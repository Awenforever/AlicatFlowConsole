"""Visual tokens and a low-cost glass-like Qt stylesheet.

No blur effects and no animations: the frosted look comes from layered
semi-transparent surfaces and soft borders, so idle CPU/GPU stays low.
"""
from __future__ import annotations

from PySide6.QtGui import QColor

# Red is deliberately absent: red is reserved for alarms, never identity.
DEVICE_COLORS = [
    "#2F6FED",  # blue
    "#149A6A",  # green
    "#E58A2B",  # amber
    "#8B5CF6",  # violet
    "#0E9384",  # teal
    "#0EA5E9",  # sky
    "#CA8A04",  # gold
    "#64748B",  # slate
]


def device_color(index: int) -> str:
    return DEVICE_COLORS[index % len(DEVICE_COLORS)]


def _rgb(hex_color: str) -> tuple[int, int, int]:
    text = hex_color.lstrip("#")
    if len(text) != 6:
        return 47, 111, 237
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def rgba(hex_color: str, alpha: float) -> str:
    r, g, b = _rgb(hex_color)
    return f"rgba({r},{g},{b},{alpha:.3f})"


def mix_with_white(hex_color: str, amount: float) -> str:
    """amount 0..1: 0 = color, 1 = white."""
    r, g, b = _rgb(hex_color)
    amount = max(0.0, min(1.0, amount))
    r = round(r + (255 - r) * amount)
    g = round(g + (255 - g) * amount)
    b = round(b + (255 - b) * amount)
    return f"#{r:02X}{g:02X}{b:02X}"


def tint(hex_color: str, amount: float = 0.9) -> QColor:
    return QColor(mix_with_white(hex_color, amount))


def dim_color(hex_color: str, amount: float = 0.42) -> str:
    """Dull version of an identity colour, still hue-shifted away from red."""
    color = QColor(hex_color)
    h, s, v, a = color.getHsvF()
    if h < 0:
        h = 0.0
    color.setHsvF(h, max(0.0, min(1.0, s * (1.0 - amount * 0.55))),
                  max(0.0, min(1.0, v * (1.0 - amount * 0.28))), a)
    return color.name()


def card_style(color: str, editing: bool = False) -> str:
    border = ("2px solid #2F6FED" if editing
              else f"1px solid {rgba('#B9C6D8', 0.55)}")
    return f"""
        QFrame#deviceCard {{
            background: {rgba("#FFFFFF", 0.66)};
            border: {border};
            border-left: 4px solid {color};
            border-radius: 14px;
        }}
        QLabel {{ background: transparent; }}
    """


POPUP_STYLE = """
    QMenu {
        background-color: #FFFFFF;
        color: #1D2939;
        border: 1px solid #D0D5DD;
        padding: 5px;
    }
    QMenu::item {
        background-color: transparent;
        color: #1D2939;
        padding: 7px 30px 7px 12px;
    }
    QMenu::item:selected {
        background-color: #EEF4FF;
        color: #175CD3;
    }
    QMenu::item:disabled { color: #98A2B3; }
    QMenu::separator {
        height: 1px;
        background: #EAECF0;
        margin: 4px 8px;
    }
    QMenu::indicator { width: 14px; height: 14px; }
    QComboBox QAbstractItemView {
        background-color: #FFFFFF;
        color: #1D2939;
        border: 1px solid #D0D5DD;
        selection-background-color: #EEF4FF;
        selection-color: #175CD3;
        outline: 0;
    }
"""

