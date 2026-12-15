"""Biến đổi video hàng loạt: ảnh chìm, logo chạy, lật / xoay / co kéo / nghiêng, khung + tỉ lệ, nhạc nền."""
from __future__ import annotations

import math
import os
import random
import zlib

from . import media
from .media import AUDIO_ARGS, FFError, encode_with, probe

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
AUDIO_EXT = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus", ".wma"}

ASPECTS = {
    "auto": ("Tự động theo video", None),
    "9:16": ("9:16 – TikTok / Reels / Shorts", (1080, 1920)),
    "16:9": ("16:9 – YouTube", (1920, 1080)),
    "1:1": ("1:1 – Vuông", (1080, 1080)),
    "4:5": ("4:5 – Facebook / Instagram", (1080, 1350)),
    "3:4": ("3:4 – Dọc", (1080, 1440)),
    "4:3": ("4:3 – Ngang", (1440, 1080)),
}
FITS = {"auto": "Tự động", "blur": "Nền mờ", "black": "Viền đen", "crop": "Cắt đầy khung"}

# Mặc định đã cân chỉnh sẵn (người dùng có thể đổi trong giao diện)
DEFAULTS = {
    "overlay_on": False, "overlay_img": "", "overlay_opacity": 3,          # ảnh chìm phủ toàn khung, 3%
    "logo_on": False, "logo_img": "", "logo_size": 12, "logo_opacity": 85,  # logo rộng 12% khung, 85%
    "logo_speed": 10,                                                         # 10% bề ngang khung mỗi giây
    "hflip": False, "vflip": False, "rotate": 0.0, "stretch_x": 100, "stretch_y": 100,
    "skew_x": 0.0, "skew_y": 0.0, "zoom_fill": True,
    "aspect": "auto", "fit": "auto", "frame_on": False, "frame_img": "", "video_scale": 100,
    "music_on": False, "music_files": [], "music_random": True,
    "music_volume": 15, "orig_volume": 100, "music_fade": True,             # nhạc nền 15% – nghe rõ, không lấn tiếng nói
    "suffix": "_vp",
}


def _even(x: float) -> int:
    x = int(round(x))
    return max(2, x - x % 2)


def canvas_size(info: dict, aspect: str):
    W, H = info["width"] or 1280, info["height"] or 720
    if aspect in ASPECTS and ASPECTS[aspect][1]:
        return ASPECTS[aspect][1]
    return _even(W), _even(H)


def _cover_zoom(W, H, rot_deg, shx, shy):
    """Hệ số phóng to tối thiểu để xoay / nghiêng không lộ góc đen."""
    a = math.radians(abs(rot_deg))
    z = 1.0
    if a > 1e-4:
        r = max(W / H, H / W)
        z = max(z, math.cos(a) + math.sin(a) * r)
    if shx or shy:
        z *= 1 + abs(shx) * H / W + abs(shy) * W / H
    return z


def pick_music(fx: dict, path: str, index: int):
    files = [f for f in fx.get("music_files") or [] if os.path.isfile(f)]
    if not fx.get("music_on") or not files:
        return None
    if fx.get("music_random", True) and len(files) > 1:
        return random.Random(zlib.crc32(path.encode("utf-8")) + index).choice(files)
    return files[index % len(files)]


