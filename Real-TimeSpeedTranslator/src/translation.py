"""
翻译模块 - 集成DeepL和OpenAI GPT-4和Google Gemini Pro翻译API

此模块提供了统一的翻译接口，支持多种翻译API，包括：
1. DeepL API - 低延迟、高并发
2. OpenAI GPT-4 API - 上下文理解、风格适应
3. Google Gemini Pro API - 平衡性能和质量

模块包含以下主要组件：
- TranslatorBase: 翻译提供者的基类
- DeepLTranslator: DeepL API实现
- OpenAITranslator: OpenAI GPT-4 API实现
- GeminiTranslator: Google Gemini Pro API实现
- TranslationManager: 翻译管理器，处理批量翻译和上下文增强
"""

import os
import time
import json
import queue
import threading
import logging
from typing import List, Dict, Callable, Optional, Any, Union

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("translation")

class TranslatorBase:
    """翻译提供者的基类，定义了统一的接口"""
    
    def __init__(self, source_lang: str = "en", target_lang: str = "zh"):
        """
        初始化翻译器
        
        参数:
            source_lang: 源语言代码
            target_lang: 目标语言代码
        """
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.name = "Base"
    
    def translate(self, text: str) -> str:
        """
        翻译文本
        
        参数:
            text: 要翻译的文本
            
        返回:
            翻译后的文本
        """
        raise NotImplementedError("子类必须实现translate方法")
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        批量翻译文本
        
        参数:
            texts: 要翻译的文本列表
            
        返回:
            翻译后的文本列表
        """
        return [self.translate(text) for text in texts]
    
    def get_name(self) -> str:
        """获取翻译器名称"""
        return self.name


class DeepLTranslator(TranslatorBase):
    """使用DeepL API的翻译器实现"""
    
    def __init__(self, api_key: str, source_lang: str = "EN", target_lang: str = "ZH"):
        """
        初始化DeepL翻译器
        
        参数:
            api_key: DeepL API密钥
            source_lang: 源语言代码 (DeepL格式)
            target_lang: 目标语言代码 (DeepL格式)
        """
        super().__init__(source_lang, target_lang)
        self.api_key = api_key
        self.name = "DeepL"
        
        # DeepL API URL
        self.api_url = "https://api-free.deepl.com/v2/translate"
        if not api_key.endswith(":fx"):
            # 使用付费API
            self.api_url = "https://api.deepl.com/v2/translate"
        
        # 导入请求库
        try:
            import requests
            self.requests = requests
        except ImportError:
            logger.error("请安装requests库: pip install requests")
            raise
    
    def translate(self, text: str) -> str:
        """
        使用DeepL API翻译文本
        
        参数:
            text: 要翻译的文本
            
        返回:
            翻译后的文本
        """
        if not text or not text.strip():
            return ""
        
        try:
            # 准备请求参数
            params = {
                "auth_key": self.api_key,
                "text": text,
                "source_lang": self.source_lang,
                "target_lang": self.target_lang
            }
            
            # 发送请求
            response = self.requests.post(self.api_url, data=params)
            response.raise_for_status()
            
            # 解析响应
            result = response.json()
            if "translations" in result and len(result["translations"]) > 0:
                return result["translations"][0]["text"]
            else:
                logger.warning(f"DeepL API返回了意外的响应格式: {result}")
                return text
        
        except Exception as e:
            logger.error(f"DeepL翻译出错: {e}")
            return text
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        批量翻译文本 (DeepL API支持批量翻译)
        
        参数:
            texts: 要翻译的文本列表
            
        返回:
            翻译后的文本列表
        """
        if not texts:
            return []
        
        try:
            # 准备请求参数
            params = {
                "auth_key": self.api_key,
                "source_lang": self.source_lang,
                "target_lang": self.target_lang
            }
            
            # DeepL API接受多个text参数
            for i, text in enumerate(texts):
                params[f"text"] = text
            
            # 发送请求
            response = self.requests.post(self.api_url, data=params)
            response.raise_for_status()
            
            # 解析响应
            result = response.json()
            if "translations" in result:
                return [t["text"] for t in result["translations"]]
            else:
                logger.warning(f"DeepL API返回了意外的响应格式: {result}")
                return texts
        
        except Exception as e:
            logger.error(f"DeepL批量翻译出错: {e}")
            return texts


