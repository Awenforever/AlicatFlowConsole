"""Visual tokens and the single Qt stylesheet for the instrument console.

The design language is a modern scientific instrument: precise numerals,
quiet white surfaces, a cool grey workbench and one blue accent.  Red remains
reserved for alarms and never becomes a device identity colour.
"""
from __future__ import annotations
from functools import lru_cache

from PySide6.QtGui import QColor

# Red is deliberately absent: red is reserved for alarms, never identity.
DEVICE_COLORS = [
    "#2F6FED", "#149A6A", "#E58A2B", "#8B5CF6",
    "#0E9384", "#0EA5E9", "#CA8A04", "#64748B",
]

BG = "#F5F7FA"
SURFACE = "#FFFFFF"
INK = "#182235"
MUTED = "#64748B"
LINE = "#E2E8F0"
ACCENT = "#316CF4"
SUCCESS = "#16A34A"
WARNING = "#B54708"
ERROR = "#C0322F"

BADGE = {
    "ok": ("#ECFDF3", "#067647"),
    "warn": ("#FEF3E2", "#B54708"),
    "error": ("#FEECEC", "#C0322F"),
    "info": ("#EFF4FF", "#1D4ED8"),
    "muted": ("#F2F4F7", "#475467"),
    "running": ("#EFF4FF", "#1D4ED8"),
}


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
    color = QColor(hex_color)
    h, s, v, a = color.getHsvF()
    if h < 0:
        h = 0.0
    color.setHsvF(h, max(0.0, min(1.0, s * (1.0 - amount * 0.55))),
                  max(0.0, min(1.0, v * (1.0 - amount * 0.28))), a)
    return color.name()


@lru_cache(maxsize=64)
def card_style(color: str, editing: bool = False) -> str:
    # The device colour lives in the animated side bar (CardBorder), not in
    # the frame: the bar doubles as the link-state indicator.
    border = "1px solid #E9EEF4"
    return f"""
        QFrame#deviceCard {{
            background: #FFFFFF;
            border: {border};
            border-radius: 10px;
        }}
        QLabel {{ background: transparent; }}
    """


def round_popup(widget) -> None:
    """Clip a popup window to a rounded shape, without translucency.

    Two ways to hide the square window corners, and only one of them is safe
    on Windows:

    * translucent background - the corners become transparent, but the window
      shows uninitialised black pixels for a frame or two when it first
      appears (the "black corners" flash);
    * a window mask - the corners are outside the window entirely, so nothing
      has to be composited.

    This uses the mask and keeps the window opaque.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QWidget

    if not isinstance(widget, QWidget):
        return
    widget.setAttribute(Qt.WA_TranslucentBackground, False)
    widget.setAttribute(Qt.WA_NoSystemBackground, False)
    _apply_round_mask(widget)


def rounded_region(width: int, height: int, radius: int = 10):
    """The rounded shape a popup window is clipped to.

    Exposed so a test can assert the four square corners are really cut off:
    ``rounded_region(160, 100).contains(QPoint(0, 0))`` is False.
    """
    from PySide6.QtGui import QPainterPath, QRegion

    path = QPainterPath()
    path.addRoundedRect(0, 0, max(1, width), max(1, height), radius, radius)
    return QRegion(path.toFillPolygon().toPolygon())


def _apply_round_mask(widget, radius: int = 10) -> None:
    """Mask the top-level window to a rounded rect of its current size."""
    size = widget.size()
    if size.width() <= 0 or size.height() <= 0:
        return
    widget.setMask(rounded_region(size.width(), size.height(), radius))

def style_combo_popup(combo, configure_window: bool = False) -> None:
    """Make one combo popup a rounded card: no shadow, no square corners.

    ``configure_window`` is only safe before the popup has ever been shown;
    it removes the native drop-shadow style.  At show time the popup is only
    re-masked, because rewriting window flags on a visible window hides it.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFrame

    try:
        view = combo.view()
        popup = view.window()
    except RuntimeError:
        return
    if popup is None or popup is combo:
        return
    if getattr(view, "_flat_delegate", False) is False:
        delegate_cls = _rounded_item_delegate()
        view.setItemDelegate(delegate_cls(view))
        view._flat_delegate = True
        view.setMouseTracking(True)
    if configure_window:
        popup.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        popup.setAttribute(Qt.WA_TranslucentBackground, False)
    popup.setStyleSheet("QFrame { background: #FFFFFF; border: 1px solid #EAECF0;"
                        " border-radius: 10px; }")
    view.setFrameShape(QFrame.NoFrame)
    view.setStyleSheet(
        "QAbstractItemView { background: #FFFFFF; border: 1px solid #EAECF0;"
        " border-radius: 10px; outline: 0; padding: 5px;"
        " selection-background-color: transparent;"
        " selection-color: #101828; }"
        "QAbstractItemView::item { border: none; border-radius: 7px;"
        " padding: 6px 10px; min-height: 20px; background: transparent; }"
        "QAbstractItemView::item:hover { background: #F5F8FF; color: #1D4ED8; }"
        "QAbstractItemView::item:selected {"
        " background: #EFF4FF; color: #1D4ED8; border: none; }"
    )
    round_popup(popup)
    popup._round_mask = True
    popup._flat_styled = True
    popup.update()

