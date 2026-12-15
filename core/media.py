"""Xử lý video bằng FFmpeg: đọc thông tin, ghép, tách, cắt đoạn highlight, đổi khung 9:16."""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile
import threading
import time

from . import config
from .paths import NO_WINDOW, TEMP, find_bin

FFMPEG = find_bin("ffmpeg")
FFPROBE = find_bin("ffprobe")
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".flv", ".wmv", ".webm", ".m4v", ".ts", ".mts", ".m2ts", ".3gp", ".mpg", ".mpeg"}


class Cancelled(Exception):
    pass


class FFError(Exception):
    pass


def is_video(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in VIDEO_EXT


def natural_key(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def fmt_time(sec: float, ms: bool = False) -> str:
    sec = max(0.0, float(sec or 0))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if ms:
        return f"{int(h):02d}:{int(m):02d}:{s:06.3f}" if h else f"{int(m):02d}:{s:05.2f}"
    return f"{int(h):d}:{int(m):02d}:{int(s):02d}" if h else f"{int(m):02d}:{int(s):02d}"


def parse_time(text) -> float:
    """'90' | '1:30' | '01:02:03.5' | '1m30s' → giây."""
    if isinstance(text, (int, float)):
        return float(text)
    t = str(text).strip().lower().replace(",", ".")
    if not t:
        raise ValueError("trống")
    m = re.fullmatch(r"(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:([\d.]+)s)?", t)
    if m and any(m.groups()) and not re.fullmatch(r"[\d.]+", t):
        h, mi, s = m.groups()
        return int(h or 0) * 3600 + int(mi or 0) * 60 + float(s or 0)
    parts = t.split(":")
    if len(parts) > 3:
        raise ValueError(text)
    val = 0.0
    for p in parts:
        val = val * 60 + float(p)
    return val


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def unique_path(path: str) -> str:
    if not os.path.exists(path):
        return path
    root, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(f"{root} ({i}){ext}"):
        i += 1
    return f"{root} ({i}){ext}"


def safe_name(s: str, maxlen: int = 60) -> str:
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", str(s or "")).strip(" .")
    s = re.sub(r"\s+", " ", s)
    return s[:maxlen].strip() or "video"


# ---------------------------------------------------------------- probe
_probe_cache: dict = {}


def probe(path: str) -> dict:
    st = os.stat(path)
    ck = (path, st.st_size, int(st.st_mtime))
    if ck in _probe_cache:
        return _probe_cache[ck]
    cmd = [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=NO_WINDOW)
        j = json.loads(out.stdout.decode("utf-8", "replace") or "{}")
    except Exception as e:  # noqa
        raise FFError(f"Không đọc được video: {os.path.basename(path)} ({e})")
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), None)
    a = next((s for s in j.get("streams", []) if s.get("codec_type") == "audio"), None)
    dur = float((j.get("format") or {}).get("duration") or (v or {}).get("duration") or 0)

    def _fps(r):
        try:
            n, d = (r or "0/1").split("/")
            return float(n) / float(d) if float(d) else 0.0
        except Exception:  # noqa
            return 0.0

    w, h = int((v or {}).get("width") or 0), int((v or {}).get("height") or 0)
    rot = 0
    for sd in (v or {}).get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    rot = int(((v or {}).get("tags") or {}).get("rotate", rot) or 0)
    if abs(rot) % 180 == 90:
        w, h = h, w
    info = {
        "path": path, "duration": dur, "size": st.st_size,
        "has_video": v is not None, "has_audio": a is not None,
        "width": w, "height": h, "fps": _fps((v or {}).get("avg_frame_rate")) or _fps((v or {}).get("r_frame_rate")),
        "vcodec": (v or {}).get("codec_name", ""), "pix_fmt": (v or {}).get("pix_fmt", ""),
        "acodec": (a or {}).get("codec_name", ""), "sample_rate": int((a or {}).get("sample_rate") or 0),
        "channels": int((a or {}).get("channels") or 0),
    }
    _probe_cache[ck] = info
    return info


