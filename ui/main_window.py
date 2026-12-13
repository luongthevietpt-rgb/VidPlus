"""Cửa sổ chính Vid Plus: thanh điều hướng bên trái + các trang."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from core import license as lic
from core import config, media
from core.paths import APP_NAME, APP_VERSION, BRAND, res

from . import theme
from .page_effects import EffectsPage
from .page_highlight import HighlightPage
from .page_license import LicensePage
from .page_merge import MergePage
from .page_settings import SettingsPage
from .page_split import SplitPage
from .widgets import Toast, label

NAV = [
    ("merge", "Ghép video", "layers", True),
    ("split", "Tách video", "scissors", True),
    ("highlight", "AI Highlight", "sparkles", True),
    ("effects", "Biến đổi video", "wand", True),
    ("settings", "Cài đặt", "settings", False),
    ("license", "Bản quyền", "key", False),
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} – Cắt, ghép video & AI Highlight")
        self.setWindowIcon(QIcon(res("assets", "icon.ico")))
        self.resize(1360, 860)
        self.setMinimumSize(1180, 740)

        root = QWidget()
        root.setObjectName("Root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # ------------------------------------------------ sidebar
        side = QWidget()
        side.setObjectName("Sidebar")
        side.setFixedWidth(228)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 20, 14, 16)
        sl.setSpacing(4)
        logo = QHBoxLayout()
        logo.setSpacing(10)
        ic = QLabel()
        pm = QPixmap(res("assets", "icon-128.png"))
        pm.setDevicePixelRatio(2.0)
        ic.setPixmap(pm.scaled(QSize(84, 84), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        ic.setFixedSize(42, 42)
        ic.setScaledContents(True)
        name = QLabel(f"<span style='font-size:17pt;font-weight:900;color:#FFFFFF'>Vid</span>"
                      f"<span style='font-size:17pt;font-weight:900;color:{theme.ORANGE}'>Plus</span>"
                      f"<br><span style='font-size:7pt;color:{theme.MUTED}'>Cắt · Ghép · AI Highlight</span>")
        logo.addWidget(ic)
        logo.addWidget(name, 1)
        sl.addLayout(logo)
        sl.addSpacing(22)
        sl.addWidget(label("CÔNG CỤ", "Small"))
        sl.addSpacing(4)

        self.stack = QStackedWidget()
        self.pages = {"merge": MergePage(), "split": SplitPage(), "highlight": HighlightPage(), "effects": EffectsPage(),
                      "settings": SettingsPage(), "license": LicensePage()}
        self.nav = {}
        grp = QButtonGroup(self)
        for i, (key, text, icn, locked) in enumerate(NAV):
            if key == "settings":
                sl.addSpacing(14)
                sl.addWidget(label("HỆ THỐNG", "Small"))
                sl.addSpacing(4)
            b = QPushButton("  " + text)
            b.setObjectName("Nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(theme.icon(icn, "#A5A5AE", 18, active=theme.ORANGE))
            b.setIconSize(QSize(18, 18))
            b.setShortcut(QKeySequence(f"Ctrl+{i + 1}"))
            b.setToolTip(f"{text}  (Ctrl+{i + 1})")
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            grp.addButton(b)
            sl.addWidget(b)
            self.nav[key] = b
            page = self.pages[key]
            self.stack.addWidget(page)
            page.toast.connect(self.toast_msg)
            page.need_license.connect(self._need_license)
        sl.addStretch(1)

        # chip bản quyền
        self.lic_chip = QPushButton()
        self.lic_chip.setCursor(Qt.PointingHandCursor)
        self.lic_chip.clicked.connect(lambda: self.go("license"))
        sl.addWidget(self.lic_chip)
        sl.addSpacing(8)
        foot = label(f"Phiên bản {APP_VERSION} · by {BRAND}", "Small")
        foot.setAlignment(Qt.AlignCenter)
        sl.addWidget(foot)

        lay.addWidget(side)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.toast = Toast(root)

        self.pages["license"].activated.connect(self._apply_license)
        self.pages["settings"].keys_changed.connect(self.pages["highlight"].refresh_keys)
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self._open_files)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._recheck)
        self._timer.start(10 * 60 * 1000)
        self._apply_license(first=True)
        if config.get("auto_update", True):
            QTimer.singleShot(4000, self._auto_update)
        if not media.ffmpeg_ok():
            QTimer.singleShot(600, lambda: QMessageBox.warning(
                self, APP_NAME, "Không tìm thấy FFmpeg đi kèm. Hãy cài lại Vid Plus bằng file Setup."))

    # ------------------------------------------------------------------
    def go(self, key):
        b = self.nav[key]
        if not b.isEnabled():
            key = "license"
            b = self.nav[key]
        b.setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])
        if key == "license":
            self.pages["license"].refresh()

    def toast_msg(self, text, kind="info"):
        self.toast.show_msg(text, kind=kind)

    def _open_files(self):
        page = self.stack.currentWidget()
        tb = getattr(page, "toolbar", None)
        if tb is not None and hasattr(tb, "pick_files"):
            tb.pick_files()

    def _need_license(self, msg):
        self._apply_license()
        self.go("license")
        self.toast_msg(msg or "Cần kích hoạt bản quyền", "err")

    def _apply_license(self, first=False):
        ok, info = self.pages["license"].refresh()
        for key, _t, _i, locked in NAV:
            if locked:
                self.nav[key].setEnabled(ok)
                self.nav[key].setToolTip("" if ok else "Cần kích hoạt bản quyền")
        if ok:
            txt = "Bản quyền vĩnh viễn" if info.get("lifetime") else f"Bản quyền: còn {info['days']} ngày"
            col = theme.GREEN if info.get("lifetime") or info["days"] > 5 else theme.YELLOW
        else:
            txt, col = "Chưa kích hoạt – Mua key", theme.RED
        self.lic_chip.setText("  " + txt)
        self.lic_chip.setIcon(theme.icon("key", col, 16))
        self.lic_chip.setStyleSheet(f"QPushButton{{text-align:left;background:#16161A;border:1px solid #2A2A31;border-radius:10px;"
                                    f"padding:9px 12px;color:{col};font-weight:700;font-size:8.8pt;}}"
                                    f"QPushButton:hover{{border-color:{col};}}")
        if first or not ok or self.stack.currentWidget() is self.pages["license"]:
            self.go("merge" if ok else "license")

    def _recheck(self):
        ok, _m, _i = lic.status(force=True)
        if not ok:
            for p in self.pages.values():
                if p.job:
                    p.job.stop()
            self._apply_license()

    def _auto_update(self):
        from .update_dialog import UpdateDialog, check_async

        def cb(info, err):
            if info and not any(p.job for p in self.pages.values()):
                UpdateDialog(info, self).exec()
        self._upd = check_async(cb)

    def closeEvent(self, e):
        try:
            self.pages["effects"].save_fx()
        except Exception:  # noqa
            pass
        running = [p for p in self.pages.values() if p.job]
        if running:
            r = QMessageBox.question(self, APP_NAME, "Đang xử lý video. Dừng lại và thoát?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                e.ignore()
                return
            for p in running:
                p.job.stop()
        e.accept()
