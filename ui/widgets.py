"""Các thành phần giao diện dùng chung."""
from __future__ import annotations

import concurrent.futures as cf
import os
import random
import threading
import time
import traceback

from PySide6.QtCore import QObject, QPoint, QPropertyAnimation, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QFileDialog, QFrame, QGraphicsOpacityEffect,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QSizePolicy, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from core import media
from core.paths import open_path

from . import theme


# ---------------------------------------------------------------- bố cục
def hbox(*ws, spacing=8, margins=(0, 0, 0, 0)):
    l = QHBoxLayout()
    l.setSpacing(spacing)
    l.setContentsMargins(*margins)
    for w in ws:
        if w is None:
            l.addStretch(1)
        elif isinstance(w, int):
            l.addSpacing(w)
        elif isinstance(w, QWidget):
            l.addWidget(w)
        else:
            l.addLayout(w)
    return l


def vbox(*ws, spacing=8, margins=(0, 0, 0, 0)):
    l = QVBoxLayout()
    l.setSpacing(spacing)
    l.setContentsMargins(*margins)
    for w in ws:
        if w is None:
            l.addStretch(1)
        elif isinstance(w, int):
            l.addSpacing(w)
        elif isinstance(w, QWidget):
            l.addWidget(w)
        else:
            l.addLayout(w)
    return l


def label(text="", name=None, wrap=False):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    l.setWordWrap(wrap)
    return l


def button(text="", icon_name=None, name=None, tip=None, color=theme.TEXT, size=16):
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    if icon_name:
        b.setIcon(theme.icon(icon_name, color, size))
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    return b


def line():
    f = QFrame()
    f.setObjectName("Line")
    return f


class Card(QFrame):
    def __init__(self, title=None, subtitle=None, icon_name=None, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 16, 18, 18)
        self.body.setSpacing(10)
        if title:
            head = QHBoxLayout()
            head.setSpacing(8)
            if icon_name:
                ic = QLabel()
                ic.setPixmap(theme.pixmap_from_svg(theme.icon_svg(icon_name, theme.ORANGE, 18), 18))
                head.addWidget(ic)
            t = QLabel(title)
            t.setObjectName("CardTitle")
            head.addWidget(t)
            head.addStretch(1)
            self.head = head
            self.body.addLayout(head)
            if subtitle:
                s = QLabel(subtitle)
                s.setObjectName("Small")
                s.setWordWrap(True)
                self.body.addWidget(s)

    def add(self, w):
        if isinstance(w, QWidget):
            self.body.addWidget(w)
        else:
            self.body.addLayout(w)
        return w


class Segmented(QWidget):
    """Nhóm nút chọn 1 (dạng tab nhỏ)."""
    changed = Signal(str)

    def __init__(self, options: dict, value=None, parent=None):
        super().__init__(parent)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self._btn = {}
        for k, text in options.items():
            b = QPushButton(text)
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.group.addButton(b)
            lay.addWidget(b)
            self._btn[k] = b
            b.clicked.connect(lambda _=False, key=k: self.changed.emit(key))
        self.set(value if value in options else next(iter(options)))

    def value(self):
        for k, b in self._btn.items():
            if b.isChecked():
                return k
        return None

    def set(self, k):
        if k in self._btn:
            self._btn[k].setChecked(True)


class PathPicker(QWidget):
    changed = Signal(str)

    def __init__(self, value="", folder=True, parent=None):
        super().__init__(parent)
        self.folder = folder
        self.edit = QLineEdit(value)
        self.edit.setPlaceholderText("Chọn thư mục lưu…")
        b = button("", "folder", "Ghost", "Chọn thư mục")
        o = button("", "eye", "Ghost", "Mở thư mục")
        b.clicked.connect(self._pick)
        o.clicked.connect(self._open)
        self.edit.editingFinished.connect(lambda: self.changed.emit(self.value()))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.edit, 1)
        lay.addWidget(b)
        lay.addWidget(o)
        self.edit.setCursorPosition(0)

    def value(self):
        return self.edit.text().strip()

    def set(self, v):
        self.edit.setText(v or "")
        self.edit.setCursorPosition(0)

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu", self.value() or os.path.expanduser("~"))
        if d:
            self.edit.setText(os.path.normpath(d))
            self.changed.emit(self.value())

    def _open(self):
        p = self.value()
        if p:
            os.makedirs(p, exist_ok=True)
            open_path(p)


