"""Diagnostics window: what is wrong, and what can be fixed from here."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QGuiApplication
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QAbstractItemView, QDialogButtonBox, QFrame,
    QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QScrollArea,
    QHeaderView, QTabWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)
from .mac_chrome import MacDialog

from .. import __version__
from ..config import APP_TITLE, config_as_json
from ..diagnostics import (
    SEVERITY_ERROR, SEVERITY_INFO, SEVERITY_WARN, Finding, analyze,
)
from ..models import AppConfig
from ..protocol import gas_matches
from ..transport import list_serial_port_info
from .device_dialog import FlatCombo
from .components import use_rounded_scrollbars
import contextlib


SEVERITY_STYLE = {
    SEVERITY_ERROR: ("#F04438", "#FEF3F2", "错误"),
    SEVERITY_WARN: ("#F79009", "#FFF6ED", "警告"),
    SEVERITY_INFO: ("#316CF4", "#EFF4FF", "提示"),
}

from pathlib import Path as _Path
PAGE_QSS = (_Path(__file__).resolve().parents[2] / "assets" / "diagnostics.qss").read_text(encoding="utf-8")


def _mono_font(size: int = 11) -> QFont:
    from .fonts import mono_family

    font = QFont(mono_family())
    font.setStyleHint(QFont.Monospace)
    font.setPixelSize(size)
    return font


class PrimaryButton(QPushButton):
    """Blue action button whose hover/pressed states are drawn, not just styled.

    Qt's :hover pseudo-state only applies while the window is active, which in
    practice left the button looking dead.  The three states are set from
    enter/leave/press events so the feedback is always visible.
    """

    NORMAL = "#316CF4"
    HOVER = "#2557D6"
    PRESSED = "#1D45AC"

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setObjectName("primary")
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self._paint(self.NORMAL)

    def _paint(self, colour: str) -> None:
        self.setStyleSheet(
            f"QPushButton {{ background: {colour}; color: #FFFFFF;"
            " border: none; border-radius: 7px; padding: 6px 16px;"
            " font-size: 12px; font-weight: 600; }")

    def enterEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.HOVER)

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.NORMAL)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.PRESSED)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.HOVER if self.underMouse() else self.NORMAL)
        super().mouseReleaseEvent(event)

def format_link_report(payload: dict) -> str:
    """Plain-text report a person can act on."""
    lines = []
    for port in payload.get("ports", []):
        lines.append(f"{port['port_id']}（{port.get('resolved') or '未解析'}）")
        if port.get("adapter"):
            lines.append(f"  适配器：{port['adapter']}")
        if port.get("error"):
            lines.append(f"  打开失败：{port['error']}")
        lines.append(f"  结论：{port['verdict']}")
        lines.append(f"  被动监听：{port['listen_bytes']} 字节"
                     + (f"  [{port['listen_hex']}]" if port.get("listen_hex") else ""))
        for poll in port.get("polls", []):
            ms = f"{poll['ms']} ms" if poll.get("ms") else "无应答"
            detail = f"  [{poll['hex']}]" if poll.get("hex") else ""
            if poll.get("error"):
                detail = f"  错误：{poll['error']}"
            lines.append(f"    Unit {poll['unit']}：{poll['bytes']} 字节，{ms}{detail}")
        lines.append("")
    if not payload.get("ok"):
        lines.append("没有任何设备应答。适配器在、串口能打开、但收不到字节，"
                     "问题在适配器之后：仪表电源、或仪表侧的串口线。")
    return "\n".join(lines).strip()


class LinkCheckThread(QThread):
    """Run the serial self test off the UI thread: it takes several seconds."""

    report_ready = Signal(object)

    def __init__(self, cfg, parent=None, live=None):
        super().__init__(parent)
        self.cfg = cfg
        self.live = live

    def run(self) -> None:  # noqa: D401 - Qt entry point
        try:
            from ..linkcheck import link_check

            transports = self.live() if self.live is not None else None
            payload = link_check(self.cfg, live=transports)
        except Exception as exc:  # never let a thread die silently
            payload = {"ok": False, "ports": [],
                       "error": f"{type(exc).__name__}: {exc}"}
        self.report_ready.emit(payload)

