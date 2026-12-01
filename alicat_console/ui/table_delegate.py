"""Painting for the condition table: the cell delegate and the header."""
from __future__ import annotations
import contextlib
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPalette, QPen,
)
from PySide6.QtWidgets import (
    QAbstractItemDelegate, QHeaderView, QLineEdit, QStyle, QStyledItemDelegate,
)
from .theme import tint

ABNORMAL_CELL_ROLE = Qt.UserRole + 41
EDITED_CELL_ROLE = Qt.UserRole + 42
SPACER_ROLE = Qt.UserRole + 43


class DeviceCellDelegate(QStyledItemDelegate):
    """Identity rails, current-row marker and execution-status pills."""

    editingStarted = Signal()
    editingFinished = Signal()

    def createEditor(self, parent, option, index):
        editor = super().createEditor(parent, option, index)
        if isinstance(editor, QLineEdit):
            editor.setObjectName("cellEditor")
            editor.setFrame(False)
            editor.setStyleSheet(
                "QLineEdit#cellEditor {"
                " font-size:12px; font-weight:600;"
                " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
                " color:#182235; background:#FFFFFF;"
                " border:1px solid #316CF4; border-radius:4px;"
                " padding:0 5px;"
                " selection-background-color:#2F6FED;"
                " selection-color:#FFFFFF; }"
                "QLineEdit#cellEditor:focus {"
                " border:1px solid #316CF4; border-radius:4px;"
                " background:#FFFFFF; padding:0 5px;"
                " selection-background-color:#2F6FED;"
                " selection-color:#FFFFFF; }"
            )
            palette = editor.palette()
            palette.setColor(QPalette.Highlight, QColor("#2F6FED"))
            palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
            editor.setPalette(palette)
            alignment = index.data(Qt.TextAlignmentRole)
            editor.setAlignment(
                Qt.Alignment(alignment) if alignment is not None
                else Qt.AlignLeft | Qt.AlignVCenter
            )
            editor.setTextMargins(4, 0, 4, 0)
            editor.setFixedHeight(max(22, option.rect.height() - 3))
            # Commit on focus-out as well: the user does not have to press
            # Enter.  Enter still commits through the same path.
            editor.editingFinished.connect(
                lambda e=editor: self._commit_and_close(e)
            )
            QTimer.singleShot(0, editor.selectAll)
        self.editingStarted.emit()
        return editor

    def _commit_and_close(self, editor) -> None:
        if getattr(editor, "_commit_done", False):
            return
        editor._commit_done = True
        try:
            self.commitData.emit(editor)
        except RuntimeError:
            return
        with contextlib.suppress(RuntimeError):
            self.closeEditor.emit(
                editor, QAbstractItemDelegate.EndEditHint.SubmitModelCache
            )

    def updateEditorGeometry(self, editor, option, index):
        rect = option.rect
        height = min(max(22, rect.height() - 3), 26)
        hint = editor.sizeHint().width()
        width = min(max(96, hint), max(96, rect.width() - 4))
        alignment = index.data(Qt.TextAlignmentRole)
        right = bool(alignment is not None and int(alignment) & int(Qt.AlignRight))
        x = rect.right() - width - 2 if right else rect.left() + 2
        editor.setGeometry(x, rect.top() + 1, width, height)

    def destroyEditor(self, editor, index):
        with contextlib.suppress(RuntimeError, TypeError):
            editor.editingFinished.disconnect()
        self.editingFinished.emit()
        super().destroyEditor(editor, index)

    @staticmethod
    def _draw_status_icon(painter: QPainter, rect: QRectF, tone: str) -> None:
        center = rect.center()
        painter.save()
        if tone == "pending":
            pen = QPen(painter.pen().color(), 1.5)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, 4.4, 4.4)
        elif tone == "running":
            painter.setPen(Qt.NoPen)
            path = QPainterPath()
            path.moveTo(center.x() - 3.2, center.y() - 4.6)
            path.lineTo(center.x() + 4.6, center.y())
            path.lineTo(center.x() - 3.2, center.y() + 4.6)
            path.closeSubpath()
            painter.drawPath(path)
        elif tone == "applied":
            pen = QPen(painter.pen().color(), 2.2)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPolyline([
                QPointF(center.x() - 4.4, center.y() + 0.2),
                QPointF(center.x() - 1.2, center.y() + 3.4),
                QPointF(center.x() + 4.6, center.y() - 3.6),
            ])
        elif tone == "history":
            pen = QPen(painter.pen().color(), 1.7)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, 5.2, 5.2)
            painter.drawPolyline([
                QPointF(center.x() - 2.6, center.y()),
                QPointF(center.x() - 0.4, center.y() + 2.0),
                QPointF(center.x() + 2.8, center.y() - 2.4),
            ])
        else:
            pen = QPen(painter.pen().color(), 1.5)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, 4.6, 4.6)
            painter.drawLine(
                QPointF(center.x() - 2.2, center.y()),
                QPointF(center.x() + 2.2, center.y()),
            )
        painter.restore()

    STATUS_COLORS = {
        "pending": ("#F2F4F7", "#475467"),
        "running": ("#EFF4FF", "#1D4ED8"),
        "applied": ("#ECFDF3", "#067647"),
        "history": ("#F0FDF4", "#3F6212"),
        "shut": ("#FEF3E2", "#B54708"),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.device_colors: dict[int, str] = {}
        self.status_column = -1
        self.statuses: dict[int, object] = {}
        self.current_row = -1
        self.error_rows: set[int] = set()
        self.warning_rows: set[int] = set()
        self.abnormal_rows: set[int] = set()
        self.edited_rows: set[int] = set()
        self.row_conditions: list[int] = []
        self.pick_mode = False
        self.hover_column = -1

    def paint(self, painter: QPainter, option, index) -> None:
        if index.data(SPACER_ROLE):
            painter.save()
            painter.fillRect(option.rect, QColor("#FFFFFF"))
            pen = QPen(QColor("#000000"), 3.0)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            viewport_width = self.parent().viewport().width()
            start = viewport_width / 2.0 - viewport_width / 4.0
            end = viewport_width / 2.0 + viewport_width / 4.0
            left = max(option.rect.left(), start)
            right = min(option.rect.right(), end)
            if right > left:
                y = option.rect.center().y()
                base = QColor("#98A2B3")
                gradient = QLinearGradient(start, y, end, y)
                gradient.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), 0))
                gradient.setColorAt(0.2, QColor(base.red(), base.green(), base.blue(), 205))
                gradient.setColorAt(0.8, QColor(base.red(), base.green(), base.blue(), 205))
                gradient.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
                pen = QPen(QBrush(gradient), 3.0)
                pen.setCapStyle(Qt.RoundCap)
                painter.setPen(pen)
                painter.drawLine(QPointF(left, y), QPointF(right, y))
            painter.restore()
            return
        if index.data(EDITED_CELL_ROLE):
            # Draw the corrected cell explicitly: row selection must not hide
            # the orange "edited" text colour, but background stays normal.
            painter.save()
            selected = bool(option.state & QStyle.State_Selected)
            background = QColor("#E8F1FF") if selected else QColor("#FFFFFF")
            painter.fillRect(option.rect, background)
            painter.setPen(QColor("#B54708"))
            align = index.data(Qt.TextAlignmentRole)
            alignment = Qt.Alignment(int(align)) if align is not None else (
                Qt.AlignLeft | Qt.AlignVCenter)
            text = str(index.data(Qt.DisplayRole) or "")
            painter.drawText(option.rect.adjusted(9, 0, -9, 0), alignment, text)
            painter.restore()
        else:
            super().paint(painter, option, index)
        if index.data(ABNORMAL_CELL_ROLE):
            painter.save()
            if not (option.state & QStyle.State_Selected):
                painter.fillRect(option.rect, QColor(254, 205, 202, 118))
            painter.restore()
        if self.pick_mode and self.hover_column == index.column():
            painter.save()
            painter.fillRect(option.rect, QColor(49, 108, 244, 30))
            painter.restore()
        if index.column() == self.status_column:
            row_key = (self.row_conditions[index.row()]
                       if index.row() < len(self.row_conditions)
                       else index.row())
            status = self.statuses.get(row_key)
            if status is None:
                return
            bg, fg = self.STATUS_COLORS.get(status.tone, self.STATUS_COLORS["pending"])
            painter.save()
            rect = option.rect.adjusted(3, 4, -3, -4)
            pill = QRectF(rect.left() + max(0, (rect.width() - 30) / 2),
                          rect.top(), 30, max(18, rect.height()))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(bg))
            painter.drawRoundedRect(pill, 7, 7)
            painter.setPen(QColor(fg))
            painter.setBrush(QColor(fg))
            self._draw_status_icon(painter, pill, status.tone)
            painter.restore()
            return
        color = self.device_colors.get(index.column())
        if color:
            painter.save()
            rail = QColor(color)
            rail.setAlpha(170)
            painter.fillRect(option.rect.left(), option.rect.top(), 1,
                             option.rect.height(), rail)
            painter.restore()



