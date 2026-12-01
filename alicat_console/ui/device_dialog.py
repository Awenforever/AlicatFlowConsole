
"""Per-device settings dialog.

The old dialog was a tab bar plus one long form: the tabs said nothing about
what they meant, and the fields were ordered by how the config class happens
to be laid out rather than by what the operator is doing.  This version keeps
one device on screen and groups its settings into flat cards — identity,
measurement, data source, live readback — with the same visual language as the
Excel import dialog (white cards on a light page, no heavy borders).
"""
from __future__ import annotations

import copy

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout,
    QSpacerItem,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)
from .mac_chrome import MacDialog

from ..models import AppConfig, DeviceConfig, MappingConfig
from .theme import POPUP_STYLE, draw_flat_check


class ReadbackTile(QFrame):
    """One quiet metric: a small caption above a single value."""

    def __init__(self, caption: str, parent=None):
        super().__init__(parent)
        self.setObjectName("readbackTile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(0)
        self.caption = QLabel(caption)
        self.caption.setObjectName("tileCaption")
        self.value = QLabel("—")
        self.value.setObjectName("tileValue")
        self.value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.caption)
        layout.addWidget(self.value)

    def set_value(self, text: str) -> None:
        text = str(text)
        if self.value.text() != text:
            self.value.setText(text)


class FlatCheckBox(QCheckBox):
    """Checkbox drawn with the import dialog box: white, then blue + tick."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(20)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        box = QRectF(1.0, (self.height() - 15) / 2.0, 15.0, 15.0)
        state = (Qt.CheckState.Checked if self.isChecked()
                 else Qt.CheckState.Unchecked)
        draw_flat_check(painter, box, state)
        painter.setPen(QColor("#101828" if self.isEnabled() else "#98A2B3"))
        painter.setFont(self.font())
        painter.drawText(QRectF(23.0, 0.0, self.width() - 24.0, self.height()),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         self.text())
        painter.end()


from .clean_combo import CleanCombo as _CleanCombo


class FlatCombo(_CleanCombo):
    """Backward-compatible name; all combos now use CleanCombo."""

    pass


def _chevron_pixmap_path() -> str:
    """Write a tiny chevron PNG once and return its path for the style sheet.

    Qt style sheets cannot take a QIcon, and the platform arrow turns into a
    grey block once the combo box gets a custom border radius.  Drawing our own
    keeps the flat look identical everywhere.
    """
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

    path = Path(tempfile.gettempdir()) / "alicat-ui-chevron.png"
    if path.exists() and path.stat().st_size > 0:
        return str(path)
    pixmap = QPixmap(18, 18)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor("#667085"), 1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline([QPointF(5, 7.5), QPointF(9, 11.5), QPointF(13, 7.5)])
    painter.end()
    pixmap.save(str(path), "PNG")
    return str(path)


def _style_dialog() -> str:
    chevron = _chevron_pixmap_path().replace("\\", "/")
    return """
            QDialog { background: #F6F8FB; }
            QLabel#dlgTitle { font-size: 17px; font-weight: 700; color: #101828; }
            QLabel#dlgHint { font-size: 11.5px; color: #667085; }
            QLabel#cardTitle { font-size: 12.5px; font-weight: 700; color: #101828; }
            QLabel#cardHint { font-size: 11px; color: #98A2B3; }
            QLabel#fieldLabel { font-size: 11.5px; color: #475467; }
            QLabel#fieldHint { font-size: 10.5px; color: #98A2B3; }
            QFrame#readbackTile {
                background: #F8FAFC; border: 1px solid #EFF2F6;
                border-radius: 8px;
            }
            QLabel#tileCaption { font-size: 11px; color: #98A2B3; }
            QLabel#tileValue {
                font-family: 'SF Mono', 'Cascadia Mono', 'Consolas', monospace;
                font-size: 15px; font-weight: 600; color: #1D2939;
            }
            QLabel#dlgError { font-size: 11.5px; color: #C0322F; }
            QFrame#settingsCard {
                background: #FFFFFF; border: 1px solid #EAECF0;
                border-radius: 10px;
            }
            QScrollArea#settingsScroll { background: transparent; border: none; }
            QWidget#settingsBody { background: transparent; }
            QFrame#chipRule { background: #EAECF0; border: none; }
            QPushButton#deviceChip {
                background: transparent; color: #667085;
                border: none; border-bottom: 2px solid transparent;
                border-radius: 0; padding: 7px 16px 6px 16px;
                font-size: 12px;
            }
            QPushButton#deviceChip:hover { color: #344054; background: #EEF2F7; }
            QPushButton#deviceChip:checked {
                color: #101828; font-weight: 600;
                background: #FFFFFF;
                border-bottom: 2px solid #316CF4;
                border-top-left-radius: 8px; border-top-right-radius: 8px;
            }
            QLineEdit, QComboBox, QDoubleSpinBox {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 7px; padding: 5px 9px; min-height: 20px;
                font-size: 12px; color: #101828;
                selection-background-color: #D6E6FF; selection-color: #101828;
            }
            QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {
                border-color: #316CF4;
            }
            QComboBox { padding-right: 26px; }
            /* FlatCombo draws its own chevron, so the stock sub-control (the
               "box inside the box") is switched off for every combo. */
            QComboBox::drop-down { width: 0px; border: none; background: transparent; }
            QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
            QDoubleSpinBox { padding-right: 6px; }
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
                width: 0; height: 0; border: none;
            }
            QLabel#formulaMark { color: #98A2B3; font-size: 12px; }
            QComboBox QAbstractItemView {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 8px; padding: 4px; outline: 0;
                selection-background-color: transparent;
                selection-color: #101828;
            }
            QComboBox QAbstractItemView::item {
                padding: 6px 9px; border: none; border-radius: 6px;
                min-height: 18px;
            }
            /* The chosen row is a plain filled pill, no outline box. */
            QComboBox QAbstractItemView::item:selected {
                background: #EFF4FF; color: #1D4ED8;
                border: none; outline: none;
            }
            QCheckBox { font-size: 11.5px; color: #344054; spacing: 7px; }
            QPushButton {
                background: #FFFFFF; border: 1px solid #D0D5DD;
                border-radius: 7px; padding: 6px 16px; font-size: 12px;
                color: #344054;
            }
            QPushButton:hover { background: #F2F4F7; }
            QPushButton#primary {
                background: #316CF4; border-color: #316CF4; color: #FFFFFF;
                font-weight: 600;
            }
            QPushButton#primary:hover { background: #245FD8; }
            QPushButton#ghost { background: transparent; border-color: #D0D5DD; }
        """.replace("CHEVRON_URL", chevron)