class OpenAITranslator(TranslatorBase):
    """使用OpenAI GPT-4 API的翻译器实现"""
    
    def __init__(self, api_key: str, source_lang: str = "en", target_lang: str = "zh", model: str = "gpt-4o"):
        """
        初始化OpenAI翻译器
        
        参数:
            api_key: OpenAI API密钥
            source_lang: 源语言代码
            target_lang: 目标语言代码
            model: 使用的模型名称
        """
        super().__init__(source_lang, target_lang)
        self.api_key = api_key
        self.model = model
        self.name = "OpenAI"
        
        # 导入OpenAI库
        try:
            import openai
            self.openai = openai
            self.openai.api_key = api_key
        except ImportError:
            logger.error("请安装OpenAI库: pip install openai")
            raise
        
        # 语言名称映射
        self.lang_names = {
            "en": "English",
            "zh": "Chinese",
            "ja": "Japanese",
            "ko": "Korean",
            "fr": "French",
            "de": "German",
            "es": "Spanish",
            "it": "Italian",
            "ru": "Russian",
            "pt": "Portuguese"
        }
        
        # 获取源语言和目标语言的名称
        self.source_lang_name = self.lang_names.get(source_lang.lower(), source_lang)
        self.target_lang_name = self.lang_names.get(target_lang.lower(), target_lang)
    
    def translate(self, text: str) -> str:
        """
        使用OpenAI API翻译文本
        
        参数:
            text: 要翻译的文本
            
        返回:
            翻译后的文本
        """
        if not text or not text.strip():
            return ""
        
        try:
            # 准备提示
            prompt = f"Translate the following {self.source_lang_name} text to {self.target_lang_name}. Preserve the original meaning, tone, and nuance as much as possible. Only return the translated text without any explanations or additional content.\n\nText: {text}"
            
            # 发送请求
            response = self.openai.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a professional translator."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1024
            )
            
            # 解析响应
            if response.choices and len(response.choices) > 0:
                return response.choices[0].message.content.strip()
            else:
                logger.warning(f"OpenAI API返回了意外的响应格式: {response}")
                return text
        
        except Exception as e:
            logger.error(f"OpenAI翻译出错: {e}")
            return text
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        批量翻译文本 (OpenAI API不支持真正的批量翻译，但我们可以合并文本)
        
        参数:
            texts: 要翻译的文本列表
            
        返回:
            翻译后的文本列表
        """
        if not texts:
            return []
        
        try:
            # 使用特殊分隔符合并文本
            separator = "\n---ITEM---\n"
            combined_text = separator.join(texts)
            
            # 准备提示
            prompt = f"Translate the following {self.source_lang_name} texts to {self.target_lang_name}. Each text is separated by '{separator}'. Preserve the original meaning, tone, and nuance as much as possible. Return the translated texts with the same separator.\n\n{combined_text}"
            
            # 发送请求
            response = self.openai.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a professional translator."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=4096
            )
            
            # 解析响应
            if response.choices and len(response.choices) > 0:
                translated_combined = response.choices[0].message.content.strip()
                # 分割翻译后的文本
                translated_texts = translated_combined.split(separator)
                
                # 确保翻译后的文本数量与原文本数量一致
                if len(translated_texts) == len(texts):
                    return translated_texts
                else:
                    logger.warning(f"OpenAI批量翻译返回的文本数量与原文本数量不一致: {len(translated_texts)} vs {len(texts)}")
                    # 尝试单独翻译
                    return [self.translate(text) for text in texts]
            else:
                logger.warning(f"OpenAI API返回了意外的响应格式: {response}")
                return texts
        
        except Exception as e:
            logger.error(f"OpenAI批量翻译出错: {e}")
            return texts


class GeminiTranslator(TranslatorBase):
    """使用Google Gemini Pro API的翻译器实现"""
    
    def __init__(self, api_key: str, source_lang: str = "en", target_lang: str = "zh", model: str = "gemini-pro"):
        """
        初始化Google Gemini翻译器
        
        参数:
            api_key: Google API密钥
            source_lang: 源语言代码
            target_lang: 目标语言代码
            model: 使用的模型名称
        """
        super().__init__(source_lang, target_lang)
        self.api_key = api_key
        self.model = model
        self.name = "Gemini"
        
        # 导入Google Generative AI库
        try:
            import google.generativeai as genai
            self.genai = genai
            self.genai.configure(api_key=api_key)
        except ImportError:
            logger.error("请安装Google Generative AI库: pip install google-generativeai")
            raise
        
        # 语言名称映射
        self.lang_names = {
            "en": "English",
            "zh": "Chinese",
            "ja": "Japanese",
            "ko": "Korean",
            "fr": "French",
            "de": "German",
            "es": "Spanish",
            "it": "Italian",
            "ru": "Russian",
            "pt": "Portuguese"
        }
        
        # 获取源语言和目标语言的名称
        self.source_lang_name = self.lang_names.get(source_lang.lower(), source_lang)
        self.target_lang_name = self.lang_names.get(target_lang.lower(), target_lang)
        
        # 初始化模型
        self.generation_config = {
            "temperature": 0.2,
            "top_p": 0.8,
            "top_k": 40,
            "max_output_tokens": 1024,
        }
        
        self.model_instance = self.genai.GenerativeModel(
            model_name=self.model,
            generation_config=self.generation_config
        )
    
    def translate(self, text: str) -> str:
        """
        使用Google Gemini API翻译文本
        
        参数:
            text: 要翻译的文本
            
        返回:
            翻译后的文本
        """
        if not text or not text.strip():
            return ""
        
        try:
            # 准备提示
            prompt = f"Translate the following {self.source_lang_name} text to {self.target_lang_name}. Preserve the original meaning, tone, and nuance as much as possible. Only return the translated text without any explanations or additional content.\n\nText: {text}"
            
            # 发送请求
            response = self.model_instance.generate_content(prompt)
            
            # 解析响应
            if response and hasattr(response, "text"):
                return response.text.strip()
            else:
                logger.warning(f"Google Gemini API返回了意外的响应格式: {response}")
                return text
        
        except Exception as e:
            logger.error(f"Google Gemini翻译出错: {e}")
            return text
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        批量翻译文本 (Gemini API不支持真正的批量翻译，但我们可以合并文本)
        
        参数:
            texts: 要翻译的文本列表
            
        返回:
            翻译后的文本列表
        """
        if not texts:
            return []
        
        try:
            # 使用特殊分隔符合并文本
            separator = "\n---ITEM---\n"
            combined_text = separator.join(texts)
            
            # 准备提示
            prompt = f"Translate the following {self.source_lang_name} texts to {self.target_lang_name}. Each text is separated by '{separator}'. Preserve the original meaning, tone, and nuance as much as possible. Return the translated texts with the same separator.\n\n{combined_text}"
            
            # 发送请求
            response = self.model_instance.generate_content(prompt)
            
            # 解析响应
            if response and hasattr(response, "text"):
                translated_combined = response.text.strip()
                # 分割翻译后的文本
                translated_texts = translated_combined.split(separator)
                
                # 确保翻译后的文本数量与原文本数量一致
                if len(translated_texts) == len(texts):
                    return translated_texts
                else:
                    logger.warning(f"Google Gemini批量翻译返回的文本数量与原文本数量不一致: {len(translated_texts)} vs {len(texts)}")
                    # 尝试单独翻译
                    return [self.translate(text) for text in texts]
            else:
                logger.warning(f"Google Gemini API返回了意外的响应格式: {response}")
                return texts
        
        except Exception as e:
            logger.error(f"Google Gemini批量翻译出错: {e}")
            return texts


