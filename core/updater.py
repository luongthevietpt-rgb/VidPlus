"""Tự động cập nhật: kiểm tra bản mới trên GitHub Releases, tải file Setup, xác minh SHA-256 rồi cài đè (im lặng) và mở lại app.

An toàn: chỉ tải từ GitHub, file phải khớp mã SHA-256 trong SHA256SUMS.txt của bản phát hành (sai 1 byte → huỷ, không cài).
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys

import requests

from .paths import APP_VERSION, NO_WINDOW, TEMP

UPDATE_REPO = "luongthevietpt-rgb/VidPlus"
SETUP_PREFIX = "VidPlus_Setup_"
ALLOWED_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com",
                 "github-releases.githubusercontent.com", "codeload.github.com")
UA = {"User-Agent": f"VidPlus/{APP_VERSION}", "Accept": "application/vnd.github+json"}


class UpdateError(Exception):
    pass


def _ver(s: str) -> tuple:
    nums = re.findall(r"\d+", s or "")
    return tuple(int(x) for x in nums[:4]) or (0,)


def is_newer(remote: str, local: str = APP_VERSION) -> bool:
    return _ver(remote) > _ver(local)


def check(timeout: float = 15) -> dict | None:
    """→ {"version", "url", "size", "notes", "page"} nếu có bản mới hơn, ngược lại None."""
    rel = None
    try:
        r = requests.get(f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest", headers=UA, timeout=timeout)
        if r.status_code == 200:
            rel = r.json()
    except requests.RequestException:
        rel = None
    if rel is None:
        # dự phòng khi API GitHub giới hạn lượt gọi: đọc tag từ link chuyển hướng
        try:
            r = requests.head(f"https://github.com/{UPDATE_REPO}/releases/latest", allow_redirects=False,
                              headers={"User-Agent": UA["User-Agent"]}, timeout=timeout)
            tag = (r.headers.get("Location") or "").rstrip("/").split("/")[-1]
        except requests.RequestException as e:
            raise UpdateError(f"Không kết nối được máy chủ cập nhật: {e}")
        if not tag or tag == "latest":
            raise UpdateError("Chưa có bản phát hành nào.")
        ver = ".".join(str(x) for x in _ver(tag))
        rel = {"tag_name": tag, "body": "", "html_url": f"https://github.com/{UPDATE_REPO}/releases/tag/{tag}",
               "assets": [{"name": f"{SETUP_PREFIX}{ver}.exe", "size": 0,
                           "browser_download_url": f"https://github.com/{UPDATE_REPO}/releases/download/{tag}/{SETUP_PREFIX}{ver}.exe"},
                          {"name": "SHA256SUMS.txt", "size": 0,
                           "browser_download_url": f"https://github.com/{UPDATE_REPO}/releases/download/{tag}/SHA256SUMS.txt"}]}
    tag = rel.get("tag_name", "")
    if not is_newer(tag):
        return None
    assets = {a.get("name", ""): a for a in rel.get("assets", [])}
    asset = next((a for n, a in assets.items() if n.startswith(SETUP_PREFIX) and n.lower().endswith(".exe")), None)
    if not asset:
        raise UpdateError("Bản phát hành mới chưa có file cài đặt.")
    sha = ""
    sums = assets.get("SHA256SUMS.txt")
    if sums:
        try:
            r = requests.get(sums["browser_download_url"], headers={"User-Agent": UA["User-Agent"]}, timeout=timeout)
            for line in r.text.splitlines():
                m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(\S.*)$", line.strip())
                if m and m.group(2).strip() == asset["name"]:
                    sha = m.group(1).lower()
        except requests.RequestException:
            sha = ""
    return {"version": ".".join(str(x) for x in _ver(tag)), "url": asset["browser_download_url"], "name": asset["name"],
            "size": int(asset.get("size") or 0), "sha256": sha, "notes": (rel.get("body") or "").strip(),
            "page": rel.get("html_url", "")}


def _host_ok(url: str) -> bool:
    from urllib.parse import urlparse
    u = urlparse(url)
    return u.scheme == "https" and (u.hostname or "").lower() in ALLOWED_HOSTS


def download(info: dict, progress=None, cancel=None, _allow_any_host: bool = False) -> str:
    if not info.get("sha256"):
        raise UpdateError("Bản phát hành thiếu SHA256SUMS.txt → không xác minh được file, đã từ chối tải.")
    if not _allow_any_host and not _host_ok(info["url"]):
        raise UpdateError("Link tải bản cập nhật không phải của GitHub – đã từ chối.")
    out = os.path.join(TEMP, f"{SETUP_PREFIX}{info['version']}.exe")
    tmp = out + ".part"
    h = hashlib.sha256()
    with requests.get(info["url"], stream=True, headers={"User-Agent": UA["User-Agent"]}, timeout=(20, 120)) as r:
        if r.status_code != 200:
            raise UpdateError(f"Tải bản cập nhật lỗi (HTTP {r.status_code}).")
        if not _allow_any_host and not _host_ok(r.url):
            raise UpdateError("Link tải bị chuyển hướng ra ngoài GitHub – đã từ chối.")
        total = int(r.headers.get("Content-Length") or info.get("size") or 0)
        got = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1024 * 256):
                if cancel is not None and cancel.is_set():
                    raise UpdateError("Đã huỷ tải bản cập nhật.")
                f.write(chunk)
                h.update(chunk)
                got += len(chunk)
                if progress and total:
                    progress(got / total)
    if h.hexdigest().lower() != info["sha256"].lower():
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise UpdateError("Mã SHA-256 không khớp – file có thể bị hỏng hoặc giả mạo, đã xoá và không cài.")
    if total and os.path.getsize(tmp) < total * 0.98:
        raise UpdateError("File tải về bị thiếu, hãy thử lại.")
    with open(tmp, "rb") as f:
        if f.read(2) != b"MZ":
            raise UpdateError("File tải về không phải bộ cài hợp lệ.")
    os.replace(tmp, out)
    return out


def install_and_restart(setup_path: str):
    """Chạy bộ cài ở chế độ im lặng (/S), bộ cài tự đóng app cũ, cài đè rồi mở lại (/RUN)."""
    if sys.platform != "win32":
        raise UpdateError("Chỉ cập nhật tự động được trên Windows.")
    DETACHED = 0x00000008
    subprocess.Popen([setup_path, "/S", "/RUN"], creationflags=DETACHED | NO_WINDOW, close_fds=True)