# ---------------------------------------------------------------- xoá dấu vết file gốc
CLEAN_OUT_EXT = (".mp4", ".mov", ".m4v", ".mkv")
_bsf_ok: bool | None = None
_stem_cache: dict = {}


def _has_filter_units() -> bool:
    global _bsf_ok
    if _bsf_ok is None:
        try:
            r = subprocess.run([FFMPEG, "-hide_banner", "-bsfs"], capture_output=True, timeout=20, creationflags=NO_WINDOW)
            _bsf_ok = b"filter_units" in r.stdout
        except Exception:  # noqa
            _bsf_ok = False
    return _bsf_ok


def _first_input_vcodec(args: list) -> str:
    for i, a in enumerate(args[:-1]):
        if a != "-i":
            continue
        src = args[i + 1]
        if args[max(0, i - 6):i].count("concat") and src.lower().endswith(".txt"):
            try:
                with open(src, encoding="utf-8") as f:
                    m = re.match(r"file '(.*)'", f.readline().strip())
                src = m.group(1).replace("'\\''", "'") if m else ""
            except OSError:
                src = ""
        try:
            return probe(src).get("vcodec", "") if src and os.path.isfile(src) else ""
        except Exception:  # noqa
            return ""
    return ""


def _out_vcodec(args: list) -> str:
    """Codec hình của file ra: h264 | hevc | '' (không rõ)."""
    val = ""
    for i, a in enumerate(args[:-1]):
        if a in ("-c", "-codec", "-c:v", "-codec:v", "-vcodec", "-c:v:0"):
            val = args[i + 1]
    if val == "copy":
        val = _first_input_vcodec(args)
    val = val.lower()
    if "264" in val:
        return "h264"
    if "265" in val or "hevc" in val:
        return "hevc"
    return ""


def clean_args(args: list) -> list:
    """Tham số xoá sạch dấu vết file gốc: metadata (tiêu đề, tác giả, bình luận, GPS, ngày tạo, thiết bị…),
    chapter, tên phần mềm mã hoá, và các gói SEI nằm trong luồng hình (thông tin encoder/ứng dụng gốc).
    Ngày tạo được đặt lại thành thời điểm xuất."""
    now = time.strftime("%Y-%m-%dT%H:%M:%S.000000Z", time.gmtime())
    c = ["-map_metadata", "-1", "-map_chapters", "-1",
         "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact",
         "-metadata", f"creation_time={now}"]
    vc = _out_vcodec(args)
    ac = ""
    for i, a in enumerate(args[:-1]):
        if a in ("-c", "-codec", "-c:a", "-codec:a", "-acodec", "-c:a:0"):
            ac = args[i + 1]
    if ac == "copy" and "-an" not in args:
        # âm thanh chép nguyên giữ chữ ký encoder gốc trong luồng AAC → mã hoá lại (rất nhanh)
        c += ["-c:a", "aac", "-b:a", "192k"]
    if vc:  # tên bộ nén ghi trong file: dùng tên chuẩn chung thay cho "Lavc libx264"/tên app gốc
        c += ["-metadata:s:v:0", "encoder=" + ("AVC Coding" if vc == "h264" else "HEVC Coding")]
    if vc and _has_filter_units():
        c += ["-bsf:v", "filter_units=remove_types=6" if vc == "h264" else "filter_units=remove_types=39|40"]
    return c


def _with_clean(args: list) -> list:
    if not args or not str(args[-1]).lower().endswith(CLEAN_OUT_EXT) or not config.get("clean_meta", True):
        return args
    return args[:-1] + clean_args(args) + [args[-1]]


def out_stem(path: str, maxlen: int = 80) -> str:
    """Tên gốc cho file ra. Bật 'Đổi tên file đầu ra' → tên mới ngẫu nhiên (cố định cho cùng 1 video trong phiên)."""
    if not config.get("clean_names", False):
        return safe_name(os.path.splitext(os.path.basename(path))[0], maxlen)
    key = os.path.abspath(path)
    if key not in _stem_cache:
        import secrets
        _stem_cache[key] = "VP_" + time.strftime("%y%m%d") + "_" + secrets.token_hex(3).upper()
    return _stem_cache[key]


