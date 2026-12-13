"""
字幕显示模块 - 使用PyQt5实现透明覆盖字幕窗口
"""
import sys
import time
import threading
import queue
from typing import Optional, Tuple, List, Dict

try:
    from PyQt5.QtWidgets import (QApplication, QMainWindow, QLabel, QVBoxLayout, 
                                QWidget, QDesktopWidget, QMenu, QAction, QSlider)
    from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QPoint, QSize
    from PyQt5.QtGui import QFont, QColor, QPalette, QMouseEvent, QCursor
    PYQT_AVAILABLE = True
except ImportError:
    PYQT_AVAILABLE = False
    print("警告: 未找到PyQt5库，请使用 'pip install PyQt5' 安装")


class SubtitleOverlay(QMainWindow):
    """透明覆盖字幕窗口类"""
    
    # 自定义信号，用于从其他线程更新字幕
    update_subtitle_signal = pyqtSignal(str)
    
    def __init__(self, font_size=24, opacity=0.8, bg_opacity=0.2, 
                 text_color="#FFFFFF", bg_color="#000000",
                 width=800, height=100, position="bottom"):
        """
        初始化字幕窗口
        
        参数:
            font_size: 字体大小
            opacity: 窗口整体透明度 (0.0-1.0)
            bg_opacity: 背景透明度 (0.0-1.0)
            text_color: 文本颜色 (CSS颜色格式)
            bg_color: 背景颜色 (CSS颜色格式)
            width: 窗口宽度
            height: 窗口高度
            position: 窗口位置，可选 "top", "middle", "bottom"
        """
        if not PYQT_AVAILABLE:
            raise ImportError("PyQt5库未安装，无法创建字幕窗口")
        
        super().__init__()
        
        # 保存设置
        self.font_size = font_size
        self.opacity = opacity
        self.bg_opacity = bg_opacity
        self.text_color = text_color
        self.bg_color = bg_color
        self.window_width = width
        self.window_height = height
        self.position = position
        
        # 初始化UI
        self._init_ui()
        
        # 连接信号
        self.update_subtitle_signal.connect(self._update_subtitle_slot)
        
        # 字幕队列和处理线程
        self.subtitle_queue = queue.Queue()
        self.is_running = False
        self.processing_thread = None
        
        # 鼠标拖动相关
        self.dragging = False
        self.drag_position = QPoint()
        
        # 自动隐藏计时器
        self.auto_hide_timer = QTimer(self)
        self.auto_hide_timer.timeout.connect(self._on_auto_hide_timeout)
        self.auto_hide_timeout = 5000  # 5秒后自动隐藏
        self.auto_hide_enabled = False
    
    def _init_ui(self):
        """初始化UI"""
        # 设置窗口属性
        self.setWindowFlags(
            Qt.FramelessWindowHint |  # 无边框
            Qt.WindowStaysOnTopHint |  # 始终置顶
            Qt.Tool  # 工具窗口，不在任务栏显示
        )
        self.setAttribute(Qt.WA_TranslucentBackground)  # 透明背景
        self.setWindowOpacity(self.opacity)  # 设置整体透明度
        
        # 创建中央部件
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        
        # 设置布局
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # 创建字幕标签
        self.subtitle_label = QLabel("字幕将在这里显示")
        self.subtitle_label.setAlignment(Qt.AlignCenter)
        self.subtitle_label.setWordWrap(True)  # 自动换行
        
        # 设置字体
        font = QFont()
        font.setPointSize(self.font_size)
        font.setBold(True)
        self.subtitle_label.setFont(font)
        
        # 设置样式
        self.subtitle_label.setStyleSheet(
            f"color: {self.text_color}; "
            f"background-color: rgba({self._hex_to_rgba(self.bg_color, self.bg_opacity)}); "
            f"border-radius: 10px; "
            f"padding: 10px;"
        )
        
        # 添加到布局
        layout.addWidget(self.subtitle_label)
        
        # 设置窗口大小
        self.resize(self.window_width, self.window_height)
        
        # 设置窗口位置
        self._position_window()
        
        # 创建右键菜单
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
    
    def _position_window(self):
        """根据设置定位窗口"""
        # 获取屏幕尺寸
        screen = QDesktopWidget().screenGeometry()
        
        # 计算窗口位置
        x = (screen.width() - self.window_width) // 2
        
        if self.position == "top":
            y = 50
        elif self.position == "middle":
            y = (screen.height() - self.window_height) // 2
        else:  # bottom
            y = screen.height() - self.window_height - 100
        
        # 设置窗口位置
        self.move(x, y)
    
    def _hex_to_rgba(self, hex_color, alpha):
        """将十六进制颜色转换为RGBA格式"""
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return f"{r}, {g}, {b}, {alpha}"
    
    def _update_subtitle_slot(self, text):
        """更新字幕文本（槽函数）"""
        self.subtitle_label.setText(text)
        
        # 如果启用了自动隐藏，重置计时器
        if self.auto_hide_enabled:
            self.auto_hide_timer.stop()
            self.setWindowOpacity(self.opacity)  # 恢复透明度
            self.auto_hide_timer.start(self.auto_hide_timeout)
    
    def _on_auto_hide_timeout(self):
        """自动隐藏超时处理"""
        # 逐渐降低透明度
        current_opacity = self.windowOpacity()
        if current_opacity > 0.1:
            self.setWindowOpacity(current_opacity - 0.1)
            self.auto_hide_timer.start(200)  # 继续降低透明度
        else:
            self.auto_hide_timer.stop()
    
    def _show_context_menu(self, position):
        """显示右键菜单"""
        menu = QMenu(self)
        
        # 添加菜单项
        font_size_menu = menu.addMenu("字体大小")
        for size in [16, 20, 24, 28, 32]:
            action = QAction(f"{size}px", self)
            action.triggered.connect(lambda checked, s=size: self._change_font_size(s))
            font_size_menu.addAction(action)
        
        position_menu = menu.addMenu("窗口位置")
        for pos in ["顶部", "中间", "底部"]:
            action = QAction(pos, self)
            action.triggered.connect(lambda checked, p=pos: self._change_position(p))
            position_menu.addAction(action)
        
        # 透明度调节
        opacity_menu = menu.addMenu("窗口透明度")
        for opacity in [0.2, 0.4, 0.6, 0.8, 1.0]:
            action = QAction(f"{int(opacity * 100)}%", self)
            action.triggered.connect(lambda checked, o=opacity: self._change_opacity(o))
            opacity_menu.addAction(action)
        
        # 自动隐藏选项
        auto_hide_action = QAction("自动隐藏", self)
        auto_hide_action.setCheckable(True)
        auto_hide_action.setChecked(self.auto_hide_enabled)
        auto_hide_action.triggered.connect(self._toggle_auto_hide)
        menu.addAction(auto_hide_action)
        
        # 退出选项
        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.close)
        menu.addSeparator()
        menu.addAction(exit_action)
        
        # 显示菜单
        menu.exec_(self.mapToGlobal(position))
    
    def _change_font_size(self, size):
        """更改字体大小"""
        self.font_size = size
        font = self.subtitle_label.font()
        font.setPointSize(size)
        self.subtitle_label.setFont(font)
    
    def _change_position(self, position):
        """更改窗口位置"""
        if position == "顶部":
            self.position = "top"
        elif position == "中间":
            self.position = "middle"
        else:
            self.position = "bottom"
        
        self._position_window()
    
    def _change_opacity(self, opacity):
        """更改窗口透明度"""
        self.opacity = opacity
        self.setWindowOpacity(opacity)
    
    def _toggle_auto_hide(self, enabled):
        """切换自动隐藏功能"""
        self.auto_hide_enabled = enabled
        if enabled:
            self.auto_hide_timer.start(self.auto_hide_timeout)
        else:
            self.auto_hide_timer.stop()
            self.setWindowOpacity(self.opacity)  # 恢复透明度
    
    def update_subtitle(self, text):
        """更新字幕文本（线程安全）"""
        self.update_subtitle_signal.emit(text)
    
    def mousePressEvent(self, event: QMouseEvent):
        """鼠标按下事件处理"""
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.drag_position = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
    
    def mouseMoveEvent(self, event: QMouseEvent):
        """鼠标移动事件处理"""
        if event.buttons() == Qt.LeftButton and self.dragging:
            self.move(event.globalPos() - self.drag_position)
            event.accept()
    
    def mouseReleaseEvent(self, event: QMouseEvent):
        """鼠标释放事件处理"""
        if event.button() == Qt.LeftButton:
            self.dragging = False
            event.accept()
    
    def start_processing(self):
        """启动字幕处理线程"""
        if self.is_running:
            return
        
        self.is_running = True
        self.processing_thread = threading.Thread(target=self._process_subtitle_thread)
        self.processing_thread.daemon = True
        self.processing_thread.start()
    
    def stop_processing(self):
        """停止字幕处理线程"""
        if not self.is_running:
            return
        
        self.is_running = False
        if self.processing_thread:
            self.processing_thread.join(timeout=1.0)
            self.processing_thread = None
    
    def add_subtitle(self, text):
        """添加字幕到队列"""
        try:
            self.subtitle_queue.put(text, block=False)
        except queue.Full:
            print("警告: 字幕队列已满，丢弃新的字幕")
    
    def _process_subtitle_thread(self):
        """字幕处理线程"""
        while self.is_running:
            try:
                # 获取字幕
                try:
                    subtitle = self.subtitle_queue.get(block=True, timeout=0.1)
                except queue.Empty:
                    continue
                
                # 更新字幕
                self.update_subtitle(subtitle)
            
            except Exception as e:
                print(f"字幕处理线程出错: {e}")
                time.sleep(0.5)
    
    def closeEvent(self, event):
        """窗口关闭事件处理"""
        self.stop_processing()
        event.accept()


