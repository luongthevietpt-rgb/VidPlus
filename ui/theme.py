"""Giao diện cam – đen của Vid Plus: màu, QSS, icon vector."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from core.paths import res

BG = "#0D0D0F"
SIDEBAR = "#111114"
CARD = "#16161A"
CARD2 = "#1C1C21"
BORDER = "#26262D"
TEXT = "#EDEDF0"
MUTED = "#8E8E98"
ORANGE = "#FF7A1A"
ORANGE2 = "#FF4D00"
ORANGE_L = "#FFA126"
GREEN = "#3DD68C"
RED = "#FF5A5F"
YELLOW = "#FFC53D"

# ---------------------------------------------------------------- icon (nét kiểu Lucide)
_P = {
    "merge": '<path d="M8 6h10M8 12h10M8 18h10"/><path d="M3 6h.01M3 12h.01M3 18h.01"/>',
    "layers": '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/>',
    "scissors": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4L8.12 15.88"/><path d="M14.47 14.48L20 20"/><path d="M8.12 8.12L12 12"/>',
    "sparkles": '<path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9z"/><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/><path d="M5 16l.6 1.4 1.4.6-1.4.6L5 20l-.6-1.4L3 18l1.4-.6z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "key": '<circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.7 12.3L21 2"/><path d="M16 7l3 3"/><path d="M18.5 4.5l2 2"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "folder-plus": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M12 10v6M9 13h6"/>',
    "trash": '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/>',
    "x": '<path d="M18 6L6 18M6 6l12 12"/>',
    "up": '<path d="M12 19V5M5 12l7-7 7 7"/>',
    "down": '<path d="M12 5v14M19 12l-7 7-7-7"/>',
    "sort": '<path d="M3 6h13M3 12h9M3 18h5"/><path d="M18 9v12M15 18l3 3 3-3"/>',
    "shuffle": '<path d="M16 3h5v5"/><path d="M4 20L21 3"/><path d="M21 16v5h-5"/><path d="M15 15l6 6"/><path d="M4 4l5 5"/>',
    "play": '<path d="M7 4l13 8-13 8z"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "copy": '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    "send": '<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4z"/>',
    "check": '<path d="M20 6L9 17l-5-5"/>',
    "film": '<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M7 3v18M17 3v18M2 9h5M2 15h5M17 9h5M17 15h5"/>',
    "lock": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "eye": '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
    "refresh": '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
    "download": '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M5 21h14"/>',
    "upload": '<path d="M12 21V9M7 14l5-5 5 5"/><path d="M5 3h14"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "flame": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    "wand": '<path d="M15 4V2M15 16v-2M8 9h2M20 9h2M17.8 11.8L19 13M17.8 6.2L19 5M3 21l9-9M12.2 6.2L11 5"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="M21 15l-5-5L5 21"/>',
    "frame": '<rect x="2" y="2" width="20" height="20" rx="2"/><rect x="6" y="6" width="12" height="12" rx="1"/>',
    "move": '<path d="M5 9l-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20"/>',
    "zap": '<path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
}


def icon_svg(name: str, color: str = TEXT, size: int = 24, stroke: float = 2.0) -> str:
    body = _P.get(name, _P["info"])
    fill = color if name in ("play", "stop") else "none"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" height="{size}" '
            f'fill="{fill}" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def pixmap_from_svg(svg: str, size: int) -> QPixmap:
    r = QSvgRenderer(QByteArray(svg.encode()))
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p, QRectF(0, 0, size * 2, size * 2))
    p.end()
    pm.setDevicePixelRatio(2)
    return pm


_icache: dict = {}


def icon(name: str, color: str = TEXT, size: int = 18, active: str | None = None) -> QIcon:
    k = (name, color, size, active)
    if k in _icache:
        return _icache[k]
    ic = QIcon()
    ic.addPixmap(pixmap_from_svg(icon_svg(name, color, size), size), QIcon.Normal, QIcon.Off)
    ic.addPixmap(pixmap_from_svg(icon_svg(name, "#55555D", size), size), QIcon.Disabled, QIcon.Off)
    if active:
        ic.addPixmap(pixmap_from_svg(icon_svg(name, active, size), size), QIcon.Normal, QIcon.On)
    _icache[k] = ic
    return ic


def app_font() -> QFont:
    f = QFont("Segoe UI")
    f.setStyleHint(QFont.SansSerif)
    f.setPointSizeF(9.6)
    return f


def _u(p: str) -> str:
    return res("assets", "ui", p).replace("\\", "/")


def qss() -> str:
    grad = f"qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {ORANGE_L}, stop:1 {ORANGE2})"
    grad_h = "qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #FFB54D, stop:1 #FF6A21)"
    return f"""
