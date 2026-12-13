"""
音频捕获模块 - 使用PyAudioWPatch实现Windows系统音频和Teams音频的实时捕获
"""
import time
import wave
import threading
import queue
import numpy as np

# 在Windows环境中使用PyAudioWPatch，在开发环境中使用普通PyAudio进行代码编写
try:
    import pyaudiowpatch as pyaudio
    USING_WPATCH = True
except ImportError:
    import pyaudio
    USING_WPATCH = False
    print("警告: 未找到PyAudioWPatch，使用标准PyAudio。在Windows环境中需要安装PyAudioWPatch以支持系统音频捕获。")

class AudioCapture:
    """音频捕获类，负责从Windows系统或Teams捕获音频"""
    
    def __init__(self, chunk_size=1024, format=pyaudio.paInt16, channels=2, rate=44100, 
                 device_type='loopback', buffer_size=10):
        """
        初始化音频捕获
        
        参数:
            chunk_size: 每次读取的音频帧大小
            format: 音频格式，默认为16位整数
            channels: 音频通道数，默认为2（立体声）
            rate: 采样率，默认为44100Hz
            device_type: 设备类型，'loopback'表示系统音频，'microphone'表示麦克风
            buffer_size: 音频缓冲区大小（单位：秒）
        """
        self.chunk_size = chunk_size
        self.format = format
        self.channels = channels
        self.rate = rate
        self.device_type = device_type
        self.buffer_size = buffer_size
        
        # 音频数据队列，用于存储捕获的音频数据
        self.audio_queue = queue.Queue(maxsize=int(buffer_size * rate / chunk_size))
        
        # 初始化PyAudio
        self.p = pyaudio.PyAudio()
        
        # 查找合适的音频设备
        self.device_info = self._find_audio_device()
        
        # 更新通道数和采样率为设备实际支持的值
        if self.device_info:
            self.channels = self.device_info["maxInputChannels"]
            self.rate = int(self.device_info["defaultSampleRate"])
        
        # 流和线程控制
        self.stream = None
        self.is_running = False
        self.capture_thread = None
    
    def _find_audio_device(self):
        """查找合适的音频设备"""
        if not USING_WPATCH and self.device_type == 'loopback':
            print("错误: 需要PyAudioWPatch才能使用loopback设备捕获系统音频")
            return None
        
        if USING_WPATCH and self.device_type == 'loopback':
            try:
                # 获取WASAPI信息
                wasapi_info = self.p.get_host_api_info_by_type(pyaudio.paWASAPI)
            except OSError:
                print("错误: 系统不支持WASAPI")
                return None
            
            # 获取默认WASAPI扬声器
            default_speakers = self.p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
            
            # 如果不是loopback设备，尝试找到对应的loopback设备
            if not default_speakers.get("isLoopbackDevice", False):
                for loopback in self.p.get_loopback_device_info_generator():
                    if default_speakers["name"] in loopback["name"]:
                        return loopback
                
                # 如果找不到对应的loopback设备，尝试使用get_default_wasapi_loopback
                try:
                    return self.p.get_default_wasapi_loopback()
                except AttributeError:
                    print("错误: 无法找到默认的WASAPI loopback设备")
                    return None
            
            return default_speakers
        else:
            # 使用默认输入设备（麦克风）
            return self.p.get_default_input_device_info()
    
    def _audio_callback(self, in_data, frame_count, time_info, status):
        """音频回调函数，将捕获的音频数据放入队列"""
        try:
            if not self.audio_queue.full():
                self.audio_queue.put(in_data)
            return (in_data, pyaudio.paContinue)
        except Exception as e:
            print(f"音频回调错误: {e}")
            return (in_data, pyaudio.paAbort)
    
    def start(self):
        """开始音频捕获"""
        if self.is_running:
            return
        
        if not self.device_info:
            print("错误: 未找到合适的音频设备，无法启动音频捕获")
            return False
        
        try:
            # 创建音频流
            self.stream = self.p.open(
                format=self.format,
                channels=self.channels,
                rate=self.rate,
                frames_per_buffer=self.chunk_size,
                input=True,
                input_device_index=self.device_info["index"],
                stream_callback=self._audio_callback
            )
            
            # 启动音频流
            self.stream.start_stream()
            self.is_running = True
            
            print(f"音频捕获已启动: 设备={self.device_info['name']}, 采样率={self.rate}Hz, 通道数={self.channels}")
            return True
        
        except Exception as e:
            print(f"启动音频捕获时出错: {e}")
            return False
    
    def stop(self):
        """停止音频捕获"""
        if not self.is_running:
            return
        
        # 停止并关闭音频流
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None
        
        # 清空音频队列
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break
        
        self.is_running = False
        print("音频捕获已停止")
    
    def get_audio(self, block=True, timeout=None):
        """
        获取音频数据
        
        参数:
            block: 是否阻塞等待
            timeout: 超时时间（秒）
            
        返回:
            音频数据字节或None（如果队列为空且非阻塞）
        """
        try:
            return self.audio_queue.get(block=block, timeout=timeout)
        except queue.Empty:
            return None
    
    def get_audio_array(self, block=True, timeout=None):
        """
        获取音频数据并转换为numpy数组
        
        参数:
            block: 是否阻塞等待
            timeout: 超时时间（秒）
            
        返回:
            音频数据numpy数组或None（如果队列为空且非阻塞）
        """
        audio_data = self.get_audio(block=block, timeout=timeout)
        if audio_data is None:
            return None
        
        # 将字节数据转换为numpy数组
        audio_array = np.frombuffer(audio_data, dtype=np.int16)
        return audio_array
    
    def save_audio(self, filename, duration):
        """
        保存音频到文件
        
        参数:
            filename: 保存的文件名
            duration: 录制时长（秒）
        """
        if not self.is_running:
            print("错误: 音频捕获未启动")
            return False
        
        try:
            # 创建WAV文件
            wave_file = wave.open(filename, 'wb')
            wave_file.setnchannels(self.channels)
            wave_file.setsampwidth(pyaudio.get_sample_size(self.format))
            wave_file.setframerate(self.rate)
            
            # 计算需要录制的帧数
            frames_to_record = int(self.rate / self.chunk_size * duration)
            
            print(f"正在录制音频到 {filename}，时长 {duration} 秒...")
            
            # 录制音频
            for _ in range(frames_to_record):
                audio_data = self.get_audio(block=True, timeout=1.0)
                if audio_data:
                    wave_file.writeframes(audio_data)
            
            # 关闭WAV文件
            wave_file.close()
            print(f"音频已保存到 {filename}")
            return True
        
        except Exception as e:
            print(f"保存音频时出错: {e}")
            return False
    
    def __del__(self):
        """析构函数，确保资源被正确释放"""
        self.stop()
        if self.p:
            self.p.terminate()