# ---------------------------------------------------------------- chạy ffmpeg
def run_ffmpeg(args: list, total: float = 0.0, progress=None, cancel: threading.Event | None = None,
               base: float = 0.0, span: float = 1.0) -> None:
    """Chạy ffmpeg, báo tiến độ (0..1) qua progress(base + span*tỉ lệ). Lỗi → FFError, huỷ → Cancelled."""
    cmd = [FFMPEG, "-hide_banner", "-y", "-nostdin", "-loglevel", "error", "-progress", "pipe:1", "-nostats"] + _with_clean(args)
    errf = tempfile.TemporaryFile(dir=TEMP)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, creationflags=NO_WINDOW)
    try:
        for raw in proc.stdout:
            if cancel is not None and cancel.is_set():
                proc.kill()
                raise Cancelled()
            line = raw.decode("utf-8", "replace").strip()
            if progress and total > 0 and line.startswith(("out_time_us=", "out_time_ms=")):
                try:
                    t = int(line.split("=", 1)[1]) / 1_000_000
                    progress(base + span * min(1.0, max(0.0, t / total)))
                except ValueError:
                    pass
        proc.wait()
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        if proc.returncode != 0:
            errf.seek(0)
            msg = errf.read().decode("utf-8", "replace").strip().splitlines()
            raise FFError("FFmpeg lỗi: " + (" | ".join(msg[-4:]) if msg else f"mã {proc.returncode}"))
        if progress:
            progress(base + span)
    finally:
        if proc.poll() is None:
            proc.kill()
        errf.close()


# ---------------------------------------------------------------- bộ mã hoá (CPU / GPU)
ENCODERS = {
    "cpu": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"],
    "nvenc": ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "21", "-b:v", "0"],
    "qsv": ["-c:v", "h264_qsv", "-preset", "faster", "-global_quality", "22"],
    "amf": ["-c:v", "h264_amf", "-quality", "speed", "-rc", "cqp", "-qp_i", "21", "-qp_p", "21"],
}
ENCODER_NAMES = {"auto": "Tự động (ưu tiên GPU)", "cpu": "CPU (x264)", "nvenc": "NVIDIA (NVENC)",
                 "qsv": "Intel (QuickSync)", "amf": "AMD (AMF)"}
_enc_ok: dict = {}


def _test_encoder(key: str) -> bool:
    if key in _enc_ok:
        return _enc_ok[key]
    if key == "cpu":
        _enc_ok[key] = True
        return True
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=1280x720:r=30:d=0.3",
           "-pix_fmt", "yuv420p"] + ENCODERS[key] + ["-f", "null", "-"]
    try:
        ok = subprocess.run(cmd, capture_output=True, timeout=25, creationflags=NO_WINDOW).returncode == 0
    except Exception:  # noqa
        ok = False
    _enc_ok[key] = ok
    return ok


def pick_encoder() -> str:
    pref = config.get("encoder", "auto")
    if pref in ENCODERS and pref != "cpu":
        return pref if _test_encoder(pref) else "cpu"
    if pref == "cpu":
        return "cpu"
    for k in ("nvenc", "qsv", "amf"):
        if _test_encoder(k):
            return k
    return "cpu"


def detect_gpus() -> list:
    return [k for k in ("nvenc", "qsv", "amf") if _test_encoder(k)]


AUDIO_ARGS = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]


# ---------------------------------------------------------------- chạy song song + chia GPU
# Card NVIDIA đời thường chỉ cho ~5–8 phiên mã hoá cùng lúc → giới hạn số phiên GPU, luồng dư chạy bằng CPU.
GPU_MAX_SESSIONS = 5
_gpu_slots = threading.BoundedSemaphore(GPU_MAX_SESSIONS)
_parallel = 1


def set_parallel(n: int):
    """Báo số tác vụ chạy cùng lúc để chia nhân CPU hợp lý cho từng ffmpeg."""
    global _parallel
    _parallel = max(1, int(n))


