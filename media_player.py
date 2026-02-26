import sys
import yt_dlp
import vlc
import requests
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QScrollArea, QGridLayout, QTabWidget, QSlider, QFrame, QComboBox
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap


# ------------------------------
# Video Card Widget
# ------------------------------
class VideoWidget(QFrame):
    def __init__(self, title, thumbnail_url, video_url, play_callback):
        super().__init__()
        self.video_url = video_url
        self.play_callback = play_callback

        self.setFixedSize(200, 250)
        self.setStyleSheet("background-color: #1e1e1e; border-radius: 8px;")
        layout = QVBoxLayout()

        self.thumb = QLabel()
        self.thumb.setFixedSize(180, 120)
        self.thumb.setAlignment(Qt.AlignCenter)

        try:
            image = requests.get(thumbnail_url, timeout=5).content
            pixmap = QPixmap()
            pixmap.loadFromData(image)
            self.thumb.setPixmap(
                pixmap.scaled(180, 120, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        except:
            pass

        self.title = QLabel(title)
        self.title.setWordWrap(True)
        self.title.setStyleSheet("color: white; font-size: 11px;")

        layout.addWidget(self.thumb)
        layout.addWidget(self.title)
        self.setLayout(layout)

    def mousePressEvent(self, event):
        self.play_callback(self.video_url)


# ------------------------------
# Popup Player Window
# ------------------------------
class PlayerWindow(QWidget):
    def __init__(self, instance):
        super().__init__()
        self.setWindowTitle("Now Playing")
        self.resize(900, 600)

        self.instance = instance
        self.player = self.instance.media_player_new()
        self.timer = QTimer()
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.update_ui)

        layout = QVBoxLayout()

        # Video Frame
        self.video_frame = QFrame()
        self.video_frame.setStyleSheet("background-color: black;")
        layout.addWidget(self.video_frame)

        # Controls
        self.position_slider = QSlider(Qt.Horizontal)
        self.position_slider.sliderMoved.connect(self.set_position)

        button_layout = QHBoxLayout()
        self.rewind_btn = QPushButton("⏪ -10s")
        self.play_btn = QPushButton("▶ Play")
        self.pause_btn = QPushButton("⏸ Pause")
        self.stop_btn = QPushButton("⏹ Stop")
        self.forward_btn = QPushButton("⏩ +10s")
        self.fullscreen_btn = QPushButton("⛶ Fullscreen")
        button_layout.addWidget(self.rewind_btn)
        button_layout.addWidget(self.play_btn)
        button_layout.addWidget(self.pause_btn)
        button_layout.addWidget(self.stop_btn)
        button_layout.addWidget(self.forward_btn)
        button_layout.addWidget(self.fullscreen_btn)

        vol_speed_layout = QHBoxLayout()
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setMaximum(100)
        self.volume_slider.setValue(50)
        self.volume_slider.valueChanged.connect(self.set_volume)

        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["0.5x", "1x", "1.5x", "2x"])
        self.speed_combo.setCurrentIndex(1)
        self.speed_combo.currentIndexChanged.connect(self.set_speed)

        vol_speed_layout.addWidget(QLabel("Volume"))
        vol_speed_layout.addWidget(self.volume_slider)
        vol_speed_layout.addWidget(QLabel("Speed"))
        vol_speed_layout.addWidget(self.speed_combo)

        layout.addWidget(self.position_slider)
        layout.addLayout(button_layout)
        layout.addLayout(vol_speed_layout)

        self.setLayout(layout)

        # Attach VLC output
        if sys.platform.startswith("win"):
            self.player.set_hwnd(self.video_frame.winId())
        elif sys.platform.startswith("linux"):
            self.player.set_xwindow(self.video_frame.winId())
        elif sys.platform.startswith("darwin"):
            self.player.set_nsobject(int(self.video_frame.winId()))

        # Button connections
        self.play_btn.clicked.connect(self.player.play)
        self.pause_btn.clicked.connect(self.player.pause)
        self.stop_btn.clicked.connect(self.player.stop)
        self.forward_btn.clicked.connect(lambda: self.skip(10))
        self.rewind_btn.clicked.connect(lambda: self.skip(-10))
        self.fullscreen_btn.clicked.connect(self.toggle_fullscreen)
        self.set_volume(50)

    def play_stream(self, stream_url):
        media = self.instance.media_new(stream_url)
        self.player.set_media(media)
        self.player.play()
        # Ensure speed is applied after play
        factor = float(self.speed_combo.currentText().replace("x", ""))
        self.player.set_rate(factor)
        self.timer.start()

    # ----------------------
    # VLC / Media controls
    # ----------------------
    def update_ui(self):
        length = self.player.get_length()
        time = self.player.get_time()
        if length > 0:
            self.position_slider.setMaximum(length)
            self.position_slider.setValue(time)

    def set_position(self, position):
        self.player.set_time(position)

    def skip(self, seconds):
        time = self.player.get_time() + seconds * 1000
        self.player.set_time(max(0, time))

    def set_volume(self, val):
        self.player.audio_set_volume(val)

    def set_speed(self):
        factor = float(self.speed_combo.currentText().replace("x", ""))
        if self.player.is_playing():
            self.player.set_rate(factor)

    def toggle_fullscreen(self):
        # Full window fullscreen instead of just frame
        self.setWindowState(self.windowState() ^ Qt.WindowFullScreen)

    def closeEvent(self, event):
        self.player.stop()
        event.accept()


