"""
视频下载器 v1.0 - YouTube 视频下载工具
基于 yt-dlp + PyQt6 构建
"""

import sys
import os
import yt_dlp
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *


class DownloadThread(QThread):
    """下载线程 - 在后台执行视频下载任务"""
    
    progress_signal = pyqtSignal(str)
    percent_signal = pyqtSignal(int)
    finished_signal = pyqtSignal(bool, str)
    
    def __init__(self, url, output_path, quality):
        super().__init__()
        self.url = url
        self.output_path = output_path
        self.quality = quality
    
    def get_quality_suffix(self):
        """根据选择的画质返回文件名后缀"""
        quality_map = {
            "仅音频MP3": "audio",
            "1080p": "1080p",
            "720p": "720p",
            "480p": "480p"
        }
        return quality_map.get(self.quality, "best")
    
    def get_format_option(self):
        """根据选择的画质返回 yt-dlp 格式选项"""
        format_map = {
            "仅音频MP3": "bestaudio/best",
            "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
            "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
            "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
            "最佳": "bestvideo+bestaudio/best"
        }
        return format_map.get(self.quality, "bestvideo+bestaudio/best")
    
    def build_options(self):
        """构建 yt-dlp 下载选项"""
        quality_suffix = self.get_quality_suffix()
        
        ydl_opts = {
            'outtmpl': os.path.join(self.output_path, f'%(title)s_{quality_suffix}.%(ext)s'),
            'progress_hooks': [self.progress_hook],
            'playlistend': 1,      # 只下载1个视频，防止播放列表自动下载
            'noplaylist': True,     # 不下载播放列表
        }
        
        # 设置画质格式
        ydl_opts['format'] = self.get_format_option()
        
        # 音频模式添加后处理
        if self.quality == "仅音频MP3":
            ydl_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }]
        
        return ydl_opts
    
    def run(self):
        """执行下载任务"""
        try:
            ydl_opts = self.build_options()
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                self.progress_signal.emit("开始下载...")
                ydl.download([self.url])
            
            self.finished_signal.emit(True, "下载成功！")
            
        except Exception as e:
            self.finished_signal.emit(False, str(e))
    
    def progress_hook(self, d):
        """下载进度回调"""
        if d['status'] == 'downloading':
            percent_str = d.get('_percent_str', '0%').replace('%', '').strip()
            try:
                percent = float(percent_str)
                self.percent_signal.emit(int(percent))
            except:
                pass
            self.progress_signal.emit(
                f"下载中: {d.get('_percent_str', '0%')} - {d.get('_speed_str', 'N/A')}"
            )
        elif d['status'] == 'finished':
            self.progress_signal.emit("下载完成，正在处理...")


class Downloader(QMainWindow):
    """主窗口 - 视频下载器 GUI"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("视频下载器 v1.0")
        self.setGeometry(100, 100, 600, 400)
        
        self.download_thread = None
        self.setup_ui()
    
    def setup_ui(self):
        """初始化用户界面"""
        layout = QVBoxLayout()
        
        # URL输入
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("输入 YouTube 视频链接...")
        layout.addWidget(QLabel("视频链接:"))
        layout.addWidget(self.url_input)
        
        # 质量选择
        self.quality = QComboBox()
        self.quality.addItems(["最佳", "1080p", "720p", "480p", "仅音频MP3"])
        layout.addWidget(QLabel("画质选择:"))
        layout.addWidget(self.quality)
        
        # 保存路径
        path_layout = QHBoxLayout()
        self.path_input = QLineEdit(os.path.expanduser("~/Downloads"))
        browse_btn = QPushButton("浏览")
        browse_btn.clicked.connect(self.browse_folder)
        path_layout.addWidget(self.path_input)
        path_layout.addWidget(browse_btn)
        layout.addWidget(QLabel("保存路径:"))
        layout.addLayout(path_layout)
        
        # 下载按钮
        self.download_btn = QPushButton("开始下载")
        self.download_btn.clicked.connect(self.start_download)
        layout.addWidget(self.download_btn)
        
        # 进度条
        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        
        # 日志显示
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(QLabel("下载日志:"))
        layout.addWidget(self.log)
        
        # 设置布局
        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)
    
    def browse_folder(self):
        """打开文件夹选择对话框"""
        path = QFileDialog.getExistingDirectory(self, "选择保存文件夹")
        if path:
            self.path_input.setText(path)
    
    def log_msg(self, msg):
        """添加日志消息"""
        self.log.append(msg)
    
    def start_download(self):
        """开始下载任务"""
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "提示", "请输入视频链接")
            return
        
        quality = self.quality.currentText()
        output_path = self.path_input.text()
        
        # 重置界面状态
        self.download_btn.setEnabled(False)
        self.progress.setValue(0)
        self.log.clear()
        
        # 创建并启动下载线程
        self.download_thread = DownloadThread(url, output_path, quality)
        self.download_thread.progress_signal.connect(self.log_msg)
        self.download_thread.percent_signal.connect(self.progress.setValue)
        self.download_thread.finished_signal.connect(self.on_download_finished)
        self.download_thread.start()
    
    def on_download_finished(self, success, msg):
        """下载完成回调"""
        self.download_btn.setEnabled(True)
        
        if success:
            self.progress.setValue(100)
            QMessageBox.information(self, "下载完成", msg)
        else:
            QMessageBox.critical(self, "下载失败", f"错误信息: {msg}")
        
        # 清理下载线程
        self.cleanup_thread()
    
    def cleanup_thread(self):
        """清理下载线程资源"""
        if self.download_thread:
            self.download_thread.quit()
            self.download_thread.wait()
            self.download_thread = None


def main():
    """程序入口"""
    app = QApplication(sys.argv)
    app.setApplicationName("视频下载器")
    app.setApplicationVersion("1.0")
    
    window = Downloader()
    window.show()
    
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
