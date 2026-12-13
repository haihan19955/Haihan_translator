"""
打包脚本 - 使用PyInstaller将应用打包为Windows可执行文件
"""
import os
import sys
import shutil
import subprocess
import argparse
from pathlib import Path

def clean_build_dirs():
    """清理构建目录"""
    print("清理构建目录...")
    
    # 清理dist和build目录
    for dir_name in ['dist', 'build']:
        if os.path.exists(dir_name):
            shutil.rmtree(dir_name)
            print(f"已删除 {dir_name} 目录")
    
    # 清理spec文件
    for spec_file in Path('.').glob('*.spec'):
        os.remove(spec_file)
        print(f"已删除 {spec_file}")

def create_version_file(version):
    """创建版本信息文件"""
    print(f"创建版本信息文件 (版本: {version})...")
    
    version_info = f"""
# UTF-8
#
# For more details about fixed file info 'ffi' see:
# http://msdn.microsoft.com/en-us/library/ms646997.aspx
VSVersionInfo(
  ffi=FixedFileInfo(
    # filevers and prodvers should be always a tuple with four items: (1, 2, 3, 4)
    # Set not needed items to zero 0.
    filevers=({version.replace('.', ', ')}, 0),
    prodvers=({version.replace('.', ', ')}, 0),
    # Contains a bitmask that specifies the valid bits 'flags'r
    mask=0x3f,
    # Contains a bitmask that specifies the Boolean attributes of the file.
    flags=0x0,
    # The operating system for which this file was designed.
    # 0x4 - NT and there is no need to change it.
    OS=0x40004,
    # The general type of file.
    # 0x1 - the file is an application.
    fileType=0x1,
    # The function of the file.
    # 0x0 - the function is not defined for this fileType
    subtype=0x0,
    # Creation date and time stamp.
    date=(0, 0)
    ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        u'040904B0',
        [StringStruct(u'CompanyName', u''),
        StringStruct(u'FileDescription', u'实时语音翻译'),
        StringStruct(u'FileVersion', u'{version}'),
        StringStruct(u'InternalName', u'real_time_translator'),
        StringStruct(u'LegalCopyright', u'Copyright (c) 2025'),
        StringStruct(u'OriginalFilename', u'real_time_translator.exe'),
        StringStruct(u'ProductName', u'实时语音翻译'),
        StringStruct(u'ProductVersion', u'{version}')])
      ]), 
    VarFileInfo([VarStruct(u'Translation', [0x0409, 1200])])
  ]
)
"""
    
    with open('version_info.txt', 'w', encoding='utf-8') as f:
        f.write(version_info)
    
    print("版本信息文件已创建")

def create_installer_script(version, output_dir):
    """创建NSIS安装脚本"""
    print("创建NSIS安装脚本...")
    
    nsis_script = f"""
; 实时语音翻译安装脚本
; 使用NSIS (Nullsoft Scriptable Install System) 创建

!include "MUI2.nsh"

; 应用信息
Name "实时语音翻译"
OutFile "{output_dir}\\实时语音翻译_安装程序_v{version}.exe"
InstallDir "$PROGRAMFILES\\实时语音翻译"
InstallDirRegKey HKCU "Software\\实时语音翻译" ""

; 请求应用程序权限
RequestExecutionLevel admin

; 界面设置
!define MUI_ABORTWARNING
!define MUI_ICON "resources\\app_icon.ico"
!define MUI_UNICON "resources\\app_icon.ico"

; 安装页面
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE.txt"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

; 卸载页面
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

; 语言
!insertmacro MUI_LANGUAGE "SimpChinese"

; 安装部分
Section "安装" SecInstall
  SetOutPath "$INSTDIR"
  
  ; 添加文件
  File /r "dist\\real_time_translator\\*.*"
  
  ; 创建卸载程序
  WriteUninstaller "$INSTDIR\\卸载.exe"
  
  ; 创建开始菜单快捷方式
  CreateDirectory "$SMPROGRAMS\\实时语音翻译"
  CreateShortcut "$SMPROGRAMS\\实时语音翻译\\实时语音翻译.lnk" "$INSTDIR\\real_time_translator.exe"
  CreateShortcut "$SMPROGRAMS\\实时语音翻译\\卸载.lnk" "$INSTDIR\\卸载.exe"
  
  ; 创建桌面快捷方式
  CreateShortcut "$DESKTOP\\实时语音翻译.lnk" "$INSTDIR\\real_time_translator.exe"
  
  ; 写入注册表信息
  WriteRegStr HKCU "Software\\实时语音翻译" "" $INSTDIR
  WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\实时语音翻译" "DisplayName" "实时语音翻译"
  WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\实时语音翻译" "UninstallString" "$INSTDIR\\卸载.exe"
  WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\实时语音翻译" "DisplayIcon" "$INSTDIR\\real_time_translator.exe"
  WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\实时语音翻译" "DisplayVersion" "{version}"
  WriteRegStr HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\实时语音翻译" "Publisher" ""
SectionEnd

; 卸载部分
Section "Uninstall"
  ; 删除文件
  RMDir /r "$INSTDIR\\*.*"
  RMDir "$INSTDIR"
  
  ; 删除快捷方式
  Delete "$SMPROGRAMS\\实时语音翻译\\实时语音翻译.lnk"
  Delete "$SMPROGRAMS\\实时语音翻译\\卸载.lnk"
  RMDir "$SMPROGRAMS\\实时语音翻译"
  Delete "$DESKTOP\\实时语音翻译.lnk"
  
  ; 删除注册表项
  DeleteRegKey HKCU "Software\\实时语音翻译"
  DeleteRegKey HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\实时语音翻译"
SectionEnd
"""
    
    with open('installer.nsi', 'w', encoding='utf-8') as f:
        f.write(nsis_script)
    
    print("NSIS安装脚本已创建")