def install_popup_rounding(app) -> None:
    """Apply :func:`round_popup` to every popup the app opens."""
    from PySide6.QtCore import QEvent, QObject, QTimer
    from PySide6.QtWidgets import QAbstractItemView, QComboBox, QMenu

    def _style_combo_popup(popup, view) -> None:
        """Rounded card, no shadow, no square corners, for one combo popup."""
        if getattr(view, "_flat_delegate", False) is False:
            delegate_cls = _rounded_item_delegate()
            view.setItemDelegate(delegate_cls(view))
            view._flat_delegate = True
            view.setMouseTracking(True)
        popup.setStyleSheet(
            "QFrame { background:#FFFFFF;"
            " border:1px solid #EAECF0;"
            " border-radius:10px; }"
            "QAbstractItemView { background:transparent;"
            " border:none; outline:0; padding:5px;"
            " selection-background-color: transparent;"
            " selection-color: #101828; }"
            "QAbstractItemView::item { border:none;"
            " border-radius:7px; padding:6px 10px;"
            " min-height:20px; }"
            "QAbstractItemView::item:hover {"
            " background:#F5F8FF; color:#1D4ED8; }"
            "QAbstractItemView::item:selected {"
            " background:#EFF4FF; color:#1D4ED8;"
            " border:none; }"
        )
        round_popup(popup)
        popup._round_mask = True
        popup.update()

    class _PopupFilter(QObject):
        def eventFilter(self, obj, event):
            try:
                is_window = bool(getattr(obj, "isWindow", None) and obj.isWindow())
                if event.type() == QEvent.Show and is_window:
                    if isinstance(obj, QMenu):
                        obj.setStyleSheet(POPUP_STYLE)
                    elif isinstance(obj, QComboBox):
                        popup = obj.view().window()
                        if popup is not obj:
                            _style_combo_popup(popup, obj.view())
                    elif type(obj).__name__ == "QComboBoxPrivateContainer":
                        # Already configured before the first show by FlatCombo;
                        # restyling a visible popup makes it visibly flicker.
                        if getattr(obj, "_flat_styled", False):
                            return False
                        view = obj.findChild(QAbstractItemView)
                        if view is not None:
                            _style_combo_popup(obj, view)
                            obj._flat_styled = True
                            QTimer.singleShot(0, lambda w=obj: _apply_round_mask(w))
                elif event.type() == QEvent.Resize and is_window:
                    if getattr(obj, "_round_mask", False):
                        _apply_round_mask(obj)
            except RuntimeError:
                pass
            return False
    filter_obj = _PopupFilter(app)
    app.installEventFilter(filter_obj)
    app._popup_rounder = filter_obj


# One tooltip style for the whole application: every stylesheet below ends
# with it, so a hint can never fall back to Qt's black bubble.
DIALOG_BUTTON_QSS = """
QPushButton {
    background: #FFFFFF; border: 1px solid #D0D5DD;
    border-radius: 7px; padding: 6px 14px; font-size: 12px;
    color: #344054;
}
QPushButton:hover { background: #F2F4F7; border-color: #B8C4D3; color: #344054; }
QPushButton:pressed { background: #E9EEF5; border-color: #B8C4D3; color: #101828; }
QPushButton:focus { border-color: #84ADFF; color: #344054; }
QPushButton:disabled {
    color: #98A2B3; background: #F9FAFB; border-color: #E4E7EC;
}
QPushButton#primary, QPushButton:default {
    background: #316CF4; border-color: #316CF4; color: #FFFFFF;
    font-weight: 600;
}
QPushButton#primary:hover, QPushButton:default:hover {
    background: #245FD8; border-color: #245FD8;
}
QPushButton#primary:focus, QPushButton:default:focus { color: #FFFFFF; }
QPushButton#primary:pressed, QPushButton:default:pressed {
    background: #1D4ED8; border-color: #1D4ED8;
}
QPushButton#ghost { background: transparent; }
QPushButton#ghost:hover { background: #F2F4F7; color: #344054; }
QPushButton#ghost:pressed { background: #E9EEF5; color: #101828; }
"""