def build(path: str, fx: dict, music: str | None = None, for_preview: bool = False,
          start: float | None = None, length: float | None = None):
    """Trả (inputs, filter_complex, map_args, duration, (CW, CH)). start/length: chỉ lấy 1 đoạn của video."""
    info = probe(path)
    dur = info["duration"] or 1.0
    W0, H0 = _even(info["width"] or 1280), _even(info["height"] or 720)
    CW, CH = canvas_size(info, fx.get("aspect", "auto"))
    inputs = ["-i", path]
    if start is not None or length is not None:
        s0 = max(0.0, float(start or 0))
        ln = float(length) if length else max(0.1, dur - s0)
        ln = max(0.1, min(ln, dur - s0)) if dur > s0 else ln
        inputs = (["-ss", f"{s0:.3f}"] if s0 > 0 else []) + ["-t", f"{ln:.3f}", "-i", path]
        dur = ln
    n_in = 1
    fc = []

    # ------------------------------------------------ biến hình trên video gốc
    chain = [f"scale={W0}:{H0}", "setsar=1"]
    sx, sy = float(fx.get("stretch_x", 100)) / 100, float(fx.get("stretch_y", 100)) / 100
    if abs(sx - 1) > 1e-3 or abs(sy - 1) > 1e-3:
        chain.append(f"scale={_even(W0 * sx)}:{_even(H0 * sy)}")
        chain.append(f"crop='min(iw,{W0})':'min(ih,{H0})'")
        chain.append(f"pad={W0}:{H0}:(ow-iw)/2:(oh-ih)/2:black")
    shx = math.tan(math.radians(float(fx.get("skew_x", 0) or 0)))
    shy = math.tan(math.radians(float(fx.get("skew_y", 0) or 0)))
    if abs(shx) > 1e-4 or abs(shy) > 1e-4:
        chain.append(f"shear=shx={shx:.4f}:shy={shy:.4f}:fillcolor=black:interp=bilinear")
    rot = float(fx.get("rotate", 0) or 0)
    if abs(rot) > 1e-3:
        if abs(rot) in (90, 270, 180):
            chain.append({90: "transpose=1", 270: "transpose=2", 180: "transpose=1,transpose=1"}[int(abs(rot))]
                         if rot > 0 else {90: "transpose=2", 270: "transpose=1", 180: "transpose=2,transpose=2"}[int(abs(rot))])
            if abs(rot) != 180:
                W0, H0 = H0, W0
                if fx.get("aspect", "auto") == "auto":
                    CW, CH = W0, H0
        else:
            chain.append(f"rotate={math.radians(rot):.5f}:ow=iw:oh=ih:fillcolor=black:bilinear=1")
    if fx.get("zoom_fill", True):
        z = _cover_zoom(W0, H0, rot if abs(rot) not in (90, 180, 270) else 0, shx, shy)
        if z > 1.001:
            chain.append(f"scale={_even(W0 * z)}:{_even(H0 * z)},crop={W0}:{H0}")
    if fx.get("hflip"):
        chain.append("hflip")
    if fx.get("vflip"):
        chain.append("vflip")
    fc.append("[0:v:0]" + ",".join(chain) + "[tv]")

    # ------------------------------------------------ đặt vào khung (tỉ lệ đầu ra)
    k = max(10, min(100, int(fx.get("video_scale", 100)))) / 100
    vw, vh = _even(CW * k), _even(CH * k)
    fit = fx.get("fit", "auto")
    if fit == "auto":
        fit = "crop" if (fx.get("aspect", "auto") == "auto" or abs(CW / CH - W0 / H0) < 0.02) else "blur"
    need_bg = fit in ("blur", "black") or k < 0.999
    if fit == "crop":
        fg = f"scale={vw}:{vh}:force_original_aspect_ratio=increase,crop={vw}:{vh}"
    else:
        fg = f"scale={vw}:{vh}:force_original_aspect_ratio=decrease"
    if need_bg:
        if fit == "black":
            fc.append(f"[tv]{fg},setsar=1[fg]")
            fc.append(f"color=c=black:s={CW}x{CH}:d={dur + 1:.2f}[bg]")
        else:
            fc.append("[tv]split[tva][tvb]")
            fc.append(f"[tva]scale={CW // 4}:{CH // 4}:force_original_aspect_ratio=increase,crop={CW // 4}:{CH // 4},"
                      f"boxblur=luma_radius=10:luma_power=2,scale={CW}:{CH},setsar=1[bg]")
            fc.append(f"[tvb]{fg},setsar=1[fg]")
        fc.append("[bg][fg]overlay=(W-w)/2:(H-h)/2:shortest=1[cv]")
    else:
        fc.append(f"[tv]{fg},setsar=1[cv]")
    cur = "cv"

    def add_image(img):
        nonlocal n_in
        inputs.extend(["-loop", "1", "-t", f"{dur + 0.5:.2f}", "-i", img])
        n_in += 1
        return n_in - 1

    # ------------------------------------------------ ảnh khung (PNG trong suốt)
    if fx.get("frame_on") and os.path.isfile(fx.get("frame_img", "")):
        i = add_image(fx["frame_img"])
        fc.append(f"[{i}:v]scale={CW}:{CH},format=rgba[frm]")
        fc.append(f"[{cur}][frm]overlay=0:0:shortest=1[c1]")
        cur = "c1"

    # ------------------------------------------------ ảnh chìm phủ toàn khung
    if fx.get("overlay_on") and os.path.isfile(fx.get("overlay_img", "")):
        op = max(0, min(100, float(fx.get("overlay_opacity", 3)))) / 100
        if op > 0:
            i = add_image(fx["overlay_img"])
            fc.append(f"[{i}:v]scale={CW}:{CH}:force_original_aspect_ratio=increase,crop={CW}:{CH},"
                      f"format=rgba,colorchannelmixer=aa={op:.3f}[ovl]")
            fc.append(f"[{cur}][ovl]overlay=0:0:shortest=1[c2]")
            cur = "c2"

    # ------------------------------------------------ logo chạy quanh màn hình (nảy như logo DVD)
    if fx.get("logo_on") and os.path.isfile(fx.get("logo_img", "")):
        lw = _even(CW * max(2, min(60, float(fx.get("logo_size", 12)))) / 100)
        op = max(0, min(100, float(fx.get("logo_opacity", 85)))) / 100
        sp = max(0.5, float(fx.get("logo_speed", 10)))
        vx = CW * sp / 100
        vy = vx * 0.77  # khác vận tốc ngang để logo đi khắp màn hình, không lặp đường cũ
        ph = (zlib.crc32(path.encode("utf-8")) % 1000) / 1000  # mỗi video xuất phát ở vị trí khác nhau
        i = add_image(fx["logo_img"])
        fc.append(f"[{i}:v]scale={lw}:-2,format=rgba,colorchannelmixer=aa={op:.3f}[lg]")
        fc.append(f"[{cur}][lg]overlay=x='abs(mod(t*{vx:.2f}+{ph:.3f}*2*(W-w),2*(W-w))-(W-w))'"
                  f":y='abs(mod(t*{vy:.2f}+{1 - ph:.3f}*2*(H-h),2*(H-h))-(H-h))':shortest=1[c3]")
        cur = "c3"

    fc.append(f"[{cur}]format=yuv420p[vout]")
    maps = ["-map", "[vout]"]
    if for_preview:
        return inputs, ";".join(fc), maps, dur, (CW, CH)

    # ------------------------------------------------ âm thanh
    ov = max(0, float(fx.get("orig_volume", 100))) / 100
    if music:
        mv = max(0, float(fx.get("music_volume", 15))) / 100
        if not info["has_audio"]:
            mv = max(mv, 0.8)  # video không có tiếng → nhạc là âm thanh chính
        inputs.extend(["-stream_loop", "-1", "-i", music])  # lặp lại nếu nhạc ngắn hơn video
        n_in += 1
        m = n_in - 1
        mchain = f"[{m}:a:0]atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={mv:.3f}"
        if fx.get("music_fade", True) and dur > 4:
            mchain += f",afade=t=in:st=0:d=1,afade=t=out:st={dur - 1.5:.3f}:d=1.5"
        fc.append(mchain + "[mus]")
        if info["has_audio"]:
            fc.append(f"[0:a:0]aresample=48000,aformat=channel_layouts=stereo,volume={ov:.3f}[orig]")
            fc.append("[orig][mus]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]")
        else:
            fc.append("[mus]anull[aout]")
        maps += ["-map", "[aout]"]
    elif info["has_audio"]:
        if abs(ov - 1) > 1e-3:
            fc.append(f"[0:a:0]volume={ov:.3f}[aout]")
            maps += ["-map", "[aout]"]
        else:
            maps += ["-map", "0:a:0"]
    return inputs, ";".join(fc), maps, dur, (CW, CH)