def _cpu_codec():
    args = list(ENCODERS["cpu"])
    if _parallel > 1:
        args += ["-threads", str(max(1, (os.cpu_count() or 4) // min(_parallel, os.cpu_count() or 4)))]
    return args


def encode_with(build, total, progress=None, cancel=None, base=0.0, span=1.0):
    """build(codec_args) → danh sách tham số ffmpeg. Ưu tiên GPU (nếu còn chỗ), lỗi GPU thì tự chạy lại bằng CPU."""
    enc = pick_encoder()
    use_gpu = enc != "cpu" and _gpu_slots.acquire(blocking=False)
    try:
        codec = list(ENCODERS[enc]) if use_gpu else _cpu_codec()
        try:
            run_ffmpeg(build(codec + ["-pix_fmt", "yuv420p"]), total, progress, cancel, base, span)
        except FFError:
            if not use_gpu:
                raise
            run_ffmpeg(build(_cpu_codec() + ["-pix_fmt", "yuv420p"]), total, progress, cancel, base, span)
    finally:
        if use_gpu:
            _gpu_slots.release()


def _encode(args_before_codec: list, out: str, total: float, progress, cancel, base, span, extra=None):
    """Mã hoá với GPU nếu có, lỗi GPU thì tự lùi về CPU."""
    tail = (extra or []) + ["-movflags", "+faststart", out]
    encode_with(lambda codec: args_before_codec + codec + AUDIO_ARGS + tail, total, progress, cancel, base, span)


def run_parallel(items, fn, threads, report=None, cancel=None, weights=None):
    """Chạy fn(item, progress_cb) cho từng item với tối đa `threads` luồng. Trả [(item, kết quả | Exception)]."""
    import concurrent.futures as cf
    items = list(items)
    if not items:
        return []
    threads = max(1, min(int(threads), len(items)))
    set_parallel(threads)
    w = weights or [1.0] * len(items)
    tot = sum(w) or 1.0
    prog = [0.0] * len(items)
    lock = threading.Lock()

    def mk(i):
        def cb(p):
            with lock:
                prog[i] = max(0.0, min(1.0, p))
                if report:
                    report(sum(pp * ww for pp, ww in zip(prog, w)) / tot)
        return cb

    def wrap(i):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        r = fn(items[i], mk(i))
        mk(i)(1.0)
        return r

    out = [None] * len(items)
    try:
        with cf.ThreadPoolExecutor(threads) as ex:
            futs = {ex.submit(wrap, i): i for i in range(len(items))}
            for f in cf.as_completed(futs):
                i = futs[f]
                try:
                    out[i] = (items[i], f.result())
                except Cancelled:
                    out[i] = (items[i], Cancelled())
                except Exception as e:  # noqa
                    out[i] = (items[i], e)
    finally:
        set_parallel(1)
    if cancel is not None and cancel.is_set():
        raise Cancelled()
    return out


# ---------------------------------------------------------------- GHÉP
def _compatible(infos: list) -> bool:
    a = infos[0]
    for b in infos[1:]:
        for k in ("vcodec", "width", "height", "pix_fmt", "has_audio", "acodec", "sample_rate", "channels"):
            if a[k] != b[k]:
                return False
        if a["fps"] and b["fps"] and abs(a["fps"] - b["fps"]) > 0.05:
            return False
    return a["vcodec"] in ("h264", "hevc", "mpeg4", "vp9", "av1")


def _concat_list(files: list) -> str:
    fd, p = tempfile.mkstemp(suffix=".txt", dir=TEMP)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for x in files:
            x = os.path.abspath(x).replace("\\", "/").replace("'", "'\\''")
            f.write(f"file '{x}'\n")
    return p


RES_PRESETS = {
    "first": "Theo video đầu tiên",
    "1080x1920": "1080×1920 (9:16 TikTok/Reels)",
    "1920x1080": "1920×1080 (16:9 YouTube)",
    "720x1280": "720×1280 (9:16 nhẹ)",
    "1280x720": "1280×720 (16:9 nhẹ)",
    "1080x1080": "1080×1080 (1:1)",
}


def merge(files: list, out: str, mode: str = "auto", resolution: str = "first", fit: str = "pad",
          progress=None, log=None, cancel=None) -> str:
    """Ghép nhiều video. mode: auto | copy | reencode. Trả đường dẫn file kết quả."""
    log = log or (lambda *_: None)
    if len(files) < 1:
        raise FFError("Chưa có video để ghép.")
    infos = [probe(f) for f in files]
    total = sum(i["duration"] for i in infos) or 1.0
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    can_copy = _compatible(infos) and resolution == "first"
    if mode == "copy" or (mode == "auto" and can_copy):
        if mode == "copy" and not can_copy:
            log("⚠️ Các video khác định dạng/độ phân giải – ghép siêu tốc có thể lỗi hình. Nên dùng 'Render lại'.")
        lst = _concat_list(files)
        try:
            log(f"⚡ Ghép siêu tốc (không render lại) {len(files)} video…")
            run_ffmpeg(["-f", "concat", "-safe", "0", "-i", lst, "-map", "0:v:0?", "-map", "0:a:0?", "-c", "copy",
                        "-movflags", "+faststart", out], total, progress, cancel)
            return out
        except FFError as e:
            if mode == "copy":
                raise
            log(f"Ghép siêu tốc không được ({e}). Chuyển sang render lại…")
        finally:
            _rm(lst)
    # --- render lại: chuẩn hoá từng video rồi nối
    if resolution != "first" and "x" in resolution:
        W, H = (int(x) for x in resolution.split("x"))
    else:
        W, H = infos[0]["width"] or 1280, infos[0]["height"] or 720
    W, H = W - W % 2, H - H % 2
    fps = infos[0]["fps"] or 30
    fps = 30 if fps > 61 or fps < 10 else round(fps, 3)
    enc = pick_encoder()
    log(f"🎞 Render lại về {W}×{H} @ {fps:g}fps – bộ mã hoá: {ENCODER_NAMES.get(enc, enc)}")
    tmpdir = tempfile.mkdtemp(prefix="merge_", dir=TEMP)
    parts, done = [], 0.0
    try:
        for i, (f, inf) in enumerate(zip(files, infos)):
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            log(f"  [{i + 1}/{len(files)}] {os.path.basename(f)}")
            p = os.path.join(tmpdir, f"p{i:04d}.mp4")
            vf = _fit_filter(W, H, fit) + f",fps={fps},format=yuv420p"
            args = ["-i", f]
            if not inf["has_audio"]:
                args += ["-f", "lavfi", "-t", f"{inf['duration']:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
                maps = ["-map", "0:v:0", "-map", "1:a:0"]
            else:
                maps = ["-map", "0:v:0", "-map", "0:a:0"]
            span = (inf["duration"] or 1) / total * 0.97
            _encode(args + maps + ["-vf", vf], p, inf["duration"], progress, cancel, done, span,
                    extra=["-video_track_timescale", "90000", "-shortest"])
            done += span
            parts.append(p)
        lst = _concat_list(parts)
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out],
                   total, progress, cancel, done, 1 - done)
        _rm(lst)
        return out
    finally:
        for p in parts:
            _rm(p)
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass


def _fit_filter(W: int, H: int, fit: str, tag: str = "") -> str:
    if fit == "crop":
        return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    if fit == "blur":
        return (f"split[a{tag}][b{tag}];[a{tag}]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,"
                f"crop={W // 4}:{H // 4},boxblur=luma_radius=12:luma_power=2,scale={W}:{H}[bg{tag}];"
                f"[b{tag}]scale={W}:{H}:force_original_aspect_ratio=decrease[fg{tag}];"
                f"[bg{tag}][fg{tag}]overlay=(W-w)/2:(H-h)/2,setsar=1")
    return f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1"


def _rm(p):
    try:
        os.remove(p)
    except OSError:
        pass


# ---------------------------------------------------------------- TÁCH
def split_bounds(path: str, mode: str, value) -> list:
    """Mốc cắt [0, c1, c2, …, thời lượng] theo cách tách đã chọn."""
    dur = probe(path)["duration"]
    if dur <= 0:
        raise FFError("Không xác định được thời lượng video.")
    if mode == "parts":
        n = max(2, int(value))
        cuts = [dur * i / n for i in range(1, n)]
    elif mode == "duration":
        step = float(value)
        if step <= 0.5:
            raise FFError("Thời lượng mỗi đoạn phải lớn hơn 0.5 giây.")
        cuts = [step * i for i in range(1, int(math.ceil(dur / step)))]
        if cuts and dur - cuts[-1] < 0.3:
            cuts.pop()
    else:
        cuts = sorted({float(x) for x in value if 0.2 < float(x) < dur - 0.2})
    if not cuts:
        raise FFError("Không có điểm cắt hợp lệ (video quá ngắn hoặc mốc vượt thời lượng).")
    return [0.0] + cuts + [dur]


def split(path: str, outdir: str, mode: str, value, accurate: bool = False,
          progress=None, log=None, cancel=None) -> list:
    """mode: parts (value = số đoạn) | duration (value = giây) | marks (value = list mốc giây)."""
    log = log or (lambda *_: None)
    inf = probe(path)
    dur = inf["duration"]
    if dur <= 0:
        raise FFError("Không xác định được thời lượng video.")
    if mode == "parts":
        n = max(2, int(value))
        cuts = [dur * i / n for i in range(1, n)]
    elif mode == "duration":
        step = float(value)
        if step <= 0.5:
            raise FFError("Thời lượng mỗi đoạn phải lớn hơn 0.5 giây.")
        cuts = [step * i for i in range(1, int(math.ceil(dur / step)))]
        if cuts and dur - cuts[-1] < 0.3:
            cuts.pop()
    else:
        cuts = sorted({float(x) for x in value if 0.2 < float(x) < dur - 0.2})
    if not cuts:
        raise FFError("Không có điểm cắt hợp lệ (video quá ngắn hoặc mốc vượt thời lượng).")
    os.makedirs(outdir, exist_ok=True)
    stem = out_stem(path, 80)
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".mp4", ".mkv", ".mov", ".ts", ".webm") or accurate:
        ext = ".mp4"
    bounds = [0.0] + cuts + [dur]
    n = len(bounds) - 1
    log(f"✂️ {os.path.basename(path)} → {n} đoạn ({'cắt chính xác, render lại' if accurate else 'siêu tốc, giữ nguyên chất lượng'})")
    outs = []
    for i in range(n):
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        s0, e0 = bounds[i], bounds[i + 1]
        out = unique_path(os.path.join(outdir, f"{stem}_part{i + 1:02d}{ext}"))
        args = (["-ss", f"{s0:.3f}"] if s0 > 0 else []) + ["-i", path, "-t", f"{e0 - s0:.3f}",
                                                             "-map", "0:v:0?", "-map", "0:a:0?"]
        base, span = s0 / dur, (e0 - s0) / dur
        if accurate:
            encode_with(lambda codec, a=args, o=out: a + codec + AUDIO_ARGS + ["-movflags", "+faststart", o],
                        e0 - s0, progress, cancel, base, span)
        else:
            extra = ["-movflags", "+faststart"] if ext in (".mp4", ".mov") else []
            run_ffmpeg(args + ["-c", "copy", "-avoid_negative_ts", "make_zero"] + extra + [out],
                       e0 - s0, progress, cancel, base, span)
        outs.append(out)
    return outs


# ---------------------------------------------------------------- CẮT HIGHLIGHT
FRAME_MODES = {"keep": "Giữ nguyên khung hình", "blur916": "9:16 nền mờ (TikTok/Reels)", "crop916": "9:16 cắt giữa"}


def cut_segments(path: str, segments: list, out: str, frame: str = "keep", fade_out: bool = False,
                 progress=None, cancel=None) -> str:
    """Cắt chính xác các đoạn [(start, end), …] của 1 video rồi nối thành 1 clip."""
    inf = probe(path)
    segs = [(max(0.0, float(s)), min(float(e), inf["duration"] or float(e))) for s, e in segments]
    segs = [(s, e) for s, e in segs if e - s >= 0.3]
    if not segs:
        raise FFError("Đoạn highlight không hợp lệ.")
    total = sum(e - s for s, e in segs)
    W0, H0 = inf["width"] or 1280, inf["height"] or 720

    def vf_for(i):
        if frame == "blur916":
            return _fit_filter(1080, 1920, "blur", str(i))
        if frame == "crop916":
            return _fit_filter(1080, 1920, "crop")
        return f"scale={W0 - W0 % 2}:{H0 - H0 % 2},setsar=1"
    fps = inf["fps"] or 30
    fps = 30 if fps > 61 or fps < 10 else round(fps, 3)
    args, fc, cat = [], [], ""
    for i, (s, e) in enumerate(segs):
        args += ["-ss", f"{s:.3f}", "-t", f"{e - s:.3f}", "-i", path]
    n = len(segs)
    for i, (s, e) in enumerate(segs):
        fc.append(f"[{i}:v:0]{vf_for(i)},fps={fps},format=yuv420p[v{i}]")
        if inf["has_audio"]:
            fc.append(f"[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]")
        else:
            fc.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{e - s:.3f}[a{i}]")
        cat += f"[v{i}][a{i}]"
    fc.append(f"{cat}concat=n={n}:v=1:a=1[vc][ac]")
    if fade_out and total > 2:
        fc.append(f"[ac]afade=t=out:st={total - 0.6:.3f}:d=0.6[ao]")
        amap = "[ao]"
    else:
        amap = "[ac]"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    _encode(args + ["-filter_complex", ";".join(fc), "-map", "[vc]", "-map", amap], out, total, progress, cancel, 0, 1)
    return out


# ---------------------------------------------------------------- bản nháp cho AI
def make_proxy(path: str, out: str, height: int = 360, fps: int = 2, progress=None, cancel=None) -> str:
    """Video nhẹ (360p, ít khung hình) để gửi AI phân tích nhanh."""
    inf = probe(path)
    args = ["-i", path, "-map", "0:v:0", "-map", "0:a:0?", "-vf", f"scale=-2:{height},fps={fps}",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "34", "-c:a", "aac", "-b:a", "48k", "-ac", "1",
            "-movflags", "+faststart", out]
    run_ffmpeg(args, inf["duration"], progress, cancel)
    return out


def extract_audio(path: str, out: str, start: float = 0, dur: float | None = None, cancel=None) -> str:
    args = ["-ss", f"{start:.3f}"] if start else []
    args += ["-i", path]
    if dur:
        args += ["-t", f"{dur:.3f}"]
    args += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "libmp3lame", "-b:a", "32k", out]
    run_ffmpeg(args, dur or probe(path)["duration"], None, cancel)
    return out


def extract_frames(path: str, times: list, width: int = 512, cancel=None) -> list:
    """Chụp ảnh JPEG tại các mốc thời gian → [(giây, bytes)]."""
    res = []
    for t in times:
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
               "-vf", f"scale={width}:-2", "-q:v", "5", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=NO_WINDOW)
            if r.returncode == 0 and r.stdout:
                res.append((t, r.stdout))
        except subprocess.TimeoutExpired:
            pass
    return res


def ffmpeg_ok() -> bool:
    try:
        return subprocess.run([FFMPEG, "-version"], capture_output=True, timeout=15,
                              creationflags=NO_WINDOW).returncode == 0
    except Exception:  # noqa
        return False


def cleanup_temp(max_age_h: float = 12):
    now = time.time()
    for root, dirs, files in os.walk(TEMP, topdown=False):
        for f in files:
            p = os.path.join(root, f)
            try:
                if now - os.path.getmtime(p) > max_age_h * 3600:
                    os.remove(p)
            except OSError:
                pass
        for d in dirs:
            try:
                os.rmdir(os.path.join(root, d))
            except OSError:
                pass