TOOLTIP_QSS = """
QToolTip {
    background: #FFFFFF; color: #344054;
    border: 1px solid #DDE3EC; border-radius: 6px;
    padding: 2px 6px; margin: 0px; font-size: 11px;
}
"""

POPUP_STYLE = """
    QMenu {
        background-color: #FFFFFF; color: #1D2939;
        border: 1px solid #D0D5DD; border-radius: 8px; padding: 5px;
    }
    QMenu::item {
        background-color: transparent; color: #1D2939;
        padding: 7px 28px 7px 12px; border-radius: 5px;
    }
    QMenu::item:selected { background-color: #EFF4FF; color: #1D4ED8; }
    QMenu::item:disabled { color: #98A2B3; }
    QMenu::separator { height: 1px; background: #EAECF0; margin: 4px 8px; }
    QMenu::indicator { width: 14px; height: 14px; }
    QComboBox QAbstractItemView {
        background-color: #FFFFFF; color: #1D2939;
        border: 1px solid #D0D5DD; selection-background-color: #EFF4FF;
        selection-color: #1D4ED8; outline: 0;
    }
""" + TOOLTIP_QSS

GLASS_STYLE = """    * { font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif; }
    QMainWindow { background: #F5F7FA; }
    QWidget#root { background: #F5F7FA; }

    QFrame#appHeader {
        background: #FFFFFF; border: none; border-bottom: 1px solid #E2E8F0;
    }
    QLabel#appTitle {
        color: #162236; font-size: 21px; font-weight: 700;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QLabel#appVersion { color: #98A2B3; font-size: 10px; font-weight: 500; }
    QLabel#appSubtitle { color: #64748B; font-size: 10.5px; }
    QLabel#appMark { background: transparent; border: none; }

    QToolBar {
        background: #FFFFFF; border: none; border-bottom: 1px solid #E7ECF3;
        border-radius: 0; spacing: 3px; padding: 0px;
    }
    QToolBar::separator {
        width: 1px; background: #E7ECF3; margin: 7px 10px;
    }
    QToolButton {
        background: transparent; border: 1px solid transparent;
        border-radius: 9px; padding: 4px 11px; color: #344054;
        font-size: 13px; font-weight: 500;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QToolButton:hover { background: #F5F8FC; border-color: #EDF1F6; }
    QToolButton:pressed { background: #EAF0F8; }
    QToolButton:checked {
        background: #EEF4FF; color: #1D4ED8; border-color: #D6E3FF;
        font-weight: 600;
    }
    QToolButton:disabled { color: #B0B8C4; }

    QSplitter::handle { background: transparent; }
    QSplitter::handle:horizontal { width: 8px; }
    QSplitter::handle:hover { background: #EAF1FF; }

    QFrame#glassPanel, QFrame#sectionPanel {
        background: #FFFFFF; border: 1px solid #E2E8F0;
        border-radius: 14px;
    }
    QFrame#cardActions {
        background: transparent; border: none;
        border-top: 1px solid #E2E8F0;
    }
    QFrame#sectionHeader { background: transparent; border: none; }
    QLabel#sectionTitle { color: #182235; font-size: 16px; font-weight: 700; }
    QLabel#sectionSub { color: #98A2B3; font-size: 10px; }
    QLabel#sectionCount { color: #64748B; font-size: 10.5px; }
    QLabel#cardLabel { color: #667085; font-size: 10.4px; }
    QToolButton#cardMenu {
        border: none; background: transparent; border-radius: 6px; padding: 0;
    }
    QToolButton#cardMenu:hover { background: #F2F4F7; }
    QToolButton#cardMenu:pressed { background: #E9EEF5; }

    QTableWidget {
        background: #FFFFFF; border: none; outline: none;
        gridline-color: transparent; alternate-background-color: #FAFBFC;
        selection-background-color: #CFE0FF; selection-color: #0B1B33;
        color: #1D2939; font-size: 10.8px;
    }
    QTableWidget::item { padding: 2px 5px; border: none; }
    QTableWidget::item:hover { background: #F8FAFC; }
    QTableWidget::item:selected {
        background: #CFE0FF; color: #0B1B33; font-weight: 600;
    }
    QHeaderView::section {
        background: #FAFBFC; color: #667085; border: none;
        border-bottom: 1px solid #E2E8F0; padding: 6px 8px;
        font-weight: 600; font-size: 10.5px;
    }
    QTableCornerButton::section { background: #FAFBFC; border: none; }

    QFrame#deviceArea { background: transparent; border: none; }
    QFrame#filterBar {
        background: transparent; border: none; border-radius: 0;
    }
    QLineEdit#deviceSearch, QComboBox#deviceFilter {
        background: #FFFFFF; border: 1px solid #E2E8F0;
        border-radius: 8px; padding: 6px 9px; color: #344054;
        font-size: 10.5px; min-height: 18px;
    }
    QComboBox#deviceFilter { min-width: 82px; }
    QToolButton#viewFlip:hover { background: #EFF4FF; }
    QToolButton#viewFlip:pressed { background: #E0EAFF; }
    QToolButton#viewFlip {
        background: transparent; border: none; border-radius: 7px;
        border-radius: 8px; padding: 0;
    }
    QToolButton#viewFlip:hover { background: #F2F7FF; border-color: #B9D0F5; }
    QToolButton#viewFlip:pressed { background: #EAF1FF; }
    QLineEdit#deviceSearch:focus, QComboBox#deviceFilter:focus {
        border: 1px solid #316CF4;
    }

    QFrame#contextStrip {
        background: #F8FAFC; border: 1px solid #EDF1F5;
        border-radius: 9px;
    }
    QLabel#contextLabel { color: #667085; font-size: 10px; }
    QLabel#contextValue { color: #182235; font-size: 11px; font-weight: 600; }

    QFrame#logPanel {
        background: #FFFFFF; border: 1px solid #E2E8F0;
        border-radius: 12px;
    }
    QScrollArea#logScroll, QWidget#logContent { background: #FFFFFF; border: none; }
    QFrame#logRow {
        background: transparent; border: none; border-radius: 0;
    }
    QLabel#logTime {
        color: #667085; font-size: 10.8px;
        font-family: "SF Mono", "Cascadia Mono", Consolas, monospace;
    }
    QLabel#logBadge { border-radius: 7px; font-size: 10px; font-weight: 600; }
    QLabel#logMessage {
        color: #344054; font-size: 12.6px;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QToolButton#logTab {
        background: #F6F8FB; border: none;
        padding: 4px 12px; border-radius: 13px;
        font-size: 11.2px; font-weight: 600; color: #667085;
    }
    QToolButton#logTab:checked {
        background: #D6E6FF; color: #0B4FD8; font-weight: 700;
    }
    QToolButton#logTab:hover { background: #EEF3F9; }
    QPushButton#quietButton {
        background: #F6F8FB; border: none;
        border-radius: 13px; padding: 4px 12px;
        color: #475467; font-size: 10.5px; font-weight: 500;
    }
    QPushButton#quietButton:hover { background: #EEF3F9; }

    QProgressBar {
        background: #EEF2F7; border: none; border-radius: 3px;
    }
    QProgressBar::chunk {
        background: #316CF4; border-radius: 3px;
    }
    QStatusBar {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 #F6FAF8, stop:0.48 #F7FAFC, stop:1 #F4F8FC);
        border-top: 1px solid #DEE8EF;
        padding: 0; margin: 0;
    }
    QStatusBar::item { border: none; }
    QFrame#statusStrip {
        background: transparent; border: none; border-radius: 0;
    }
    QLabel#statusText {
        color: #4B5A6D; font-size: 11px; font-weight: 500;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    /* One size and family for every footer item; weight and colour still
       carry the hierarchy (title bold, pills tinted). */
    QLabel#statusStrong {
        color: #15233A; font-size: 11px; font-weight: 700;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QLabel#statusMixPill {
        background: #E9F8EF; color: #067647; border-radius: 9px;
        padding: 3px 9px; font-size: 11px; font-weight: 600;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QLabel#statusPill {
        background: #F2F4F7; color: #475467; border-radius: 8px;
        padding: 3px 9px; font-size: 11px; font-weight: 500;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QFrame#statusPillBox {
        background: #F2F4F7; border-radius: 8px; border: none;
    }
    QLabel#statusValue {
        color: #344054; font-size: 11px; font-weight: 600;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QLabel#statusPillText {
        background: transparent; color: #475467;
        font-size: 11px; font-weight: 500;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }
    QLabel#statusPillStrong {
        background: #EFF4FF; color: #1D4ED8; border-radius: 8px;
        padding: 3px 9px; font-size: 11px; font-weight: 600;
        font-family: "Inter", "SF Pro Text", "Segoe UI Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    }    QLabel#statusModePill {
        background: transparent; color: #475467;
        padding: 0; font-size: 11px; font-weight: 600;
    }
    QLabel#statusSafetyPill {
        background: #FEF3E2; color: #B54708; border-radius: 9px;
        padding: 3px 9px; font-size: 10px; font-weight: 600;
    }
    QFrame#statusSep { background: #D8E3EA; border: none; }

    QPushButton {
        background: #FFFFFF; border: 1px solid #D0D5DD;
        border-radius: 8px; padding: 7px 13px; color: #344054;
        font-size: 11.5px;
    }
    QPushButton:hover { background: #F8FAFC; border-color: #B8C4D3; }
    QPushButton:disabled {
        color: #B0B8C4; background: #F9FAFB; border-color: #EAECF0;
    }
    QPushButton#primary {
        background: #316CF4; color: #FFFFFF;
        border: 1px solid #316CF4; font-weight: 600;
    }
    QPushButton#primary:hover { background: #255FD2; border-color: #255FD2; }
    QPushButton#primary:disabled {
        background: #E4E7EC; color: #667085; border: 1px solid #D0D5DD;
    }
    QPushButton#danger {
        background: #FFFFFF; color: #C0322F;
        border: 1px solid #F2B8B5; font-weight: 600;
    }
    QPushButton#danger:hover { background: #FEECEC; }
    QPushButton#danger:disabled {
        background: #F9FAFB; color: #B0B8C4; border-color: #EAECF0;
    }
    QPushButton#ghost { background: transparent; border: 1px solid #E2E8F0; }

    QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
        background: #FFFFFF; border: 1px solid #D0D5DD;
        border-radius: 7px; padding: 5px 7px; color: #1D2939;
        selection-background-color: #DCEBFF;
    }
    QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus {
        border: 1px solid #316CF4;
    }
    QComboBox {
        background: #FFFFFF; border: 1px solid #E4EAF2;
        border-radius: 8px; padding: 5px 10px; color: #344054;
        min-height: 24px;
    }
    QComboBox:hover { border-color: #C5D4E8; }
    QComboBox QAbstractItemView {
        background: #FFFFFF; color: #1D2939;
        border: 1px solid #E4EAF2; border-radius: 8px;
        padding: 4px; outline: 0;
        selection-background-color: #EAF2FF; selection-color: #1D4ED8;
    }
    QComboBox::drop-down { border: none; width: 22px; }
    QComboBox::down-arrow { image: none; width: 0; height: 0; }
    QCheckBox { color: #475467; font-size: 10.5px; spacing: 6px; }
    QCheckBox::indicator {
        width: 14px; height: 14px; border: 1px solid #B8C4D3;
        border-radius: 4px; background: #FFFFFF;
    }
    QCheckBox::indicator:checked { background: #316CF4; border-color: #316CF4; }
    QTableWidget::indicator {
        width: 14px; height: 14px; border: 1px solid #B8C4D3;
        border-radius: 3px; background: #FFFFFF;
    }
    QTableWidget::indicator:checked { background: #316CF4; border-color: #316CF4; }

    QMenu {
        background: #FFFFFF; color: #1D2939;
        border: 1px solid #D0D5DD; border-radius: 8px; padding: 5px;
    }
    QMenu::item { padding: 6px 28px 6px 12px; border-radius: 5px; }
    QMenu::item:selected { background: #EFF4FF; color: #1D4ED8; }
    QMenu::separator { height: 1px; background: #EAECF0; margin: 4px 8px; }
    QMenu::indicator { width: 14px; height: 14px; }

    QScrollArea { background: transparent; border: none; }
    QScrollBar:vertical {
        background: transparent; width: 8px; margin: 4px 1px;
    }
    QScrollBar::handle:vertical {
        background: #CBD5E1; border-radius: 4px; min-height: 28px;
    }
    QScrollBar::handle:vertical:hover { background: #94A3B8; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar:horizontal { background: transparent; height: 8px; }
    QScrollBar::handle:horizontal {
        background: #CBD5E1; border-radius: 4px; min-width: 28px;
    }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
    QSplitter::handle { background: transparent; }
    QSplitter::handle:hover { background: #DCE4EF; }

    QTabBar#deviceTabs::tab {
        background: transparent; color: #667085;
        padding: 7px 14px; margin-right: 4px;
        border: none; border-bottom: 2px solid transparent;
        font-size: 12px; font-weight: 600;
    }
    QTabBar#deviceTabs::tab:selected {
        color: #175CD3; border-bottom: 2px solid #316CF4;
    }
    QTabBar#deviceTabs::tab:hover { color: #344054; }

    QStatusBar { background: transparent; color: #64748B; }
    QStatusBar::item { border: none; }

    QDialog { background: #F5F7FA; }
    QDialog QLabel { color: #344054; }

    QDialog QTabWidget::pane {
        background: #FFFFFF; border: 1px solid #E2E8F0;
        border-radius: 10px; top: -1px;
    }
    QDialog QTabBar::tab {
        background: transparent; color: #64748B; border: none;
        border-bottom: 2px solid transparent;
        padding: 7px 14px; margin-right: 2px;
    }
    QDialog QTabBar::tab:selected {
        color: #1D4ED8; border-bottom: 2px solid #316CF4;
        font-weight: 600;
    }
    QDialog QTabBar::tab:hover { color: #344054; }
    QDialog QTableWidget {
        background: #FFFFFF; border: 1px solid #E2E8F0;
        border-radius: 8px; gridline-color: #EAECF0;
        alternate-background-color: #FAFBFC;
    }
    QDialog QHeaderView::section {
        background: #FAFBFC; color: #475467; border: none;
        border-bottom: 1px solid #E2E8F0; padding: 7px 8px;
        font-weight: 600;
    }
    QDialog QTextEdit {
        background: #FFFFFF; border: 1px solid #E2E8F0;
        border-radius: 8px; color: #344054; padding: 6px;
    }
""" + TOOLTIP_QSS

