"""AI phân tích video tìm đoạn highlight – Gemini (xem trực tiếp video) hoặc GPT (phụ đề + khung hình)."""
from __future__ import annotations

import base64
import concurrent.futures as cf
import json
import os
import re
import tempfile
import time

import requests

from . import config, media
from .paths import TEMP

GEMINI_BASE = "https://generativelanguage.googleapis.com"
GEMINI_MODELS = ["gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash",
                 "gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro"]
OPENAI_MODELS = ["gpt-5.6-terra", "gpt-5.6-sol", "gpt-5.6-luna", "gpt-5.5", "gpt-5-mini", "gpt-4.1-mini"]
TRANSCRIBE_MODELS = ["whisper-1", "gpt-transcribe", "gpt-4o-mini-transcribe", "gpt-4o-transcribe", "none"]
UA = {"User-Agent": "VidPlus/1.0"}


class AIError(Exception):
    pass


ENDINGS = {
    "curiosity": "Gây tò mò (dừng ngay trước cao trào)",
    "complete": "Xem trọn (có đủ kết quả)",
}


# ====================================================================== PROMPT
def build_prompt(duration: float, target: int, count: int, ending: str, lang: str, note: str = "",
                 transcript: str = "") -> str:
    target = int(target)
    lo, hi = max(3, int(target * 0.85)), int(target * 1.15) + 1
    if ending == "curiosity":
        end_rule = (
            "KIỂU KẾT THÚC: GÂY TÒ MÒ (cliffhanger).\n"
            "- Mỗi clip phải DỪNG NGAY TRƯỚC khoảnh khắc được giải đáp: trước khi lộ kết quả, trước cú twist, trước câu trả lời, "
            "trước khi mở hộp/nếm thử/thấy thành phẩm, hoặc ngay giữa cao trào – đúng lúc người xem tò mò, hồi hộp nhất.\n"
            "- TUYỆT ĐỐI KHÔNG đưa phần giải đáp/kết quả vào clip. Người xem xem xong phải muốn xem tiếp phần sau.\n"
            "- Điểm kết thúc nên là một câu hỏi bỏ ngỏ, một câu nói dang dở gây hồi hộp, hoặc khoảnh khắc ngay trước hành động quyết định.")
    else:
        end_rule = (
            "KIỂU KẾT THÚC: XEM TRỌN.\n"
            "- Mỗi clip là một câu chuyện trọn vẹn: mở đầu (hook) → diễn biến/cao trào → kết quả/cú chốt.\n"
            "- PHẢI bao gồm phần giải đáp/kết quả/punchline, người xem xem xong thấy thoả mãn.\n"
            "- Kết thúc ở điểm ngắt tự nhiên: hết câu nói, hết hành động, có thể kèm 0.5 giây phản ứng. Không cắt giữa câu.")
    extra = f"\nYÊU CẦU RIÊNG CỦA NGƯỜI DÙNG: {note.strip()}\n" if note and note.strip() else ""
    tx = ("\nPHỤ ĐỀ (định dạng [bắt đầu-kết thúc] nội dung):\n" + transcript) if transcript else ""
    src = ("Bạn được xem trực tiếp video (hình ảnh + âm thanh)." if not transcript else
           "Bạn được cung cấp PHỤ ĐỀ có mốc thời gian và các KHUNG HÌNH chụp tại các mốc thời gian của video.")
    return f"""Bạn là biên tập viên video ngắn (TikTok, Reels, Shorts) chuyên cắt highlight viral.
{src}
Video dài {duration:.1f} giây ({media.fmt_time(duration)}).

NHIỆM VỤ: Tìm {count} đoạn highlight HẤP DẪN NHẤT để đăng video ngắn.
- Tổng thời lượng mỗi highlight ≈ {target} giây (chấp nhận từ {lo} đến {hi} giây).
- 1–3 giây đầu phải có HOOK mạnh: câu nói gây chú ý, hành động bất ngờ, cảm xúc mạnh, hình ảnh ấn tượng. Không mở đầu bằng đoạn chào hỏi, giới thiệu dài dòng hay màn hình đen.
- Mỗi highlight gồm 1 đến 4 đoạn cắt (segments) theo đúng thứ tự thời gian, có thể bỏ bớt đoạn thừa/nhạt ở giữa nhưng nội dung vẫn liền mạch, dễ hiểu.
- Mỗi đoạn cắt dài ít nhất 2 giây. Không cắt giữa từ.
- Các highlight khác nhau không trùng nội dung với nhau. Sắp xếp theo điểm hấp dẫn giảm dần.
- Nếu video ngắn hơn thời lượng yêu cầu, chọn phần hay nhất có thể.

{end_rule}
{extra}
Mốc thời gian (start, end) tính bằng GIÂY (số thực, ví dụ 83.5), tính từ đầu video, nằm trong khoảng 0 – {duration:.1f}.
Viết title, hook, caption, reason bằng {lang}. Caption là mô tả ngắn để đăng TikTok kèm 3-5 hashtag.

CHỈ trả về JSON đúng mẫu sau, không thêm chữ nào khác:
{{"video_summary": "tóm tắt nội dung video trong 1-2 câu",
  "highlights": [
    {{"title": "tiêu đề ngắn gọn, giật tít",
      "hook": "câu/khoảnh khắc mở đầu thu hút",
      "caption": "caption đăng TikTok #hashtag",
      "reason": "vì sao đoạn này hấp dẫn và vì sao kết thúc ở đây",
      "score": 90,
      "segments": [{{"start": 12.5, "end": 40.0}}]}}
  ]}}
{tx}"""