* {{ color: {TEXT}; outline: 0; }}
QMainWindow, QWidget#Root, QWidget#Page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; }}
QWidget#Sidebar {{ background: {SIDEBAR}; border-right: 1px solid #202026; }}
QLabel {{ background: transparent; }}
QLabel#H1 {{ font-size: 17pt; font-weight: 800; color: #FFFFFF; }}
QLabel#Sub {{ color: {MUTED}; font-size: 9.5pt; }}
QLabel#CardTitle {{ font-size: 10.5pt; font-weight: 700; color: #FFFFFF; }}
QLabel#Muted {{ color: {MUTED}; }}
QLabel#Small {{ color: {MUTED}; font-size: 8.5pt; }}
QLabel#Accent {{ color: {ORANGE}; font-weight: 700; }}
QLabel#Field {{ color: #C9C9D1; font-weight: 600; }}
QLabel#Badge {{ background: rgba(255,122,26,0.14); color: {ORANGE}; border: 1px solid rgba(255,122,26,0.35);
               border-radius: 10px; padding: 3px 10px; font-weight: 700; font-size: 8.5pt; }}
QLabel#BadgeOk {{ background: rgba(61,214,140,0.12); color: {GREEN}; border: 1px solid rgba(61,214,140,0.35);
               border-radius: 10px; padding: 3px 10px; font-weight: 700; font-size: 8.5pt; }}
QLabel#BadgeBad {{ background: rgba(255,90,95,0.12); color: {RED}; border: 1px solid rgba(255,90,95,0.35);
               border-radius: 10px; padding: 3px 10px; font-weight: 700; font-size: 8.5pt; }}
QFrame#Card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#Inset {{ background: #121215; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#Line {{ background: {BORDER}; max-height: 1px; min-height: 1px; border: none; }}

