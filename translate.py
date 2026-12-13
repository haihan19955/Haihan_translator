import queue
import threading
import pyaudio
import json
import tkinter as tk
from vosk import Model, KaldiRecognizer
from googletrans import Translator

# 语音识别模型路径（需提前下载 Vosk 英语模型）
MODEL_PATH = "vosk-model-en-us-0.22"

# 创建 Vosk 语音识别器
model = Model(MODEL_PATH)
recognizer = KaldiRecognizer(model, 16000)

# 翻译器
translator = Translator()

# 音频队列
audio_queue = queue.Queue()

# 录音参数
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
CHUNK = 1024

# 初始化音频流
audio = pyaudio.PyAudio()
stream = audio.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                    input=True, frames_per_buffer=CHUNK)

# GUI 初始化
root = tk.Tk()
root.title("Microsoft Teams 实时翻译")
root.geometry("600x200")

text_display = tk.Text(root, wrap=tk.WORD, font=("Arial", 14))
text_display.pack(expand=True, fill=tk.BOTH)

def update_text(translated_text):
    """更新 GUI 翻译文本"""
    text_display.insert(tk.END, translated_text + "\n")
    text_display.see(tk.END)

def audio_listener():
    """监听音频并放入队列"""
    while True:
        data = stream.read(CHUNK, exception_on_overflow=False)
        audio_queue.put(data)

def process_audio():
    """处理音频并进行翻译"""
    while True:
        data = audio_queue.get()
        if recognizer.AcceptWaveform(data):
            result = json.loads(recognizer.Result())
            if "text" in result:
                original_text = result["text"]
                if original_text.strip():
                    translated_text = translator.translate(original_text, dest='zh-cn').text
                    print(f"原文: {original_text} -> 译文: {translated_text}")
                    root.after(0, update_text, translated_text)

# 启动音频监听和处理线程
threading.Thread(target=audio_listener, daemon=True).start()
threading.Thread(target=process_audio, daemon=True).start()

# 运行 GUI
root.mainloop()