class LogBox(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMaximumBlockCount(3000)
        self.setPlaceholderText("Nhật ký xử lý sẽ hiện ở đây…")
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSizeF(8.8)
        self.setFont(f)
        self.setStyleSheet("QPlainTextEdit{background:#0E0E11;border:1px solid #222228;border-radius:10px;color:#C9C9D1;padding:8px;}")

    def log(self, msg: str):
        self.appendPlainText(f"[{time.strftime('%H:%M:%S')}] {msg}")
        sb = self.verticalScrollBar()
        sb.setValue(sb.maximum())


# ---------------------------------------------------------------- chạy nền
class Job(QObject):
    """Chạy hàm nặng ở luồng nền, đẩy tiến độ / nhật ký / kết quả về giao diện qua signal."""
    progress = Signal(float)
    message = Signal(str)
    item = Signal(str, str, str)      # đường dẫn, trạng thái, màu
    data = Signal(object)             # dữ liệu trung gian
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn
        self.cancel = threading.Event()
        self._last = 0.0

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def report(self, p: float):
        now = time.time()
        if now - self._last > 0.08 or p >= 1:
            self._last = now
            self.progress.emit(float(p))

    def _run(self):
        try:
            res = self.fn(self)
            if self.cancel.is_set():
                self.cancelled.emit()
            else:
                self.finished.emit(res)
        except media.Cancelled:
            self.cancelled.emit()
        except Exception as e:  # noqa
            traceback.print_exc()
            self.failed.emit(str(e) or e.__class__.__name__)

    def stop(self):
        self.cancel.set()


# ---------------------------------------------------------------- danh sách video (kéo thả)
class VideoList(QTreeWidget):
    changed = Signal()
    _probed = Signal(str, object)

    COLS = ["#", "Tên video", "Thời lượng", "Khung hình", "Dung lượng", "Trạng thái"]

    def __init__(self, extra_col="Trạng thái", parent=None):
        super().__init__(parent)
        cols = self.COLS[:-1] + [extra_col]
        self.setColumnCount(len(cols))
        self.setHeaderLabels(cols)
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(True)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setDropIndicatorShown(True)
        self.setIndentation(0)
        h = self.header()
        h.setStretchLastSection(False)
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for c in range(2, len(cols)):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self._pool = cf.ThreadPoolExecutor(4)
        self._probed.connect(self._on_probed)
        self.info = {}
        self._hover = False

    # --- kéo thả
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            self._hover = True
            self.viewport().update()
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dragLeaveEvent(self, e):
        self._hover = False
        self.viewport().update()
        super().dragLeaveEvent(e)

    def dropEvent(self, e):
        self._hover = False
        if e.mimeData().hasUrls():
            self.add_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
            e.acceptProposedAction()
        self.viewport().update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self.topLevelItemCount() == 0 or self._hover:
            p = QPainter(self.viewport())
            p.setRenderHint(QPainter.Antialiasing)
            r = self.viewport().rect().adjusted(14, 14, -14, -14)
            pen = QPen(QColor(theme.ORANGE if self._hover else "#34343C"))
            pen.setStyle(Qt.DashLine)
            pen.setWidthF(1.6)
            p.setPen(pen)
            p.setBrush(QColor(255, 122, 26, 18) if self._hover else Qt.NoBrush)
            p.drawRoundedRect(r, 14, 14)
            if self.topLevelItemCount() == 0:
                pm = theme.pixmap_from_svg(theme.icon_svg("upload", theme.ORANGE, 44, 1.6), 44)
                cx, cy = r.center().x(), r.center().y()
                p.drawPixmap(QPoint(cx - 22, cy - 60), pm)
                p.setPen(QColor("#FFFFFF"))
                f = QFont(self.font())
                f.setPointSizeF(11.5)
                f.setBold(True)
                p.setFont(f)
                p.drawText(r.adjusted(0, 20, 0, 0), Qt.AlignHCenter | Qt.AlignVCenter, "Kéo thả video hoặc thư mục vào đây")
                f.setPointSizeF(9)
                f.setBold(False)
                p.setFont(f)
                p.setPen(QColor(theme.MUTED))
                p.drawText(r.adjusted(0, 68, 0, 0), Qt.AlignHCenter | Qt.AlignVCenter,
                           "hoặc bấm  “Thêm video”  ·  MP4, MOV, MKV, AVI, WEBM…")
            p.end()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Delete:
            self.remove_selected()
        else:
            super().keyPressEvent(e)

    # --- dữ liệu
    def paths(self):
        return [self.topLevelItem(i).data(1, Qt.UserRole) for i in range(self.topLevelItemCount())]

    def item_for(self, path):
        for i in range(self.topLevelItemCount()):
            it = self.topLevelItem(i)
            if it.data(1, Qt.UserRole) == path:
                return it
        return None

    def add_paths(self, paths):
        files = []
        for p in paths:
            if os.path.isdir(p):
                for root, _dirs, fs in os.walk(p):
                    for f in sorted(fs, key=media.natural_key):
                        if media.is_video(f):
                            files.append(os.path.join(root, f))
            elif os.path.isfile(p) and media.is_video(p):
                files.append(p)
        have = set(self.paths())
        added = 0
        for f in files:
            f = os.path.normpath(f)
            if f in have:
                continue
            have.add(f)
            it = QTreeWidgetItem(["", os.path.basename(f), "…", "…", media.human_size(os.path.getsize(f)), ""])
            it.setData(1, Qt.UserRole, f)
            it.setToolTip(1, f)
            for c in (0, 2, 3, 4):
                it.setTextAlignment(c, Qt.AlignCenter)
            self.addTopLevelItem(it)
            self._pool.submit(self._probe, f)
            added += 1
        self.renumber()
        self.changed.emit()
        return added

    def _probe(self, f):
        try:
            self._probed.emit(f, media.probe(f))
        except Exception as e:  # noqa
            self._probed.emit(f, {"error": str(e)})

    def _on_probed(self, f, inf):
        self.info[f] = inf
        it = self.item_for(f)
        if not it:
            return
        if "error" in inf:
            it.setText(2, "lỗi")
            it.setForeground(2, QColor(theme.RED))
            it.setToolTip(2, inf["error"])
        else:
            it.setText(2, media.fmt_time(inf["duration"]))
            it.setText(3, f"{inf['width']}×{inf['height']}" if inf["width"] else "—")
            if not inf["has_audio"]:
                it.setToolTip(3, "Video không có âm thanh")
        self.changed.emit()

    def renumber(self):
        for i in range(self.topLevelItemCount()):
            self.topLevelItem(i).setText(0, str(i + 1))
        self.viewport().update()

    def set_status(self, path, text, color=None):
        it = self.item_for(path)
        if it:
            col = self.columnCount() - 1
            it.setText(col, text)
            it.setForeground(col, QColor(color or theme.MUTED))

    def remove_selected(self):
        for it in self.selectedItems():
            self.takeTopLevelItem(self.indexOfTopLevelItem(it))
        self.renumber()
        self.changed.emit()

    def clear_all(self):
        self.clear()
        self.renumber()
        self.changed.emit()

    def move(self, delta):
        rows = sorted((self.indexOfTopLevelItem(i) for i in self.selectedItems()), reverse=delta > 0)
        if not rows:
            return
        n = self.topLevelItemCount()
        if (delta < 0 and rows[0] == 0) or (delta > 0 and rows[0] == n - 1):
            return
        moved = []
        for r in rows:
            it = self.takeTopLevelItem(r)
            self.insertTopLevelItem(r + delta, it)
            moved.append(it)
        self.clearSelection()
        for it in moved:
            it.setSelected(True)
        self.renumber()
        self.changed.emit()

    def _reorder(self, key=None, shuffle=False):
        items = [self.takeTopLevelItem(0) for _ in range(self.topLevelItemCount())]
        if shuffle:
            random.shuffle(items)
        else:
            items.sort(key=lambda it: media.natural_key(it.text(1)))
        self.addTopLevelItems(items)
        self.renumber()
        self.changed.emit()

    def sort_name(self):
        self._reorder()

    def shuffle(self):
        self._reorder(shuffle=True)

    def total_duration(self):
        return sum((self.info.get(p) or {}).get("duration", 0) or 0 for p in self.paths())


def list_toolbar(lst: VideoList, parent, with_order=True):
    """Thanh công cụ cho danh sách video."""
    add = button("Thêm video", "plus", None, "Chọn file video (Ctrl+O)", theme.ORANGE)
    addd = button("Thêm thư mục", "folder-plus", None, "Thêm toàn bộ video trong thư mục", theme.ORANGE)

    def pick_files():
        fs, _ = QFileDialog.getOpenFileNames(parent, "Chọn video", "",
                                             "Video (" + " ".join("*" + e for e in sorted(media.VIDEO_EXT)) + ");;Tất cả (*.*)")
        if fs:
            lst.add_paths(fs)

    def pick_dir():
        d = QFileDialog.getExistingDirectory(parent, "Chọn thư mục chứa video")
        if d:
            lst.add_paths([d])

    add.clicked.connect(pick_files)
    addd.clicked.connect(pick_dir)
    items = [add, addd, None]
    if with_order:
        for ic, tip, fn in (("up", "Đưa lên", lambda: lst.move(-1)), ("down", "Đưa xuống", lambda: lst.move(1)),
                            ("sort", "Sắp xếp theo tên (1, 2, … 10)", lst.sort_name),
                            ("shuffle", "Xáo trộn ngẫu nhiên", lst.shuffle)):
            b = button("", ic, "Ghost", tip)
            b.clicked.connect(fn)
            items.append(b)
    rm = button("", "x", "Ghost", "Xoá video đang chọn (Delete)")
    rm.clicked.connect(lst.remove_selected)
    clr = button("", "trash", "Ghost", "Xoá hết danh sách")
    clr.clicked.connect(lst.clear_all)
    items += [rm, clr]
    lay = hbox(*items, spacing=6)
    lay.pick_files = pick_files
    return lay


# ---------------------------------------------------------------- thông báo nổi
class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.hide()
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self._fade)
        self.eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.eff)
        self.anim = QPropertyAnimation(self.eff, b"opacity", self)
        self.anim.finished.connect(lambda: self.eff.opacity() < 0.05 and self.hide())

    def show_msg(self, text, ms=3200, kind="info"):
        col = {"ok": theme.GREEN, "err": theme.RED}.get(kind, theme.ORANGE)
        self.setStyleSheet(f"QLabel#Toast{{border-color:{col};}}")
        self.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        self.move(p.width() - self.width() - 24, p.height() - self.height() - 24)
        self.raise_()
        self.anim.stop()
        self.eff.setOpacity(1.0)
        self.show()
        self._t.start(ms)

    def _fade(self):
        self.anim.stop()
        self.anim.setDuration(400)
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.start()


