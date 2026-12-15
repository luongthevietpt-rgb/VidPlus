"""Cài đặt người dùng (JSON). API key được mã hoá bằng Windows DPAPI."""
from __future__ import annotations

import json
import os
import threading

from . import secure
from .paths import DATA, default_output_dir

FILE = os.path.join(DATA, "settings.json")
SECRET_KEYS = {"gemini_key", "openai_key"}

DEFAULTS = {
    "ai_provider": "gemini",              # gemini | openai
    "gemini_key": "",
    "gemini_model": "gemini-3.5-flash",
    "openai_key": "",
    "openai_base": "https://api.openai.com/v1",
    "openai_model": "gpt-5.6-terra",
    "openai_transcribe": "whisper-1",
    "encoder": "auto",                    # auto | cpu | nvenc | qsv | amf
    "output_dir": default_output_dir(),
    "merge_mode": "auto",
    "hl_duration": 60,
    "hl_count": 3,
    "hl_ending": "curiosity",             # curiosity | complete
    "hl_frame": "keep",                   # keep | blur916 | crop916
    "hl_lang": "Tiếng Việt",
    "hl_auto_export": True,
    "threads": 5,                         # số tác vụ chạy cùng lúc (1–30)
    "auto_update": True,
    "clean_meta": True,                   # xoá sạch metadata/dấu vết file gốc ở mọi video xuất ra
    "clean_names": False,                 # đặt tên file đầu ra mới, không giữ tên file gốc
    "fx": {},
}
MAX_THREADS = 30

_lock = threading.Lock()
_data: dict | None = None


def _load():
    global _data
    d = dict(DEFAULTS)
    try:
        with open(FILE, encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            d.update(raw)
    except Exception:  # noqa
        pass
    _data = d
    return d


def get(key, default=None):
    with _lock:
        d = _data if _data is not None else _load()
        v = d.get(key, DEFAULTS.get(key, default))
    if key in SECRET_KEYS and v:
        v = secure.dec_safe(v, key)
    return v if v is not None else default


def set(key, value):  # noqa: A001
    with _lock:
        d = _data if _data is not None else _load()
        if key in SECRET_KEYS and value:
            value = secure.enc(str(value).strip())
        d[key] = value
        _save(d)


def update(values: dict):
    for k, v in values.items():
        set(k, v)


def _save(d):
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, FILE)
