"""Vid Plus – Cắt, ghép video & AI Highlight.  © Việt Theo AI"""
from __future__ import annotations

import os
import sys

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VietTheoAI.VidPlus")
    except Exception:  # noqa
        pass

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from core import media
from core.paths import APP_NAME, res
from ui import theme
from ui.main_window import MainWindow

SERVER = "VidPlus-single-instance"


def selftest() -> int:
    """VidPlus.exe --selftest : kiểm tra nhanh sau khi đóng gói (không mở cửa sổ)."""
    from core import license as lic
    from core.paths import DATA
    lines = [f"ffmpeg={media.FFMPEG}", f"ffmpeg_ok={media.ffmpeg_ok()}", f"ffprobe={media.FFPROBE}",
             f"machine_id={lic.machine_id_display()}", f"data={DATA}"]
    try:
        from ui.main_window import MainWindow  # noqa: F401
        lines.append("ui_import=ok")
    except Exception as e:  # noqa
        lines.append(f"ui_import=FAIL {e}")
    out = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "selftest.txt")
    try:
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except OSError:
        print("\n".join(lines))
    return 0 if media.ffmpeg_ok() else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Viet Theo AI")
    app.setWindowIcon(QIcon(res("assets", "icon.ico")))
    app.setStyle("Fusion")
    app.setPalette(theme.palette())
    app.setFont(theme.app_font())
    app.setStyleSheet(theme.qss())

    # chỉ mở 1 cửa sổ: mở lần 2 → đưa cửa sổ cũ lên trước
    sock = QLocalSocket()
    sock.connectToServer(SERVER)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(SERVER)
    server = QLocalServer()
    server.listen(SERVER)

    media.cleanup_temp()
    win = MainWindow()

    def _raise():
        c = server.nextPendingConnection()
        if c:
            c.close()
        win.showNormal()
        win.raise_()
        win.activateWindow()

    server.newConnection.connect(_raise)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