def create_readme():
    """创建README文件"""
    print("创建README文件...")
    
    readme_content = """# 实时语音翻译

## 简介

实时语音翻译是一款Windows桌面应用程序，可以实时捕获系统音频或Microsoft Teams的音频输出，进行语音识别并翻译成中文，然后在屏幕上显示透明的字幕覆盖窗口。

## 主要功能

1. 实时捕获系统音频或Microsoft Teams音频
2. 使用OpenAI的Whisper模型进行高精度语音识别
3. 支持多种翻译API（DeepL、OpenAI GPT-4、Google Gemini Pro）
4. 透明字幕覆盖窗口，可自定义位置、大小和样式
5. 完整的配置界面，可调整所有参数
6. 支持热键控制和日志记录

## 系统要求

- Windows 10/11 64位操作系统
- 4GB以上内存
- 2GB以上可用磁盘空间
- 网络连接（用于API调用）

## 安装说明

1. 运行安装程序 `实时语音翻译_安装程序_vX.X.X.exe`
2. 按照安装向导的提示完成安装
3. 从开始菜单或桌面快捷方式启动应用程序

## 使用说明

### 首次使用

1. 启动应用程序后，首先需要配置翻译API密钥
2. 点击"配置"按钮，在翻译设置选项卡中输入API密钥
3. 选择合适的音频源、语音识别模型和翻译设置
4. 点击"保存配置"按钮应用设置

### 日常使用

1. 启动应用程序
2. 字幕窗口将自动显示在屏幕上
3. 开始播放需要翻译的音频（如Teams会议）
4. 实时翻译将显示在字幕窗口中
5. 使用热键（默认为Ctrl+Shift+T）可以暂停/恢复翻译
6. 使用热键（默认为Ctrl+Shift+S）可以隐藏/显示字幕窗口
7. 右键点击字幕窗口可以调整字体大小、透明度等设置

## 常见问题

1. **问题**: 应用程序无法启动
   **解决方案**: 确保您的Windows系统已安装最新更新，并检查是否有杀毒软件阻止应用程序运行

2. **问题**: 无法捕获系统音频
   **解决方案**: 确保在Windows声音设置中启用了"立体声混音"或使用虚拟音频设备

3. **问题**: 翻译不工作
   **解决方案**: 检查API密钥是否正确，以及网络连接是否正常

4. **问题**: 字幕窗口不显示
   **解决方案**: 使用热键（Ctrl+Shift+S）切换字幕窗口的显示状态

## 隐私说明

本应用程序会将捕获的音频发送到选定的API进行处理。请确保您了解并同意相关API提供商的隐私政策：

- OpenAI: https://openai.com/policies/privacy-policy
- DeepL: https://www.deepl.com/privacy
- Google: https://policies.google.com/privacy

## 许可证

本软件遵循MIT许可证发布。

## 联系方式

如有问题或建议，请联系开发者。
"""
    
    with open('README.md', 'w', encoding='utf-8') as f:
        f.write(readme_content)
    
    print("README文件已创建")