GLASS_STYLE = """
    QMainWindow { background: #EDF3FA; }
    QWidget#root {
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #F3F6FA, stop:0.55 #F7F8FA, stop:1 #EEF3F7);
    }
    QFrame#glassPanel {
        background: rgba(255,255,255,0.74);
        border: 1px solid rgba(185,198,216,0.42);
        border-radius: 14px;
    }
    QFrame#headerCard {
        background: rgba(255,255,255,0.82);
        border: 1px solid rgba(185,198,216,0.42);
        border-radius: 14px;
    }
    QFrame#actionBar {
        background: rgba(255,255,255,0.86);
        border: 1px solid rgba(185,198,216,0.42);
        border-radius: 12px;
    }
    QFrame#cardActions {
        background: transparent;
        border: none;
        border-top: 1px solid rgba(185,198,216,0.42);
    }
    QToolBar {
        background: transparent;
        border: none;
        spacing: 4px;
        padding: 2px 2px 8px 2px;
    }
    QToolButton {
        background: transparent;
        border: 1px solid transparent;
        border-radius: 9px;
        padding: 6px 10px;
        color: #344054;
    }
    QToolButton:hover { background: rgba(255,255,255,0.72); border-color: rgba(255,255,255,0.9); }
    QToolButton:checked { background: rgba(47,111,237,0.12); color: #1D4ED8; }
    QTableWidget {
        background: transparent;
        border: none;
        outline: none;
        gridline-color: transparent;
        alternate-background-color: rgba(248,250,252,0.45);
        selection-background-color: rgba(47,111,237,0.14);
        selection-color: #101828;
        color: #1D2939;
        font-size: 12px;
    }
    QTableWidget::item { padding: 5px 8px; border: none; }
    QHeaderView::section {
        background: transparent;
        color: #667085;
        border: none;
        border-bottom: 1px solid rgba(152,162,179,0.25);
        padding: 7px 8px;
        font-weight: 600;
        font-size: 11px;
    }
    QTableCornerButton::section { background: transparent; border: none; }
    QTextEdit#logView {
        background: rgba(255,255,255,0.62);
        color: #344054;
        border: 1px solid rgba(185,198,216,0.55);
        border-radius: 12px;
        font-family: "Cascadia Mono", Consolas, monospace;
        font-size: 11px;
        padding: 6px;
    }
    QPushButton {
        background: rgba(255,255,255,0.74);
        border: 1px solid rgba(185,198,216,0.7);
        border-radius: 10px;
        padding: 7px 13px;
        color: #344054;
    }
    QPushButton:hover { background: rgba(255,255,255,0.95); }
    QPushButton:disabled { color: #98A2B3; background: rgba(249,250,251,0.55); }
    QPushButton#primary {
        background: #2F6FED;
        color: white;
        border: none;
        font-weight: 600;
    }
    QPushButton#primary:hover { background: #255FD2; }
    QPushButton#primary:disabled {
        background: #E4E7EC;
        color: #475467;
        border: 1px solid #D0D5DD;
        font-weight: 600;
    }
    QPushButton#danger {
        background: #D92D20;
        color: white;
        border: none;
        font-weight: 700;
    }
    QPushButton#danger:hover { background: #B42318; }
    QPushButton#danger:disabled {
        background: #F2F4F7;
        color: #98A2B3;
        border: 1px solid #E4E7EC;
    }
    QProgressBar { background: transparent; }
    QCheckBox::indicator, QTableWidget::indicator {
        width: 14px;
        height: 14px;
        border: 1px solid #98A2B3;
        border-radius: 3px;
        background: #FFFFFF;
    }
    QCheckBox::indicator:checked, QTableWidget::indicator:checked {
        background: #2F6FED;
        border: 1px solid #2F6FED;
    }
    QCheckBox::indicator:hover, QTableWidget::indicator:hover {
        border: 1px solid #2F6FED;
    }
    QPushButton#ghost {
        background: transparent;
        border: 1px solid rgba(185,198,216,0.65);
    }
    QMenu {
        background: #FFFFFF;
        color: #1D2939;
        border: 1px solid #D0D5DD;
        border-radius: 9px;
        padding: 5px;
    }
    QMenu::item {
        background: transparent;
        color: #1D2939;
        padding: 6px 30px 6px 12px;
        border-radius: 5px;
    }
    QMenu::item:selected {
        background: #EEF4FF;
        color: #175CD3;
    }
    QMenu::item:disabled {
        color: #98A2B3;
    }
    QMenu::separator {
        height: 1px;
        background: #EAECF0;
        margin: 4px 8px;
    }
    QMenu::indicator {
        width: 14px;
        height: 14px;
    }
    QComboBox QAbstractItemView {
        background: #FFFFFF;
        color: #1D2939;
        border: 1px solid #D0D5DD;
        outline: 0;
        selection-background-color: #EEF4FF;
        selection-color: #175CD3;
        padding: 3px;
    }
    QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
        background: #FFFFFF;
        border: 1px solid rgba(185,198,216,0.8);
        border-radius: 7px;
        padding: 5px 7px;
        color: #1D2939;
    }
    QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {
        border: 1px solid #2F6FED;
    }
    QTableWidget QLineEdit, QTableWidget QSpinBox, QTableWidget QDoubleSpinBox,
    QTableWidget QComboBox {
        background: #FFFFFF;
        color: #1D2939;
        border: 1px solid #2F6FED;
        border-radius: 4px;
        padding: 2px 5px;
        selection-background-color: #DCEBFF;
        selection-color: #101828;
    }
    QTableWidget QComboBox QAbstractItemView {
        background: #FFFFFF;
        color: #1D2939;
        selection-background-color: #EEF4FF;
        selection-color: #175CD3;
    }
    QComboBox QAbstractItemView {
        background: #FFFFFF;
        selection-background-color: #DCEBFF;
        selection-color: #101828;
    }
    QScrollArea { background: transparent; border: none; }
    QScrollBar:vertical {
        background: transparent; width: 8px; margin: 4px 1px;
    }
    QScrollBar::handle:vertical {
        background: rgba(152,162,179,0.45); border-radius: 4px; min-height: 28px;
    }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QStatusBar { background: transparent; color: #667085; }
    QToolTip {
        background: #101828; color: #F9FAFB; border: none; padding: 5px;
    }
    QDialog { background: #F3F6FA; }
    QDialog QLabel { color: #344054; }
    QDialog QTabWidget::pane {
        background: rgba(255,255,255,0.78);
        border: 1px solid rgba(185,198,216,0.55);
        border-radius: 10px;
        top: -1px;
    }
    QDialog QTabBar::tab {
        background: transparent;
        color: #667085;
        border: none;
        border-bottom: 2px solid transparent;
        padding: 7px 14px;
        margin-right: 2px;
    }
    QDialog QTabBar::tab:selected {
        color: #1D4ED8;
        border-bottom: 2px solid #2F6FED;
        font-weight: 600;
    }
    QDialog QTabBar::tab:hover { color: #344054; }
    QDialog QTableWidget {
        background: rgba(255,255,255,0.82);
        border: 1px solid rgba(185,198,216,0.55);
        border-radius: 9px;
        gridline-color: rgba(228,231,236,0.8);
        alternate-background-color: rgba(248,250,252,0.65);
    }
    QDialog QHeaderView::section {
        background: rgba(242,244,247,0.95);
        color: #475467;
        border: none;
        border-bottom: 1px solid rgba(185,198,216,0.45);
        padding: 7px 8px;
        font-weight: 600;
    }
    QDialog QTextEdit {
        background: rgba(255,255,255,0.82);
        border: 1px solid rgba(185,198,216,0.55);
        border-radius: 9px;
        color: #344054;
        padding: 6px;
    }
    QDialog QTableCornerButton::section { background: transparent; border: none; }
"""