def list_audio_devices():
    """列出所有可用的音频设备"""
    try:
        p = pyaudio.PyAudio()
        
        print("\n可用音频设备:")
        print("-" * 60)
        
        # 获取设备数量
        device_count = p.get_device_count()
        
        # 遍历所有设备
        for i in range(device_count):
            device_info = p.get_device_info_by_index(i)
            
            # 设备名称
            name = device_info["name"]
            
            # 设备类型
            host_api = p.get_host_api_info_by_index(device_info["hostApi"])["name"]
            
            # 输入/输出通道
            max_input_channels = device_info["maxInputChannels"]
            max_output_channels = device_info["maxOutputChannels"]
            
            # 采样率
            default_sample_rate = device_info["defaultSampleRate"]
            
            # 是否为loopback设备
            is_loopback = device_info.get("isLoopbackDevice", False)
            
            # 打印设备信息
            print(f"设备 {i}: {name}")
            print(f"  API: {host_api}")
            print(f"  输入通道: {max_input_channels}, 输出通道: {max_output_channels}")
            print(f"  默认采样率: {default_sample_rate} Hz")
            if is_loopback:
                print(f"  Loopback设备: 是")
            print("-" * 60)
        
        # 如果是PyAudioWPatch，列出loopback设备
        if USING_WPATCH:
            try:
                print("\nWASAPI Loopback设备:")
                print("-" * 60)
                
                # 获取WASAPI信息
                wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
                
                # 获取默认WASAPI扬声器
                default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
                print(f"默认扬声器: {default_speakers['name']} (索引: {default_speakers['index']})")
                
                # 获取默认WASAPI loopback设备
                try:
                    default_loopback = p.get_default_wasapi_loopback()
                    print(f"默认Loopback设备: {default_loopback['name']} (索引: {default_loopback['index']})")
                except AttributeError:
                    print("无法获取默认Loopback设备")
                
                # 列出所有loopback设备
                print("\n所有Loopback设备:")
                for i, loopback in enumerate(p.get_loopback_device_info_generator()):
                    print(f"  {i}: {loopback['name']} (索引: {loopback['index']})")
                
                print("-" * 60)
            except Exception as e:
                print(f"列出WASAPI Loopback设备时出错: {e}")
        
        p.terminate()
    
    except Exception as e:
        print(f"列出音频设备时出错: {e}")


def test_audio_capture():
    """测试音频捕获功能"""
    print("测试音频捕获...")
    
    # 列出所有可用的音频设备
    list_audio_devices()
    
    # 创建音频捕获对象
    audio_capture = AudioCapture(chunk_size=1024, device_type='loopback')
    
    # 启动音频捕获
    if audio_capture.start():
        # 录制5秒音频
        audio_capture.save_audio("test_capture.wav", 5)
        
        # 停止音频捕获
        audio_capture.stop()
        
        print("测试完成，音频已保存到 test_capture.wav")
    else:
        print("启动音频捕获失败")


if __name__ == "__main__":
    # 测试音频捕获功能
    test_audio_capture()