# ====================================================================== tiện ích
def _parse_json(text: str) -> dict:
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try:
        return json.loads(t)
    except Exception:  # noqa
        a, b = t.find("{"), t.rfind("}")
        if a >= 0 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except Exception:  # noqa
                pass
    raise AIError("AI trả về dữ liệu không đúng định dạng JSON. Hãy thử lại hoặc đổi model.")


def _ts(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return media.parse_time(str(v).strip().rstrip("s"))
    except Exception:  # noqa
        return None


def _err_text(r: requests.Response) -> str:
    try:
        j = r.json()
        e = j.get("error", j)
        msg = e.get("message") if isinstance(e, dict) else str(e)
    except Exception:  # noqa
        msg = r.text[:300]
    hint = ""
    if r.status_code in (401, 403):
        hint = " → API key sai, hết hạn hoặc chưa bật quyền."
    elif r.status_code == 429:
        hint = " → Hết hạn mức/quá nhiều yêu cầu. Đợi một lúc hoặc nạp thêm tiền/đổi key."
    elif r.status_code == 404:
        hint = " → Model không tồn tại. Vào Cài đặt bấm 'Tải danh sách model' để chọn model đúng."
    return f"HTTP {r.status_code}: {msg}{hint}"


def _check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise media.Cancelled()


class _ProgressFile:
    def __init__(self, path, cb=None, cancel=None):
        self.f = open(path, "rb")
        self.size = os.path.getsize(path)
        self.read_n = 0
        self.cb, self.cancel = cb, cancel

    def __len__(self):
        return self.size

    def read(self, n=-1):
        _check_cancel(self.cancel)
        b = self.f.read(n if n and n > 0 else 1024 * 1024)
        self.read_n += len(b)
        if self.cb and self.size:
            self.cb(self.read_n / self.size)
        return b

    def close(self):
        self.f.close()


# ====================================================================== GEMINI
def _gkey(key=None):
    key = (key or config.get("gemini_key") or "").strip()
    if not key:
        raise AIError("Chưa nhập Gemini API key. Vào Cài đặt → AI để nhập (lấy miễn phí tại aistudio.google.com).")
    return key


def gemini_list_models(key=None) -> list:
    r = requests.get(f"{GEMINI_BASE}/v1beta/models", params={"pageSize": 200},
                     headers={"x-goog-api-key": _gkey(key), **UA}, timeout=30)
    if r.status_code != 200:
        raise AIError(_err_text(r))
    out = []
    for m in r.json().get("models", []):
        name = m.get("name", "").split("/")[-1]
        if "generateContent" in (m.get("supportedGenerationMethods") or []) and name.startswith("gemini") \
                and not any(x in name for x in ("image", "tts", "embedding", "live", "audio", "robotics", "computer")):
            out.append(name)
    return sorted(set(out), key=lambda n: (not n.startswith("gemini-3"), n), reverse=False)


def gemini_test(key=None, model=None) -> str:
    model = model or config.get("gemini_model")
    r = requests.post(f"{GEMINI_BASE}/v1beta/models/{model}:generateContent",
                      headers={"x-goog-api-key": _gkey(key), "Content-Type": "application/json", **UA},
                      json={"contents": [{"role": "user", "parts": [{"text": "Trả lời đúng 1 từ: OK"}]}]}, timeout=60)
    if r.status_code != 200:
        raise AIError(_err_text(r))
    return f"Kết nối Gemini OK – model {model}"


def _gemini_upload(path, key, log, progress, cancel) -> dict:
    size = os.path.getsize(path)
    h = {"x-goog-api-key": key, "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
         "X-Goog-Upload-Header-Content-Length": str(size), "X-Goog-Upload-Header-Content-Type": "video/mp4",
         "Content-Type": "application/json", **UA}
    r = requests.post(f"{GEMINI_BASE}/upload/v1beta/files", headers=h,
                      json={"file": {"display_name": "vidplus_" + str(int(time.time()))}}, timeout=60)
    if r.status_code != 200:
        raise AIError("Không tạo được phiên tải lên Gemini – " + _err_text(r))
    url = r.headers.get("x-goog-upload-url") or r.headers.get("X-Goog-Upload-URL")
    if not url:
        raise AIError("Gemini không trả về link tải lên.")
    log(f"⬆️ Đang gửi video lên Gemini ({media.human_size(size)})…")
    pf = _ProgressFile(path, progress, cancel)
    try:
        r = requests.post(url, data=pf, timeout=(30, 1800),
                          headers={"Content-Length": str(size), "X-Goog-Upload-Offset": "0",
                                   "X-Goog-Upload-Command": "upload, finalize", **UA})
    finally:
        pf.close()
    if r.status_code != 200:
        raise AIError("Tải video lên Gemini lỗi – " + _err_text(r))
    f = r.json().get("file", {})
    name = f.get("name")
    log("⏳ Gemini đang xử lý video…")
    t0 = time.time()
    while f.get("state") == "PROCESSING":
        _check_cancel(cancel)
        if time.time() - t0 > 900:
            raise AIError("Gemini xử lý video quá lâu (15 phút). Hãy thử video ngắn hơn.")
        time.sleep(3)
        r = requests.get(f"{GEMINI_BASE}/v1beta/{name}", headers={"x-goog-api-key": key, **UA}, timeout=30)
        if r.status_code == 200:
            f = r.json()
    if f.get("state") == "FAILED":
        raise AIError("Gemini không xử lý được video này.")
    return f


def _gemini_delete(name, key):
    try:
        requests.delete(f"{GEMINI_BASE}/v1beta/{name}", headers={"x-goog-api-key": key, **UA}, timeout=20)
    except Exception:  # noqa
        pass


def analyze_gemini(path, target, count, ending, lang, note, log, progress, cancel) -> dict:
    key = _gkey()
    model = config.get("gemini_model") or GEMINI_MODELS[0]
    inf = media.probe(path)
    dur = inf["duration"]
    proxy = os.path.join(TEMP, f"proxy_{int(time.time() * 1000)}.mp4")
    try:
        log("🗜 Tạo bản nhẹ của video để gửi AI…")
        media.make_proxy(path, proxy, height=360, fps=2, progress=lambda p: progress(0.25 * p), cancel=cancel)
        f = _gemini_upload(proxy, key, log, lambda p: progress(0.25 + 0.35 * p), cancel)
    finally:
        try:
            os.remove(proxy)
        except OSError:
            pass
    try:
        _check_cancel(cancel)
        log(f"🧠 {model} đang xem video và chọn highlight…")
        progress(0.65)
        gen = {"responseMimeType": "application/json", "temperature": 0.4}
        if dur > 20 * 60:
            gen["mediaResolution"] = "MEDIA_RESOLUTION_LOW"
        body = {"contents": [{"role": "user", "parts": [
            {"file_data": {"mime_type": f.get("mimeType", "video/mp4"), "file_uri": f["uri"]}},
            {"text": build_prompt(dur, target, count, ending, lang, note)}]}],
            "generationConfig": gen}
        data = None
        for attempt in range(3):
            _check_cancel(cancel)
            r = requests.post(f"{GEMINI_BASE}/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": key, "Content-Type": "application/json", **UA},
                              json=body, timeout=(30, 900))
            if r.status_code == 200:
                data = r.json()
                break
            if r.status_code == 400 and "mediaResolution" in r.text:
                gen.pop("mediaResolution", None)
                continue
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                log(f"   Gemini bận ({r.status_code}), thử lại sau {10 * (attempt + 1)} giây…")
                time.sleep(10 * (attempt + 1))
                continue
            raise AIError(_err_text(r))
        if data is None:
            raise AIError("Gemini không phản hồi.")
        cands = data.get("candidates") or []
        if not cands:
            fb = data.get("promptFeedback", {})
            raise AIError(f"Gemini từ chối phân tích video ({fb.get('blockReason', 'không rõ lý do')}).")
        text = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []) if not p.get("thought"))
        progress(0.95)
        return _parse_json(text)
    finally:
        _gemini_delete(f.get("name"), key)