class Page(QWidget):
    """Trang nội dung: tiêu đề + mô tả + thân trang."""
    toast = Signal(str, str)
    need_license = Signal(str)

    def __init__(self, title, subtitle, parent=None):
        super().__init__(parent)
        self.setObjectName("Page")
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(26, 22, 26, 22)
        self.root.setSpacing(16)
        head = QHBoxLayout()
        tl = QVBoxLayout()
        tl.setSpacing(2)
        tl.addWidget(label(title, "H1"))
        tl.addWidget(label(subtitle, "Sub", wrap=True))
        head.addLayout(tl, 1)
        self.head_right = QHBoxLayout()
        self.head_right.setSpacing(8)
        head.addLayout(self.head_right)
        self.root.addLayout(head)
        self.job = None

    def busy(self):
        return self.job is not None

    def notify(self, text, kind="info"):
        self.toast.emit(text, kind)

    def licensed(self):
        from core import license as lic
        ok, msg, _ = lic.status(force=True)
        if not ok:
            self.need_license.emit(msg)
        return ok


# ---------------------------------------------------------------- số luồng (dùng chung mọi trang)
class ThreadSpin(QWidget):
    """Ô chỉnh số luồng chạy cùng lúc – lưu chung vào cài đặt, mọi trang dùng cùng 1 giá trị."""
    _all: list = []

    def __init__(self, parent=None):
        from PySide6.QtWidgets import QSpinBox
        from core import config
        super().__init__(parent)
        self.spin = QSpinBox()
        self.spin.setRange(1, config.MAX_THREADS)
        self.spin.setValue(int(config.get("threads", 5)))
        self.spin.setSuffix(" luồng")
        self.spin.setToolTip("Số video xử lý cùng lúc (1–30). Máy mạnh / có GPU để 5–10.\n"
                             "GPU NVIDIA chạy tối đa 5 luồng cùng lúc, luồng dư tự chạy bằng CPU.")
        self.spin.valueChanged.connect(self._changed)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(label("Số luồng chạy", "Field"))
        lay.addStretch(1)
        lay.addWidget(self.spin)
        ThreadSpin._all.append(self)

    def _changed(self, v):
        from core import config
        config.set("threads", int(v))
        for w in ThreadSpin._all:
            if w is not self and w.spin.value() != v:
                w.spin.blockSignals(True)
                w.spin.setValue(v)
                w.spin.blockSignals(False)

    def value(self):
        return self.spin.value()