class SubtitleManager:
    """字幕管理器，处理字幕显示和更新"""
    
    def __init__(self, font_size=24, opacity=0.8, bg_opacity=0.2,
                 text_color="#FFFFFF", bg_color="#000000",
                 width=800, height=100, position="bottom"):
        """
        初始化字幕管理器
        
        参数:
            font_size: 字体大小
            opacity: 窗口整体透明度 (0.0-1.0)
            bg_opacity: 背景透明度 (0.0-1.0)
            text_color: 文本颜色 (CSS颜色格式)
            bg_color: 背景颜色 (CSS颜色格式)
            width: 窗口宽度
            height: 窗口高度
            position: 窗口位置，可选 "top", "middle", "bottom"
        """
        self.app = None
        self.overlay = None
        self.settings = {
            "font_size": font_size,
            "opacity": opacity,
            "bg_opacity": bg_opacity,
            "text_color": text_color,
            "bg_color": bg_color,
            "width": width,
            "height": height,
            "position": position
        }
        
        # 应用实例
        self.app = QApplication.instance()
        if not self.app:
            self.app = QApplication(sys.argv)
    
    def start(self):
        """启动字幕管理器"""
        if not PYQT_AVAILABLE:
            print("错误: PyQt5库未安装，无法创建字幕窗口")
            return False
        
        try:
            # 创建字幕窗口
            self.overlay = SubtitleOverlay(**self.settings)
            self.overlay.show()
            
            # 启动字幕处理
            self.overlay.start_processing()
            
            return True
        
        except Exception as e:
            print(f"启动字幕管理器时出错: {e}")
            return False
    
    def stop(self):
        """停止字幕管理器"""
        if self.overlay:
            self.overlay.stop_processing()
            self.overlay.close()
            self.overlay = None
    
    def update_subtitle(self, text):
        """更新字幕文本"""
        if self.overlay:
            self.overlay.update_subtitle(text)
    
    def add_subtitle(self, text):
        """添加字幕到队列"""
        if self.overlay:
            self.overlay.add_subtitle(text)
    
    def run(self):
        """运行应用程序主循环"""
        if self.app:
            return self.app.exec_()