# ====================================================================== OPENAI / GPT
def _obase():
    return (config.get("openai_base") or "https://api.openai.com/v1").rstrip("/")


def _okey(key=None):
    key = (key or config.get("openai_key") or "").strip()
    if not key:
        raise AIError("Chưa nhập OpenAI API key. Vào Cài đặt → AI để nhập (platform.openai.com).")
    return key


def openai_list_models(key=None, base=None) -> list:
    r = requests.get(f"{(base or _obase()).rstrip('/')}/models",
                     headers={"Authorization": f"Bearer {_okey(key)}", **UA}, timeout=30)
    if r.status_code != 200:
        raise AIError(_err_text(r))
    ids = [m.get("id", "") for m in r.json().get("data", [])]
    keep = [i for i in ids if re.match(r"^(gpt-|o\d|chatgpt)", i)
            and not any(x in i for x in ("audio", "realtime", "tts", "image", "search", "transcribe", "embedding", "codex"))]
    return sorted(set(keep), reverse=True)


def openai_test(key=None, base=None, model=None) -> str:
    model = model or config.get("openai_model")
    r = requests.post(f"{(base or _obase()).rstrip('/')}/chat/completions",
                      headers={"Authorization": f"Bearer {_okey(key)}", "Content-Type": "application/json", **UA},
                      json={"model": model, "messages": [{"role": "user", "content": "Trả lời đúng 1 từ: OK"}]},
                      timeout=60)
    if r.status_code != 200:
        raise AIError(_err_text(r))
    return f"Kết nối GPT OK – model {model}"