QPushButton {{ background: {CARD2}; border: 1px solid #2E2E36; border-radius: 9px; padding: 7px 13px; color: #E8E8EC; font-weight: 600; }}
QPushButton:hover {{ border-color: {ORANGE}; color: #FFFFFF; background: #222228; }}
QPushButton:pressed {{ background: #18181C; }}
QPushButton:disabled {{ color: #55555D; background: #151518; border-color: #222228; }}
QPushButton#Primary {{ background: {grad}; border: none; color: #120A04; font-weight: 800; font-size: 10.5pt; padding: 11px 18px; border-radius: 11px; }}
QPushButton#Primary:hover {{ background: {grad_h}; }}
QPushButton#Primary:disabled {{ background: #2A2118; color: #6B5844; }}
QPushButton#Danger {{ background: rgba(255,90,95,0.12); border: 1px solid rgba(255,90,95,0.45); color: {RED}; font-weight: 700; padding: 11px 16px; border-radius: 11px; }}
QPushButton#Danger:hover {{ background: rgba(255,90,95,0.22); }}
QPushButton#Ghost {{ background: transparent; border: 1px solid transparent; color: #BDBDC6; padding: 6px 9px; }}
QPushButton#Ghost:hover {{ background: #1E1E24; border-color: #2E2E36; color: #FFFFFF; }}
QPushButton#Ghost:disabled {{ color: #45454C; }}
QPushButton#Nav {{ text-align: left; padding: 11px 14px; border-radius: 10px; background: transparent; border: none;
                   color: #A5A5AE; font-weight: 600; font-size: 10pt; }}
QPushButton#Nav:hover {{ background: #1A1A1F; color: #FFFFFF; }}
QPushButton#Nav:checked {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(255,122,26,0.20), stop:1 rgba(255,122,26,0.02));
                           color: {ORANGE}; font-weight: 700; }}
QPushButton#Nav:disabled {{ color: #4A4A52; }}
QPushButton#Seg {{ background: #111114; border: 1px solid #2A2A31; border-radius: 8px; padding: 7px 10px; color: #B5B5BE; font-weight: 600; }}
QPushButton#Seg:hover {{ border-color: #4A3A2C; color: #FFFFFF; }}
QPushButton#Seg:checked {{ background: rgba(255,122,26,0.16); border: 1px solid {ORANGE}; color: {ORANGE}; font-weight: 700; }}
QPushButton#Choice {{ text-align: left; background: #111114; border: 1px solid #2A2A31; border-radius: 12px; padding: 12px 14px; color: #C9C9D1; font-weight: 500; }}
QPushButton#Choice:hover {{ border-color: #5A4330; }}
QPushButton#Choice:checked {{ background: rgba(255,122,26,0.12); border: 1.5px solid {ORANGE}; color: #FFFFFF; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
    background: #0F0F12; border: 1px solid #2A2A31; border-radius: 8px; padding: 6px 9px; color: {TEXT};
    selection-background-color: {ORANGE}; selection-color: #000; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {ORANGE}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: #55555D; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url({_u('down.svg')}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: #18181D; border: 1px solid #2E2E36; border-radius: 8px; padding: 4px;
    selection-background-color: rgba(255,122,26,0.25); selection-color: #FFFFFF; color: {TEXT}; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 20px; border: none; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 20px; border: none; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({_u('up.svg')}); width: 10px; height: 10px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({_u('down.svg')}); width: 10px; height: 10px; }}

QTreeWidget, QTableWidget, QListWidget {{ background: #121215; alternate-background-color: #141418; border: 1px solid #24242A;
    border-radius: 10px; gridline-color: #202026; }}
QTreeWidget::item, QTableWidget::item, QListWidget::item {{ padding: 6px 4px; border: none; }}
QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {{ background: rgba(255,122,26,0.20); color: #FFFFFF; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: #1A1A1F; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: #16161A; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER};
    padding: 8px 6px; font-weight: 700; font-size: 8.5pt; }}
QTableCornerButton::section {{ background: #16161A; border: none; }}

QTableWidget::indicator, QTreeWidget::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid #3A3A44; background: #0F0F12; }}
QTableWidget::indicator:checked, QTreeWidget::indicator:checked {{ background: {ORANGE}; border-color: {ORANGE}; image: url({_u('check.svg')}); }}
QProgressBar {{ background: #0F0F12; border: 1px solid #2A2A31; border-radius: 7px; min-height: 14px; max-height: 14px;
    text-align: center; color: #FFFFFF; font-size: 8pt; font-weight: 700; }}
QProgressBar::chunk {{ background: {grad}; border-radius: 6px; }}

QCheckBox, QRadioButton {{ spacing: 8px; color: #D6D6DD; background: transparent; }}
QCheckBox::indicator {{ width: 17px; height: 17px; border-radius: 5px; border: 1px solid #3A3A44; background: #0F0F12; }}
QCheckBox::indicator:hover {{ border-color: {ORANGE}; }}
QCheckBox::indicator:checked {{ background: {ORANGE}; border-color: {ORANGE}; image: url({_u('check.svg')}); }}
QRadioButton::indicator {{ width: 17px; height: 17px; border-radius: 9px; border: 1px solid #3A3A44; background: #0F0F12; }}
QRadioButton::indicator:hover {{ border-color: {ORANGE}; }}
QRadioButton::indicator:checked {{ background: {ORANGE}; border-color: {ORANGE}; image: url({_u('dot.svg')}); }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2C2C34; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {ORANGE}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2C2C34; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {ORANGE}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; width: 0; height: 0; }}

QSlider::groove:horizontal {{ height: 4px; background: #2A2A31; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {grad}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: #FFFFFF; border: 3px solid {ORANGE}; width: 10px; height: 10px; margin: -6px 0; border-radius: 8px; }}
QSlider::handle:horizontal:hover {{ background: {ORANGE}; }}
QSlider::handle:horizontal:disabled {{ border-color: #55555D; }}
QSplitter::handle {{ background: transparent; }}
QToolTip {{ background: #1E1E24; color: #FFFFFF; border: 1px solid {ORANGE}; border-radius: 6px; padding: 5px 8px; }}
QMenu {{ background: #18181D; border: 1px solid #2E2E36; border-radius: 8px; padding: 5px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: rgba(255,122,26,0.22); }}
QMessageBox {{ background: {CARD}; }}
QMessageBox QLabel {{ color: {TEXT}; }}
QDialog {{ background: {CARD}; }}
QLabel#Toast {{ background: #1E1E24; border: 1px solid {ORANGE}; border-radius: 10px; padding: 10px 16px; color: #FFFFFF; font-weight: 600; }}
"""


def color(c: str) -> QColor:
    return QColor(c)


def palette():
    from PySide6.QtGui import QPalette
    p = QPalette()
    for role, c in ((QPalette.Window, BG), (QPalette.WindowText, TEXT), (QPalette.Base, "#0F0F12"),
                    (QPalette.AlternateBase, "#141418"), (QPalette.Text, TEXT), (QPalette.Button, CARD2),
                    (QPalette.ButtonText, TEXT), (QPalette.Highlight, "#5A3314"), (QPalette.HighlightedText, "#FFFFFF"),
                    (QPalette.ToolTipBase, "#1E1E24"), (QPalette.ToolTipText, "#FFFFFF"), (QPalette.PlaceholderText, "#5E5E68"),
                    (QPalette.Link, ORANGE)):
        p.setColor(role, QColor(c))
    for grp in (QPalette.Inactive,):
        p.setColor(grp, QPalette.Highlight, QColor("#4A2C14"))
        p.setColor(grp, QPalette.HighlightedText, QColor("#FFFFFF"))
    return p
