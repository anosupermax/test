import sys
import os
import yt_dlp
import hashlib
import sqlite3
import requests

from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, 
    QVBoxLayout, QHBoxLayout, QLineEdit, QFileDialog,
    QMessageBox, QProgressBar, QListWidget, QInputDialog
)
from PyQt5.QtCore import QThread, pyqtSignal


# =========================
# CONFIG
# =========================
TRIAL_LIMIT = 20
DB_FILE = "app_data.db"
VALIDATION_URL = "http://localhost/youtube/validate.php"


# =========================
# DATABASE
# =========================
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS app_state (
            id INTEGER PRIMARY KEY,
            download_count INTEGER,
            activated INTEGER,
            hardware_id TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT
        )
    """)

    conn.commit()

    cursor.execute("SELECT * FROM app_state")
    if cursor.fetchone() is None:
        cursor.execute("""
            INSERT INTO app_state (download_count, activated, hardware_id)
            VALUES (?, ?, ?)
        """, (0, 0, get_hardware_id()))
        conn.commit()

    conn.close()


def get_hardware_id():
    return hashlib.sha256(
        os.environ.get("COMPUTERNAME", "default").encode()
    ).hexdigest()


def get_app_state():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT download_count, activated FROM app_state LIMIT 1")
    row = cursor.fetchone()
    conn.close()
    return row


def update_download_count(count):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE app_state SET download_count=?", (count,))
    conn.commit()
    conn.close()


def activate_app_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE app_state SET activated=1")
    conn.commit()
    conn.close()


def add_history(filename):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO history (filename) VALUES (?)", (filename,))
    conn.commit()
    conn.close()


def get_history():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT filename FROM history")
    rows = cursor.fetchall()
    conn.close()
    return rows


def clear_history_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM history")
    conn.commit()
    conn.close()


# =========================
# DOWNLOAD THREAD
# =========================
class DownloadWorker(QThread):
    progress_signal = pyqtSignal(int)
    speed_signal = pyqtSignal(str)
    eta_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(self, url, save_path):
        super().__init__()
        self.url = url
        self.save_path = save_path
        self._cancel = False

    def run(self):

        def hook(d):
            if self._cancel:
                raise Exception("Download Cancelled")

            if d['status'] == 'downloading':
                percent = d.get('_percent_str', '0%').replace('%', '').strip()
                speed = d.get('_speed_str', '-')
                eta = d.get('_eta_str', '-')

                try:
                    self.progress_signal.emit(int(float(percent)))
                except:
                    pass

                self.speed_signal.emit(speed)
                self.eta_signal.emit(eta)

            elif d['status'] == 'finished':
                filename = d.get('filename', 'Downloaded File')
                self.progress_signal.emit(100)
                self.finished_signal.emit(filename)

        opts = {
            'format': 'best',
            'outtmpl': f'{self.save_path}/%(title)s.%(ext)s',
            'progress_hooks': [hook]
        }

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([self.url])
        except Exception as e:
            self.error_signal.emit(str(e))

    def cancel(self):
        self._cancel = True


# =========================
# MAIN APP
# =========================
class DownloadManager(QWidget):

    def __init__(self):
        super().__init__()

        init_db()

        self.setWindowTitle("Media Download Manager")
        self.resize(520, 700)  # a little taller for top banner

        self.layout = QVBoxLayout()

        # --- Top Banner: About / Privacy / Terms ---
        top_banner = QHBoxLayout()
        about_btn = QPushButton("About")
        privacy_btn = QPushButton("Privacy Policy")
        terms_btn = QPushButton("Terms & Conditions")

        about_btn.clicked.connect(lambda: self.show_info("About", "Media Download Manager v1.0\nCreated by You"))
        privacy_btn.clicked.connect(lambda: self.show_info("Privacy Policy", "Your privacy policy goes here."))
        terms_btn.clicked.connect(lambda: self.show_info("Terms & Conditions", "Your terms and conditions go here."))

        top_banner.addWidget(about_btn)
        top_banner.addWidget(privacy_btn)
        top_banner.addWidget(terms_btn)

        self.layout.addLayout(top_banner)

        # --- Rest of UI ---
        self.path_label = QLabel("Save Path: Not Selected")
        self.layout.addWidget(self.path_label)

        self.path_btn = QPushButton("Choose Folder")
        self.path_btn.clicked.connect(self.choose_folder)
        self.layout.addWidget(self.path_btn)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste media link here")
        self.layout.addWidget(self.url_input)

        self.add_btn = QPushButton("Add To Queue")
        self.add_btn.clicked.connect(self.add_to_queue)
        self.layout.addWidget(self.add_btn)

        self.queue_list = QListWidget()
        self.layout.addWidget(self.queue_list)

        self.progress = QProgressBar()
        self.layout.addWidget(self.progress)

        self.speed_label = QLabel("Speed: -")
        self.layout.addWidget(self.speed_label)

        self.eta_label = QLabel("ETA: -")
        self.layout.addWidget(self.eta_label)

        self.start_btn = QPushButton("Start Download")
        self.start_btn.clicked.connect(self.start_download)
        self.layout.addWidget(self.start_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.cancel_download)
        self.cancel_btn.setEnabled(False)
        self.layout.addWidget(self.cancel_btn)

        self.activate_btn = QPushButton("Activate App")
        self.activate_btn.clicked.connect(self.activate_app)
        self.layout.addWidget(self.activate_btn)

        self.limit_label = QLabel()
        self.layout.addWidget(self.limit_label)

        self.history_label = QLabel("Download History")
        self.layout.addWidget(self.history_label)

        self.history_list = QListWidget()
        self.layout.addWidget(self.history_list)

        self.clear_history_btn = QPushButton("Clear History")
        self.clear_history_btn.clicked.connect(self.clear_history)
        self.layout.addWidget(self.clear_history_btn)

        self.setLayout(self.layout)

        self.queue = []
        self.worker = None
        self.save_path = os.getcwd()

        self.load_history()
        self.update_limit_label()
        self.apply_dark_theme()
        self.check_activation_status()

    # =========================
    # UI
    # =========================
    def apply_dark_theme(self):
        self.setStyleSheet("""
            QWidget { background:#121212; color:white; }
            QPushButton { background:#1f1f1f; padding:8px; border:1px solid #444; }
            QPushButton:hover { background:#2a2a2a; }
            QLineEdit { background:#1f1f1f; border:1px solid #444; padding:6px; }
            QListWidget { background:#1f1f1f; border:1px solid #444; }
            QProgressBar::chunk { background:#00c853; }
        """)

    # =========================
    # INFO BOXES
    # =========================
    def show_info(self, title, message):
        QMessageBox.information(self, title, message)

    # =========================
    # ACTIVATION
    # =========================
    def check_activation_status(self):
       _, activated = get_app_state()
       if activated:
            self.activate_btn.setEnabled(False)
            self.activate_btn.setText("Activated")   # ensure label is correct

    def verify_code_online(self, code):
        self.activate_btn.setText("Verifying...")
        self.activate_btn.setEnabled(False)
        QApplication.processEvents()

        try:
            response = requests.post(
                VALIDATION_URL,
                json={
                    "code": code,
                    "hardware_id": get_hardware_id()
                },
                timeout=10
            )

            data = response.json()

            if data.get("status") == "success":
                return True
            else:
                QMessageBox.warning(self, "Activation Failed",
                                    data.get("message", "Invalid Code"))
                self.activate_btn.setEnabled(True)
                self.activate_btn.setText("Activate App")
                return False

        except Exception as e:
            QMessageBox.warning(self, "Server Error", str(e))
            self.activate_btn.setEnabled(True)
            self.activate_btn.setText("Activate App")
            return False

    def activate_app(self):
        code, ok = QInputDialog.getText(
            self,
            "Activation",
            "Enter activation code:"
        )

        if ok and code:
            if self.verify_code_online(code):
                activate_app_db()
                QMessageBox.information(self, "Success", "App Activated!")
                # Update UI
                self.update_limit_label()
                self.activate_btn.setText("Activated")
                self.activate_btn.setEnabled(False)

    # =========================
    # HISTORY
    # =========================
    def clear_history(self):
        confirm = QMessageBox.question(
            self,
            "Confirm",
            "Are you sure you want to clear download history?"
        )

        if confirm == QMessageBox.Yes:
            clear_history_db()
            self.load_history()

    # =========================
    # OTHER FUNCTIONS
    # =========================
    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            self.save_path = folder
            self.path_label.setText(f"Save Path: {folder}")

    def add_to_queue(self):
        url = self.url_input.text()
        if url:
            self.queue.append(url)
            self.queue_list.addItem(url)
            self.url_input.clear()

    def start_download(self):
        count, activated = get_app_state()

        if not activated and count >= TRIAL_LIMIT:
            QMessageBox.warning(
                self,
                "Trial Expired",
                "Trial limit reached. Please activate."
            )
            return

        if not self.queue:
            return

        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)

        url = self.queue.pop(0)
        self.queue_list.takeItem(0)

        self.worker = DownloadWorker(url, self.save_path)
        self.worker.progress_signal.connect(self.progress.setValue)
        self.worker.speed_signal.connect(
            lambda s: self.speed_label.setText(f"Speed: {s}")
        )
        self.worker.eta_signal.connect(
            lambda e: self.eta_label.setText(f"ETA: {e}")
        )
        self.worker.finished_signal.connect(self.download_finished)
        self.worker.error_signal.connect(self.download_error)
        self.worker.start()

    def cancel_download(self):
        if self.worker:
            self.worker.cancel()
            self.start_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)

    def download_finished(self, filename):
        add_history(filename)

        count, activated = get_app_state()

        if not activated:
            update_download_count(count + 1)

        self.load_history()
        self.update_limit_label()

        self.progress.setValue(0)
        self.speed_label.setText("Speed: -")
        self.eta_label.setText("ETA: -")

        if self.queue:
            self.start_download()
        else:
            self.start_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)

    def download_error(self, error):
        QMessageBox.warning(self, "Error", error)
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)

    def load_history(self):
        self.history_list.clear()
        for row in get_history():
            self.history_list.addItem(row[0])

    def update_limit_label(self):
        count, activated = get_app_state()
        if activated:
            self.limit_label.setText("Status: Activated")
        else:
            self.limit_label.setText(f"Downloads Used: {count}/{TRIAL_LIMIT}")


# =========================
# RUN
# =========================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = DownloadManager()
    window.show()
    sys.exit(app.exec_())