def _transcribe_file(fp, model, key, verbose: bool):
    with open(fp, "rb") as fh:
        data = {"model": model}
        if verbose:
            data.update({"response_format": "verbose_json", "timestamp_granularities[]": "segment"})
        r = requests.post(f"{_obase()}/audio/transcriptions", headers={"Authorization": f"Bearer {key}", **UA},
                          data=data, files={"file": (os.path.basename(fp), fh, "audio/mpeg")}, timeout=(30, 900))
    if r.status_code != 200:
        raise AIError("Nhận dạng giọng nói lỗi – " + _err_text(r))
    return r.json()


def _short(e) -> str:
    t = str(e).replace("Nhận dạng giọng nói lỗi – ", "")
    return t if len(t) < 140 else t[:140] + "…"


def _asr_whisper(path, dur, model, key, tmpdir, log, progress, cancel) -> list:
    """Model có mốc thời gian (whisper-1): gửi cả file âm thanh (chia khối 45 phút)."""
    chunk = 45 * 60  # 32kbps mono ≈ 10.8MB / 45 phút (< 25MB)
    n = max(1, int((dur + chunk - 1) // chunk))
    segs = []
    for i in range(n):
        _check_cancel(cancel)
        st = i * chunk
        fp = os.path.join(tmpdir, f"a{i}.mp3")
        media.extract_audio(path, fp, st, min(chunk, dur - st), cancel)
        log(f"🎙 Nhận dạng lời thoại bằng {model} ({i + 1}/{n})…")
        j = _transcribe_file(fp, model, key, True)
        for s in j.get("segments") or []:
            segs.append((st + float(s["start"]), st + float(s["end"]), str(s.get("text", "")).strip()))
        if not j.get("segments") and j.get("text"):
            segs.append((st, st + min(chunk, dur - st), j["text"].strip()))
        progress((i + 1) / n)
    return segs


def _asr_pieces(path, dur, model, key, tmpdir, log, progress, cancel) -> list:
    """Model không trả mốc thời gian → cắt nhỏ 30 giây để tự gắn mốc. Thử phần đầu trước cho biết model có dùng được."""
    piece = 30.0
    starts = [i * piece for i in range(int((dur + piece - 1) // piece))]

    def job(st):
        _check_cancel(cancel)
        fp = os.path.join(tmpdir, f"c{int(st)}_{abs(hash(model)) % 9999}.mp3")
        media.extract_audio(path, fp, st, min(piece, dur - st), cancel)
        j = _transcribe_file(fp, model, key, False)
        return st, (j.get("text") or "").strip()

    first = job(starts[0])  # lỗi ở đây → model không dùng được
    log(f"🎙 Nhận dạng lời thoại bằng {model} ({len(starts)} phần)…")
    segs = [(first[0], min(first[0] + piece, dur), first[1])] if first[1] else []
    done = 1
    with cf.ThreadPoolExecutor(4) as ex:
        for fut in cf.as_completed([ex.submit(job, s) for s in starts[1:]]):
            st, txt = fut.result()
            if txt:
                segs.append((st, min(st + piece, dur), txt))
            done += 1
            progress(done / len(starts))
    return sorted(segs)


def transcribe(path, log, progress, cancel) -> list:
    """→ [(start, end, text)]. Thử lần lượt các model; không model nào dùng được → AIError."""
    key = _okey()
    pref = (config.get("openai_transcribe") or "whisper-1").strip()
    if pref.lower() in ("none", "off", "bỏ qua", "bo qua", "-"):
        raise AIError("Đã tắt nhận dạng lời thoại trong Cài đặt.")
    models = [pref] + [m for m in TRANSCRIBE_MODELS if m != pref and m != "none"]
    dur = media.probe(path)["duration"]
    tmpdir = tempfile.mkdtemp(prefix="asr_", dir=TEMP)
    errs = []
    try:
        for model in models:
            _check_cancel(cancel)
            try:
                fn = _asr_whisper if model == "whisper-1" else _asr_pieces
                return fn(path, dur, model, key, tmpdir, log, progress, cancel)
            except AIError as e:
                errs.append(f"{model}: {_short(e)}")
                log(f"   ⚠️ {model} không dùng được – {_short(e)}")
        raise AIError("Cổng API không có model nhận dạng giọng nói nào dùng được (" + "; ".join(errs) + ")")
    finally:
        for f in os.listdir(tmpdir):
            try:
                os.remove(os.path.join(tmpdir, f))
            except OSError:
                pass
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass


def _transcript_text(segs, limit=150_000) -> str:
    lines = [f"[{s:.1f}-{e:.1f}] {t}" for s, e, t in segs if t]
    txt = "\n".join(lines)
    if len(txt) <= limit:
        return txt
    # quá dài → gộp các dòng liền nhau theo khối ~20 giây
    merged, cur = [], None
    for s, e, t in segs:
        if cur and e - cur[0] < 20:
            cur = (cur[0], e, cur[2] + " " + t)
        else:
            if cur:
                merged.append(cur)
            cur = (s, e, t)
    if cur:
        merged.append(cur)
    return "\n".join(f"[{s:.0f}-{e:.0f}] {t}" for s, e, t in merged)[:limit]


def analyze_openai(path, target, count, ending, lang, note, log, progress, cancel):
    key = _okey()
    model = config.get("openai_model") or OPENAI_MODELS[0]
    inf = media.probe(path)
    dur = inf["duration"]
    segs = []
    if inf["has_audio"]:
        try:
            segs = transcribe(path, log, lambda p: progress(0.45 * p), cancel)
        except AIError as e:
            log(f"⚠️ Không nhận dạng được lời thoại: {_short(e)}")
            log("   → AI sẽ chọn highlight chỉ dựa vào khung hình (kém chính xác hơn với video nói nhiều). "
                "Muốn chính xác nhất hãy dùng Gemini.")
    _check_cancel(cancel)
    cap = 48 if segs else 64  # không có lời thoại → cho AI xem nhiều khung hình hơn
    nframes = int(min(cap, max(12, dur / (20 if dur > 600 else 8) * (1 if segs else 1.5))))
    times = [dur * (i + 0.5) / nframes for i in range(nframes)]
    log(f"🖼 Chụp {nframes} khung hình để AI xem…")
    frames = media.extract_frames(path, times, 384 if nframes > 30 else 512, cancel)
    progress(0.55)
    transcript = _transcript_text(segs) or "(video không có lời thoại – hãy dựa vào khung hình)"
    content = [{"type": "text", "text": build_prompt(dur, target, count, ending, lang, note, transcript)}]
    for t, jpg in frames:
        content.append({"type": "text", "text": f"Khung hình tại t={t:.1f}s:"})
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpg).decode(),
                                                           "detail": "low"}})
    body = {"model": model, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": "Bạn là biên tập viên video ngắn chuyên nghiệp. Luôn trả lời bằng JSON hợp lệ."},
                         {"role": "user", "content": content}]}
    log(f"🧠 {model} đang chọn highlight…")
    progress(0.6)
    data = None
    for attempt in range(4):
        _check_cancel(cancel)
        r = requests.post(f"{_obase()}/chat/completions",
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", **UA},
                          json=body, timeout=(30, 900))
        if r.status_code == 200:
            data = r.json()
            break
        if r.status_code == 400 and "response_format" in r.text and "response_format" in body:
            body.pop("response_format", None)
            continue
        if segs and len(content) > 1 and r.status_code in (400, 413, 415, 422) and \
                any(w in r.text.lower() for w in ("image", "vision", "multimodal", "content type", "too large")):
            log("   Model/cổng API không nhận ảnh → phân tích chỉ bằng lời thoại…")
            body["messages"][1]["content"] = content[:1]
            content = content[:1]
            continue
        if r.status_code in (429, 500, 502, 503, 504) and attempt < 2:
            log(f"   GPT bận ({r.status_code}), thử lại sau {10 * (attempt + 1)} giây…")
            time.sleep(10 * (attempt + 1))
            continue
        raise AIError(_err_text(r))
    if data is None:
        raise AIError("GPT không phản hồi.")
    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    progress(0.95)
    return _parse_json(text), segs