class SliderRow(QWidget):
    """Thanh trượt + ô số, có đơn vị."""
    changed = Signal(float)

    def __init__(self, title, lo, hi, value, suffix="", step=1, decimals=0, parent=None):
        from PySide6.QtWidgets import QDoubleSpinBox, QSlider
        super().__init__(parent)
        self.mult = 10 ** decimals
        self.sl = QSlider(Qt.Horizontal)
        self.sl.setRange(int(lo * self.mult), int(hi * self.mult))
        self.sl.setValue(int(round(value * self.mult)))
        self.sp = QDoubleSpinBox()
        self.sp.setDecimals(decimals)
        self.sp.setRange(lo, hi)
        self.sp.setSingleStep(step)
        self.sp.setSuffix(suffix)
        self.sp.setValue(value)
        self.sp.setFixedWidth(92)
        self.sl.valueChanged.connect(lambda v: self.sp.setValue(v / self.mult))
        self.sp.valueChanged.connect(self._sp)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        if title:
            t = label(title, "Muted", wrap=True)
            t.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            lay.addWidget(t)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.sl, 1)
        row.addWidget(self.sp)
        lay.addLayout(row)

    def _sp(self, v):
        self.sl.blockSignals(True)
        self.sl.setValue(int(round(v * self.mult)))
        self.sl.blockSignals(False)
        self.changed.emit(v)

    def value(self):
        return self.sp.value()

    def set(self, v):
        self.sp.setValue(v)