def draw_flat_check(painter, box, state) -> None:
    """The single flat checkbox visual shared by tables, headers and dialogs."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPen

    painter.save()
    painter.setRenderHint(painter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor("#B8C4D3"), 1))
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawRoundedRect(box, 3, 3)
    if state == Qt.CheckState.Checked:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#316CF4"))
        painter.drawRoundedRect(box, 3, 3)
        painter.setPen(QPen(QColor("#FFFFFF"), 1.8))
        painter.drawLine(QPointF(box.left() + 3, box.center().y()),
                         QPointF(box.left() + 6, box.bottom() - 3))
        painter.drawLine(QPointF(box.left() + 6, box.bottom() - 3),
                         QPointF(box.right() - 2, box.top() + 3))
    elif state == Qt.CheckState.PartiallyChecked:
        painter.setPen(QPen(QColor("#316CF4"), 1.8))
        painter.drawLine(QPointF(box.left() + 3, box.center().y()),
                         QPointF(box.right() - 3, box.center().y()))
    painter.restore()

def _rounded_item_delegate():
    """Item delegate that paints a flat rounded highlight.

    Style sheets can recolor the item, but Fusion still draws its square
    highlight plus a focus frame on top.  Painting the row ourselves is the
    only way to get the same flat pill everywhere (the gas picker included).
    """
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QStyle, QStyledItemDelegate

    class RoundedItemDelegate(QStyledItemDelegate):
        def paint(self, painter, option, index):  # noqa: N802 - Qt API
            painter.save()
            painter.setRenderHint(painter.RenderHint.Antialiasing, True)
            rect = QRectF(option.rect).adjusted(3.0, 1.5, -3.0, -1.5)
            selected = bool(option.state & QStyle.StateFlag.State_Selected)
            hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
            if selected:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#EFF4FF"))
                painter.drawRoundedRect(rect, 7.0, 7.0)
            elif hovered:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#F5F8FF"))
                painter.drawRoundedRect(rect, 7.0, 7.0)
            colour = "#1D4ED8" if selected else "#101828"
            font = option.font
            if selected:
                font.setWeight(font.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(QColor(colour))
            painter.drawText(
                rect.adjusted(9.0, 0.0, -9.0, 0.0),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                str(index.data() or ""),
            )
            painter.restore()

    return RoundedItemDelegate
