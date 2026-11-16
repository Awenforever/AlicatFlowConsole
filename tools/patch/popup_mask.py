def round_popup(widget) -> None:
    """Clip a popup window to a rounded shape.

    Qt paints menu/combo popups on their own top-level window.  A stylesheet
    border-radius alone leaves the window's square background visible in the
    four corners (the white wedges under a combo), so the window itself is
    masked to the same rounded rectangle.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPainterPath, QRegion
    from PySide6.QtWidgets import QWidget

    if not isinstance(widget, QWidget):
        return
    widget.setAttribute(Qt.WA_TranslucentBackground, False)
    widget.setAttribute(Qt.WA_NoSystemBackground, False)
    widget.setWindowFlag(Qt.NoDropShadowWindowHint, True)
    _apply_round_mask(widget)


def _apply_round_mask(widget, radius: int = 10) -> None:
    """Mask the top-level window to a rounded rect of its current size."""
    from PySide6.QtGui import QPainterPath, QRegion

    size = widget.size()
    if size.width() <= 0 or size.height() <= 0:
        return
    path = QPainterPath()
    path.addRoundedRect(0, 0, size.width(), size.height(), radius, radius)
    widget.setMask(QRegion(path.toFillPolygon().toPolygon()))
