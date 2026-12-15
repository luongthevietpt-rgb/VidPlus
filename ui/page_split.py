"""Trang TÁCH VIDEO."""
from __future__ import annotations

import os
import time

from PySide6.QtWidgets import QButtonGroup, QCheckBox, QLineEdit, QProgressBar, QRadioButton, QSpinBox

from core import config, effects, media
from core.paths import reveal

from . import theme
from .widgets import (Card, FxToggle, Job, LogBox, Page, PathPicker, ThreadSpin, VideoList, button, hbox, label,
                      list_toolbar, vbox)


class SplitPage(Page):
    def __init__(self, parent=None):
        super().__init__("Tách video", "Cắt nhỏ 1 hoặc nhiều video cùng lúc: chia đều theo số đoạn, theo thời lượng "
                                       "mỗi đoạn hoặc theo mốc thời gian bạn nhập.", parent)
        self.list = VideoList("Kết quả")
        self.list.changed.connect(self._refresh)
        left = Card("Video cần tách", None, "film")
        self.count_lbl = label("0 video", "Badge")
        left.head.addWidget(self.count_lbl)
        left.add(list_toolbar(self.list, self, with_order=False))
        left.add(self.list)

        opt = Card("Cách tách", None, "scissors")
        self.r_parts = QRadioButton("Chia đều thành")
        self.r_dur = QRadioButton("Mỗi đoạn dài")
        self.r_marks = QRadioButton("Theo mốc thời gian")
        grp = QButtonGroup(self)
        for r in (self.r_parts, self.r_dur, self.r_marks):
            grp.addButton(r)
            r.toggled.connect(self._refresh)
        self.parts = QSpinBox()
        self.parts.setRange(2, 500)
        self.parts.setValue(3)
        self.parts.setSuffix(" đoạn")
        self.dur = QLineEdit("60")
        self.dur.setPlaceholderText("giây, vd 60 hoặc 1:30")
        self.marks = QLineEdit()
        self.marks.setPlaceholderText("vd: 0:30, 1:15, 2:40")
        self.r_dur.setChecked(True)
        self.parts.valueChanged.connect(self._refresh)
        self.dur.textChanged.connect(self._refresh)
        self.marks.textChanged.connect(self._refresh)
        quick = hbox(*[self._chip(s) for s in (15, 30, 60, 90, 180)], spacing=4)

        opt.add(hbox(self.r_parts, None, self.parts))
        opt.add(hbox(self.r_dur, None, self.dur))
        opt.add(quick)
        opt.add(self.r_marks)
        opt.add(self.marks)
        opt.add(label("Mỗi mốc là 1 điểm cắt. 3 mốc → 4 đoạn.", "Small"))
        self.accurate = QCheckBox("Cắt chính xác từng giây (render lại)")
        self.accurate.setToolTip("Tắt: siêu tốc, giữ nguyên chất lượng nhưng điểm cắt bám theo keyframe gần nhất (lệch 1–2 giây).\n"
                                 "Bật: điểm cắt chính xác tuyệt đối, chậm hơn vì phải render lại.")
        self.subdir = QCheckBox("Mỗi video lưu vào 1 thư mục riêng")
        self.subdir.setChecked(True)
        opt.add(self.accurate)
        opt.add(self.subdir)
        opt.add(label("Lưu vào", "Field"))
        self.out = PathPicker(os.path.join(config.get("output_dir"), "Tach"))
        opt.add(self.out)
        self.threads = ThreadSpin()
        opt.add(self.threads)
        self.fxbox = FxToggle("fx_split")
        self.fxbox.go_effects.connect(lambda: self.window().go("effects") if hasattr(self.window(), "go") else None)
        opt.add(self.fxbox)
        self.summary = label("", "Muted", wrap=True)
        opt.add(self.summary)
        opt.body.addStretch(1)
        self.start_btn = button("BẮT ĐẦU TÁCH", "scissors", "Primary", color="#120A04")
        self.stop_btn = button("Dừng", "stop", "Danger", color=theme.RED)
        self.stop_btn.hide()
        self.start_btn.clicked.connect(self.start)
        self.stop_btn.clicked.connect(self.stop)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.status = label("Sẵn sàng", "Small")
        opt.add(hbox(self.start_btn, self.stop_btn))
        opt.add(self.bar)
        opt.add(self.status)
        opt.setFixedWidth(360)

        self.logbox = LogBox()
        self.logbox.setFixedHeight(130)
        self.root.addLayout(hbox(vbox(left, self.logbox, spacing=12), opt, spacing=16), 1)
        self._refresh()

    def _chip(self, sec):
        b = button(f"{sec}s" if sec < 60 else f"{sec // 60}p" + (f"{sec % 60}" if sec % 60 else ""), None, "Seg")
        b.clicked.connect(lambda: (self.r_dur.setChecked(True), self.dur.setText(str(sec))))
        return b

    def _params(self):
        if self.r_parts.isChecked():
            return "parts", self.parts.value()
        if self.r_dur.isChecked():
            return "duration", media.parse_time(self.dur.text())
        vals = [media.parse_time(x) for x in self.marks.text().replace(";", ",").split(",") if x.strip()]
        if not vals:
            raise ValueError("Chưa nhập mốc thời gian.")
        return "marks", vals

    def _refresh(self, *_):
        if not hasattr(self, "summary"):
            return
        self.parts.setEnabled(self.r_parts.isChecked())
        self.dur.setEnabled(self.r_dur.isChecked())
        self.marks.setEnabled(self.r_marks.isChecked())
        n = len(self.list.paths())
        self.count_lbl.setText(f"{n} video")
        try:
            mode, val = self._params()
            if mode == "parts":
                txt = f"Mỗi video → {val} đoạn bằng nhau."
            elif mode == "duration":
                txt = f"Mỗi đoạn dài {media.fmt_time(val)}."
                tot = self.list.total_duration()
                if tot and val > 0:
                    est = sum(int(((self.list.info.get(p) or {}).get("duration", 0) or 0) // val) + 1 for p in self.list.paths())
                    txt += f" Ước tính ~{est} đoạn."
            else:
                txt = f"{len(val)} điểm cắt → {len(val) + 1} đoạn mỗi video."
            self.summary.setText(txt)
        except Exception:  # noqa
            self.summary.setText(f"<span style='color:{theme.RED}'>Thời gian nhập chưa đúng (vd 90, 1:30, 01:02:03).</span>")

    def start(self):
        paths = self.list.paths()
        if not paths:
            self.notify("Chưa có video để tách.", "err")
            return
        try:
            mode, val = self._params()
        except Exception as e:  # noqa
            self.notify(f"Thông số chưa đúng: {e}", "err")
            return
        fx, err = self.fxbox.enabled_fx()
        if err:
            self.notify(err, "err")
            return
        if not self.licensed():
            return
        outdir, accurate, subdir = self.out.value(), self.accurate.isChecked(), self.subdir.isChecked()

        threads = self.threads.value()

        def work(job: Job):
            weights = [max(1.0, (self.list.info.get(p) or {}).get("duration", 1) or 1) for p in paths]
            if fx:
                job.message.emit("✨ Áp dụng hiệu ứng cho từng đoạn: " + effects.summary(fx))
            if len(paths) > 1:
                job.message.emit(f"⚙ {len(paths)} video · chạy {min(threads, len(paths))} luồng cùng lúc")

            def one(p, cb):
                job.message.emit(f"▶ {os.path.basename(p)}")
                d = os.path.join(outdir, media.safe_name(os.path.splitext(os.path.basename(p))[0], 80)) if subdir else outdir
                self._status_sig(p, "đang tách…", theme.ORANGE)
                t0 = time.time()
                try:
                    outs = media.split(p, d, mode, val, accurate, progress=(lambda x: cb(0.25 * x)) if fx else cb,
                                       log=job.message.emit, cancel=job.cancel)
                    if fx:
                        done = []
                        for k, part in enumerate(outs):
                            tmp = effects.tmp_name(part)
                            os.replace(part, tmp)
                            final = os.path.splitext(part)[0] + ".mp4"
                            effects.finish(tmp, final, fx, k, progress=lambda x, k=k: cb(0.25 + 0.75 * (k + x) / len(outs)),
                                           cancel=job.cancel)
                            done.append(final)
                        outs = done
                except media.Cancelled:
                    raise
                except Exception as e:  # noqa
                    job.message.emit(f"❌ {os.path.basename(p)}: {e}")
                    self._status_sig(p, "lỗi", theme.RED)
                    raise
                job.message.emit(f"✅ {len(outs)} đoạn ({time.time() - t0:.1f}s) → {d}")
                self._status_sig(p, f"✓ {len(outs)} đoạn", theme.GREEN)
                return outs

            if not fx:
                res = media.run_parallel(paths, one, threads, job.report, job.cancel, weights)
                return [f for _, r in res if isinstance(r, list) for f in r]

            # Có hiệu ứng: mỗi đoạn được cắt + thêm hiệu ứng trong 1 lần, mọi đoạn chạy song song.
            tasks, per_video = [], {}
            for p in paths:
                try:
                    bounds = media.split_bounds(p, mode, val)
                except Exception as e:  # noqa
                    job.message.emit(f"❌ {os.path.basename(p)}: {e}")
                    self._status_sig(p, "lỗi", theme.RED)
                    continue
                stem = media.safe_name(os.path.splitext(os.path.basename(p))[0], 80)
                d = os.path.join(outdir, stem) if subdir else outdir
                os.makedirs(d, exist_ok=True)
                n = len(bounds) - 1
                per_video[p] = {"n": n, "done": 0, "fail": 0, "t0": time.time(), "dir": d}
                job.message.emit(f"✂️ {os.path.basename(p)} → {n} đoạn (cắt chính xác + hiệu ứng)")
                self._status_sig(p, f"0/{n} đoạn…", theme.ORANGE)
                for k in range(n):
                    out = media.unique_path(os.path.join(d, f"{stem}_part{k + 1:02d}.mp4"))
                    tasks.append((p, k, bounds[k], bounds[k + 1], out))
            if not tasks:
                return []
            job.message.emit(f"⚙ {len(tasks)} đoạn · chạy {min(threads, len(tasks))} luồng cùng lúc")

            def one_part(t, cb):
                p, k, s0, e0, out = t
                try:
                    effects.process(p, out, fx, effects.pick_music(fx, out, k), progress=cb, cancel=job.cancel,
                                    start=s0, length=e0 - s0)
                except media.Cancelled:
                    raise
                except Exception as e:  # noqa
                    per_video[p]["fail"] += 1
                    job.message.emit(f"❌ {os.path.basename(out)}: {e}")
                    raise
                v = per_video[p]
                v["done"] += 1
                self._status_sig(p, f"{v['done']}/{v['n']} đoạn…" if v["done"] < v["n"] else f"✓ {v['n']} đoạn",
                                 theme.ORANGE if v["done"] < v["n"] else theme.GREEN)
                if v["done"] + v["fail"] == v["n"]:
                    job.message.emit(f"✅ {os.path.basename(p)}: {v['done']} đoạn ({time.time() - v['t0']:.0f}s) → {v['dir']}")
                return out

            res = media.run_parallel(tasks, one_part, threads, job.report, job.cancel,
                                     [max(0.5, t[3] - t[2]) for t in tasks])
            return [r for _, r in res if isinstance(r, str)]

        self.job = Job(work)
        self.job.progress.connect(lambda p: self.bar.setValue(int(p * 1000)))
        self.job.message.connect(self.logbox.log)
        self.job.message.connect(lambda m: self.status.setText(m[:80]))
        self.job.item.connect(self.list.set_status)
        self.job.finished.connect(self._done)
        self.job.failed.connect(self._failed)
        self.job.cancelled.connect(self._cancelled)
        self._set_running(True)
        self.job.start()

    def _status_sig(self, p, text, color):
        self.job.item.emit(p, text, color)

    def _set_running(self, on):
        self.start_btn.setVisible(not on)
        self.stop_btn.setVisible(on)
        for w in (self.list, self.parts, self.dur, self.marks, self.accurate, self.subdir, self.out,
                  self.r_parts, self.r_dur, self.r_marks):
            w.setEnabled(not on)
        if not on:
            self._refresh()

    def stop(self):
        if self.job:
            self.job.stop()

    def _done(self, outs):
        self.job = None
        self._set_running(False)
        self.bar.setValue(1000)
        self.status.setText(f"Hoàn tất – {len(outs)} đoạn")
        self.logbox.log(f"🎉 Hoàn tất! Đã tạo {len(outs)} đoạn video.")
        self.notify(f"Tách xong {len(outs)} đoạn", "ok")
        if outs:
            reveal(outs[0])

    def _failed(self, err):
        self.job = None
        self._set_running(False)
        self.logbox.log("❌ " + err)
        self.status.setText("Lỗi – xem nhật ký")
        self.notify("Có lỗi khi tách – xem nhật ký", "err")

    def _cancelled(self):
        self.job = None
        self._set_running(False)
        self.status.setText("Đã dừng")
        self.logbox.log("⏹ Đã dừng theo yêu cầu.")
