"""One dropdown implementation for the whole application."""
from __future__ import annotations


from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox,
                               QFrame, QListWidget, QListWidgetItem,
                               QStyledItemDelegate, QVBoxLayout)
import contextlib

ROW_H = 28
PAD = 6
PAD_Y = 6
FIELD_H = 33
HIGHLIGHT_H = 20
MAX_ROWS = 8


class _RowDelegate(QStyledItemDelegate):
    """Full row for layout, but a shorter inset pill for selected/hover."""

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), ROW_H)

    def paint(self, painter, option, index):
        from PySide6.QtWidgets import QStyle

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = option.rect
        inset = (ROW_H - HIGHLIGHT_H) // 2
        pill = rect.adjusted(0, inset, 0, -inset)
        state = option.state
        active = bool(state & (QStyle.State_Selected | QStyle.State_MouseOver))
        if active:
            path = QPainterPath()
            path.addRoundedRect(QRectF(pill), 6.0, 6.0)
            painter.fillPath(path, QColor("#EFF4FF"))
        painter.setPen(QPen(QColor("#1D4ED8" if active else "#1D2939")))
        text = index.data(Qt.DisplayRole) or ""
        painter.drawText(pill.adjusted(10, 0, -10, 0),
                         Qt.AlignLeft | Qt.AlignVCenter, str(text))
        painter.restore()


class _PopupFrame(QFrame):
    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 10.0, 10.0)
        painter.fillPath(path, QColor("#FFFFFF"))
        pen = QPen(QColor("#D0D5DD"))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.drawPath(path)
        painter.end()


class CleanCombo(QComboBox):
    def __init__(self, parent=None, editable: bool = False):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(FIELD_H)
        self.setMaximumHeight(FIELD_H)
        self._opened = False
        self._last_toggle_stamp = None
        self._popup = _PopupFrame(self, Qt.Tool | Qt.FramelessWindowHint
                                  | Qt.NoDropShadowWindowHint)
        self._popup.setAttribute(Qt.WA_TranslucentBackground, True)
        self._popup.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._list = QListWidget(self._popup)
        self._list.setFrameShape(QFrame.NoFrame)
        self._list.setUniformItemSizes(True)
        self._list.setItemDelegate(_RowDelegate(self._list))
        self._list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self._list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._list.setFocusPolicy(Qt.NoFocus)
        self._list.setMouseTracking(True)
        self._list.setStyleSheet(
            "QListWidget { background:transparent; border:none; outline:0;"
            " padding:0px; font-size:13px; }"
            "QListWidget::item { height:%dpx; padding:0px;"
            " border:none; border-radius:6px; color:#1D2939;"
            " background:transparent; }"
            "QScrollBar:vertical { width:7px; background:transparent;"
            " margin:2px; }"
            "QScrollBar::handle:vertical { background:#CBD5E1;"
            " border-radius:3px; min-height:20px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {"
            " height:0px; }" % ROW_H)
        outer = QFrame(self._popup)
        outer.setStyleSheet("QFrame { background:transparent; border:none; }")
        box = QVBoxLayout(outer)
        box.setContentsMargins(PAD, PAD_Y, PAD, PAD_Y)
        box.addWidget(self._list)
        shell = QVBoxLayout(self._popup)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.addWidget(outer)
        self._list.itemClicked.connect(self._pick)

    def sizeHint(self):  # noqa: N802
        size = super().sizeHint()
        return QSize(size.width(), FIELD_H)

    def minimumSizeHint(self):  # noqa: N802
        size = super().minimumSizeHint()
        return QSize(size.width(), FIELD_H)

    def showPopup(self) -> None:  # noqa: N802
        if self._opened:
            self.hidePopup()
            return
        count = self.count()
        if count == 0:
            return
        self._list.clear()
        for i in range(count):
            item = QListWidgetItem(self.itemText(i))
            item.setData(Qt.UserRole, i)
            item.setSizeHint(QSize(0, ROW_H))
            self._list.addItem(item)
        cur = self.currentIndex()
        if 0 <= cur < self._list.count():
            self._list.setCurrentRow(cur)
            self._list.scrollToItem(self._list.item(cur))
        rows = min(count, MAX_ROWS)
        width = max(180, self.width())
        height = rows * ROW_H + 2 * PAD_Y
        screen = self.screen().availableGeometry() if self.screen() else None
        below = self.mapToGlobal(QPoint(0, self.height()))
        if screen is not None:
            if below.y() + height > screen.bottom() - 4:
                above = self.mapToGlobal(QPoint(0, -height))
                below = above if above.y() >= screen.top() + 4 else below
            width = min(width, screen.width() - 8)
            height = min(height, screen.height() - 8)
        self._list.setFixedHeight(rows * ROW_H)
        self._popup.setFixedSize(width, height)
        self._popup.move(below)
        self._list.setVerticalScrollBarPolicy(
            Qt.ScrollBarAsNeeded if count > MAX_ROWS else Qt.ScrollBarAlwaysOff)
        self._popup.show()
        self._popup.raise_()
        QApplication.instance().installEventFilter(self)
        self._filter_installed = True
        self._opened = True

    def hidePopup(self) -> None:  # noqa: N802
        with contextlib.suppress(RuntimeError):
            self._popup.hide()
        if getattr(self, "_filter_installed", False):
            QApplication.instance().removeEventFilter(self)
            self._filter_installed = False
        self._opened = False

    def _pick(self, item) -> None:
        idx = item.data(Qt.UserRole)
        if idx is not None:
            self.setCurrentIndex(int(idx))
            self.currentIndexChanged.emit(int(idx))
            self.activated.emit(int(idx))
        self.hidePopup()

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == QEvent.MouseButtonPress and self._opened:
            try:
                gpos = event.globalPosition().toPoint()
            except Exception:
                gpos = None
            if gpos is not None:
                in_popup = self._popup.geometry().contains(gpos)
                in_field = self.rect().contains(self.mapFromGlobal(gpos))
                if not in_popup and not in_field:
                    self.hidePopup()
        return super().eventFilter(obj, event)

    def mousePressEvent(self, event):  # noqa: N802
        import time as _t
        stamp = getattr(event, "timestamp", lambda: None)()
        if stamp == self._last_toggle_stamp:
            return
        self._last_toggle_stamp = stamp
        if self._opened:
            self.hidePopup()
        else:
            self.showPopup()
        self._last_click_toggle = _t.monotonic()
        event.accept()

    def keyPressEvent(self, event):  # noqa: N802
        if self._opened and event.key() == Qt.Key_Escape:
            self.hidePopup()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 7.0, 7.0)
        enabled = self.isEnabled()
        focused = self.hasFocus()
        painter.fillPath(path, QColor("#F9FAFB") if not enabled else QColor("#FFFFFF"))
        pen = QPen(QColor("#84ADFF") if focused else QColor("#D0D5DD"))
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.drawPath(path)
        color = QColor("#98A2B3") if not enabled else QColor("#1D2939")
        painter.setPen(QPen(color))
        fm = QFontMetrics(self.font())
        text = fm.elidedText(self.currentText(), Qt.ElideRight, self.width() - 46)
        painter.drawText(self.rect().adjusted(10, 0, -32, 0),
                         Qt.AlignLeft | Qt.AlignVCenter, text)
        pen = QPen(QColor("#667085"))
        pen.setWidthF(1.6)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        cx = self.width() - 17
        cy = self.height() / 2
        painter.drawLine(cx - 4, cy - 2, cx, cy + 2)
        painter.drawLine(cx, cy + 2, cx + 4, cy - 2)
        painter.end()
