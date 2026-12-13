"""
实时语音转写模块 - 使用Whisper实现高精度实时语音识别
"""
import os
import time
import threading
import queue
import numpy as np
import torch
from datetime import datetime, timedelta

# 尝试导入whisper，如果不存在则提示安装
try:
    import whisper
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    print("警告: 未找到Whisper库，请使用 'pip install -U openai-whisper' 安装")

class WhisperTranscriber:
    """使用OpenAI Whisper模型进行实时语音转写的类"""
    
    def __init__(self, model_name="small", language="zh", device=None, 
                 compute_type="float16", phrase_timeout=3.0, initial_prompt=None):
        """
        初始化Whisper转写器
        
        参数:
            model_name: Whisper模型大小，可选 "tiny", "base", "small", "medium", "large"
            language: 语言代码，如 "zh" 表示中文，"en" 表示英文
            device: 计算设备，None表示自动选择，可以是 "cpu", "cuda", "mps" 等
            compute_type: 计算精度，可选 "float16", "float32"
            phrase_timeout: 短语超时时间（秒），超过此时间无新音频则认为是新的短语
            initial_prompt: 初始提示词，可以提高特定领域的识别准确率
        """
        self.model_name = model_name
        self.language = language
        self.compute_type = compute_type
        self.phrase_timeout = phrase_timeout
        self.initial_prompt = initial_prompt
        
        # 自动选择设备
        if device is None:
            if torch.cuda.is_available():
                self.device = "cuda"
            elif torch.backends.mps.is_available():
                self.device = "mps"
            else:
                self.device = "cpu"
        else:
            self.device = device

        # 根据设备调整compute_type
        if self.device == "cuda":
            self.compute_type = "float16"
        else:
            self.compute_type = "float32"
        
        # 模型和处理状态
        self.model = None
        self.audio_queue = queue.Queue()
        self.result_queue = queue.Queue()
        self.is_running = False
        self.processing_thread = None
        
        # 当前短语的状态
        self.phrase_time = None
        self.phrase_buffer = np.array([], dtype=np.float32)
        
        # 转写结果
        self.current_text = ""
        self.transcription_history = []
    
    def load_model(self):
        """加载Whisper模型"""
        if not WHISPER_AVAILABLE:
            print("错误: 未安装Whisper库，无法加载模型")
            return False
        
        try:
            print(f"正在加载Whisper模型 '{self.model_name}'...")
            # 对于非英语，使用多语言模型；对于英语，使用英语特定模型以提高性能
            model_to_load = self.model_name
            if self.language == "en" and self.model_name != "large":
                model_to_load = f"{self.model_name}.en"
            
            self.model = whisper.load_model(model_to_load, device=self.device)
            print(f"Whisper模型加载完成，使用设备: {self.device}")
            return True
        
        except Exception as e:
            print(f"加载Whisper模型时出错: {e}")
            return False
    
    def start(self):
        """启动转写处理线程"""
        if self.is_running:
            return
        
        if self.model is None and not self.load_model():
            return False
        
        self.is_running = True
        self.processing_thread = threading.Thread(target=self._process_audio_thread)
        self.processing_thread.daemon = True
        self.processing_thread.start()
        
        print("实时转写已启动")
        return True
    
    def stop(self):
        """停止转写处理"""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.processing_thread:
            self.processing_thread.join(timeout=2.0)
            self.processing_thread = None
        
        # 清空队列
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
        
        while not self.result_queue.empty():
            try:
                self.result_queue.get_nowait()
            except queue.Empty:
                break
        
        print("实时转写已停止")
    
    def feed_audio(self, audio_data, sample_rate=16000):
        """
        输入音频数据进行转写
        
        参数:
            audio_data: 音频数据，可以是字节数据或numpy数组
            sample_rate: 音频采样率，默认16000Hz
        """
        if not self.is_running:
            return
        
        # 将字节数据转换为numpy数组
        if isinstance(audio_data, bytes):
            # 假设音频为16位PCM
            np_audio = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
        elif isinstance(audio_data, np.ndarray):
            if audio_data.dtype != np.float32:
                np_audio = audio_data.astype(np.float32)
                # 如果是整型数据，归一化到[-1.0, 1.0]
                if np.issubdtype(audio_data.dtype, np.integer):
                    np_audio /= max(np.iinfo(audio_data.dtype).max, -np.iinfo(audio_data.dtype).min)
            else:
                np_audio = audio_data
        else:
            print(f"错误: 不支持的音频数据类型 {type(audio_data)}")
            return
        
        # 如果采样率不是16000Hz，需要重采样
        if sample_rate != 16000:
            try:
                import librosa
                np_audio = librosa.resample(np_audio, orig_sr=sample_rate, target_sr=16000)
            except ImportError:
                print("警告: 需要重采样但未安装librosa库，可能导致转写质量下降")
        
        # 将音频数据放入队列
        self.audio_queue.put(np_audio)
    
    def get_current_text(self):
        """获取当前转写文本"""
        # 检查结果队列是否有新的转写结果
        while not self.result_queue.empty():
            try:
                text, is_new_phrase = self.result_queue.get_nowait()
                if is_new_phrase:
                    if self.current_text:
                        self.transcription_history.append(self.current_text)
                    self.current_text = text
                else:
                    self.current_text = text
            except queue.Empty:
                break
        
        return self.current_text
    
    def get_transcription_history(self):
        """获取转写历史记录"""
        # 先更新当前文本
        self.get_current_text()
        
        # 返回历史记录和当前文本
        return self.transcription_history + ([self.current_text] if self.current_text else [])
    
    def _process_audio_thread(self):
        """音频处理线程"""
        while self.is_running:
            try:
                # 检查是否有新的音频数据
                if self.audio_queue.empty():
                    time.sleep(0.1)
                    continue
                
                now = datetime.now()
                
                # 获取新的音频数据
                new_audio = self.audio_queue.get()
                
                # 检查是否需要开始新的短语
                is_new_phrase = False
                if self.phrase_time is None or now - self.phrase_time > timedelta(seconds=self.phrase_timeout):
                    self.phrase_buffer = np.array([], dtype=np.float32)
                    is_new_phrase = True
                
                # 更新短语时间
                self.phrase_time = now
                
                # 将新音频添加到短语缓冲区
                self.phrase_buffer = np.concatenate([self.phrase_buffer, new_audio])
                
                # 使用Whisper模型进行转写
                result = self.model.transcribe(
                    self.phrase_buffer,
                    language=self.language,
                    initial_prompt=self.initial_prompt,
                    fp16=(self.compute_type == "float16" and self.device == "cuda")
                )
                
                # 获取转写文本
                text = result["text"].strip()
                
                # 将结果放入结果队列
                self.result_queue.put((text, is_new_phrase))
            
            except Exception as e:
                print(f"音频处理线程出错: {e}")
                time.sleep(0.5)
    
    def __del__(self):
        """析构函数，确保资源被正确释放"""
        self.stop()


