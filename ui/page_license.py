"""Trang BẢN QUYỀN – mã máy, mua key qua bot @mmoappstore_bot, kích hoạt."""
from __future__ import annotations

import time
import webbrowser

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QLabel, QPlainTextEdit

from core import license as lic

from . import theme
from .widgets import Card, Page, button, hbox, label, vbox


class LicensePage(Page):
    activated = Signal()

    def __init__(self, parent=None):
        super().__init__("Bản quyền", "Mỗi key dùng cho 1 máy. Mua key tự động qua Telegram – thanh toán xong bot gửi key ngay.", parent)

        # ----- trạng thái
        st = Card("Trạng thái", None, "key")
        self.state_badge = label("", "Badge")
        st.head.addWidget(self.state_badge)
        self.state_text = label("", None, wrap=True)
        self.state_text.setStyleSheet("font-size:10.5pt;")
        st.add(self.state_text)

        # ----- mã máy
        mid = Card("Mã máy của bạn", "Gửi mã này cho bot khi mua key. Key chỉ chạy trên đúng máy có mã này.", "cpu")
        self.mid = QLabel(lic.machine_id_display())
        self.mid.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.mid.setAlignment(Qt.AlignCenter)
        self.mid.setStyleSheet(f"font-family:Consolas,monospace;font-size:20pt;font-weight:800;color:{theme.ORANGE};"
                               "letter-spacing:3px;background:#0F0F12;border:1px dashed #4A3A2C;border-radius:12px;padding:14px;")
        copy = button("Copy mã máy", "copy", None, None, theme.ORANGE)
        copy.clicked.connect(self.copy_mid)
        buy = button("Mua / gia hạn key qua Telegram @mmoappstore_bot", "send", "Primary", color="#120A04")
        buy.clicked.connect(self.open_bot)
        mid.add(self.mid)
        mid.add(hbox(copy, buy, spacing=10))

        # ----- nhập key
        kc = Card("Nhập key kích hoạt", None, "lock")
        self.key = QPlainTextEdit()
        self.key.setPlaceholderText("Dán key bot gửi cho bạn vào đây (dạng VIDP.xxxxx.yyyyy)")
        self.key.setFixedHeight(84)
        self.key.setStyleSheet("font-family:Consolas,monospace;")
        act = button("KÍCH HOẠT", "check", "Primary", color="#120A04")
        act.clicked.connect(self.activate)
        paste = button("Dán", "copy", None)
        paste.clicked.connect(lambda: self.key.setPlainText(QGuiApplication.clipboard().text().strip()))
        self.msg = label("", "Small", wrap=True)
        kc.add(self.key)
        kc.add(hbox(paste, None, act))
        kc.add(self.msg)

        # ----- hướng dẫn
        how = Card("Cách mua key (1 phút)", None, "info")
        steps = [
            ("1", "Bấm <b>Copy mã máy</b> ở trên."),
            ("2", "Bấm <b>Mua / gia hạn key</b> → mở bot <b>@mmoappstore_bot</b> trên Telegram → chọn <b>Vid Plus</b> → chọn gói."),
            ("3", "Gửi <b>Mã máy</b> cho bot và chuyển khoản theo hướng dẫn. Bot tự xác nhận và gửi key."),
            ("4", "Dán key vào ô bên cạnh → bấm <b>KÍCH HOẠT</b>. Xong!"),
        ]
        for n, t in steps:
            num = QLabel(n)
            num.setAlignment(Qt.AlignCenter)
            num.setFixedSize(26, 26)
            num.setStyleSheet(f"background:{theme.ORANGE};color:#120A04;border-radius:13px;font-weight:800;")
            tx = label(t, None, wrap=True)
            how.add(hbox(num, tx, spacing=10))
        how.add(label("Gia hạn: mua gói mới trong bot với cùng Mã máy rồi dán key mới. Đổi máy: liên hệ người bán qua bot.",
                      "Small", wrap=True))
        how.body.addStretch(1)

        left = vbox(st, mid, kc, None, spacing=16)
        self.root.addLayout(hbox(left, how, spacing=16), 1)
        how.setFixedWidth(380)
        self.refresh()

    def copy_mid(self):
        QGuiApplication.clipboard().setText(lic.machine_id_display())
        self.notify("Đã copy Mã máy – dán vào bot khi mua key", "ok")

    def open_bot(self):
        QGuiApplication.clipboard().setText(lic.machine_id_display())
        webbrowser.open(lic.BUY_URL)
        self.notify("Đã copy Mã máy và mở bot Telegram", "ok")

    def activate(self):
        k = self.key.toPlainText().strip()
        if not k:
            self.msg.setText(f"<span style='color:{theme.RED}'>Hãy dán key vào ô trên.</span>")
            return
        ok, m, info = lic.activate(k)
        if ok:
            self.key.clear()
            self.msg.setText(f"<span style='color:{theme.GREEN}'>✓ Kích hoạt thành công!</span>")
            self.refresh()
            self.notify("Kích hoạt bản quyền thành công 🎉", "ok")
            self.activated.emit()
        else:
            self.msg.setText(f"<span style='color:{theme.RED}'>✗ {m}</span>")

    def refresh(self):
        ok, m, info = lic.status(force=True)
        if ok:
            exp = time.strftime("%d/%m/%Y", time.localtime(info["exp"]))
            name = f" · {info['name']}" if info.get("name") else ""
            if info.get("lifetime"):
                self.state_badge.setText("VĨNH VIỄN")
                self.state_badge.setObjectName("BadgeOk")
                self.state_text.setText(f"<span style='color:{theme.GREEN}'>● Đã kích hoạt</span> – bản quyền vĩnh viễn{name}.")
            else:
                d = info["days"]
                self.state_badge.setText(f"CÒN {d} NGÀY")
                self.state_badge.setObjectName("BadgeOk" if d > 5 else "Badge")
                self.state_text.setText(f"<span style='color:{theme.GREEN}'>● Đã kích hoạt</span> – hết hạn ngày <b>{exp}</b>"
                                        f" (còn {d} ngày){name}.")
        else:
            self.state_badge.setText("CHƯA KÍCH HOẠT" if not info else "HẾT HẠN")
            self.state_badge.setObjectName("BadgeBad")
            self.state_text.setText(f"<span style='color:{theme.RED}'>● {m}</span><br>"
                                    "<span style='color:#9A9AA3'>Mua key để dùng đầy đủ: ghép, tách và AI Highlight.</span>")
        self.state_badge.style().unpolish(self.state_badge)
        self.state_badge.style().polish(self.state_badge)
        return ok, info