class DeviceHeaderView(QHeaderView):
    """Paints device columns as solid color blocks matching their cards."""

    hoverSection = Signal(int)

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.device_colors: dict[int, str] = {}
        self.pick_mode = False
        self.pick_columns: set[int] = set()
        self.hovered_section = -1
        self.pick_color = "#2F6FED"
        self.setSectionsClickable(True)
        self.setHighlightSections(False)
        self.setDefaultAlignment(Qt.AlignCenter)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)

    def mouseMoveEvent(self, event) -> None:
        index = self.logicalIndexAt(event.position().toPoint())
        if index != self.hovered_section:
            self.hovered_section = index
            self.viewport().update()
            self.hoverSection.emit(index)
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self.hovered_section != -1:
            self.hovered_section = -1
            self.viewport().update()
            self.hoverSection.emit(-1)
        super().leaveEvent(event)

    def set_pick_mode(self, active: bool, columns: set[int] | None = None,
                      color: str | None = None) -> None:
        self.pick_mode = active
        self.pick_columns = set(columns or ())
        self.hovered_section = -1
        if color:
            self.pick_color = color
        self.viewport().update()

    def paintSection(self, painter: QPainter, rect, logical_index: int) -> None:
        painter.save()
        painter.setClipRect(rect)
        color = self.device_colors.get(logical_index)
        eligible = (
            self.pick_mode and logical_index in self.pick_columns
        )
        hovered = eligible and logical_index == self.hovered_section
        if color:
            painter.fillRect(rect, tint(color, 0.94))
            painter.fillRect(rect.left(), rect.top(), 4, rect.height(),
                             QColor(color))
        elif hovered:
            painter.fillRect(rect, QColor("#DDEBFF"))
        else:
            painter.fillRect(rect, QColor("#FFFFFF"))
        painter.fillRect(rect.left(), rect.bottom(), rect.width(), 1,
                         QColor("#EEF2F6"))
        text = self.model().headerData(
            logical_index, Qt.Horizontal, Qt.DisplayRole
        ) if self.model() else ""
        font = self.font()
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#175CD3" if hovered else
                              ("#175CD3" if eligible else "#101828")))
        painter.drawText(
            rect.adjusted(7, 3, -5, -3),
            Qt.AlignCenter | Qt.TextWordWrap,
            str(text or ""),
        )
        if eligible:
            painter.fillRect(rect.left(), rect.bottom() - 2, rect.width(), 2,
                             QColor(self.pick_color))
        painter.restore()