def process(path: str, out: str, fx: dict, music: str | None = None, progress=None, cancel=None,
            start: float | None = None, length: float | None = None) -> str:
    inputs, fc, maps, dur, _ = build(path, fx, music, start=start, length=length)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    encode_with(lambda codec: inputs + ["-filter_complex", fc] + maps + codec + AUDIO_ARGS +
                ["-t", f"{dur:.3f}", "-movflags", "+faststart", out], dur, progress, cancel)
    return out


def preview(path: str, fx: dict, out_jpg: str, at: float | None = None) -> str:
    """Ảnh xem trước 1 khung hình với toàn bộ hiệu ứng."""
    inputs, fc, maps, dur, _ = build(path, fx, None, for_preview=True)
    t = at if at is not None else min(3.0, dur * 0.3)
    # tua tới đúng giây t (đặt -ss sau -i của video để logo chạy đúng vị trí)
    args = inputs[:2] + inputs[2:] + ["-filter_complex", fc] + maps + ["-ss", f"{t:.2f}", "-frames:v", "1", "-q:v", "3", out_jpg]
    media.run_ffmpeg(args, 0)
    if not os.path.isfile(out_jpg):
        raise FFError("Không tạo được ảnh xem trước.")
    return out_jpg


# ---------------------------------------------------------------- dùng chung cho Ghép / Tách / AI Highlight
def is_active(fx: dict) -> bool:
    """Có hiệu ứng nào thật sự làm thay đổi video không."""
    return bool(
        (fx.get("overlay_on") and fx.get("overlay_img")) or (fx.get("logo_on") and fx.get("logo_img"))
        or (fx.get("frame_on") and fx.get("frame_img")) or (fx.get("music_on") and fx.get("music_files"))
        or fx.get("hflip") or fx.get("vflip") or abs(float(fx.get("rotate", 0) or 0)) > 1e-3
        or abs(float(fx.get("stretch_x", 100)) - 100) > 0.01 or abs(float(fx.get("stretch_y", 100)) - 100) > 0.01
        or abs(float(fx.get("skew_x", 0) or 0)) > 1e-3 or abs(float(fx.get("skew_y", 0) or 0)) > 1e-3
        or fx.get("aspect", "auto") != "auto" or float(fx.get("video_scale", 100)) < 99.9
        or abs(float(fx.get("orig_volume", 100)) - 100) > 0.01)


