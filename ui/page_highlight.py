"""Trang AI HIGHLIGHT – Gemini / GPT chọn đoạn hay nhất rồi tự cắt."""
from __future__ import annotations

import json
import os
import re
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QHeaderView, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QTableWidget,
                               QTableWidgetItem, QTextBrowser, QWidget)

from core import ai, config, effects, media
from core.paths import open_path, reveal

from . import theme
from .widgets import (Card, FxToggle, Job, LogBox, Page, PathPicker, Segmented, ThreadSpin, VideoList, button, hbox,
                      label, list_toolbar, vbox)

PROVIDERS = {"gemini": "Gemini", "openai": "GPT (OpenAI)"}
LANGS = ["Tiếng Việt", "English", "ภาษาไทย (Thai)", "Bahasa Indonesia", "Filipino", "中文", "Español"]


def seg_text(segs):
    return "; ".join(f"{media.fmt_time(a, True)} – {media.fmt_time(b, True)}" for a, b in segs)


def parse_seg_text(text, dur):
    segs = []
    for part in re.split(r"[;\n]+", text):
        part = part.strip()
        if not part:
            continue
        ab = re.split(r"\s*(?:–|—|→|->|\s-\s|-)\s*", part)
        if len(ab) != 2:
            raise ValueError(part)
        a, b = media.parse_time(ab[0]), media.parse_time(ab[1])
        if not (0 <= a < b <= dur + 0.5):
            raise ValueError(part)
        segs.append((round(a, 2), round(min(b, dur), 2)))
    if not segs:
        raise ValueError("trống")
    return sorted(segs)