# ------------------------------
# Main StreamBox App
# ------------------------------
class StreamBox(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("StreamBox Pro")
        self.resize(1200, 800)

        self.instance = vlc.Instance()
        self.player_window = None

        self.init_ui()
        self.apply_dark_theme()

    def init_ui(self):
        main_layout = QVBoxLayout()

        # Search Bar
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search YouTube...")
        self.search_button = QPushButton("Search")

        search_layout.addWidget(self.search_input)
        search_layout.addWidget(self.search_button)

        # Tabs
        self.tabs = QTabWidget()
        self.movies_tab = QWidget()
        self.music_tab = QWidget()
        self.live_tab = QWidget()
        self.shorts_tab = QWidget()

        self.tabs.addTab(self.movies_tab, "🎬 Movies")
        self.tabs.addTab(self.music_tab, "🎵 Music")
        self.tabs.addTab(self.live_tab, "📺 Live")
        self.tabs.addTab(self.shorts_tab, "🎥 Shorts")

        self.tabs.currentChanged.connect(self.load_tab_content)

        main_layout.addLayout(search_layout)
        main_layout.addWidget(self.tabs)

        self.setLayout(main_layout)

        self.search_button.clicked.connect(self.custom_search)

    # ------------------------------
    # Play Video (popup)
    # ------------------------------
    def play_video(self, url):
        ydl_opts = {'quiet': True, 'format': 'best'}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                stream_url = info['url']
        except Exception as e:
            print("Error loading stream:", e)
            return

        if self.player_window is None or not self.player_window.isVisible():
            self.player_window = PlayerWindow(self.instance)

        self.player_window.show()
        self.player_window.raise_()
        self.player_window.activateWindow()
        self.player_window.play_stream(stream_url)

    # ------------------------------
    # Tabs Content
    # ------------------------------
    def load_tab_content(self, index):
        tab = self.tabs.widget(index)
        if hasattr(tab, "loaded") and tab.loaded:
            return

        layout = QVBoxLayout()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        grid = QGridLayout()

        queries = ["full movie", "latest music", "live news", "#shorts"]
        live_only = index == 2

        self.populate_grid(grid, queries[index], live_only)

        container.setLayout(grid)
        scroll.setWidget(container)
        layout.addWidget(scroll)
        tab.setLayout(layout)
        tab.loaded = True

    def populate_grid(self, grid, query, live_only=False):
        ydl_opts = {'quiet': True, 'extract_flat': False}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                results = ydl.extract_info(f"ytsearch12:{query}", download=False)
        except Exception as e:
            print("YouTube search error:", e)
            return

        row = 0
        col = 0
        for entry in results.get("entries", []):
            if live_only and entry.get("live_status", None) != "is_live":
                continue

            video_widget = VideoWidget(
                entry.get("title", "No Title"),
                entry.get("thumbnail", ""),
                entry.get("webpage_url", ""),
                self.play_video
            )

            grid.addWidget(video_widget, row, col)
            col += 1
            if col > 4:
                col = 0
                row += 1

    # ------------------------------
    # Custom Search
    # ------------------------------
    def custom_search(self):
        query = self.search_input.text()
        if not query:
            return

        tab = QWidget()
        layout = QVBoxLayout()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        grid = QGridLayout()
        self.populate_grid(grid, query)
        container.setLayout(grid)
        scroll.setWidget(container)
        layout.addWidget(scroll)
        tab.setLayout(layout)

        self.tabs.addTab(tab, f"🔎 {query}")
        self.tabs.setCurrentWidget(tab)

    # ------------------------------
    # Dark Theme
    # ------------------------------
    def apply_dark_theme(self):
        self.setStyleSheet("""
            QWidget {background-color: #121212; color: white; font-family: Arial;}
            QPushButton {background-color: #1f1f1f; border: 1px solid #333; padding: 6px; border-radius: 5px;}
            QPushButton:hover {background-color: #333;}
            QLineEdit {background-color: #1e1e1e; border: 1px solid #333; padding: 5px; border-radius: 4px; color: white;}
            QTabWidget::pane {border: 1px solid #333;}
            QSlider::groove:horizontal {height: 6px; background: #333;}
            QSlider::handle:horizontal {width: 12px; background: #666; margin: -3px 0;}
            QComboBox {background-color: #1f1f1f; border: 1px solid #333; color: white;}
        """)


# ------------------------------
# Run App
# ------------------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = StreamBox()
    window.show()
    sys.exit(app.exec_())