def summary(fx: dict) -> str:
    parts = []
    if fx.get("overlay_on") and fx.get("overlay_img"):
        parts.append(f"ảnh chìm {fx.get('overlay_opacity', 3):g}%")
    if fx.get("logo_on") and fx.get("logo_img"):
        parts.append("logo chạy")
    if fx.get("hflip") or fx.get("vflip"):
        parts.append("lật")
    if abs(float(fx.get("rotate", 0) or 0)) > 1e-3:
        parts.append(f"xoay {fx.get('rotate'):g}°")
    if abs(float(fx.get("stretch_x", 100)) - 100) > 0.01 or abs(float(fx.get("stretch_y", 100)) - 100) > 0.01:
        parts.append("co kéo")
    if abs(float(fx.get("skew_x", 0) or 0)) > 1e-3 or abs(float(fx.get("skew_y", 0) or 0)) > 1e-3:
        parts.append("nghiêng")
    if fx.get("aspect", "auto") != "auto":
        parts.append(f"khung {fx.get('aspect')}")
    if fx.get("frame_on") and fx.get("frame_img"):
        parts.append("ảnh khung")
    if fx.get("music_on") and fx.get("music_files"):
        parts.append(f"nhạc nền {fx.get('music_volume', 15):g}%")
    return ", ".join(parts) if parts else "chưa bật hiệu ứng nào"


def check(fx: dict) -> str | None:
    if fx.get("overlay_on") and not os.path.isfile(fx.get("overlay_img", "")):
        return "Chưa chọn ảnh chìm (hoặc file không còn)."
    if fx.get("logo_on") and not os.path.isfile(fx.get("logo_img", "")):
        return "Chưa chọn logo (hoặc file không còn)."
    if fx.get("frame_on") and not os.path.isfile(fx.get("frame_img", "")):
        return "Chưa chọn ảnh khung (hoặc file không còn)."
    if fx.get("music_on") and not any(os.path.isfile(f) for f in fx.get("music_files") or []):
        return "Đã bật nhạc nền nhưng chưa thêm bài nhạc nào."
    return None


def current() -> dict:
    """Thiết lập hiệu ứng đang lưu (trang Biến đổi video)."""
    from . import config
    fx = dict(DEFAULTS)
    fx.update(config.get("fx") or {})
    return fx


def finish(tmp: str, out: str, fx: dict, index: int = 0, progress=None, cancel=None) -> str:
    """Áp hiệu ứng lên file tạm `tmp` → `out`, rồi xoá file tạm."""
    try:
        process(tmp, out, fx, pick_music(fx, out, index), progress=progress, cancel=cancel)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
        try:
            os.rmdir(os.path.dirname(tmp))  # xoá thư mục tạm nếu đã trống
        except OSError:
            pass
    return out


TMP_DIR = ".vidplus_tmp"


def tmp_name(out: str) -> str:
    """File tạm (chưa có hiệu ứng) nằm trong thư mục ẩn cạnh file kết quả – không lẫn với kết quả."""
    d = os.path.join(os.path.dirname(out) or ".", TMP_DIR)
    if not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
        if os.name == "nt":
            try:
                import subprocess
                from .paths import NO_WINDOW
                subprocess.run(["attrib", "+h", d], capture_output=True, timeout=10, creationflags=NO_WINDOW)
            except Exception:  # noqa
                pass
    root = os.path.splitext(os.path.basename(out))[0]
    return os.path.join(d, root + ".tmp.mp4")