class HighlightPage(Page):
    def __init__(self, parent=None):
        super().__init__("AI Highlight", "AI xem video, tự chọn những đoạn hấp dẫn nhất và cắt thành clip ngắn "
                                         "cho TikTok, Reels, Shorts – kèm tiêu đề và caption.", parent)
        self.results: dict = {}
        self.current = None

        # =============================== cột tuỳ chọn
        opt = Card("Thiết lập highlight", None, "sparkles")
        self.provider = Segmented(PROVIDERS, config.get("ai_provider", "gemini"))
        self.provider.changed.connect(self._provider_changed)
        self.key_state = label("", "Small", wrap=True)
        self.key_state.setOpenExternalLinks(False)
        self.key_state.linkActivated.connect(lambda _: self.go_settings())
        opt.add(label("Bộ não AI", "Field"))
        opt.add(self.provider)
        opt.add(self.key_state)

        opt.add(label("Thời lượng mỗi highlight", "Field"))
        self.dur_grp = QButtonGroup(self)
        chips = []
        for s in (15, 30, 45, 60, 90, 120):
            b = QPushButton(f"{s}s")
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.dur_grp.addButton(b, s)
            chips.append(b)
        self.dur_spin = QSpinBox()
        self.dur_spin.setRange(5, 900)
        self.dur_spin.setSuffix(" giây")
        self.dur_spin.setValue(int(config.get("hl_duration", 60)))
        self.dur_grp.idClicked.connect(lambda s: self.dur_spin.setValue(s))
        self.dur_spin.valueChanged.connect(self._sync_chips)
        opt.add(hbox(*chips[:3], spacing=6))
        opt.add(hbox(*chips[3:], spacing=6))
        opt.add(hbox(label("Tuỳ chỉnh:", "Muted"), self.dur_spin, spacing=8))
        self._sync_chips()

        self.count = QSpinBox()
        self.count.setRange(1, 10)
        self.count.setValue(int(config.get("hl_count", 3)))
        self.count.setSuffix(" clip / video")
        opt.add(hbox(label("Số highlight", "Field"), None, self.count))

        opt.add(label("Kiểu kết thúc", "Field"))
        self.end_grp = QButtonGroup(self)
        self.b_cur = QPushButton("  Gây tò mò\n  Dừng trước cao trào – kích thích xem tiếp")
        self.b_full = QPushButton("  Xem trọn highlight\n  Đủ mở đầu → cao trào → kết quả")
        for b, ic, key in ((self.b_cur, "flame", "curiosity"), (self.b_full, "target", "complete")):
            b.setObjectName("Choice")
            b.setCheckable(True)
            b.setIcon(theme.icon(ic, theme.ORANGE, 20))
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(58)
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.setProperty("key", key)
            self.end_grp.addButton(b)
            opt.add(b)
        (self.b_full if config.get("hl_ending") == "complete" else self.b_cur).setChecked(True)

        self.frame = QComboBox()
        for k, v in media.FRAME_MODES.items():
            self.frame.addItem(v, k)
        self.frame.setCurrentIndex(max(0, self.frame.findData(config.get("hl_frame", "keep"))))
        opt.add(label("Khung hình clip", "Field"))
        opt.add(self.frame)

        self.lang = QComboBox()
        self.lang.setEditable(True)
        self.lang.addItems(LANGS)
        self.lang.setCurrentText(config.get("hl_lang", "Tiếng Việt"))
        opt.add(label("Ngôn ngữ tiêu đề & caption", "Field"))
        opt.add(self.lang)

        self.note = QPlainTextEdit()
        self.note.setPlaceholderText("Ghi chú cho AI (không bắt buộc)\nVD: ưu tiên đoạn review sản phẩm, bỏ phần quảng cáo đầu video")
        self.note.setFixedHeight(66)
        opt.add(self.note)
        self.auto_export = QCheckBox("Tự cắt && xuất clip ngay sau khi AI phân tích")
        self.auto_export.setChecked(bool(config.get("hl_auto_export", True)))
        opt.add(self.auto_export)
        opt.add(label("Lưu vào", "Field"))
        self.out = PathPicker(os.path.join(config.get("output_dir"), "Highlight"))
        opt.add(self.out)
        self.threads = ThreadSpin()
        opt.add(self.threads)
        self.fxbox = FxToggle("fx_highlight")
        self.fxbox.go_effects.connect(lambda: self.window().go("effects") if hasattr(self.window(), "go") else None)
        opt.add(self.fxbox)

        self.start_btn = button("PHÂN TÍCH && CẮT HIGHLIGHT", "sparkles", "Primary", color="#120A04")
        self.stop_btn = button("Dừng", "stop", "Danger", color=theme.RED)
        self.stop_btn.hide()
        self.start_btn.clicked.connect(self.start)
        self.stop_btn.clicked.connect(self.stop)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.status = label("Sẵn sàng", "Small", wrap=True)
        opt.add(hbox(self.start_btn, self.stop_btn))
        opt.add(self.bar)
        opt.add(self.status)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(opt)
        scroll.setFixedWidth(392)
        opt.setMaximumWidth(380)
        for w in (self.provider, self.frame, self.lang, self.note, self.out, self.key_state):
            w.setSizePolicy(QSizePolicy.Ignored, w.sizePolicy().verticalPolicy())
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # =============================== danh sách video
        self.list = VideoList("Trạng thái")
        self.list.itemSelectionChanged.connect(self._select_video)
        self.list.changed.connect(lambda: self.count_lbl.setText(f"{len(self.list.paths())} video"))
        vcard = Card("Video cần cắt highlight", None, "film")
        self.count_lbl = label("0 video", "Badge")
        vcard.head.addWidget(self.count_lbl)
        vcard.add(list_toolbar(self.list, self, with_order=False))
        vcard.add(self.list)

        # =============================== kết quả
        rcard = Card("Kết quả highlight", None, "target")
        self.res_name = label("Chọn 1 video trong danh sách để xem các đoạn AI đã chọn.", "Muted", wrap=True)
        rcard.add(self.res_name)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Xuất", "#", "Tiêu đề", "Đoạn cắt (sửa được)", "Dài", "Điểm"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        h = self.table.horizontalHeader()
        for c, m in ((0, QHeaderView.ResizeToContents), (1, QHeaderView.ResizeToContents), (2, QHeaderView.Stretch),
                     (3, QHeaderView.Stretch), (4, QHeaderView.ResizeToContents), (5, QHeaderView.ResizeToContents)):
            h.setSectionResizeMode(c, m)
        self.table.itemChanged.connect(self._cell_changed)
        self.table.itemSelectionChanged.connect(self._show_detail)
        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(False)
        self.detail.setStyleSheet("QTextBrowser{background:#0E0E11;border:1px solid #222228;border-radius:10px;padding:8px;}")
        self.detail.setMinimumHeight(90)
        self.export_btn = button("Xuất clip đã chọn", "download", None, None, theme.ORANGE)
        self.copy_btn = button("Copy caption", "copy", None)
        self.open_btn = button("Mở thư mục", "folder", None)
        self.export_btn.clicked.connect(self.export_selected)
        self.copy_btn.clicked.connect(self.copy_caption)
        self.open_btn.clicked.connect(self.open_folder)
        rsplit = QSplitter(Qt.Vertical)
        rsplit.addWidget(self.table)
        rsplit.addWidget(self.detail)
        rsplit.setSizes([260, 110])
        rcard.add(rsplit)
        rcard.add(hbox(self.export_btn, self.copy_btn, self.open_btn, None))

        self.logbox = LogBox()
        self.logbox.setFixedHeight(110)
        right = QSplitter(Qt.Vertical)
        right.addWidget(vcard)
        right.addWidget(rcard)
        right.setSizes([230, 420])
        right.setChildrenCollapsible(False)
        self.root.addLayout(hbox(scroll, vbox(right, self.logbox, spacing=12), spacing=16), 1)
        self._provider_changed(self.provider.value())
        self._enable_result_buttons()

    # ---------------------------------------------------------------- tiện ích
    def go_settings(self):
        w = self.window()
        if hasattr(w, "go"):
            w.go("settings")

    def refresh_keys(self):
        self._provider_changed(self.provider.value())

    def _provider_changed(self, p):
        config.set("ai_provider", p)
        key = config.get("gemini_key" if p == "gemini" else "openai_key")
        model = config.get("gemini_model" if p == "gemini" else "openai_model")
        how = ("Gemini xem trực tiếp cả hình lẫn tiếng – chính xác nhất, có gói miễn phí." if p == "gemini" else
               "GPT đọc lời thoại (Whisper) + xem khung hình chụp – hợp video nói nhiều.")
        if key:
            self.key_state.setText(f"<span style='color:{theme.GREEN}'>● Đã có API key</span> · model <b>{model}</b><br>{how}")
        else:
            self.key_state.setText(f"<span style='color:{theme.RED}'>● Chưa có API key</span> – "
                                   f"<a href='#' style='color:{theme.ORANGE}'>vào Cài đặt để nhập</a><br>{how}")

    def _sync_chips(self, *_):
        v = self.dur_spin.value()
        self.dur_grp.setExclusive(False)
        for b in self.dur_grp.buttons():
            b.setChecked(self.dur_grp.id(b) == v)
        self.dur_grp.setExclusive(True)

    def ending(self):
        b = self.end_grp.checkedButton()
        return b.property("key") if b else "curiosity"

    def _save_prefs(self):
        config.update({"hl_duration": self.dur_spin.value(), "hl_count": self.count.value(), "hl_ending": self.ending(),
                       "hl_frame": self.frame.currentData(), "hl_lang": self.lang.currentText(),
                       "hl_auto_export": self.auto_export.isChecked()})

    def _video_dir(self, path, outdir):
        return os.path.join(outdir, media.safe_name(os.path.splitext(os.path.basename(path))[0], 70))

    # ---------------------------------------------------------------- chạy phân tích
    def start(self):
        paths = self.list.paths()
        if not paths:
            self.notify("Hãy thêm video cần cắt highlight.", "err")
            return
        prov = self.provider.value()
        if not config.get("gemini_key" if prov == "gemini" else "openai_key"):
            self.notify("Chưa nhập API key – vào Cài đặt để nhập.", "err")
            self.go_settings()
            return
        fx, err = self.fxbox.enabled_fx()
        if err:
            self.notify(err, "err")
            return
        if not self.licensed():
            return
        self._save_prefs()
        target, count, ending = self.dur_spin.value(), self.count.value(), self.ending()
        lang, note, frame = self.lang.currentText(), self.note.toPlainText(), self.frame.currentData()
        auto, outdir = self.auto_export.isChecked(), self.out.value()
        todo = [p for p in paths if p not in self.results] or paths

        threads = self.threads.value()

        def work(job: Job):
            n = len(todo)
            made, fail = [], []
            w_an = 0.65 if auto else 1.0
            if n > 1:
                job.message.emit(f"⚙ {n} video · chạy {min(threads, n)} luồng cùng lúc")

            def one(p, cb):
                name = os.path.basename(p)
                job.message.emit(f"▶ {name}")
                job.item.emit(p, "AI đang xem…", theme.ORANGE)
                try:
                    res = ai.analyze(p, prov, target, count, ending, lang, note,
                                     lambda m: job.message.emit(f"[{name[:24]}] {m.strip()}" if n > 1 else m),
                                     lambda x: cb(w_an * x), job.cancel)
                except media.Cancelled:
                    raise
                except Exception as e:  # noqa
                    job.message.emit(f"❌ {name}: {e}")
                    job.item.emit(p, "lỗi AI", theme.RED)
                    fail.append(str(e))
                    raise
                res["frame"] = frame
                for h in res["highlights"]:
                    h["export"] = True
                job.data.emit((p, res))
                job.message.emit(f"✨ {name}: AI chọn {len(res['highlights'])} highlight – " +
                                 " | ".join(f"{h['title']} ({sum(b - a for a, b in h['segments']):.0f}s)" for h in res["highlights"]))
                if auto:
                    job.item.emit(p, "đang cắt…", theme.ORANGE)
                    outs = self._export(p, res, outdir, job, lambda x: cb(w_an + (1 - w_an) * x), fx)
                    made.extend(outs)
                    job.item.emit(p, f"✓ {len(outs)} clip", theme.GREEN)
                else:
                    job.item.emit(p, f"✓ {len(res['highlights'])} đoạn", theme.GREEN)
                return True

            res_ = media.run_parallel(todo, one, threads, job.report, job.cancel)
            ok = sum(1 for _, r in res_ if r is True)
            return {"made": made, "ok": ok, "fail": fail}

        self._run(work)

    def _export(self, path, res, outdir, job, report, fx=None):
        vdir = self._video_dir(path, outdir)
        os.makedirs(vdir, exist_ok=True)
        stem = media.safe_name(os.path.splitext(os.path.basename(path))[0], 40)
        sel = [(i, h) for i, h in enumerate(res["highlights"]) if h.get("export", True)]
        outs = []
        tot = sum(sum(b - a for a, b in h["segments"]) for _, h in sel) or 1
        done = 0.0
        for i, h in sel:
            if job.cancel.is_set():
                raise media.Cancelled()
            d = sum(b - a for a, b in h["segments"])
            prev = h.get("file")
            if prev and os.path.dirname(prev) == vdir:
                out = prev  # xuất lại sau khi sửa → ghi đè clip cũ
            else:
                out = media.unique_path(os.path.join(vdir, f"{stem}_HL{i + 1:02d}_{media.safe_name(h['title'], 45)}.mp4"))
            job.message.emit(f"   ✂️ Clip {i + 1}: {h['title']} ({d:.0f}s)")
            if fx:
                tmp = effects.tmp_name(out)
                media.cut_segments(path, h["segments"], tmp, res.get("frame", "keep"),
                                   fade_out=res.get("ending") == "complete",
                                   progress=lambda x, dn=done, d=d: report((dn + d * 0.4 * x) / tot), cancel=job.cancel)
                effects.finish(tmp, out, fx, i, progress=lambda x, dn=done, d=d: report((dn + d * (0.4 + 0.6 * x)) / tot),
                               cancel=job.cancel)
            else:
                media.cut_segments(path, h["segments"], out, res.get("frame", "keep"),
                                   fade_out=res.get("ending") == "complete",
                                   progress=lambda x, dn=done, d=d: report((dn + d * x) / tot), cancel=job.cancel)
            h["file"] = out
            done += d
            outs.append(out)
        self._write_report(path, res, vdir)
        job.message.emit(f"✅ Đã lưu {len(outs)} clip vào: {vdir}")
        return outs

    def _write_report(self, path, res, vdir):
        try:
            with open(os.path.join(vdir, "highlights.json"), "w", encoding="utf-8") as f:
                json.dump({"video": path, **res}, f, ensure_ascii=False, indent=2)
            lines = [f"VIDEO: {os.path.basename(path)}", f"TÓM TẮT: {res.get('summary', '')}", ""]
            for i, h in enumerate(res["highlights"]):
                lines += [f"=== HIGHLIGHT {i + 1}: {h['title']}  (điểm {h['score']})",
                          f"Đoạn cắt: {seg_text(h['segments'])}", f"Hook: {h['hook']}", f"Caption: {h['caption']}",
                          f"Lý do: {h['reason']}", f"File: {os.path.basename(h.get('file', ''))}", ""]
            with open(os.path.join(vdir, "captions.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
        except OSError:
            pass

    def export_selected(self):
        if not self.current or self.current not in self.results:
            self.notify("Chọn 1 video đã phân tích trước.", "err")
            return
        res = self.results[self.current]
        if not any(h.get("export", True) for h in res["highlights"]):
            self.notify("Hãy tick ô “Xuất” ở ít nhất 1 highlight.", "err")
            return
        fx, err = self.fxbox.enabled_fx()
        if err:
            self.notify(err, "err")
            return
        if not self.licensed():
            return
        path, outdir = self.current, self.out.value()
        res["frame"] = self.frame.currentData()

        def work(job: Job):
            job.item.emit(path, "đang cắt…", theme.ORANGE)
            outs = self._export(path, res, outdir, job, job.report, fx)
            job.item.emit(path, f"✓ {len(outs)} clip", theme.GREEN)
            return outs

        self._run(work)

    # ---------------------------------------------------------------- job
    def _run(self, work):
        self.job = Job(work)
        self.job.progress.connect(lambda p: self.bar.setValue(int(p * 1000)))
        self.job.message.connect(self.logbox.log)
        self.job.message.connect(lambda m: self.status.setText(m.strip()[:120]))
        self.job.item.connect(self.list.set_status)
        self.job.data.connect(self._got_result)
        self.job.finished.connect(self._done)
        self.job.failed.connect(self._failed)
        self.job.cancelled.connect(self._cancelled)
        self._set_running(True)
        self.bar.setValue(0)
        self.job.start()

    def _set_running(self, on):
        self.start_btn.setVisible(not on)
        self.stop_btn.setVisible(on)
        for w in (self.provider, self.dur_spin, self.count, self.b_cur, self.b_full, self.frame, self.lang, self.note,
                  self.auto_export, self.out, self.export_btn, self.table):
            w.setEnabled(not on)
        for b in self.dur_grp.buttons():
            b.setEnabled(not on)
        if not on:
            self._enable_result_buttons()

    def stop(self):
        if self.job:
            self.job.stop()
            self.status.setText("Đang dừng…")

    def _got_result(self, data):
        p, res = data
        self.results[p] = res
        it = self.list.item_for(p)
        if it:
            self.list.setCurrentItem(it)
        self._show_results(p)

    def _done(self, outs):
        self.job = None
        self._set_running(False)
        self.bar.setValue(1000)
        self._show_results(self.current)
        if isinstance(outs, dict):
            info, outs = outs, outs["made"]
            if info["fail"] and not info["ok"]:
                self.bar.setValue(0)
                self.status.setText("Lỗi – xem nhật ký bên dưới")
                hint = ""
                low = info["fail"][-1].lower()
                if any(w in low for w in ("401", "403", "api key")):
                    hint = " Kiểm tra lại API key trong Cài đặt."
                elif "429" in low:
                    hint = " Hết hạn mức API – đợi một lúc hoặc đổi key."
                elif any(w in low for w in ("no available channel", "503", "404", "model")):
                    hint = " Cổng API không hỗ trợ model đang chọn – vào Cài đặt đổi model hoặc dùng Gemini."
                self.notify("AI phân tích lỗi." + hint, "err")
                return
            if info["fail"]:
                self.logbox.log(f"⚠️ {len(info['fail'])} video lỗi – xem các dòng ❌ ở trên.")
        if outs:
            self.status.setText(f"Hoàn tất – {len(outs)} clip")
            self.logbox.log(f"🎉 Hoàn tất! Đã tạo {len(outs)} clip highlight.")
            self.notify(f"Đã cắt xong {len(outs)} clip highlight", "ok")
            reveal(outs[0])
        else:
            self.status.setText("Hoàn tất")
            self.notify("Phân tích xong – xem kết quả bên phải", "ok")

    def _failed(self, err):
        self.job = None
        self._set_running(False)
        self.status.setText("Lỗi – xem nhật ký")
        self.logbox.log("❌ " + err)
        self.notify("Có lỗi – xem nhật ký", "err")

    def _cancelled(self):
        self.job = None
        self._set_running(False)
        self.status.setText("Đã dừng")
        self.logbox.log("⏹ Đã dừng theo yêu cầu.")

    # ---------------------------------------------------------------- bảng kết quả
    def _select_video(self):
        its = self.list.selectedItems()
        if its:
            self._show_results(its[0].data(1, Qt.UserRole))

    def _show_results(self, path):
        self.current = path
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        res = self.results.get(path) if path else None
        if not res:
            self.res_name.setText((os.path.basename(path) + " – chưa phân tích.") if path else
                                  "Chọn 1 video trong danh sách để xem các đoạn AI đã chọn.")
            self.detail.clear()
            self.table.blockSignals(False)
            self._enable_result_buttons()
            return
        self.res_name.setText(f"<b>{os.path.basename(path)}</b> · {media.fmt_time(res['duration'])} · "
                              f"<span style='color:{theme.ORANGE}'>{ai.ENDINGS.get(res['ending'], '')}</span><br>"
                              f"<span style='color:{theme.MUTED}'>{res.get('summary', '')}</span>")
        for i, h in enumerate(res["highlights"]):
            self.table.insertRow(i)
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            chk.setCheckState(Qt.Checked if h.get("export", True) else Qt.Unchecked)
            self.table.setItem(i, 0, chk)
            for c, val, edit in ((1, str(i + 1), False), (2, h["title"], True), (3, seg_text(h["segments"]), True),
                                 (4, f"{sum(b - a for a, b in h['segments']):.0f}s", False), (5, str(h["score"]), False)):
                it = QTableWidgetItem(val)
                if not edit:
                    it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                if c in (1, 4, 5):
                    it.setTextAlignment(Qt.AlignCenter)
                if c == 5:
                    it.setForeground(QColor(theme.GREEN if h["score"] >= 80 else theme.ORANGE if h["score"] >= 60 else theme.MUTED))
                if c == 2 and h.get("file"):
                    it.setToolTip("Đã xuất: " + h["file"])
                self.table.setItem(i, c, it)
        self.table.blockSignals(False)
        if res["highlights"]:
            self.table.selectRow(0)
        self._enable_result_buttons()

    def _cell_changed(self, it):
        res = self.results.get(self.current)
        if not res:
            return
        r, c = it.row(), it.column()
        h = res["highlights"][r]
        if c == 0:
            h["export"] = it.checkState() == Qt.Checked
        elif c == 2:
            h["title"] = it.text().strip() or h["title"]
        elif c == 3:
            try:
                h["segments"] = parse_seg_text(it.text(), res["duration"])
                self.notify("Đã cập nhật đoạn cắt – bấm “Xuất clip đã chọn” để cắt lại.", "ok")
            except Exception:  # noqa
                self.notify("Đoạn cắt không hợp lệ. Mẫu: 00:12.5 – 00:40; 01:05 – 01:20", "err")
            self.table.blockSignals(True)
            it.setText(seg_text(h["segments"]))
            self.table.item(r, 4).setText(f"{sum(b - a for a, b in h['segments']):.0f}s")
            self.table.blockSignals(False)
        self._show_detail()

    def _sel_highlight(self):
        res = self.results.get(self.current)
        rows = self.table.selectionModel().selectedRows() if res else []
        if not rows:
            return None
        return res["highlights"][rows[0].row()]

    def _show_detail(self):
        h = self._sel_highlight()
        if not h:
            self.detail.clear()
            return
        f = h.get("file")
        self.detail.setHtml(
            f"<div style='color:#EDEDF0'>"
            f"<b style='color:{theme.ORANGE}'>Hook:</b> {h['hook']}<br>"
            f"<b style='color:{theme.ORANGE}'>Caption:</b> {h['caption']}<br>"
            f"<b style='color:{theme.ORANGE}'>Vì sao chọn:</b> <span style='color:#B5B5BE'>{h['reason']}</span>"
            + (f"<br><b style='color:{theme.GREEN}'>Đã xuất:</b> {os.path.basename(f)}" if f else "") + "</div>")

    def copy_caption(self):
        h = self._sel_highlight()
        if h:
            QGuiApplication.clipboard().setText(h["caption"] or h["title"])
            self.notify("Đã copy caption", "ok")

    def open_folder(self):
        if self.current:
            d = self._video_dir(self.current, self.out.value())
            if os.path.isdir(d):
                open_path(d)
                return
        d = self.out.value()
        os.makedirs(d, exist_ok=True)
        open_path(d)

    def _enable_result_buttons(self):
        has = bool(self.current and self.current in self.results)
        self.export_btn.setEnabled(has and self.job is None)
        self.copy_btn.setEnabled(has)
