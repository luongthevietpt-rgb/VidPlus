"""Trang GHÉP VIDEO."""
from __future__ import annotations

import os
import random
import re
import time

from PySide6.QtWidgets import QCheckBox, QComboBox, QProgressBar, QSpinBox, QWidget

from core import config, effects, media
from core.paths import reveal

from . import theme
from .widgets import (Card, FxToggle, Job, LogBox, Page, PathPicker, Segmented, ThreadSpin, VideoList, button, hbox,
                      label, list_toolbar, vbox)

GROUP_MODES = {
    "all": "Ghép tất cả thành 1 video",
    "every": "Cứ N video ghép thành 1",
    "folder": "Theo thư mục (mỗi thư mục 1 video)",
    "name": "Theo tên (cùng tên, khác số thứ tự)",
}
MERGE_MODES = {"auto": "Tự động", "copy": "Siêu tốc", "reencode": "Render lại"}
FITS = {"pad": "Viền đen", "blur": "Nền mờ", "crop": "Cắt đầy khung"}


def _stem_prefix(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    p = re.sub(r"[\s_\-.#]*\(?\d+\)?$", "", stem).strip(" _-.")
    return p or stem


class MergePage(Page):
    def __init__(self, parent=None):
        super().__init__("Ghép video", "Nối nhiều video thành một – siêu tốc không render lại khi các video cùng định dạng, "
                                       "tự đồng bộ khung hình khi khác nhau.", parent)
        # ---- danh sách
        self.list = VideoList("Nhóm")
        self.list.changed.connect(self._refresh_groups)
        left = Card("Danh sách video", None, "film")
        self.count_lbl = label("0 video", "Badge")
        left.head.addWidget(self.count_lbl)
        self.toolbar = list_toolbar(self.list, self)
        left.add(self.toolbar)
        left.add(self.list)

        # ---- tuỳ chọn
        opt = Card("Cách ghép", None, "layers")
        self.group_mode = QComboBox()
        for k, v in GROUP_MODES.items():
            self.group_mode.addItem(v, k)
        self.every = QSpinBox()
        self.every.setRange(2, 500)
        self.every.setValue(3)
        self.every.setSuffix(" video / nhóm")
        self.drop_short = QCheckBox("Bỏ nhóm cuối nếu không đủ N video")
        self.shuffle = QCheckBox("Xáo trộn thứ tự video trong mỗi nhóm")
        self.group_mode.currentIndexChanged.connect(self._refresh_groups)
        self.every.valueChanged.connect(self._refresh_groups)
        self.drop_short.toggled.connect(self._refresh_groups)

        self.mode = Segmented(MERGE_MODES, config.get("merge_mode", "auto"))
        self.mode.changed.connect(self._mode_changed)
        self.mode_hint = label("", "Small", wrap=True)
        self.res = QComboBox()
        for k, v in media.RES_PRESETS.items():
            self.res.addItem(v, k)
        self.fit = Segmented(FITS, "blur")
        self.res.currentIndexChanged.connect(self._mode_changed)
        self.out = PathPicker(os.path.join(config.get("output_dir"), "Ghep"))

        opt.add(label("Chia nhóm", "Field"))
        opt.add(self.group_mode)
        self.every_row = QWidget()
        self.every_row.setLayout(vbox(self.every, self.drop_short, spacing=6))
        opt.add(self.every_row)
        opt.add(self.shuffle)
        opt.add(label("Kiểu ghép", "Field"))
        opt.add(self.mode)
        opt.add(self.mode_hint)
        self.res_box = QWidget()
        self.res_box.setLayout(vbox(label("Khung hình đầu ra", "Field"), self.res, self.fit, spacing=6))
        opt.add(self.res_box)
        opt.add(label("Lưu vào", "Field"))
        opt.add(self.out)
        self.threads = ThreadSpin()
        opt.add(self.threads)
        self.fxbox = FxToggle("fx_merge")
        self.fxbox.go_effects.connect(lambda: self.window().go("effects") if hasattr(self.window(), "go") else None)
        opt.add(self.fxbox)
        self.summary = label("", "Muted", wrap=True)
        opt.add(self.summary)
        opt.body.addStretch(1)
        self.start_btn = button("BẮT ĐẦU GHÉP", "play", "Primary", color="#120A04")
        self.stop_btn = button("Dừng", "stop", "Danger", color=theme.RED)
        self.stop_btn.hide()
        self.start_btn.clicked.connect(self.start)
        self.stop_btn.clicked.connect(self.stop)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFormat("%p%")
        self.bar.setValue(0)
        self.status = label("Sẵn sàng", "Small")
        opt.add(hbox(self.start_btn, self.stop_btn))
        opt.add(self.bar)
        opt.add(self.status)
        opt.setFixedWidth(360)

        self.logbox = LogBox()
        self.logbox.setFixedHeight(130)
        self.root.addLayout(hbox(vbox(left, self.logbox, spacing=12), opt, spacing=16), 1)
        self.outputs = []
        self._mode_changed()
        self._refresh_groups()

    # ---------------------------------------------------------------- nhóm
    def groups(self):
        paths = self.list.paths()
        mode = self.group_mode.currentData()
        groups = []
        if not paths:
            return groups
        if mode == "all":
            groups = [("Video_ghep_" + time.strftime("%Y%m%d_%H%M%S"), paths)]
        elif mode == "every":
            n = self.every.value()
            for i in range(0, len(paths), n):
                chunk = paths[i:i + n]
                if len(chunk) < n and self.drop_short.isChecked() and i:
                    break
                groups.append((f"Nhom_{i // n + 1:02d}", chunk))
        elif mode == "folder":
            order = {}
            for p in paths:
                order.setdefault(os.path.dirname(p), []).append(p)
            groups = [(os.path.basename(d) or "Goc", ps) for d, ps in order.items()]
        else:
            order = {}
            for p in paths:
                order.setdefault(_stem_prefix(p), []).append(p)
            groups = list(order.items())
        return groups

    def _refresh_groups(self):
        mode = self.group_mode.currentData()
        self.every_row.setVisible(mode == "every")
        groups = self.groups()
        label_of = {}
        for gi, (name, ps) in enumerate(groups):
            for p in ps:
                label_of[p] = f"{gi + 1}. {name}" if mode != "all" else "1"
        for p in self.list.paths():
            self.list.set_status(p, label_of.get(p, "— bỏ qua"), theme.ORANGE if p in label_of else theme.MUTED)
        n = len(self.list.paths())
        self.count_lbl.setText(f"{n} video")
        tot = self.list.total_duration()
        if n:
            self.summary.setText(f"→ Sẽ tạo <b style='color:{theme.ORANGE}'>{len(groups)}</b> video ghép"
                                 f" · tổng thời lượng {media.fmt_time(tot)}")
        else:
            self.summary.setText("Thêm ít nhất 2 video để ghép.")

    def _mode_changed(self, *_):
        m = self.mode.value()
        config.set("merge_mode", m)
        hints = {"auto": "Cùng định dạng → ghép siêu tốc giữ 100% chất lượng; khác nhau → tự render lại cho khớp.",
                 "copy": "Không render lại – nhanh nhất. Chỉ dùng khi các video cùng độ phân giải, cùng codec.",
                 "reencode": "Đồng bộ khung hình, fps, âm thanh cho mọi video. Chậm hơn nhưng luôn chuẩn."}
        self.mode_hint.setText(hints[m])
        self.res_box.setVisible(m != "copy")
        self.fit.setVisible(self.res.currentData() != "first")

    # ---------------------------------------------------------------- chạy
    def start(self):
        groups = [(n, ps) for n, ps in self.groups() if ps]
        if not groups:
            self.notify("Chưa có video nào trong danh sách.", "err")
            return
        if all(len(ps) < 2 for _, ps in groups):
            self.notify("Mỗi nhóm cần ít nhất 2 video để ghép.", "err")
            return
        fx, err = self.fxbox.enabled_fx()
        if err:
            self.notify(err, "err")
            return
        if not self.licensed():
            return
        outdir = self.out.value() or os.path.join(config.get("output_dir"), "Ghep")
        mode, res, fit, shuffle = self.mode.value(), self.res.currentData(), self.fit.value(), self.shuffle.isChecked()
        self.outputs = []

        threads = self.threads.value()

        def work(job: Job):
            todo = []
            for name, ps in groups:
                if len(ps) < 2:
                    job.message.emit(f"Bỏ qua nhóm “{name}” (chỉ có 1 video).")
                    continue
                ps = list(ps)
                if shuffle:
                    random.shuffle(ps)
                todo.append((name, ps))
            weights = [sum((self.list.info.get(p) or {}).get("duration", 1) or 1 for p in ps) for _, ps in todo]
            names = {}
            for name, _ps in todo:  # đặt tên file trước để các luồng không trùng tên
                out = media.unique_path(os.path.join(outdir, media.safe_name(name, 80) + ".mp4"))
                while out in names.values():
                    out = out[:-4] + "_2.mp4"
                names[name] = out
            if len(todo) > 1:
                job.message.emit(f"⚙ {len(todo)} nhóm · chạy {min(threads, len(todo))} luồng cùng lúc")

            if fx:
                job.message.emit("✨ Áp dụng hiệu ứng: " + effects.summary(fx))

            def one(item, cb):
                name, ps = item
                out = names[name]
                job.message.emit(f"▶ Nhóm “{name}” ({len(ps)} video)")
                t0 = time.time()
                try:
                    if fx:
                        tmp = effects.tmp_name(out)
                        media.merge(ps, tmp, mode, res, fit, progress=lambda p: cb(0.4 * p), log=job.message.emit,
                                    cancel=job.cancel)
                        effects.finish(tmp, out, fx, todo.index(item), progress=lambda p: cb(0.4 + 0.6 * p),
                                       cancel=job.cancel)
                    else:
                        media.merge(ps, out, mode, res, fit, progress=cb, log=job.message.emit, cancel=job.cancel)
                except media.Cancelled:
                    raise
                except Exception as e:  # noqa
                    job.message.emit(f"❌ Nhóm “{name}”: {e}")
                    raise
                job.message.emit(f"✅ Xong: {os.path.basename(out)} ({time.time() - t0:.1f}s)")
                return out

            res_ = media.run_parallel(todo, one, threads, job.report, job.cancel, weights)
            return [r for _, r in res_ if isinstance(r, str)]

        self._run(work)

    def _run(self, work):
        self.job = Job(work)
        self.job.progress.connect(lambda p: self.bar.setValue(int(p * 1000)))
        self.job.message.connect(self.logbox.log)
        self.job.message.connect(lambda m: self.status.setText(m[:80]))
        self.job.finished.connect(self._done)
        self.job.failed.connect(self._failed)
        self.job.cancelled.connect(self._cancelled)
        self._set_running(True)
        self.bar.setValue(0)
        self.job.start()

    def _set_running(self, on):
        self.start_btn.setVisible(not on)
        self.stop_btn.setVisible(on)
        for w in (self.list, self.group_mode, self.every, self.mode, self.res, self.fit, self.out, self.shuffle):
            w.setEnabled(not on)

    def stop(self):
        if self.job:
            self.job.stop()
            self.status.setText("Đang dừng…")

    def _done(self, outs):
        self.job = None
        self._set_running(False)
        self.bar.setValue(1000)
        self.status.setText(f"Hoàn tất {len(outs)} video")
        self.logbox.log(f"🎉 Hoàn tất! Đã tạo {len(outs)} video.")
        self.notify(f"Ghép xong {len(outs)} video", "ok")
        if outs:
            reveal(outs[-1])

    def _failed(self, err):
        self.job = None
        self._set_running(False)
        self.status.setText("Lỗi – xem nhật ký")
        self.logbox.log("❌ " + err)
        self.notify("Có lỗi khi ghép – xem nhật ký", "err")

    def _cancelled(self):
        self.job = None
        self._set_running(False)
        self.status.setText("Đã dừng")
        self.logbox.log("⏹ Đã dừng theo yêu cầu.")