def test_subtitle_overlay():
    """测试字幕覆盖窗口"""
    if not PYQT_AVAILABLE:
        print("错误: PyQt5库未安装，无法测试字幕窗口")
        return
    
    # 创建字幕管理器
    manager = SubtitleManager(
        font_size=24,
        opacity=0.9,
        bg_opacity=0.5,
        text_color="#FFFFFF",
        bg_color="#000000",
        width=800,
        height=100,
        position="bottom"
    )
    
    # 启动字幕管理器
    if not manager.start():
        print("启动字幕管理器失败")
        return
    
    # 测试字幕
    test_subtitles = [
        "这是一个测试字幕，用于演示透明覆盖窗口。",
        "你可以通过右键菜单调整字体大小、窗口位置和透明度。",
        "字幕窗口可以通过鼠标拖动到屏幕的任何位置。",
        "这个字幕窗口将始终显示在其他窗口之上。",
        "实时语音翻译系统将在这里显示翻译后的文本。"
    ]
    
    # 创建更新字幕的线程
    def update_subtitle_thread():
        for subtitle in test_subtitles:
            manager.update_subtitle(subtitle)
            time.sleep(3)
        
        # 循环显示
        while True:
            for subtitle in test_subtitles:
                manager.update_subtitle(subtitle)
                time.sleep(3)
    
    # 启动更新线程
    update_thread = threading.Thread(target=update_subtitle_thread)
    update_thread.daemon = True
    update_thread.start()
    
    # 运行应用程序主循环
    return manager.run()


if __name__ == "__main__":
    # 测试字幕覆盖窗口
    sys.exit(test_subtitle_overlay())