class FilePick(QWidget):
    """Chọn 1 file (ảnh / logo / khung) – có ảnh thu nhỏ."""
    changed = Signal(str)

    def __init__(self, value="", kind="image", placeholder="Chọn ảnh…", parent=None):
        super().__init__(parent)
        self.kind = kind
        self.edit = QLineEdit(value or "")
        self.edit.setPlaceholderText(placeholder)
        self.thumb = QLabel()
        self.thumb.setFixedSize(34, 34)
        self.thumb.setStyleSheet("background:#0F0F12;border:1px solid #2A2A31;border-radius:6px;")
        self.thumb.setAlignment(Qt.AlignCenter)
        b = button("", "folder", "Ghost", "Chọn file")
        b.clicked.connect(self._pick)
        self.edit.editingFinished.connect(self._update)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.thumb)
        lay.addWidget(self.edit, 1)
        lay.addWidget(b)
        self._update()

    def _pick(self):
        flt = "Ảnh (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
        f, _ = QFileDialog.getOpenFileName(self, "Chọn ảnh", os.path.dirname(self.value()) or "", flt)
        if f:
            self.edit.setText(os.path.normpath(f))
            self._update()

    def _update(self):
        from PySide6.QtGui import QPixmap
        p = self.value()
        pm = QPixmap(p) if p and os.path.isfile(p) else QPixmap()
        if not pm.isNull():
            self.thumb.setPixmap(pm.scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.thumb.clear()
        self.edit.setCursorPosition(0)
        self.changed.emit(p)

    def value(self):
        return self.edit.text().strip().strip('"')

    def set(self, v):
        self.edit.setText(v or "")
        self._update()


class FxToggle(QWidget):
    """Ô bật hiệu ứng của trang Biến đổi video cho Ghép / Tách / AI Highlight (mỗi trang nhớ riêng)."""
    go_effects = Signal()

    def __init__(self, key: str, parent=None):
        from PySide6.QtWidgets import QCheckBox
        from core import config
        super().__init__(parent)
        self.key = key
        self.chk = QCheckBox("Áp dụng hiệu ứng Biến đổi video")
        self.chk.setToolTip("Ảnh chìm, logo chạy, nhạc nền, khung & tỉ lệ, lật / xoay / co kéo / nghiêng\n"
                            "– thiết lập ở trang Biến đổi video.")
        self.chk.setChecked(bool(config.get(key, False)))
        self.chk.toggled.connect(lambda v: (config.set(self.key, bool(v)), self.refresh()))
        self.info = label("", "Small", wrap=True)
        self.info.setTextFormat(Qt.RichText)
        self.info.setMinimumWidth(10)
        go = button("Chỉnh", "wand", "Ghost", "Mở trang Biến đổi video để chỉnh hiệu ứng", theme.ORANGE, 14)
        go.clicked.connect(self.go_effects.emit)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.chk, 1)
        row.addWidget(go)
        lay.addLayout(row)
        lay.addWidget(self.info)
        self.refresh()

    def refresh(self):
        from core import effects
        fx = effects.current()
        if not self.chk.isChecked():
            self.info.setText("Tắt – video giữ nguyên, không thêm hiệu ứng.")
        elif effects.is_active(fx):
            self.info.setText(f"<span style='color:{theme.GREEN}'>● {effects.summary(fx)}</span>")
        else:
            self.info.setText(f"<span style='color:{theme.YELLOW}'>Chưa bật hiệu ứng nào – bấm “Chỉnh”.</span>")

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def enabled_fx(self):
        """→ (fx | None, lỗi | None). None khi không bật hoặc không có hiệu ứng nào."""
        from core import effects
        if not self.chk.isChecked():
            return None, None
        fx = effects.current()
        if not effects.is_active(fx):
            return None, None
        return fx, effects.check(fx)
