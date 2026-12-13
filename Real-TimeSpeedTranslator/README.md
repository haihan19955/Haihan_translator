# 实时语音翻译 (Real-time Speech Translator)

## 项目概述

实时语音翻译是一款Windows桌面应用程序，可以实时捕获系统音频或Microsoft Teams的音频输出，进行语音识别并翻译成中文，然后在屏幕上显示透明的字幕覆盖窗口。

## 主要功能

1. 实时捕获系统音频或Microsoft Teams音频
2. 使用OpenAI的Whisper模型进行高精度语音识别
3. 支持多种翻译API（DeepL、OpenAI GPT-4、Google Gemini Pro）
4. 透明字幕覆盖窗口，可自定义位置、大小和样式
5. 完整的配置界面，可调整所有参数
6. 支持热键控制和日志记录

## 项目结构

```
real_time_translator/
├── src/                      # 源代码目录
│   ├── audio_capture.py      # 音频捕获模块
│   ├── transcription.py      # 语音识别模块
│   ├── translation.py        # 翻译模块
│   ├── subtitle_ui.py        # 字幕显示模块
│   ├── config_ui.py          # 配置界面模块
│   └── main.py               # 主应用程序
├── build_app.py              # 打包脚本
├── performance_test.py       # 性能测试脚本
├── user_guide.md             # 用户指南
├── README.md                 # 项目说明
└── LICENSE.txt               # 许可证文件
```

## 技术栈

- **语言**: Python 3.11
- **音频捕获**: PyAudioWPatch (WASAPI loopback)
- **语音识别**: OpenAI Whisper
- **翻译API**: DeepL API, OpenAI GPT-4 API, Google Gemini Pro API
- **UI框架**: PyQt5
- **打包工具**: PyInstaller

## 安装与使用

### 环境要求

- Windows 10/11 64位操作系统
- 4GB以上内存
- 2GB以上可用磁盘空间
- 网络连接（用于API调用）

### 安装步骤

1. 克隆或下载本仓库
2. 安装依赖库:
   ```
   pip install pyaudio pyaudiowpatch openai-whisper deepl pyqt5 keyboard
   pip install openai google-generativeai
   ```
3. 运行应用程序:
   ```
   python src/main.py
   ```

### 打包为可执行文件

使用提供的打包脚本:

```
python build_app.py --version 1.0.0 --output output --onefile
```

如需创建安装程序:

```
python build_app.py --version 1.0.0 --output output --installer
```

## 配置说明

首次使用应用程序时，需要配置以下内容:

1. **API密钥**: 在配置界面中输入DeepL、OpenAI或Google API密钥
2. **音频设置**: 选择音频源和相关参数
3. **语音识别设置**: 选择Whisper模型和语言
4. **翻译设置**: 选择源语言和目标语言
5. **字幕设置**: 自定义字幕窗口的外观和位置

详细配置说明请参阅用户指南文档。

## 性能优化

为获得最佳性能和低延迟，建议:

1. 选择合适的Whisper模型（tiny或base适合低配置电脑）
2. 对于低延迟需求，优先使用DeepL API
3. 调整音频块大小，找到延迟和稳定性的平衡点

## 许可证

本项目采用MIT许可证。详见LICENSE.txt文件。

## 致谢

- OpenAI Whisper团队提供的优秀语音识别模型
- PyAudioWPatch项目提供的WASAPI loopback支持
- 所有API提供商（DeepL、OpenAI、Google）

## 支持与联系

如有问题或建议，请提交issue或联系开发者。
