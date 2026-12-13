"""
性能测试模块 - 测试应用程序的延迟和准确性
"""
import os
import sys
import time
import json
import threading
import queue
import argparse
from typing import Dict, List, Optional, Tuple

# 尝试导入应用程序模块
try:
    from src.audio_capture import AudioCapture
    from src.transcription import WhisperTranscriber
    from src.translation import DeepLTranslator, OpenAITranslator, GeminiTranslator, TranslationManager
    from src.subtitle_ui import SubtitleManager
except ImportError:
    print("错误: 无法导入应用程序模块，请确保当前目录是项目根目录")
    sys.exit(1)

class PerformanceTester:
    """性能测试器，测试应用程序的延迟和准确性"""
    
    def __init__(self, config_file=None):
        """
        初始化性能测试器
        
        参数:
            config_file: 配置文件路径，如果为None则使用默认配置
        """
        # 加载配置
        self.config = self._load_config(config_file)
        
        # 初始化组件
        self.audio_capture = None
        self.transcriber = None
        self.translation_manager = None
        self.subtitle_manager = None
        
        # 测试结果
        self.results = {
            "audio_capture": {
                "latency": [],
                "stability": 0.0
            },
            "transcription": {
                "latency": [],
                "accuracy": 0.0
            },
            "translation": {
                "latency": [],
                "quality": 0.0
            },
            "subtitle": {
                "latency": [],
                "smoothness": 0.0
            },
            "overall": {
                "latency": 0.0,
                "cpu_usage": [],
                "memory_usage": []
            }
        }
        
        # 测试状态
        self.is_running = False
        self.test_thread = None
        
        # 测试样本
        self.test_samples = []
        
        # 测试日志
        self.log_file = "performance_test_log.txt"
    
    def _load_config(self, config_file):
        """加载配置文件"""
        # 默认配置
        default_config = {
            "audio": {
                "device_type": "loopback",
                "chunk_size": 1024,
                "sample_rate": 16000
            },
            "transcription": {
                "model": "small",
                "language": "en",
                "compute_type": "float16"
            },
            "translation": {
                "source_lang": "en",
                "target_lang": "zh",
                "provider": "deepl",
                "batch_size": 1,
                "context_window_size": 3
            },
            "subtitle": {
                "font_size": 24,
                "opacity": 0.9,
                "bg_opacity": 0.5,
                "text_color": "#FFFFFF",
                "bg_color": "#000000",
                "width": 800,
                "height": 100,
                "position": "bottom"
            },
            "test": {
                "duration": 60,  # 测试持续时间（秒）
                "sample_interval": 1.0,  # 采样间隔（秒）
                "test_audio_file": "test_audio.wav"  # 测试音频文件
            }
        }
        
        # 如果提供了配置文件，尝试加载
        if config_file and os.path.exists(config_file):
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                
                # 合并配置
                self._merge_config(default_config, user_config)
            except Exception as e:
                print(f"加载配置文件时出错: {e}")
                print("使用默认配置")
        
        return default_config
    
    def _merge_config(self, default_config, user_config):
        """合并用户配置到默认配置"""
        for key, value in user_config.items():
            if key in default_config and isinstance(value, dict) and isinstance(default_config[key], dict):
                self._merge_config(default_config[key], value)
            else:
                default_config[key] = value
    
    def _init_components(self):
        """初始化测试组件"""
        print("初始化测试组件...")
        
        # 初始化音频捕获
        try:
            audio_config = self.config["audio"]
            self.audio_capture = AudioCapture(
                chunk_size=audio_config["chunk_size"],
                device_type=audio_config["device_type"]
            )
            print("音频捕获模块初始化成功")
        except Exception as e:
            print(f"初始化音频捕获模块时出错: {e}")
            return False
        
        # 初始化语音识别
        try:
            transcription_config = self.config["transcription"]
            self.transcriber = WhisperTranscriber(
                model_name=transcription_config["model"],
                language=transcription_config["language"],
                compute_type=transcription_config["compute_type"]
            )
            
            # 加载模型
            if not self.transcriber.load_model():
                print("加载Whisper模型失败")
                return False
            
            print("语音识别模块初始化成功")
        except Exception as e:
            print(f"初始化语音识别模块时出错: {e}")
            return False
        
        # 初始化翻译管理器
        try:
            translation_config = self.config["translation"]
            
            # 根据配置选择翻译提供者
            provider = translation_config["provider"].lower()
            
            if provider == "deepl":
                # 从环境变量获取API密钥
                api_key = os.environ.get("DEEPL_API_KEY", "")
                if not api_key:
                    print("错误: 未设置DeepL API密钥环境变量")
                    print("请设置DEEPL_API_KEY环境变量")
                    return False
                
                translator = DeepLTranslator(
                    api_key=api_key,
                    source_lang=translation_config["source_lang"],
                    target_lang=translation_config["target_lang"]
                )
            
            elif provider == "openai":
                # 从环境变量获取API密钥
                api_key = os.environ.get("OPENAI_API_KEY", "")
                if not api_key:
                    print("错误: 未设置OpenAI API密钥环境变量")
                    print("请设置OPENAI_API_KEY环境变量")
                    return False
                
                translator = OpenAITranslator(
                    api_key=api_key,
                    source_lang=translation_config["source_lang"],
                    target_lang=translation_config["target_lang"]
                )
            
            elif provider == "gemini":
                # 从环境变量获取API密钥
                api_key = os.environ.get("GOOGLE_API_KEY", "")
                if not api_key:
                    print("错误: 未设置Google API密钥环境变量")
                    print("请设置GOOGLE_API_KEY环境变量")
                    return False
                
                translator = GeminiTranslator(
                    api_key=api_key,
                    source_lang=translation_config["source_lang"],
                    target_lang=translation_config["target_lang"]
                )
            
            else:
                print(f"错误: 不支持的翻译提供者 {provider}")
                return False
            
            # 创建翻译管理器
            self.translation_manager = TranslationManager(
                translator=translator,
                context_window_size=translation_config["context_window_size"],
                batch_size=translation_config["batch_size"]
            )
            
            # 设置翻译回调
            self.translation_manager.set_on_translation_callback(self._on_translation_completed)
            
            print("翻译管理器初始化成功")
        except Exception as e:
            print(f"初始化翻译管理器时出错: {e}")
            return False
        
        # 初始化字幕管理器
        try:
            subtitle_config = self.config["subtitle"]
            self.subtitle_manager = SubtitleManager(**subtitle_config)
            print("字幕管理器初始化成功")
        except Exception as e:
            print(f"初始化字幕管理器时出错: {e}")
            return False
        
        return True
    
    def _on_translation_completed(self, original_text, translated_text):
        """翻译完成回调"""
        # 记录翻译延迟
        current_time = time.time()
        
        # 查找对应的原文记录
        for sample in self.test_samples:
            if sample["text"] == original_text and "translation_start_time" in sample:
                # 计算延迟
                latency = current_time - sample["translation_start_time"]
                self.results["translation"]["latency"].append(latency)
                
                # 记录翻译结果
                sample["translated_text"] = translated_text
                sample["translation_end_time"] = current_time
                
                # 更新字幕
                if self.subtitle_manager:
                    # 记录字幕显示开始时间
                    sample["subtitle_start_time"] = current_time
                    self.subtitle_manager.update_subtitle(translated_text)
                
                # 记录日志
                self._log(f"翻译完成: {original_text} -> {translated_text} (延迟: {latency:.3f}秒)")
                break
    
    def _log(self, message):
        """记录测试日志"""
        try:
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            log_entry = f"[{timestamp}] {message}\n"
            
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
            
            print(log_entry.strip())
        except Exception as e:
            print(f"记录日志时出错: {e}")
    
    def _test_thread_func(self):
        """测试线程函数"""
        try:
            # 记录测试开始
            self._log("性能测试开始")
            
            # 启动各组件
            if not self.audio_capture.start():
                self._log("启动音频捕获失败")
                return
            
            if not self.transcriber.start():
                self._log("启动语音识别失败")
                self.audio_capture.stop()
                return
            
            if not self.translation_manager.start():
                self._log("启动翻译管理器失败")
                self.audio_capture.stop()
                self.transcriber.stop()
                return
            
            if not self.subtitle_manager.start():
                self._log("启动字幕管理器失败")
                self.audio_capture.stop()
                self.transcriber.stop()
                self.translation_manager.stop()
                return
            
            # 测试参数
            test_config = self.config["test"]
            duration = test_config["duration"]
            sample_interval = test_config["sample_interval"]
            
            # 测试开始时间
            start_time = time.time()
            
            # 主测试循环
            while self.is_running and (time.time() - start_time) < duration:
                try:
                    # 获取音频数据
                    audio_capture_start_time = time.time()
                    audio_data = self.audio_capture.get_audio(block=True, timeout=0.5)
                    
                    if audio_data is not None:
                        # 记录音频捕获延迟
                        audio_capture_latency = time.time() - audio_capture_start_time
                        self.results["audio_capture"]["latency"].append(audio_capture_latency)
                        
                        # 输入音频数据进行转写
                        transcription_start_time = time.time()
                        self.transcriber.feed_audio(audio_data)
                        
                        # 获取当前转写文本
                        text = self.transcriber.get_current_text()
                        if text and text.strip():
                            # 记录转写延迟
                            transcription_latency = time.time() - transcription_start_time
                            self.results["transcription"]["latency"].append(transcription_latency)
                            
                            # 创建测试样本
                            sample = {
                                "text": text,
                                "audio_capture_time": audio_capture_start_time,
                                "audio_capture_latency": audio_capture_latency,
                                "transcription_start_time": transcription_start_time,
                                "transcription_end_time": time.time(),
                                "transcription_latency": transcription_latency,
                                "translation_start_time": time.time()
                            }
                            self.test_samples.append(sample)
                            
                            # 提交翻译请求
                            self.translation_manager.translate_text(text)
                            
                            # 记录日志
                            self._log(f"转写文本: {text} (音频延迟: {audio_capture_latency:.3f}秒, 转写延迟: {transcription_latency:.3f}秒)")
                    
                    # 采样CPU和内存使用情况
                    self._sample_system_metrics()
                    
                    # 等待下一个采样间隔
                    time.sleep(sample_interval)
                
                except Exception as e:
                    self._log(f"测试循环出错: {e}")
                    time.sleep(1.0)
            
            # 等待所有翻译完成
            self._log("等待所有翻译完成...")
            time.sleep(5.0)
            
            # 停止各组件
            self.audio_capture.stop()
            self.transcriber.stop()
            self.translation_manager.stop()
            self.subtitle_manager.stop()
            
            # 计算总体延迟
            self._calculate_overall_latency()
            
            # 记录测试结束
            self._log("性能测试结束")
            
            # 输出测试结果
            self._print_test_results()
        
        except Exception as e:
            self._log(f"测试线程出错: {e}")
    
    def _sample_system_metrics(self):
        """采样系统指标（CPU和内存使用）"""
        try:
            import psutil
            
            # 获取当前进程
            process = psutil.Process(os.getpid())
            
            # 获取CPU使用率
            cpu_percent = process.cpu_percent(interval=0.1)
            self.results["overall"]["cpu_usage"].append(cpu_percent)
            
            # 获取内存使用
            memory_info = process.memory_info()
            memory_mb = memory_info.rss / (1024 * 1024)  # 转换为MB
            self.results["overall"]["memory_usage"].append(memory_mb)
        
        except ImportError:
            # psutil库未安装，跳过系统指标采样
            pass
        except Exception as e:
            self._log(f"采样系统指标时出错: {e}")
    
    def _calculate_overall_latency(self):
        """计算总体延迟"""
        total_latency = 0.0
        count = 0
        
        for sample in self.test_samples:
            if "audio_capture_time" in sample and "subtitle_start_time" in sample:
                # 计算端到端延迟（从音频捕获到字幕显示）
                latency = sample["subtitle_start_time"] - sample["audio_capture_time"]
                total_latency += latency
                count += 1
        
        if count > 0:
            self.results["overall"]["latency"] = total_latency / count
    
    def _print_test_results(self):
        """打印测试结果"""
        self._log("\n===== 性能测试结果 =====")
        
        # 音频捕获延迟
        audio_latencies = self.results["audio_capture"]["latency"]
        if audio_latencies:
            avg_audio_latency = sum(audio_latencies) / len(audio_latencies)
            max_audio_latency = max(audio_latencies)
            min_audio_latency = min(audio_latencies)
            self._log(f"音频捕获延迟: 平均 {avg_audio_latency:.3f}秒, 最大 {max_audio_latency:.3f}秒, 最小 {min_audio_latency:.3f}秒")
        
        # 转写延迟
        transcription_latencies = self.results["transcription"]["latency"]
        if transcription_latencies:
            avg_transcription_latency = sum(transcription_latencies) / len(transcription_latencies)
            max_transcription_latency = max(transcription_latencies)
            min_transcription_latency = min(transcription_latencies)
            self._log(f"语音识别延迟: 平均 {avg_transcription_latency:.3f}秒, 最大 {max_transcription_latency:.3f}秒, 最小 {min_transcription_latency:.3f}秒")
        
        # 翻译延迟
        translation_latencies = self.results["tran
(Content truncated due to size limit. Use line ranges to read in chunks)