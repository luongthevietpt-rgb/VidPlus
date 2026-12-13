"""Trang BIẾN ĐỔI VIDEO – ảnh chìm, logo chạy, lật / xoay / co kéo / nghiêng, khung + tỉ lệ, nhạc nền (hàng loạt)."""
from __future__ import annotations

import os
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QLabel, QLineEdit, QListWidget, QProgressBar,
                               QScrollArea, QSizePolicy, QSplitter, QWidget)

from core import config, effects, media
from core.paths import TEMP, reveal

from . import theme
from .widgets import (Card, FilePick, Job, LogBox, Page, PathPicker, SliderRow, ThreadSpin, VideoList, button, hbox,
                      label, list_toolbar, vbox)


class EffectsPage(Page):
    def __init__(self, parent=None):
        super().__init__("Biến đổi video", "Làm mới video hàng loạt: ảnh chìm, logo chạy quanh màn hình, lật – xoay – co kéo – "
                                           "nghiêng, đổi khung hình, chèn nhạc nền. Thiết lập ở đây cũng dùng cho Ghép, Tách, AI Highlight "
                                           "khi bật “Áp dụng hiệu ứng”.", parent)
        fx = dict(effects.DEFAULTS)
        fx.update(config.get("fx") or {})

        # =========================================== cột trái: danh sách + xem trước
        self.list = VideoList("Trạng thái")
        self.list.changed.connect(lambda: self.count_lbl.setText(f"{len(self.list.paths())} video"))
        self.list.itemSelectionChanged.connect(lambda: self.preview(silent=True))
        vcard = Card("Video cần biến đổi", None, "film")
        self.count_lbl = label("0 video", "Badge")
        vcard.head.addWidget(self.count_lbl)
        self.toolbar = list_toolbar(self.list, self, with_order=False)
        vcard.add(self.toolbar)
        vcard.add(self.list)

        pcard = Card("Xem trước", None, "eye")
        self.prev_btn = button("Xem trước khung hình", "refresh", None, None, theme.ORANGE)
        self.prev_btn.clicked.connect(lambda: self.preview(silent=False))
        pcard.head.addWidget(self.prev_btn)
        self.prev_img = QLabel("Chọn 1 video rồi bấm “Xem trước” để thấy kết quả trước khi chạy.")
        self.prev_img.setAlignment(Qt.AlignCenter)
        self.prev_img.setObjectName("Muted")
        self.prev_img.setMinimumHeight(160)
        self.prev_img.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        pcard.add(self.prev_img)
        self._prev_pm = None

        self.logbox = LogBox()
        self.logbox.setFixedHeight(110)
        left = QSplitter(Qt.Vertical)
        left.addWidget(vcard)
        left.addWidget(pcard)
        left.setSizes([300, 320])
        left.setChildrenCollapsible(False)

        # =========================================== cột phải: tuỳ chọn
        col = QWidget()
        col.setObjectName("Page")
        cl = vbox(spacing=12)
        col.setLayout(cl)

        # --- ảnh chìm
        c1 = Card("Ảnh chìm phủ video", "Phủ 1 ảnh mờ lên toàn khung để video khác bản gốc. Mặc định 3% gần như không nhìn thấy.", "image")
        self.ov_on = QCheckBox("Bật")
        self.ov_on.setChecked(fx["overlay_on"])
        c1.head.addWidget(self.ov_on)
        self.ov_img = FilePick(fx["overlay_img"])
        self.ov_op = SliderRow("Độ đậm (opacity)", 0, 100, fx["overlay_opacity"], " %", 1, 0)
        c1.add(self.ov_img)
        c1.add(self.ov_op)
        cl.addWidget(c1)

        # --- logo chạy
        c2 = Card("Logo chạy quanh màn hình", "Logo tự di chuyển, chạm cạnh thì nảy lại – chống quét trùng, chống lấy cắp video.", "move")
        self.lg_on = QCheckBox("Bật")
        self.lg_on.setChecked(fx["logo_on"])
        c2.head.addWidget(self.lg_on)
        self.lg_img = FilePick(fx["logo_img"], placeholder="Chọn logo (PNG nền trong suốt)…")
        self.lg_speed = SliderRow("Tốc độ chạy (% bề ngang khung / giây) – mặc định 10 là vừa mắt", 1, 60, fx["logo_speed"], "", 1, 0)
        self.lg_size = SliderRow("Cỡ logo (% bề ngang khung)", 3, 40, fx["logo_size"], " %", 1, 0)
        self.lg_op = SliderRow("Độ đậm logo", 5, 100, fx["logo_opacity"], " %", 1, 0)
        for w in (self.lg_img, self.lg_speed, self.lg_size, self.lg_op):
            c2.add(w)
        cl.addWidget(c2)

        # --- biến hình
        c3 = Card("Lật · Xoay · Co kéo · Nghiêng", None, "refresh")
        self.hflip = QCheckBox("Lật ngang (gương)")
        self.vflip = QCheckBox("Lật dọc")
        self.hflip.setChecked(fx["hflip"])
        self.vflip.setChecked(fx["vflip"])
        c3.add(hbox(self.hflip, self.vflip, None))
        self.rot = SliderRow("Xoay (độ, âm = ngược chiều kim đồng hồ; 90/180/270 xoay hẳn)", -180, 180, fx["rotate"], "°", 0.5, 1)
        self.sx = SliderRow("Co kéo ngang", 50, 150, fx["stretch_x"], " %", 1, 0)
        self.sy = SliderRow("Co kéo dọc", 50, 150, fx["stretch_y"], " %", 1, 0)
        self.kx = SliderRow("Nghiêng ngang", -30, 30, fx["skew_x"], "°", 0.5, 1)
        self.ky = SliderRow("Nghiêng dọc", -30, 30, fx["skew_y"], "°", 0.5, 1)
        self.zoom = QCheckBox("Tự phóng nhẹ để không lộ góc đen khi xoay / nghiêng")
        self.zoom.setChecked(fx["zoom_fill"])
        for w in (self.rot, self.sx, self.sy, self.kx, self.ky, self.zoom):
            c3.add(w)
        reset = button("Đặt lại biến hình", "refresh", "Ghost")
        reset.clicked.connect(self._reset_transform)
        c3.add(hbox(None, reset))
        cl.addWidget(c3)

        # --- khung & tỉ lệ
        c4 = Card("Khung & tỉ lệ khung hình", None, "frame")
        self.aspect = QComboBox()
        for k, (t, _s) in effects.ASPECTS.items():
            self.aspect.addItem(t, k)
        self.aspect.setCurrentIndex(max(0, self.aspect.findData(fx["aspect"])))
        self.fit = QComboBox()
        for k, t in effects.FITS.items():
            self.fit.addItem(t, k)
        self.fit.setCurrentIndex(max(0, self.fit.findData(fx["fit"])))
        self.vscale = SliderRow("Cỡ video trong khung (giảm để lộ ảnh khung xung quanh)", 40, 100, fx["video_scale"], " %", 1, 0)
        self.fr_on = QCheckBox("Chèn ảnh khung (PNG nền trong suốt)")
        self.fr_on.setChecked(fx["frame_on"])
        self.fr_img = FilePick(fx["frame_img"], placeholder="Chọn ảnh khung PNG…")
        c4.add(label("Tỉ lệ đầu ra", "Field"))
        c4.add(self.aspect)
        c4.add(label("Cách lấp khung", "Field"))
        c4.add(self.fit)
        c4.add(self.vscale)
        c4.add(self.fr_on)
        c4.add(self.fr_img)
        cl.addWidget(c4)

        # --- nhạc nền
        c5 = Card("Nhạc nền", "Nhạc tự cắt vừa khít thời lượng video; nhạc ngắn hơn video thì tự lặp lại.", "music")
        self.mu_on = QCheckBox("Bật")
        self.mu_on.setChecked(fx["music_on"])
        c5.head.addWidget(self.mu_on)
        self.mu_list = QListWidget()
        self.mu_list.setFixedHeight(82)
        for f in fx["music_files"]:
            self.mu_list.addItem(f)
        madd = button("Thêm nhạc", "plus", None, None, theme.ORANGE)
        mdel = button("", "x", "Ghost", "Bỏ bài đang chọn")
        madd.clicked.connect(self._add_music)
        mdel.clicked.connect(lambda: [self.mu_list.takeItem(self.mu_list.row(i)) for i in self.mu_list.selectedItems()])
        self.mu_rand = QCheckBox("Nhiều bài → mỗi video chọn ngẫu nhiên 1 bài")
        self.mu_rand.setChecked(fx["music_random"])
        self.mu_vol = SliderRow("Âm lượng nhạc nền – mặc định 15% (nghe rõ, không lấn tiếng nói)", 0, 200, fx["music_volume"], " %", 1, 0)
        self.or_vol = SliderRow("Âm lượng tiếng gốc của video", 0, 200, fx["orig_volume"], " %", 1, 0)
        self.mu_fade = QCheckBox("Nhạc to dần đầu video, nhỏ dần cuối video")
        self.mu_fade.setChecked(fx["music_fade"])
        c5.add(self.mu_list)
        c5.add(hbox(madd, mdel, None))
        for w in (self.mu_rand, self.mu_vol, self.or_vol, self.mu_fade):
            c5.add(w)
        cl.addWidget(c5)

        # --- xuất
        c6 = Card("Xuất video", None, "zap")
        self.threads = ThreadSpin()
        self.suffix = QLineEdit(fx["suffix"])
        self.suffix.setPlaceholderText("_vp")
        self.out = PathPicker(os.path.join(config.get("output_dir"), "BienDoi"))
        c6.add(self.threads)
        c6.add(hbox(label("Thêm vào tên file", "Field"), None, self.suffix))
        c6.add(label("Lưu vào", "Field"))
        c6.add(self.out)
        cl.addWidget(c6)
        cl.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(col)
        col.setMaximumWidth(392)
        for w in (self.ov_img, self.lg_img, self.fr_img, self.aspect, self.fit, self.out, self.mu_list):
            w.setSizePolicy(QSizePolicy.Ignored, w.sizePolicy().verticalPolicy())

        self.start_btn = button("BẮT ĐẦU BIẾN ĐỔI", "wand", "Primary", color="#120A04")
        self.stop_btn = button("Dừng", "stop", "Danger", color=theme.RED)
        self.stop_btn.hide()
        self.start_btn.clicked.connect(self.start)
        self.stop_btn.clicked.connect(self.stop)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.status = label("Sẵn sàng", "Small", wrap=True)
        right = QWidget()
        right.setFixedWidth(404)
        right.setLayout(vbox(scroll, hbox(self.start_btn, self.stop_btn), self.bar, self.status, spacing=8))
        self.root.addLayout(hbox(vbox(left, self.logbox, spacing=12), right, spacing=16), 1)

    # ------------------------------------------------------------------ tiện ích
    def _reset_transform(self):
        self.hflip.setChecked(False)
        self.vflip.setChecked(False)
        for w, v in ((self.rot, 0), (self.sx, 100), (self.sy, 100), (self.kx, 0), (self.ky, 0)):
            w.set(v)

    def _add_music(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Chọn nhạc nền", "",
                                             "Âm thanh (" + " ".join("*" + e for e in sorted(effects.AUDIO_EXT)) + ")")
        have = {self.mu_list.item(i).text() for i in range(self.mu_list.count())}
        for f in fs:
            f = os.path.normpath(f)
            if f not in have:
                self.mu_list.addItem(f)
        if fs:
            self.mu_on.setChecked(True)

    def fx(self) -> dict:
        return {
            "overlay_on": self.ov_on.isChecked(), "overlay_img": self.ov_img.value(), "overlay_opacity": self.ov_op.value(),
            "logo_on": self.lg_on.isChecked(), "logo_img": self.lg_img.value(), "logo_size": self.lg_size.value(),
            "logo_opacity": self.lg_op.value(), "logo_speed": self.lg_speed.value(),
            "hflip": self.hflip.isChecked(), "vflip": self.vflip.isChecked(), "rotate": self.rot.value(),
            "stretch_x": self.sx.value(), "stretch_y": self.sy.value(), "skew_x": self.kx.value(), "skew_y": self.ky.value(),
            "zoom_fill": self.zoom.isChecked(), "aspect": self.aspect.currentData(), "fit": self.fit.currentData(),
            "frame_on": self.fr_on.isChecked(), "frame_img": self.fr_img.value(), "video_scale": self.vscale.value(),
            "music_on": self.mu_on.isChecked(),
            "music_files": [self.mu_list.item(i).text() for i in range(self.mu_list.count())],
            "music_random": self.mu_rand.isChecked(), "music_volume": self.mu_vol.value(),
            "orig_volume": self.or_vol.value(), "music_fade": self.mu_fade.isChecked(),
            "suffix": self.suffix.text().strip() or "_vp",
        }

    def _check(self, fx) -> str | None:
        return effects.check(fx)

    def save_fx(self):
        config.set("fx", self.fx())

    def hideEvent(self, e):
        # rời trang → lưu thiết lập để Ghép / Tách / AI Highlight dùng chung
        self.save_fx()
        super().hideEvent(e)

    # ------------------------------------------------------------------ xem trước
    def preview(self, silent=False):
        its = self.list.selectedItems()
        path = its[0].data(1, Qt.UserRole) if its else (self.list.paths() or [None])[0]
        if not path:
            if not silent:
                self.notify("Thêm 1 video để xem trước.", "err")
            return
        fx = self.fx()
        err = self._check(fx)
        if err:
            if not silent:
                self.notify(err, "err")
            return
        out = os.path.join(TEMP, f"preview_{int(time.time() * 1000)}.jpg")
        self.prev_btn.setEnabled(False)
        self.prev_img.setText("Đang dựng ảnh xem trước…")
        job = Job(lambda j: effects.preview(path, fx, out))
        job.finished.connect(lambda p: self._show_prev(p))
        job.failed.connect(lambda e: (self.prev_img.setText("Không xem trước được: " + e[:200]),
                                      self.prev_btn.setEnabled(True)))
        self._pjob = job.start()

    def _show_prev(self, p):
        self.prev_btn.setEnabled(True)
        pm = QPixmap(p)
        try:
            os.remove(p)
        except OSError:
            pass
        if pm.isNull():
            self.prev_img.setText("Không đọc được ảnh xem trước.")
            return
        self._prev_pm = pm
        self._fit_prev()

    def _fit_prev(self):
        if self._prev_pm is not None:
            self.prev_img.setPixmap(self._prev_pm.scaled(self.prev_img.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_prev()

    # ------------------------------------------------------------------ chạy
    def start(self):
        paths = self.list.paths()
        if not paths:
            self.notify("Hãy thêm video cần biến đổi.", "err")
            return
        fx = self.fx()
        err = self._check(fx)
        if err:
            self.notify(err, "err")
            return
        if not self.licensed():
            return
        config.set("fx", fx)
        outdir = self.out.value() or os.path.join(config.get("output_dir"), "BienDoi")
        threads = self.threads.value()

        def work(job: Job):
            job.message.emit(f"▶ Biến đổi {len(paths)} video · {min(threads, len(paths))} luồng · "
                             f"bộ mã hoá: {media.ENCODER_NAMES.get(media.pick_encoder(), '')}")
            weights = [max(1.0, (self.list.info.get(p) or {}).get("duration", 1) or 1) for p in paths]

            def one(p, cb):
                idx = paths.index(p)
                name = os.path.basename(p)
                job.item.emit(p, "đang xử lý…", theme.ORANGE)
                stem = media.safe_name(os.path.splitext(name)[0], 90)
                out = media.unique_path(os.path.join(outdir, stem + fx["suffix"] + ".mp4"))
                music = effects.pick_music(fx, p, idx)
                t0 = time.time()
                try:
                    effects.process(p, out, fx, music, progress=cb, cancel=job.cancel)
                except media.Cancelled:
                    job.item.emit(p, "đã dừng", theme.MUTED)
                    raise
                except Exception as e:  # noqa
                    job.item.emit(p, "lỗi", theme.RED)
                    job.message.emit(f"❌ {name}: {e}")
                    raise
                job.item.emit(p, "✓ xong", theme.GREEN)
                job.message.emit(f"✅ {name} → {os.path.basename(out)} ({time.time() - t0:.0f}s"
                                 + (f", nhạc: {os.path.basename(music)}" if music else "") + ")")
                return out

            res = media.run_parallel(paths, one, threads, job.report, job.cancel, weights)
            outs = [r for _, r in res if isinstance(r, str)]
            fails = [r for _, r in res if isinstance(r, Exception)]
            return {"outs": outs, "fails": len(fails)}

        self.job = Job(work)
        self.job.progress.connect(lambda p: self.bar.setValue(int(p * 1000)))
        self.job.message.connect(self.logbox.log)
        self.job.message.connect(lambda m: self.status.setText(m.strip()[:120]))
        self.job.item.connect(self.list.set_status)
        self.job.finished.connect(self._done)
        self.job.failed.connect(self._failed)
        self.job.cancelled.connect(self._cancelled)
        self._set_running(True)
        self.bar.setValue(0)
        self.job.start()

    def _set_running(self, on):
        self.start_btn.setVisible(not on)
        self.stop_btn.setVisible(on)
        self.list.setEnabled(not on)
        self.prev_btn.setEnabled(not on)

    def stop(self):
        if self.job:
            self.job.stop()
            self.status.setText("Đang dừng…")

    def _done(self, r):
        self.job = None
        self._set_running(False)
        outs, fails = r["outs"], r["fails"]
        self.bar.setValue(1000 if outs else 0)
        msg = f"Xong {len(outs)} video" + (f", {fails} lỗi (xem nhật ký)" if fails else "")
        self.status.setText(msg)
        self.logbox.log("🎉 " + msg)
        self.notify(msg, "ok" if outs and not fails else "err")
        if outs:
            reveal(outs[0])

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
