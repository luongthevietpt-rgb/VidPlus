"""Hộp thoại cập nhật phiên bản mới."""
from __future__ import annotations

import html
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QProgressBar, QTextBrowser, QVBoxLayout

from core import media, updater
from core.paths import APP_VERSION

from . import theme
from .widgets import button, hbox


class _Bridge(QObject):
    checked = Signal(object, str)   # info | None, lỗi
    progress = Signal(float)
    done = Signal(str, str)         # đường dẫn setup, lỗi


def check_async(callback):
    """Kiểm tra bản mới ở luồng nền → callback(info | None, lỗi) trên luồng giao diện."""
    b = _Bridge()
    b.checked.connect(callback)
    b.checked.connect(lambda *_: b.deleteLater())

    def run():
        try:
            b.checked.emit(updater.check(), "")
        except Exception as e:  # noqa
            b.checked.emit(None, str(e))
    threading.Thread(target=run, daemon=True).start()
    return b


class UpdateDialog(QDialog):
    def __init__(self, info: dict, parent=None):
        super().__init__(parent)
        self.info = info
        self.setWindowTitle("Cập nhật Vid Plus")
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        t = QLabel(f"<span style='font-size:14pt;font-weight:800'>Có bản mới <span style='color:{theme.ORANGE}'>"
                   f"{info['version']}</span></span><br><span style='color:{theme.MUTED}'>Bạn đang dùng bản {APP_VERSION}"
                   + (f" · dung lượng {media.human_size(info['size'])}" if info.get("size") else "") + "</span>")
        lay.addWidget(t)
        notes = QTextBrowser()
        notes.setHtml("<div style='color:#DADAE0'>" + (html.escape(info.get("notes") or "Cải tiến và sửa lỗi.")
                                                       .replace("\n", "<br>")) + "</div>")
        notes.setMaximumHeight(200)
        notes.setStyleSheet("QTextBrowser{background:#0E0E11;border:1px solid #26262D;border-radius:10px;padding:8px;}")
        lay.addWidget(notes)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.hide()
        self.msg = QLabel("Cập nhật mất khoảng 1 phút, Vid Plus sẽ tự đóng rồi mở lại. Bản quyền và cài đặt được giữ nguyên.")
        self.msg.setWordWrap(True)
        self.msg.setObjectName("Small")
        lay.addWidget(self.bar)
        lay.addWidget(self.msg)
        self.later = button("Để sau", None, None)
        self.go = button("CẬP NHẬT NGAY", "download", "Primary", color="#120A04")
        self.later.clicked.connect(self.reject)
        self.go.clicked.connect(self.start)
        lay.addLayout(hbox(None, self.later, self.go))
        self._b = _Bridge()
        self._b.progress.connect(lambda p: self.bar.setValue(int(p * 1000)))
        self._b.done.connect(self._downloaded)
        self._cancel = threading.Event()

    def start(self):
        self.go.setEnabled(False)
        self.later.setText("Huỷ")
        self.bar.show()
        self.msg.setText("Đang tải bản cập nhật…")

        def run():
            try:
                self._b.done.emit(updater.download(self.info, self._b.progress.emit, self._cancel), "")
            except Exception as e:  # noqa
                self._b.done.emit("", str(e))
        threading.Thread(target=run, daemon=True).start()

    def reject(self):
        self._cancel.set()
        super().reject()

    def _downloaded(self, path, err):
        if err:
            self.go.setEnabled(True)
            self.later.setText("Để sau")
            self.msg.setText(f"<span style='color:{theme.RED}'>{html.escape(err)}</span>")
            return
        self.msg.setText("Đang cài bản mới… Vid Plus sẽ tự mở lại sau ít giây.")
        try:
            updater.install_and_restart(path)
        except Exception as e:  # noqa
            self.msg.setText(f"<span style='color:{theme.RED}'>{html.escape(str(e))}</span>")
            self.go.setEnabled(True)
            return
        QApplication.instance().quit()