# ====================================================================== chuẩn hoá kết quả
def normalize(data: dict, dur: float, target: float, count: int, ending: str, tsegs=None) -> list:
    hls = data.get("highlights") or data.get("clips") or []
    out = []
    for h in hls:
        if not isinstance(h, dict):
            continue
        raw = h.get("segments") or [{"start": h.get("start"), "end": h.get("end")}]
        segs = []
        for s in raw:
            if not isinstance(s, dict):
                continue
            a, b = _ts(s.get("start")), _ts(s.get("end"))
            if a is None or b is None:
                continue
            a, b = max(0.0, min(a, dur)), max(0.0, min(b, dur))
            if b - a >= 1.0:
                segs.append([a, b])
        if not segs:
            continue
        if tsegs:
            segs = _snap(segs, tsegs, ending, dur)
        segs.sort()
        merged = [segs[0]]
        for a, b in segs[1:]:
            if a <= merged[-1][1] + 0.4:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        total = sum(b - a for a, b in merged)
        limit = target * 1.35 + 2
        while total > limit and merged:
            over = total - limit
            a, b = merged[-1]
            if b - a - over >= 2:
                merged[-1][1] = b - over
            else:
                merged.pop()
            total = sum(b - a for a, b in merged)
        if not merged:
            continue
        try:
            score = int(float(h.get("score", 0)))
        except Exception:  # noqa
            score = 0
        out.append({"title": str(h.get("title") or "Highlight").strip(), "hook": str(h.get("hook") or "").strip(),
                    "caption": str(h.get("caption") or "").strip(), "reason": str(h.get("reason") or "").strip(),
                    "score": max(0, min(100, score)), "segments": [(round(a, 2), round(b, 2)) for a, b in merged]})
    out.sort(key=lambda x: -x["score"])
    return out[:max(1, int(count))]


