"""Đường dẫn dùng chung: tài nguyên đóng gói, thư mục dữ liệu, ffmpeg."""
from __future__ import annotations

import os
import shutil
import sys

APP_NAME = "Vid Plus"
APP_ID = "VidPlus"
APP_VERSION = "1.2.1"
BRAND = "Việt Theo AI"

FROZEN = getattr(sys, "frozen", False)
# Thư mục chứa mã / tài nguyên (khi đóng gói: _MEIPASS hoặc _internal)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Thư mục chứa file exe (khi chạy mã nguồn: thư mục dự án)
APP_DIR = os.path.dirname(sys.executable) if FROZEN else BASE


def res(*parts: str) -> str:
    return os.path.join(BASE, *parts)


def _data_dir() -> str:
    env = os.environ.get("VIDPLUS_DATA")
    if env:
        return env
    if sys.platform == "win32":
        root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        return os.path.join(root, APP_ID)
    return os.path.join(os.path.expanduser("~"), ".vidplus")


DATA = _data_dir()
os.makedirs(DATA, exist_ok=True)
TEMP = os.path.join(DATA, "temp")
os.makedirs(TEMP, exist_ok=True)


def default_output_dir() -> str:
    for cand in (os.path.join(os.path.expanduser("~"), "Videos"), os.path.expanduser("~")):
        if os.path.isdir(cand):
            return os.path.join(cand, "VidPlus")
    return os.path.join(DATA, "output")


def find_bin(name: str) -> str:
    """Tìm ffmpeg / ffprobe: cạnh exe → bin/ → tài nguyên đóng gói → PATH."""
    exe = name + (".exe" if sys.platform == "win32" else "")
    for d in (APP_DIR, os.path.join(APP_DIR, "bin"), BASE, os.path.join(BASE, "bin")):
        p = os.path.join(d, exe)
        if os.path.isfile(p):
            return p
    return shutil.which(name) or name


NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def open_path(path: str):
    """Mở file / thư mục bằng ứng dụng mặc định."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # noqa
        elif sys.platform == "darwin":
            import subprocess
            subprocess.Popen(["open", path])
        else:
            import subprocess
            subprocess.Popen(["xdg-open", path])
    except Exception:  # noqa
        pass


def reveal(path: str):
    """Mở thư mục và chọn sẵn file (Windows Explorer)."""
    if sys.platform == "win32" and os.path.exists(path):
        import subprocess
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    else:
        open_path(os.path.dirname(path) if os.path.isfile(path) else path)