def create_license():
    """创建LICENSE文件"""
    print("创建LICENSE文件...")
    
    license_content = """MIT License

Copyright (c) 2025

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
    
    with open('LICENSE.txt', 'w', encoding='utf-8') as f:
        f.write(license_content)
    
    print("LICENSE文件已创建")

def create_resources_dir():
    """创建资源目录"""
    print("创建资源目录...")
    
    # 创建资源目录
    os.makedirs('resources', exist_ok=True)
    
    # 创建一个简单的图标文件（实际应用中应替换为真实图标）
    # 这里只是一个占位符
    with open('resources/app_icon.ico', 'wb') as f:
        f.write(b'\x00\x00\x01\x00\x01\x00\x10\x10\x00\x00\x01\x00\x20\x00\x68\x04\x00\x00\x16\x00\x00\x00\x28\x00\x00\x00\x10\x00\x00\x00\x20\x00\x00\x00\x01\x00\x20\x00\x00\x00\x00\x00\x00\x04\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00')
    
    print("资源目录已创建")

def run_pyinstaller(version, one_file=False):
    """运行PyInstaller打包应用"""
    print("运行PyInstaller打包应用...")
    
    # 基本命令
    cmd = [
        'pyinstaller',
        '--name=real_time_translator',
        '--icon=resources/app_icon.ico',
        '--version-file=version_info.txt',
        '--add-data=LICENSE.txt;.',
        '--add-data=README.md;.',
    ]
    
    # 添加Whisper模型文件
    cmd.append('--add-data=models;models')
    
    # 是否打包为单个文件
    if one_file:
        cmd.append('--onefile')
    else:
        cmd.append('--onedir')
    
    # 隐藏控制台窗口
    cmd.append('--windowed')
    
    # 主脚本
    cmd.append('src/main.py')
    
    # 运行命令
    print(f"执行命令: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)
    
    print("PyInstaller打包完成")

def create_output_dir(output_dir):
    """创建输出目录"""
    print(f"创建输出目录: {output_dir}")
    os.makedirs(output_dir, exist_ok=True)

def copy_to_output(output_dir, version, one_file):
    """复制打包结果到输出目录"""
    print(f"复制打包结果到输出目录: {output_dir}")
    
    # 复制README和LICENSE
    for file in ['README.md', 'LICENSE.txt']:
        shutil.copy(file, output_dir)
    
    # 复制可执行文件
    if one_file:
        shutil.copy('dist/real_time_translator.exe', f"{output_dir}/实时语音翻译_v{version}.exe")
    else:
        shutil.copytree('dist/real_time_translator', f"{output_dir}/实时语音翻译_v{version}", dirs_exist_ok=True)
    
    print("文件复制完成")

def build_installer(output_dir):
    """构建安装程序"""
    print("构建安装程序...")
    
    # 检查NSIS是否安装
    try:
        subprocess.run(['makensis', '/VERSION'], check=True, capture_output=True)
        
        # 运行NSIS编译器
        subprocess.run(['makensis', 'installer.nsi'], check=True)
        
        print("安装程序构建完成")
    except (subprocess.SubprocessError, FileNotFoundError):
        print("警告: NSIS未安装或无法运行，跳过安装程序构建")
        print("如需构建安装程序，请安装NSIS: https://nsis.sourceforge.io/")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='打包实时语音翻译应用')
    parser.add_argument('--version', default='1.0.0', help='应用版本号')
    parser.add_argument('--output', default='output', help='输出目录')
    parser.add_argument('--onefile', action='store_true', help='打包为单个文件')
    parser.add_argument('--installer', action='store_true', help='构建安装程序')
    parser.add_argument('--clean', action='store_true', help='清理构建目录')
    args = parser.parse_args()
    
    # 清理构建目录
    if args.clean:
        clean_build_dirs()
    
    # 创建版本信息文件
    create_version_file(args.version)
    
    # 创建资源目录
    create_resources_dir()
    
    # 创建README和LICENSE文件
    create_readme()
    create_license()
    
    # 运行PyInstaller
    run_pyinstaller(args.version, args.onefile)
    
    # 创建输出目录
    create_output_dir(args.output)
    
    # 复制打包结果到输出目录
    copy_to_output(args.output, args.version, args.onefile)
    
    # 构建安装程序
    if args.installer:
        create_installer_script(args.version, args.output)
        build_installer(args.output)
    
    print(f"打包完成! 输出目录: {args.output}")

if __name__ == '__main__':
    main()