class TranslationManager:
    """翻译管理器，处理批量翻译和上下文增强"""
    
    def __init__(self, translator: TranslatorBase, context_window_size: int = 3, batch_size: int = 1):
        """
        初始化翻译管理器
        
        参数:
            translator: 翻译提供者实例
            context_window_size: 上下文窗口大小
            batch_size: 批量翻译大小
        """
        self.translator = translator
        self.context_window_size = context_window_size
        self.batch_size = batch_size
        
        # 翻译队列
        self.translation_queue = queue.Queue()
        
        # 上下文历史
        self.context_history = []
        
        # 翻译线程
        self.translation_thread = None
        self.is_running = False
        
        # 翻译回调
        self.on_translation_callback = None
        
        # 线程锁
        self.lock = threading.Lock()
    
    def set_on_translation_callback(self, callback: Callable[[str, str], None]):
        """
        设置翻译完成回调函数
        
        参数:
            callback: 回调函数，接收原文和译文两个参数
        """
        self.on_translation_callback = callback
    
    def start(self) -> bool:
        """
        启动翻译管理器
        
        返回:
            是否成功启动
        """
        if self.is_running:
            logger.warning("翻译管理器已经在运行")
            return True
        
        self.is_running = True
        self.translation_thread = threading.Thread(target=self._translation_worker)
        self.translation_thread.daemon = True
        self.translation_thread.start()
        
        logger.info(f"翻译管理器已启动 (使用{self.translator.get_name()}翻译器)")
        return True
    
    def stop(self) -> bool:
        """
        停止翻译管理器
        
        返回:
            是否成功停止
        """
        if not self.is_running:
            logger.warning("翻译管理器未在运行")
            return True
        
        self.is_running = False
        if self.translation_thread:
            self.translation_thread.join(timeout=5.0)
            self.translation_thread = None
        
        logger.info("翻译管理器已停止")
        return True
    
    def translate_text(self, text: str) -> None:
        """
        提交文本进行翻译
        
        参数:
            text: 要翻译的文本
        """
        if not text or not text.strip():
            return
        
        # 将文本放入队列
        self.translation_queue.put(text)
    
    def _translation_worker(self) -> None:
        """翻译工作线程"""
        batch = []
        last_batch_time = time.time()
        
        while self.is_running:
            try:
                # 尝试从队列获取文本
                try:
                    text = self.translation_queue.get(block=True, timeout=0.5)
                    batch.append(text)
                    self.translation_queue.task_done()
                except queue.Empty:
                    # 队列为空，检查是否需要处理当前批次
                    if batch and (len(batch) >= self.batch_size or time.time() - last_batch_time > 2.0):
                        self._process_batch(batch)
                        batch = []
                        last_batch_time = time.time()
                    continue
                
                # 检查批次大小
                if len(batch) >= self.batch_size:
                    self._process_batch(batch)
                    batch = []
                    last_batch_time = time.time()
            
            except Exception as e:
                logger.error(f"翻译工作线程出错: {e}")
                time.sleep(1.0)
        
        # 处理剩余的批次
        if batch:
            self._process_batch(batch)
    
    def _process_batch(self, batch: List[str]) -> None:
        """
        处理翻译批次
        
        参数:
            batch: 要翻译的文本批次
        """
        try:
            # 更新上下文历史
            with self.lock:
                for text in batch:
                    self.context_history.append(text)
                    # 保持上下文窗口大小
                    if len(self.context_history) > self.context_window_size:
                        self.context_history.pop(0)
            
            # 如果批次大小为1且不需要上下文增强，直接翻译
            if len(batch) == 1 and self.context_window_size <= 1:
                text = batch[0]
                translated_text = self.translator.translate(text)
                
                # 调用回调函数
                if self.on_translation_callback:
                    self.on_translation_callback(text, translated_text)
                
                return
            
            # 批量翻译
            translated_texts = self.translator.translate_batch(batch)
            
            # 调用回调函数
            if self.on_translation_callback:
                for i, text in enumerate(batch):
                    if i < len(translated_texts):
                        self.on_translation_callback(text, translated_texts[i])
        
        except Exception as e:
            logger.error(f"处理翻译批次时出错: {e}")
    
    def get_context_history(self) -> List[str]:
        """
        获取上下文历史
        
        返回:
            上下文历史文本列表
        """
        with self.lock:
            return self.context_history.copy()
    
    def clear_context_history(self) -> None:
        """清除上下文历史"""
        with self.lock:
            self.context_history.clear()
    
    def set_translator(self, translator: TranslatorBase) -> None:
        """
        设置翻译提供者
        
        参数:
            translator: 新的翻译提供者实例
        """
        self.translator = translator
        logger.info(f"已切换到{translator.get_name()}翻译器")
    
    def get_queue_size(self) -> int:
        """
        获取当前队列大小
        
        返回:
            队列中等待翻译的文本数量
        """
        return self.translation_queue.qsize()
