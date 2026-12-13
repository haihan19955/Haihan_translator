"""
主应用程序 - 集成音频捕获、语音识别、翻译和字幕显示模块
"""
import os
import sys
import time
import json
import threading
import queue
import argparse
from typing import Dict, List, Optional, Tuple

# 导入自定义模块
from audio_capture import AudioCapture
from transcription import WhisperTranscriber
from translation import DeepLTranslator, OpenAITranslator, GeminiTranslator, TranslationManager
from subtitle_ui import SubtitleManager

class RealTimeTranslator:
    """实时语音翻译应用程序主类"""
    
    def __init__(self, config_file=None):
        """
        初始化实时语音翻译应用
        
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
        
        # 线程和队列
        self.is_running = False
        self.audio_processing_thread = None
        self.transcription_queue = queue.Queue(maxsize=100)
        self.translation_queue = queue.Queue(maxsize=100)
        
        # 日志
        self.log_enabled = self.config.get("logging", {}).get("enabled", False)
        self.log_file = self.config.get("logging", {}).get("file", "translation_log.txt")
        
        # 热键
        self.hotkey_thread = None
        self.is_paused = False
    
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
                "language": "zh",
                "compute_type": "float16"
            },
            "translation": {
                "source_lang": "zh",
                "target_lang": "en",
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
            "logging": {
                "enabled": True,
                "file": "translation_log.txt"
            },
            "hotkeys": {
                "toggle_translation": "ctrl+shift+t",
                "toggle_subtitle": "ctrl+shift+s"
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
    
    def _save_config(self, config_file):
        """保存配置到文件"""
        try:
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
            print(f"配置已保存到 {config_file}")
            return True
        except Exception as e:
            print(f"保存配置文件时出错: {e}")
            return False
    
    def _init_audio_capture(self):
        """初始化音频捕获模块"""
        audio_config = self.config["audio"]
        
        try:
            self.audio_capture = AudioCapture(
                chunk_size=audio_config["chunk_size"],
                device_type=audio_config["device_type"]
            )
            return True
        except Exception as e:
            print(f"初始化音频捕获模块时出错: {e}")
            return False
    
    def _init_transcriber(self):
        """初始化语音识别模块"""
        transcription_config = self.config["transcription"]
        
        try:
            self.transcriber = WhisperTranscriber(
                model_name=transcription_config["model"],
                language=transcription_config["language"],
                compute_type=transcription_config["compute_type"]
            )
            
            # 加载模型
            if not self.transcriber.load_model():
                print("加载Whisper模型失败")
                return False
            
            return True
        except Exception as e:
            print(f"初始化语音识别模块时出错: {e}")
            return False
    
    def _init_translation_manager(self):
        """初始化翻译管理器"""
        translation_config = self.config["translation"]
        
        try:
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
            
            return True
        
        except Exception as e:
            print(f"初始化翻译管理器时出错: {e}")
            return False
    
    def _init_subtitle_manager(self):
        """初始化字幕管理器"""
        subtitle_config = self.config["subtitle"]
        
        try:
            self.subtitle_manager = SubtitleManager(**subtitle_config)
            return True
        except Exception as e:
            print(f"初始化字幕管理器时出错: {e}")
            return False
    
    def _init_hotkeys(self):
        """初始化热键"""
        try:
            # 尝试导入keyboard库
            import keyboard
            
            # 注册热键
            hotkeys = self.config.get("hotkeys", {})
            
            # 切换翻译热键
            toggle_translation_key = hotkeys.get("toggle_translation", "ctrl+shift+t")
            keyboard.add_hotkey(toggle_translation_key, self._toggle_translation)
            
            # 切换字幕热键
            toggle_subtitle_key = hotkeys.get("toggle_subtitle", "ctrl+shift+s")
            keyboard.add_hotkey(toggle_subtitle_key, self._toggle_subtitle)
            
            print(f"热键已注册: {toggle_translation_key} (切换翻译), {toggle_subtitle_key} (切换字幕)")
            return True
        
        except ImportError:
            print("警告: 未找到keyboard库，热键功能不可用")
            print("请使用 'pip install keyboard' 安装")
            return False
        
        except Exception as e:
            print(f"初始化热键时出错: {e}")
            return False
    
    def _toggle_translation(self):
        """切换翻译状态"""
        self.is_paused = not self.is_paused
        status = "暂停" if self.is_paused else "恢复"
        print(f"翻译已{status}")
        
        if self.subtitle_manager:
            self.subtitle_manager.update_subtitle(f"翻译已{status}")
    
    def _toggle_subtitle(self):
        """切换字幕显示"""
        if self.subtitle_manager and self.subtitle_manager.overlay:
            visible = self.subtitle_manager.overlay.isVisible()
            if visible:
                self.subtitle_manager.overlay.hide()
            else:
                self.subtitle_manager.overlay.show()
    
    def _audio_processing_thread_func(self):
        """音频处理线程函数"""
        while self.is_running:
            try:
                # 如果暂停，则跳过处理
                if self.is_paused:
                    time.sleep(0.1)
                    continue
                
                # 获取音频数据
                audio_data = self.audio_capture.get_audio(block=True, timeout=0.5)
                if audio_data is None:
                    continue
                
                # 输入音频数据进行转写
                self.transcriber.feed_audio(audio_data)
                
                # 获取当前转写文本
                text = self.transcriber.get_current_text()
                if text and text.strip():
                    # 放入转写队列
                    try:
                        self.transcription_queue.put(text, block=False)
                    except queue.Full:
                        # 队列满，丢弃最旧的项目
                        try:
                            self.transcription_queue.get_nowait()
                            self.transcription_queue.put(text, block=False)
                        except (queue.Empty, queue.Full):
                            pass
                    
                    # 提交翻译请求
                    self.translation_manager.translate_text(text)
                
                # 短暂休眠以减少CPU使用
                time.sleep(0.01)
            
            except Exception as e:
                print(f"音频处理线程出错: {e}")
                time.sleep(0.5)
    
    def _on_translation_completed(self, original_text, translated_text):
        """翻译完成回调"""
        # 更新字幕
        if self.subtitle_manager:
            self.subtitle_manager.update_subtitle(translated_text)
        
        # 记录日志
        if self.log_enabled:
            self._log_translation(original_text, translated_text)
    
    def _log_translation(self, original_text, translated_text):
        """记录翻译日志"""
        try:
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            log_entry = f"[{timestamp}]\n原文: {original_text}\n译文: {translated_text}\n\n"
            
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        
        except Exception as e:
            print(f"记录翻译日志时出错: {e}")
    
    def start(self):
        """启动实时语音翻译应用"""
        print("正在启动实时语音翻译应用...")
        
        # 初始化各模块
        if not self._init_audio_capture():
            return False
        
        if not self._init_transcriber():
            return False
        
        if not self._init_translation_manager():
            return False
        
        if not self._init_subtitle_manager():
            return False
        
        # 启动各模块
        if not self.audio_capture.start():
            print("启动音频捕获失败")
            return False
        
        if not self.transcriber.start():
            print("启动语音识别失败")
            self.audio_capture.stop()
            return False
        
        if not self.translation_manager.start():
            print("启动翻译管理器失败")
            self.audio_capture.stop()
            self.transcriber.stop()
            return False
        
        if not self.subtitle_manager.start():
            print("启动字幕管理器失败")
            self.audio_capture.stop()
            self.transcriber.stop()
            self.translation_manager.stop()
            return False
        
        # 初始化热键（可选）
        self._init_hotkeys()
        
        # 启动音频处理线程
        self.is_running = True
        self.audio_processing_thread = threading.Thread(target=self._audio_processing_thread_func)
        self.audio_processing_thread.daemon = True
        self.audio_processing_thread.start()
        
        print("实时语音翻译应用已启动")
        return True
    
    def stop(self):
        """停止实时语音翻译应用"""
        print("正在停止实时语音翻译应用...")
        
        # 停止音频处理线程
        self.is_running = False
        if self.audio_processing_thread:
            self.audio_processing_thread.join(timeout=2.0)
            self.audio_processing_thread = None
        
        # 停止各模块
        if self.audio_capture:
            self.audio_capture.stop()
        
        if self.transcriber:
            self.transcriber.stop()
        
        if self.translation_manager:
            self.translation_manager.stop()
        
        if self.subtitle_manager:
            self.subtitle_manager.stop()
        
        print("实时语音翻译应用已停止")
    
    def run(self):
        """运行应用程序主循环"""
        if not self.start():
            print("启动应用程序失败")
            return 1
        
        try:
            # 运行字幕管理器的主循环
            if self.subtitle_manager:
                return self.subtitle_manager.run()
            else:
                # 如果没有UI，则在主线程中等待
                while self.is_running:
                    time.sleep(0.1)
                return 0
        
        except KeyboardInterrupt:
            print("\n应用程序被用户中断")
        
        finally:
            self.stop()
        
        return 0


def main():
    """主函数"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(description="实时语音翻译应用")
    parser.add_argument("--config", help="配置文件路径")
    args = parser.parse_args()

    # 设置DeepL API密钥环境变量（如有需要）
    os.environ["DEEPL_API_KEY"] = "d9ad7ca2-6263-4660-acd7-ccd7bc12e9be:fx"

    # 创建应用程序实例
    app = RealTimeTranslator(config_file=args.config)
    
    # 运行应用程序
    return app.run()


if __name__ == "__main__":
    sys.exit(main())