def test_whisper_transcriber():
    """测试Whisper转写器功能"""
    from src.audio_capture import AudioCapture
    
    print("测试Whisper实时转写...")
    
    # 创建音频捕获对象
    audio_capture = AudioCapture(chunk_size=1024, device_type='loopback')
    
    # 创建Whisper转写器
    transcriber = WhisperTranscriber(model_name="small", language="zh")
    
    # 加载模型
    if not transcriber.load_model():
        print("加载Whisper模型失败")
        return
    
    # 启动转写器
    if not transcriber.start():
        print("启动转写器失败")
        return
    
    # 启动音频捕获
    if not audio_capture.start():
        print("启动音频捕获失败")
        transcriber.stop()
        return
    
    print("开始测试，将捕获系统音频并实时转写...")
    print("按Ctrl+C停止测试")
    
    try:
        # 测试30秒
        start_time = time.time()
        while time.time() - start_time < 30:
            # 获取音频数据
            audio_data = audio_capture.get_audio(block=True, timeout=0.5)
            if audio_data:
                # 输入音频数据进行转写
                transcriber.feed_audio(audio_data)
            
            # 获取当前转写文本
            text = transcriber.get_current_text()
            
            # 清屏并显示转写结果
            os.system('cls' if os.name == 'nt' else 'clear')
            print("实时转写结果:")
            print("-" * 50)
            print(text)
            print("-" * 50)
            
            # 短暂休眠以减少CPU使用
            time.sleep(0.1)
    
    except KeyboardInterrupt:
        print("\n测试被用户中断")
    
    finally:
        # 停止音频捕获和转写
        audio_capture.stop()
        transcriber.stop()
        
        # 显示完整的转写历史
        print("\n转写历史:")
        for i, text in enumerate(transcriber.get_transcription_history()):
            print(f"{i+1}. {text}")
        
        print("\n测试完成")


if __name__ == "__main__":
    # 测试Whisper转写器功能
    test_whisper_transcriber()