def _snap(segs, tsegs, ending, dur):
    """Bám điểm cắt vào ranh giới câu nói để không cắt giữa câu."""
    res = []
    for a, b in segs:
        for s, e, _ in tsegs:
            if s <= a < e and a - s <= 2.5:
                a = s
                break
        for s, e, _ in tsegs:
            if s < b <= e:
                if ending == "complete" and e - b <= 4:
                    b = min(dur, e + 0.3)
                elif ending == "curiosity" and e - b <= 1.5:
                    b = min(dur, e + 0.1)
                break
        res.append([a, b])
    return res


# ====================================================================== điều phối
def analyze(path, provider, target, count, ending, lang, note, log, progress, cancel) -> dict:
    dur = media.probe(path)["duration"]
    if dur < 3:
        raise AIError("Video quá ngắn để cắt highlight.")
    tsegs = None
    if provider == "openai":
        data, tsegs = analyze_openai(path, target, count, ending, lang, note, log, progress, cancel)
    else:
        data = analyze_gemini(path, target, count, ending, lang, note, log, progress, cancel)
    hls = normalize(data, dur, target, count, ending, tsegs)
    if not hls:
        raise AIError("AI không tìm được đoạn highlight hợp lệ. Hãy thử lại, đổi model hoặc giảm thời lượng.")
    progress(1.0)
    return {"summary": str(data.get("video_summary") or "").strip(), "highlights": hls, "duration": dur,
            "provider": provider, "ending": ending, "target": target}
