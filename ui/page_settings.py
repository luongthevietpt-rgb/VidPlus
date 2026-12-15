"""Trang CÀI ĐẶT – API key AI, model, bộ mã hoá, thư mục lưu."""
from __future__ import annotations

import os
import shutil
import threading
import webbrowser

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QGridLayout, QLineEdit, QScrollArea, QWidget

from core import ai, config, media
from core.paths import DATA, TEMP, open_path

from . import theme
from .widgets import Card, Page, PathPicker, ThreadSpin, button, hbox, label, vbox


class _Bridge(QObject):
    done = Signal(object, object, object)  # callback, ok, result


class SettingsPage(Page):
    keys_changed = Signal()

    def __init__(self, parent=None):
        super().__init__("Cài đặt", "API key cho AI Highlight, bộ tăng tốc GPU và thư mục lưu mặc định.", parent)
        self._b = _Bridge()
        self._b.done.connect(lambda cb, ok, r: cb(ok, r))

        # ------------------------------------------------ Gemini
        g = Card("Google Gemini", "Khuyên dùng: xem trực tiếp cả hình lẫn tiếng của video. Có gói miễn phí.", "sparkles")
        self.g_key = self._secret(config.get("gemini_key"))
        self.g_model = self._model_box(ai.GEMINI_MODELS, config.get("gemini_model"))
        g_list = button("Tải danh sách model", "refresh", None)
        g_test = button("Kiểm tra kết nối", "check", None, None, theme.GREEN)
        g_get = button("Lấy key miễn phí", "key", "Ghost", None, theme.ORANGE)
        g_get.clicked.connect(lambda: webbrowser.open("https://aistudio.google.com/apikey"))
        self.g_state = label("", "Small", wrap=True)
        f = self._form()
        f.addRow(label("API key", "Field"), hbox(self.g_key, self._eye(self.g_key), g_get, spacing=4))
        f.addRow(label("Model", "Field"), hbox(self.g_model, g_list, spacing=6))
        g.add(f)
        g.add(hbox(g_test, None))
        g.add(self.g_state)
        g_list.clicked.connect(lambda: self._async(lambda: ai.gemini_list_models(self.g_key.text().strip()),
                                                   lambda ok, r: self._fill_models(self.g_model, ok, r, self.g_state)))
        g_test.clicked.connect(lambda: self._test("gemini"))

        # ------------------------------------------------ OpenAI
        o = Card("OpenAI GPT", "Đọc lời thoại bằng Whisper + xem các khung hình. Dùng được cả API tương thích OpenAI.", "sparkles")
        self.o_key = self._secret(config.get("openai_key"))
        self.o_base = QLineEdit(config.get("openai_base"))
        self.o_model = self._model_box(ai.OPENAI_MODELS, config.get("openai_model"))
        self.o_asr = self._model_box(ai.TRANSCRIBE_MODELS, config.get("openai_transcribe"))
        self.o_asr.setToolTip("Model nghe lời thoại để lấy mốc thời gian câu nói.\n"
                              "Nếu cổng API của bạn không có model này, Vid Plus tự thử model khác;\n"
                              "không có model nào thì AI chỉ xem khung hình. Chọn 'none' để bỏ qua bước này.")
        o_list = button("Tải danh sách model", "refresh", None)
        o_test = button("Kiểm tra kết nối", "check", None, None, theme.GREEN)
        o_get = button("Lấy key", "key", "Ghost", None, theme.ORANGE)
        o_get.clicked.connect(lambda: webbrowser.open("https://platform.openai.com/api-keys"))
        self.o_state = label("", "Small", wrap=True)
        f = self._form()
        f.addRow(label("API key", "Field"), hbox(self.o_key, self._eye(self.o_key), o_get, spacing=4))
        f.addRow(label("Base URL", "Field"), self.o_base)
        f.addRow(label("Model phân tích", "Field"), hbox(self.o_model, o_list, spacing=6))
        f.addRow(label("Model nghe lời thoại", "Field"), self.o_asr)
        o.add(f)
        o.add(hbox(o_test, None))
        o.add(self.o_state)
        o_list.clicked.connect(lambda: self._async(lambda: ai.openai_list_models(self.o_key.text().strip(), self.o_base.text().strip()),
                                                   lambda ok, r: self._fill_models(self.o_model, ok, r, self.o_state)))
        o_test.clicked.connect(lambda: self._test("openai"))

        # ------------------------------------------------ xuất video
        v = Card("Xuất video", None, "cpu")
        self.enc = QComboBox()
        for k, t in media.ENCODER_NAMES.items():
            self.enc.addItem(t, k)
        self.enc.setCurrentIndex(max(0, self.enc.findData(config.get("encoder", "auto"))))
        det = button("Dò card đồ hoạ", "cpu", None)
        self.enc_state = label("GPU giúp render nhanh gấp 3–10 lần khi ghép khác định dạng, cắt chính xác và cắt highlight.", "Small", wrap=True)
        det.clicked.connect(self._detect)
        self.outdir = PathPicker(config.get("output_dir"))
        f = self._form()
        f.addRow(label("Bộ mã hoá", "Field"), hbox(self.enc, det, spacing=6))
        self.threads = ThreadSpin()
        f.addRow(label("Số luồng", "Field"), self.threads.spin)
        f.addRow(label("Thư mục lưu gốc", "Field"), self.outdir)
        v.add(f)
        v.add(self.enc_state)
        from PySide6.QtWidgets import QCheckBox as _QC
        self.clean_meta = _QC("Xoá sạch dấu vết file gốc trong video xuất ra")
        self.clean_meta.setChecked(bool(config.get("clean_meta", True)))
        self.clean_meta.toggled.connect(lambda x: config.set("clean_meta", bool(x)))
        self.clean_names = _QC("Đặt tên file đầu ra mới (không giữ tên file gốc)")
        self.clean_names.setChecked(bool(config.get("clean_names", False)))
        self.clean_names.toggled.connect(lambda x: config.set("clean_names", bool(x)))
        v.add(self.clean_meta)
        v.add(label("Xoá tiêu đề, tác giả, bình luận, ngày tạo, thiết bị/GPS, chapter, tên phần mềm/encoder gốc "
                    "và gói thông tin SEI trong luồng hình. Ngày tạo đặt lại = lúc xuất. Áp dụng cho Ghép, Tách, "
                    "AI Highlight và Biến đổi.", "Small", wrap=True))
        v.add(self.clean_names)

        self.enc_state.setText(self.enc_state.text() + " Số luồng mặc định 5, tối đa 30: số video xử lý cùng lúc ở mọi trang.")

        u = Card("Cập nhật", None, "download")
        from PySide6.QtWidgets import QCheckBox
        from core.paths import APP_VERSION
        self.auto_upd = QCheckBox("Tự kiểm tra bản mới mỗi khi mở Vid Plus")
        self.auto_upd.setChecked(bool(config.get("auto_update", True)))
        self.auto_upd.toggled.connect(lambda v: config.set("auto_update", bool(v)))
        chk = button("Kiểm tra cập nhật ngay", "refresh", None, None, theme.ORANGE)
        chk.clicked.connect(self.check_update)
        self.upd_state = label(f"Phiên bản hiện tại: <b>{APP_VERSION}</b>", "Small", wrap=True)
        u.add(self.auto_upd)
        u.add(hbox(chk, None))
        u.add(self.upd_state)

        d = Card("Dữ liệu", None, "folder")
        b1 = button("Mở thư mục dữ liệu", "folder", None)
        b2 = button("Dọn file tạm", "trash", None)
        b1.clicked.connect(lambda: open_path(DATA))
        b2.clicked.connect(self._clean)
        d.add(label(f"Cài đặt & API key (đã mã hoá) lưu tại: {DATA}", "Small", wrap=True))
        d.add(hbox(b1, b2, None))

        save = button("LƯU CÀI ĐẶT", "check", "Primary", color="#120A04")
        save.clicked.connect(self.save)
        save.setFixedWidth(220)

        grid = QGridLayout()
        grid.setSpacing(16)
        grid.addWidget(g, 0, 0)
        grid.addWidget(o, 0, 1)
        grid.addWidget(v, 1, 0)
        grid.addWidget(d, 1, 1)
        grid.addWidget(u, 2, 0)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        inner = QWidget()
        inner.setObjectName("Page")
        inner.setLayout(vbox(grid, hbox(None, save), None, spacing=16))
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.NoFrame)
        sc.setWidget(inner)
        self.root.addWidget(sc, 1)

    # ------------------------------------------------ helpers
    def _form(self):
        f = QFormLayout()
        f.setHorizontalSpacing(12)
        f.setVerticalSpacing(10)
        f.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        return f

    def _secret(self, v):
        e = QLineEdit(v or "")
        e.setEchoMode(QLineEdit.Password)
        e.setPlaceholderText("Dán API key vào đây")
        return e

    def _eye(self, e):
        b = button("", "eye", "Ghost", "Hiện / ẩn key")
        b.clicked.connect(lambda: e.setEchoMode(QLineEdit.Normal if e.echoMode() == QLineEdit.Password else QLineEdit.Password))
        return b

    def _model_box(self, items, cur):
        c = QComboBox()
        c.setEditable(True)
        c.addItems(items)
        c.setCurrentText(cur or items[0])
        c.setMinimumWidth(200)
        return c

    def _async(self, fn, cb):
        def run():
            try:
                r = fn()
                self._b.done.emit(cb, True, r)
            except Exception as e:  # noqa
                self._b.done.emit(cb, False, str(e))
        threading.Thread(target=run, daemon=True).start()

    def _fill_models(self, box, ok, r, state):
        if not ok:
            state.setText(f"<span style='color:{theme.RED}'>✗ {r}</span>")
            return
        cur = box.currentText()
        box.clear()
        box.addItems(r)
        box.setCurrentText(cur if cur in r or not r else r[0])
        state.setText(f"<span style='color:{theme.GREEN}'>✓ Tải được {len(r)} model.</span>")

    def _test(self, which):
        self.save(silent=True)
        st = self.g_state if which == "gemini" else self.o_state
        st.setText("Đang kiểm tra…")
        fn = ai.gemini_test if which == "gemini" else ai.openai_test

        def cb(ok, r):
            st.setText(f"<span style='color:{theme.GREEN if ok else theme.RED}'>{'✓' if ok else '✗'} {r}</span>")
        self._async(fn, cb)

    def _detect(self):
        self.enc_state.setText("Đang dò card đồ hoạ…")

        def cb(ok, r):
            if ok and r:
                names = ", ".join(media.ENCODER_NAMES[k] for k in r)
                self.enc_state.setText(f"<span style='color:{theme.GREEN}'>✓ Dùng được: {names}</span> – để “Tự động” là app tự chọn.")
            else:
                self.enc_state.setText("Không thấy GPU hỗ trợ – app dùng CPU (vẫn chạy tốt, chậm hơn chút).")
        media._enc_ok.clear()
        self._async(media.detect_gpus, cb)

    def _clean(self):
        n = 0
        for root, _d, files in os.walk(TEMP):
            for fn in files:
                try:
                    os.remove(os.path.join(root, fn))
                    n += 1
                except OSError:
                    pass
        shutil.rmtree(TEMP, ignore_errors=True)
        os.makedirs(TEMP, exist_ok=True)
        self.notify(f"Đã dọn {n} file tạm", "ok")

    def check_update(self):
        from .update_dialog import UpdateDialog, check_async
        self.upd_state.setText("Đang kiểm tra…")

        def cb(info, err):
            from core.paths import APP_VERSION
            if err:
                self.upd_state.setText(f"<span style='color:{theme.RED}'>✗ {err}</span>")
            elif not info:
                self.upd_state.setText(f"<span style='color:{theme.GREEN}'>✓ Bạn đang dùng bản mới nhất ({APP_VERSION}).</span>")
            else:
                self.upd_state.setText(f"Có bản mới <b style='color:{theme.ORANGE}'>{info['version']}</b>.")
                UpdateDialog(info, self.window()).exec()
        self._upd = check_async(cb)

    def save(self, silent=False):
        config.update({
            "gemini_key": self.g_key.text().strip(), "gemini_model": self.g_model.currentText().strip(),
            "openai_key": self.o_key.text().strip(), "openai_base": self.o_base.text().strip() or "https://api.openai.com/v1",
            "openai_model": self.o_model.currentText().strip(), "openai_transcribe": self.o_asr.currentText().strip(),
            "encoder": self.enc.currentData(), "output_dir": self.outdir.value() or config.DEFAULTS["output_dir"],
        })
        media._enc_ok.clear()
        self.keys_changed.emit()
        if not silent:
            self.notify("Đã lưu cài đặt", "ok")
