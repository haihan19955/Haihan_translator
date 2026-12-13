"""
配置界面模块 - 使用PyQt5实现配置界面
"""
import os
import sys
import json
import time
from typing import Dict, Optional, List, Callable

try:
    from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                                QHBoxLayout, QLabel, QLineEdit, QComboBox, 
                                QPushButton, QTabWidget, QSlider, QSpinBox, 
                                QCheckBox, QGroupBox, QFileDialog, QMessageBox,
                                QColorDialog, QFormLayout, QScrollArea)
    from PyQt5.QtCore import Qt, QSettings, pyqtSignal
    from PyQt5.QtGui import QFont, QColor, QIcon
    PYQT_AVAILABLE = True
except ImportError:
    PYQT_AVAILABLE = False
    print("警告: 未找到PyQt5库，请使用 'pip install PyQt5' 安装")


class ConfigWindow(QMainWindow):
    """配置界面窗口类"""
    
    # 配置更改信号
    config_changed = pyqtSignal(dict)
    
    def __init__(self, config: Dict, parent=None):
        """
        初始化配置窗口
        
        参数:
            config: 当前配置字典
            parent: 父窗口
        """
        if not PYQT_AVAILABLE:
            raise ImportError("PyQt5库未安装，无法创建配置窗口")
        
        super().__init__(parent)
        
        # 保存配置
        self.config = config.copy()
        
        # 初始化UI
        self._init_ui()
        
        # 加载配置到UI
        self._load_config_to_ui()
    
    def _init_ui(self):
        """初始化UI"""
        # 设置窗口属性
        self.setWindowTitle("实时语音翻译配置")
        self.setMinimumSize(600, 500)
        
        # 创建中央部件
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        
        # 创建主布局
        main_layout = QVBoxLayout(central_widget)
        
        # 创建选项卡部件
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)
        
        # 创建各个选项卡
        self._create_audio_tab()
        self._create_transcription_tab()
        self._create_translation_tab()
        self._create_subtitle_tab()
        self._create_logging_tab()
        self._create_hotkeys_tab()
        
        # 创建按钮布局
        button_layout = QHBoxLayout()
        main_layout.addLayout(button_layout)
        
        # 创建按钮
        self.save_button = QPushButton("保存配置")
        self.save_button.clicked.connect(self._save_config)
        button_layout.addWidget(self.save_button)
        
        self.save_as_button = QPushButton("另存为...")
        self.save_as_button.clicked.connect(self._save_config_as)
        button_layout.addWidget(self.save_as_button)
        
        self.load_button = QPushButton("加载配置")
        self.load_button.clicked.connect(self._load_config_from_file)
        button_layout.addWidget(self.load_button)
        
        self.reset_button = QPushButton("重置默认")
        self.reset_button.clicked.connect(self._reset_default)
        button_layout.addWidget(self.reset_button)
        
        self.close_button = QPushButton("关闭")
        self.close_button.clicked.connect(self.close)
        button_layout.addWidget(self.close_button)
    
    def _create_audio_tab(self):
        """创建音频选项卡"""
        audio_tab = QWidget()
        self.tab_widget.addTab(audio_tab, "音频设置")
        
        # 创建布局
        layout = QFormLayout(audio_tab)
        
        # 设备类型
        self.device_type_combo = QComboBox()
        self.device_type_combo.addItems(["系统音频 (loopback)", "麦克风 (microphone)"])
        layout.addRow("音频源:", self.device_type_combo)
        
        # 块大小
        self.chunk_size_spin = QSpinBox()
        self.chunk_size_spin.setRange(256, 4096)
        self.chunk_size_spin.setSingleStep(256)
        layout.addRow("块大小:", self.chunk_size_spin)
        
        # 采样率
        self.sample_rate_combo = QComboBox()
        self.sample_rate_combo.addItems(["16000 Hz", "22050 Hz", "44100 Hz", "48000 Hz"])
        layout.addRow("采样率:", self.sample_rate_combo)
    
    def _create_transcription_tab(self):
        """创建转写选项卡"""
        transcription_tab = QWidget()
        self.tab_widget.addTab(transcription_tab, "语音识别")
        
        # 创建布局
        layout = QFormLayout(transcription_tab)
        
        # Whisper模型
        self.model_combo = QComboBox()
        self.model_combo.addItems(["tiny", "base", "small", "medium", "large"])
        layout.addRow("Whisper模型:", self.model_combo)
        
        # 语言
        self.language_combo = QComboBox()
        self.language_combo.addItems(["中文 (zh)", "英文 (en)", "日文 (ja)", "德文 (de)", "法文 (fr)", "自动检测 (auto)"])
        layout.addRow("识别语言:", self.language_combo)
        
        # 计算类型
        self.compute_type_combo = QComboBox()
        self.compute_type_combo.addItems(["float16", "float32"])
        layout.addRow("计算精度:", self.compute_type_combo)
    
    def _create_translation_tab(self):
        """创建翻译选项卡"""
        translation_tab = QWidget()
        self.tab_widget.addTab(translation_tab, "翻译设置")
        
        # 创建布局
        layout = QVBoxLayout(translation_tab)
        
        # 创建表单布局
        form_layout = QFormLayout()
        layout.addLayout(form_layout)
        
        # 翻译提供者
        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["DeepL", "OpenAI", "Google Gemini"])
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        form_layout.addRow("翻译提供者:", self.provider_combo)
        
        # 源语言
        self.source_lang_combo = QComboBox()
        self.source_lang_combo.addItems(["中文 (zh)", "英文 (en)", "日文 (ja)", "德文 (de)", "法文 (fr)"])
        form_layout.addRow("源语言:", self.source_lang_combo)
        
        # 目标语言
        self.target_lang_combo = QComboBox()
        self.target_lang_combo.addItems(["中文 (zh)", "英文 (en)", "日文 (ja)", "德文 (de)", "法文 (fr)"])
        form_layout.addRow("目标语言:", self.target_lang_combo)
        
        # 批处理大小
        self.batch_size_spin = QSpinBox()
        self.batch_size_spin.setRange(1, 10)
        form_layout.addRow("批处理大小:", self.batch_size_spin)
        
        # 上下文窗口大小
        self.context_window_spin = QSpinBox()
        self.context_window_spin.setRange(0, 10)
        form_layout.addRow("上下文窗口大小:", self.context_window_spin)
        
        # API密钥设置
        api_group = QGroupBox("API密钥设置")
        layout.addWidget(api_group)
        
        api_layout = QFormLayout(api_group)
        
        # DeepL API密钥
        self.deepl_api_key_edit = QLineEdit()
        self.deepl_api_key_edit.setEchoMode(QLineEdit.Password)
        api_layout.addRow("DeepL API密钥:", self.deepl_api_key_edit)
        
        # OpenAI API密钥
        self.openai_api_key_edit = QLineEdit()
        self.openai_api_key_edit.setEchoMode(QLineEdit.Password)
        api_layout.addRow("OpenAI API密钥:", self.openai_api_key_edit)
        
        # Google API密钥
        self.google_api_key_edit = QLineEdit()
        self.google_api_key_edit.setEchoMode(QLineEdit.Password)
        api_layout.addRow("Google API密钥:", self.google_api_key_edit)
        
        # 测试按钮
        test_layout = QHBoxLayout()
        layout.addLayout(test_layout)
        
        self.test_translation_button = QPushButton("测试翻译")
        self.test_translation_button.clicked.connect(self._test_translation)
        test_layout.addWidget(self.test_translation_button)
    
    def _create_subtitle_tab(self):
        """创建字幕选项卡"""
        subtitle_tab = QWidget()
        self.tab_widget.addTab(subtitle_tab, "字幕设置")
        
        # 创建布局
        layout = QFormLayout(subtitle_tab)
        
        # 字体大小
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(12, 48)
        layout.addRow("字体大小:", self.font_size_spin)
        
        # 窗口透明度
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(1, 10)
        self.opacity_slider.setTickPosition(QSlider.TicksBelow)
        self.opacity_slider.setTickInterval(1)
        layout.addRow("窗口透明度:", self.opacity_slider)
        
        # 背景透明度
        self.bg_opacity_slider = QSlider(Qt.Horizontal)
        self.bg_opacity_slider.setRange(0, 10)
        self.bg_opacity_slider.setTickPosition(QSlider.TicksBelow)
        self.bg_opacity_slider.setTickInterval(1)
        layout.addRow("背景透明度:", self.bg_opacity_slider)
        
        # 文本颜色
        self.text_color_button = QPushButton()
        self.text_color_button.setAutoFillBackground(True)
        self.text_color_button.clicked.connect(self._select_text_color)
        layout.addRow("文本颜色:", self.text_color_button)
        
        # 背景颜色
        self.bg_color_button = QPushButton()
        self.bg_color_button.setAutoFillBackground(True)
        self.bg_color_button.clicked.connect(self._select_bg_color)
        layout.addRow("背景颜色:", self.bg_color_button)
        
        # 窗口宽度
        self.width_spin = QSpinBox()
        self.width_spin.setRange(400, 2000)
        self.width_spin.setSingleStep(50)
        layout.addRow("窗口宽度:", self.width_spin)
        
        # 窗口高度
        self.height_spin = QSpinBox()
        self.height_spin.setRange(50, 500)
        self.height_spin.setSingleStep(10)
        layout.addRow("窗口高度:", self.height_spin)
        
        # 窗口位置
        self.position_combo = QComboBox()
        self.position_combo.addItems(["顶部", "中间", "底部"])
        layout.addRow("窗口位置:", self.position_combo)
    
    def _create_logging_tab(self):
        """创建日志选项卡"""
        logging_tab = QWidget()
        self.tab_widget.addTab(logging_tab, "日志设置")
        
        # 创建布局
        layout = QVBoxLayout(logging_tab)
        
        # 启用日志
        self.logging_enabled_check = QCheckBox("启用翻译日志")
        layout.addWidget(self.logging_enabled_check)
        
        # 日志文件路径
        file_layout = QHBoxLayout()
        layout.addLayout(file_layout)
        
        self.log_file_edit = QLineEdit()
        file_layout.addWidget(self.log_file_edit)
        
        self.browse_button = QPushButton("浏览...")
        self.browse_button.clicked.connect(self._browse_log_file)
        file_layout.addWidget(self.browse_button)
        
        # 日志预览
        layout.addWidget(QLabel("日志预览:"))
        
        self.log_preview = QLabel("启用日志后，翻译结果将被记录到指定文件。")
        self.log_preview.setWordWrap(True)
        self.log_preview.setStyleSheet("background-color: #f0f0f0; padding: 10px; border-radius: 5px;")
        layout.addWidget(self.log_preview)
        
        # 添加弹性空间
        layout.addStretch()
    
    def _create_hotkeys_tab(self):
        """创建热键选项卡"""
        hotkeys_tab = QWidget()
        self.tab_widget.addTab(hotkeys_tab, "热键设置")
        
        # 创建布局
        layout = QFormLayout(hotkeys_tab)
        
        # 切换翻译热键
        self.toggle_translation_edit = QLineEdit()
        layout.addRow("切换翻译:", self.toggle_translation_edit)
        
        # 切换字幕热键
        self.toggle_subtitle_edit = QLineEdit()
        layout.addRow("切换字幕:", self.toggle_subtitle_edit)
        
        # 热键说明
        layout.addRow(QLabel("热键格式示例: ctrl+shift+t, alt+s"))
        
        # 添加弹性空间
        layout.addItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
    
    def _on_provider_changed(self, index):
        """翻译提供者更改处理"""
        provider = self.provider_combo.currentText().lower()
        
        # 更新源语言和目标语言选项
        self.source_lang_combo.clear()
        self.target_lang_combo.clear()
        
        if "deepl" in provider:
            self.source_lang_combo.addItems(["中文 (zh)", "英文 (en)", "日文 (ja)", "德文 (de)", "法文 (fr)"])
            self.target_lang_combo.addItems(["中文 (zh)", "英文 (en)", "日文 (ja)", "德文 (de)", "法文 (fr)"])
        else:
            # OpenAI和Google支持更多语言
            self.source_lang_combo.addItems(["中文 (zh)", "英文 (en)", "日文 (ja)", "德文 (de)", "法文 (fr)", 
                                           "西班牙文 (es)", "意大利文 (it)", "俄文 (ru)"])
            self.target_lang_combo.addItems(["中文 (zh)", "英文 (en)", "日文 (ja)", "德文 (de)", "法文 (fr)", 
                                           "西班牙文 (es)", "意大利文 (it)", "俄文 (ru)"])
    
    def _select_text_color(self):
        """选择文本颜色"""
        color = QColorDialog.getColor(QColor(self.config["subtitle"]["text_color"]), self, "选择文本颜色")
        if color.isValid():
            self.text_color_button.setStyleSheet(f"background-color: {color.name()};")
            self.text_color = color.name()
    
    def _select_bg_color(self):
        """选择背景颜色"""
        color = QColorDialog.getColor(QColor(self.config["subtitle"]["bg_color"]), self, "选择背景颜色")
        if color.isValid():
            self.bg_color_button.setStyleSheet(f"background-color: {color.name()};")
            self.bg_color = color.name()
    
    def _browse_log_file(self):
        """浏览日志文件"""
        file_path, _ = QFileDialog.getSaveFileName(self, "选择日志文件", self.log_file_edit.text(), "文本文件 (*.txt)")
        if file_path:
            self.log_file_edit.setText(file_path)
    
    def _test_translation(self):
        """测试翻译功能"""
        # 获取当前选择的翻译提供者
        provider = self.provider_combo.currentText().lower()
        
        # 获取API密钥
        api_key = ""
        if "deepl" in provider:
            api_key = self.deepl_api_key_edit.text()
        elif "openai" in provider:
            api_key = self.openai_api_key_edit.text()
        elif "google" in provider or "gemini" in provider:
            api_key = self.google_api_key_edit.text()
        
        if not api_key:
            QMessageBox.warning(self, "API密钥缺失", f"请输入{provider}的API密钥")
            return
        
        # 获取源语言和目标语言
        source_lang = self.source_lang_combo.currentText().split(" ")[1].strip("()")
        target_lang = self.target_lang_combo.currentText().split(" ")[1].strip("()")
        
        # 显示测试中消息
        QMessageBox.information(self, "测试翻译", "测试功能将在完整应用中实现。\n\n"
                               f"当前设置:\n提供者: {provider}\n源语言: {source_lang}\n目标语言: {target_lang}")
    
    def _load_config_to_ui(self):
        """将配置加载到UI控件"""
        # 音频设置
        audio_config = self.config.get("audio", {})
        device_type = audio_config.get("device_type", "loopback")
        self.device_type_combo.setCurrentIndex(0 if device_type == "loopback" else 1)
        
        self.chunk_size_spin.setValue(audio_config.get("chunk_size", 1024))
        
        sample_rate = audio_config.get("sample_rate", 16000)
        sample_rate_index = {16000: 0, 22050: 1, 44100: 2, 48000: 3}.get(sample_rate, 0)
        self.sample_rate_combo.setCurrentIndex(sample_rate_index)
        
        # 转写设置
        transcription_config = self.config.get("transcription", {})
        model = transcription_config.get("model", "small")
        model_index = {"tiny": 0, "base": 1, "small": 2, "medium": 3, "large": 4}.get(model, 2)
        self.model_combo.setCurrentIndex(model_index)
        
        language = transcription_config.get("language", "zh")
        language_index = {"zh": 0, "en": 1, "ja": 2, "de": 3, "fr": 4, "auto": 5}.get(language, 0)
        self.language_combo.setCurrentIndex(language_index)
        
        compute_type = transcription_config.get("compute_type", "float16")
        self.compute_type_combo.setCurrentIndex(0 if compute_type == "float16" else 1)
        
        # 翻译设置
        translation_config = self.config.get("translation", {})
        provider = translation_config.get("provider", "deepl")
        provider_index = {"deepl": 0, "openai": 1, "gemini": 2}.get(provider.lower(), 0)
        self.provider_combo.setCurrentIndex(provider_index)
        
        source_lang = translation_config.get("source_lang", "zh")
        target_lang = translation_config.get("target_lang", "en")
        
        # 设置源语言和目标语言（需要在provider_changed事件后设置）
        for i in range(self.source_lang_combo.count()):
            if source_lang in self.source_lang_combo.itemText(i):
                self.source_lang_combo.setCurrentIndex(i)
                break
        
        for i in range(self.target_lang_combo.count()):
            if target_lang in self.target_lang_combo.itemText(i):
                self.target_lang_combo.setCurrentIndex(i)
                break
        
        self.batc
(Content truncated due to size limit. Use line ranges to read in chunks)