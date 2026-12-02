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
/* No plain :default selector: Qt gives that state to whichever button
   was pressed last, so every ordinary button turned into the blue
   primary one - white text on a white background. */
QPushButton#primary {
    background: #316CF4; border-color: #316CF4; color: #FFFFFF;
    font-weight: 600;
}
QPushButton#primary:hover {
    background: #245FD8; border-color: #245FD8;
}
QPushButton#primary:focus { color: #FFFFFF; }
QPushButton#primary:pressed {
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

from pathlib import Path as _Path
_THEME_QSS = _Path(__file__).resolve().parents[2] / "assets" / "theme.qss"
GLASS_STYLE = _THEME_QSS.read_text(encoding="utf-8")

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