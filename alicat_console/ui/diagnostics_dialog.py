"""Diagnostics window: what is wrong, and what can be fixed from here."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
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


SEVERITY_STYLE = {
    SEVERITY_ERROR: ("#F04438", "#FEF3F2", "错误"),
    SEVERITY_WARN: ("#F79009", "#FFF6ED", "警告"),
    SEVERITY_INFO: ("#316CF4", "#EFF4FF", "提示"),
}

PAGE_QSS = """
QDialog { background: #F6F8FB; }
QFrame#diagCard {
    background: #FFFFFF; border: 1px solid #EAECF0; border-radius: 10px;
}
QFrame#kpiCard {
    background: #FFFFFF; border: 1px solid #EAECF0; border-radius: 10px;
}
QLabel#kpiValue { font-size: 19px; font-weight: 700; color: #101828; }
QLabel#kpiLabel { font-size: 11px; color: #667085; }
QLabel#issueTitle { font-size: 13px; font-weight: 600; color: #101828; }
QLabel#issueDetail { font-size: 11.5px; color: #667085; }
QPushButton#issueAction {
    background: #FFFFFF; border: 1px solid #D0D5DD; border-radius: 7px;
    padding: 4px 12px; font-size: 11.5px; color: #344054;
}
QPushButton#issueAction:hover { background: #F2F4F7; }
QPushButton#primary {
    background: #316CF4; color: #FFFFFF; border: none; border-radius: 7px;
    padding: 6px 16px; font-size: 12px; font-weight: 600;
}
QPushButton#primary:hover { background: #2557D6; }
QPushButton#primary:pressed { background: #1D45AC; }
QPushButton#primary:focus { outline: none; }
QWidget#issuesPage { background: #FFFFFF; border-radius: 10px; }
QScrollArea#issuesScroll { background: transparent; border: none; }
QScrollArea#issuesScroll > QWidget > QWidget { background: transparent; }
QFrame#issueRow { background: #FFFFFF; border: none;
                  border-bottom: 1px solid #F2F4F7; }
QFrame#issueRow:hover { background: #FAFBFC; }
QTabWidget::pane { border: none; background: transparent; }
QTabWidget::tab-bar { alignment: left; }
QPlainTextEdit {
    background: #FFFFFF; border: 1px solid #EAECF0; border-radius: 10px;
    padding: 8px; color: #101828; selection-background-color: #D1E0FF;
}
QTabBar { background: transparent; }
QTabBar::tab {
    background: transparent; color: #667085; border: none;
    padding: 7px 16px; font-size: 12px;
    border-top-left-radius: 8px; border-top-right-radius: 8px;
}
QTabBar::tab:hover { color: #344054; }
/* The active tab is a white card top: it reads as the panel it opens. */
QTabBar::tab:selected {
    background: #FFFFFF; color: #101828; font-weight: 600;
    border-bottom: 2px solid #316CF4;
}
QTabBar { qproperty-drawBase: 0; }
"""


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


class DiagnosticsDialog(MacDialog):
    """Live device/port/frame inspection with the fixes that are safe here."""

    # Only the fields an operator reads at a glance; Qv / P / T / 重试 / 固件
    # live in the row tooltip and in the exported report, not in nine more
    # columns that push the status column off the screen.
    HEADERS = ["设备", "Unit", "在线", "气体", "设定", "实际",
               "偏差 %", "延迟", "状态 / 错误"]
    # Fixed widths measured from the content; the last column takes the rest.
    # Keeping every field readable at the smallest supported window beats
    # scaling all of them down until the numbers break mid-value.
    COLUMN_WIDTHS = [224, 50, 50, 60, 92, 92, 66, 70]

    def __init__(self, cfg: AppConfig, snapshots, session=None, parent=None, *,
                 on_restart: Callable[[], None] | None = None,
                 on_reconnect: Callable[[], None] | None = None,
                 on_open_settings: Callable[[], None] | None = None,
                 on_open_device: Callable[[str], None] | None = None,
                 on_save_config: Callable[[], None] | None = None,
                 on_tare: Callable[[str], None] | None = None,
                 read_only: bool = False):
        super().__init__(parent)
        self.setWindowTitle("诊断")
        self.resize(1180, 720)
        self.cfg = cfg
        self.session = session
        self._snapshots = snapshots
        self._on_restart = on_restart
        self._on_reconnect = on_reconnect
        self._on_open_settings = on_open_settings
        self._on_open_device = on_open_device
        self._on_save_config = on_save_config
        self._on_tare = on_tare
        self.read_only = bool(read_only)
        self._ports: list[dict] = []
        self._ports_known = True
        self._findings: list[Finding] = []
        self._last_refresh = ""
        self._last_log_tail = None
        self._last_config_text = None

        self.setStyleSheet(PAGE_QSS)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)
        root.addLayout(self._build_header())
        root.addLayout(self._build_kpis())
        root.addWidget(self._build_tabs(), 1)
        # The link-check result belongs in the window: a modal box opened
        # behind this dialog, so pressing 链路自检 looked like it did
        # nothing at all.
        self.link_panel = QPlainTextEdit()
        self.link_panel.setReadOnly(True)
        self.link_panel.setFont(_mono_font(10))
        self.link_panel.setVisible(False)
        self.link_panel.setMaximumHeight(190)
        root.addWidget(self.link_panel)
        root.addLayout(self._build_footer())

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.finished.connect(lambda _code: self.timer.stop())
        self.refresh()

    # -- construction --------------------------------------------------
    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        # No stand-alone 诊断 headline: the window title already says it, and
        # the tabs below make the purpose obvious.
        self.summary = QLabel("")
        self.summary.setStyleSheet("font-size:11.5px; color:#667085;")
        row.addWidget(self.summary)
        row.addStretch(1)
        self.repair_btn = PrimaryButton("一键修复")
        self.repair_btn.setToolTip("重试连接，并把不存在的 COM 口换成系统里的对应端口")
        self.repair_btn.clicked.connect(self.auto_repair)
        row.addWidget(self.repair_btn)
        self.link_btn = QPushButton("链路自检")
        self.link_btn.setToolTip(
            "逐个串口做底层体检：适配器身份、能否打开、被动监听、逐台轮询，"
            "并把收到的字节以十六进制记录。")
        self.link_btn.clicked.connect(self._start_link_check)
        row.addWidget(self.link_btn)
        self.tare_btn = QPushButton("零点校验")
        self.tare_btn.setToolTip(
            "对选中的设备做一次调零（写 EEPROM）。需要零流量、设定值已归零，"
            "且同一设备 10 分钟内只允许一次。")
        self.tare_btn.setEnabled(False)
        self.tare_btn.clicked.connect(self._start_tare)
        row.addWidget(self.tare_btn)
        # No refresh button: the window refreshes itself every second.
        return row

    def _start_link_check(self) -> None:
        if getattr(self, "_link_thread", None) is not None:
            return
        self.link_btn.setEnabled(False)
        self.link_btn.setText("自检中…")
        self.link_panel.setPlainText("正在自检串口，约需 5-10 秒…")
        self.link_panel.setVisible(True)
        self._link_thread = LinkCheckThread(
            self.cfg, self, live=getattr(self, "live_transports", None))
        self._link_thread.report_ready.connect(self._on_link_report)
        self._link_thread.finished.connect(self._on_link_done)
        self._link_thread.start()

    def _on_link_done(self) -> None:
        self.link_btn.setEnabled(True)
        self.link_btn.setText("链路自检")
        thread = getattr(self, "_link_thread", None)
        self._link_thread = None
        if thread is not None:
            thread.deleteLater()

    def _on_link_report(self, payload) -> None:
        text = format_link_report(payload)
        if payload.get("error"):
            text += "\n\n自检本身出错：" + payload["error"]
        # Keep the artefact: a report someone can paste into a ticket.
        try:
            from ..config import logs_dir
            import json

            path = logs_dir() / "link-check.json"
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                            encoding="utf-8")
            text += f"\n\n报告已保存：{path}"
        except Exception:
            pass
        self.link_panel.setPlainText(text)
        self.link_panel.setVisible(True)
        verdict = "全部正常" if payload.get("ok") else "有端口未通过"
        self.summary.setText("链路自检：" + verdict)

    def _selected_device_id(self) -> str:
        table = getattr(self, "device_table", None)
        if table is None:
            return ""
        row = table.currentRow()
        if row < 0:
            return ""
        item = table.item(row, 0)
        if item is None:
            return ""
        return str(item.data(Qt.UserRole) or "")

    def _start_tare(self) -> None:
        device_id = self._selected_device_id()
        if not device_id or self._on_tare is None:
            return
        name = device_id
        for device in self.cfg.devices:
            if device.id == device_id:
                name = device.label or device_id
        answer = QMessageBox.warning(
            self, "零点校验",
            f"将对该设备执行一次调零（写 EEPROM）：{name}",
            "调零前请确认：",
            "  1. 设定值已归零，设备没有在控制；",
            "  2. 气源已关断，流量读数为零。",
            "",
            "调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，",
            "同一设备 10 分钟内只允许一次。",
            "",
            "继续吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.tare_btn.setEnabled(False)
        self._on_tare(device_id)

    def _kpi(self, label: str) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("kpiCard")
        card.setFixedHeight(56)
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 8, 14, 8)
        box.setSpacing(1)
        value = QLabel("—")
        value.setObjectName("kpiValue")
        box.addWidget(value)
        caption = QLabel(label)
        caption.setObjectName("kpiLabel")
        box.addWidget(caption)
        return card, value

    def _build_kpis(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        card, self.kpi_online = self._kpi("在线设备")
        row.addWidget(card, 1)
        card, self.kpi_issues = self._kpi("需要关注")
        row.addWidget(card, 1)
        card, self.kpi_latency = self._kpi("平均延迟")
        row.addWidget(card, 1)
        card, self.kpi_ports = self._kpi("系统串口")
        row.addWidget(card, 1)
        return row

    def _build_tabs(self) -> QTabWidget:
        self.tabs = QTabWidget()

        self.issues_page = QWidget()
        self.issues_page.setObjectName("issuesPage")
        issues_layout = QVBoxLayout(self.issues_page)
        issues_layout.setContentsMargins(8, 8, 8, 8)
        self.issues_area = QScrollArea()
        self.issues_area.setObjectName("issuesScroll")
        self.issues_area.setWidgetResizable(True)
        self.issues_area.setFrameShape(QFrame.NoFrame)
        self.issues_host = QWidget()
        self.issues_box = QVBoxLayout(self.issues_host)
        # A little air above the first card: a flush edge looks like a clipped
        # table rather than a list of findings.
        self.issues_box.setContentsMargins(0, 8, 0, 4)
        self.issues_box.setSpacing(8)
        self.issues_box.addStretch(1)
        self.issues_area.setWidget(self.issues_host)
        issues_layout.addWidget(self.issues_area)
        self.tabs.addTab(self.issues_page, "问题")

        self.device_table = QTableWidget(0, len(self.HEADERS))
        use_rounded_scrollbars(self.device_table)
        self.device_table.setHorizontalHeaderLabels(self.HEADERS)
        for index in range(len(self.HEADERS)):
            header = self.device_table.horizontalHeaderItem(index)
            if header is not None and index > 0:
                header.setTextAlignment(Qt.AlignCenter)
        self.device_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.device_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.device_table.verticalHeader().setVisible(False)
        self.device_table.setShowGrid(False)
        # Long error text wraps onto a second line instead of being cut off;
        # the row height is recalculated after each refresh.
        self.device_table.setWordWrap(True)
        # The widths are computed to fill the viewport exactly, so Qt must not
        # stretch or squeeze them again (that put the status column off-screen).
        self.device_table.horizontalHeader().setStretchLastSection(False)
        for index, width in enumerate(self.COLUMN_WIDTHS):
            self.device_table.setColumnWidth(index, width)
        self.tabs.addTab(self.device_table, "设备")
        # A hidden tab page keeps a stale viewport width; refit when it shows.
        self.tabs.currentChanged.connect(
            lambda _index: QTimer.singleShot(0, self._fit_device_columns))

        self.ports_page = QWidget()
        ports_layout = QVBoxLayout(self.ports_page)
        ports_layout.setContentsMargins(0, 0, 0, 0)
        ports_layout.setSpacing(8)
        self.port_table = QTableWidget(0, 5)
        use_rounded_scrollbars(self.port_table)
        self.port_table.setHorizontalHeaderLabels(
            ["端口", "描述", "VID:PID", "序列号", "用途"])
        for index in range(self.port_table.columnCount()):
            header = self.port_table.horizontalHeaderItem(index)
            if header is not None:
                header.setTextAlignment(Qt.AlignCenter)
        self.port_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.port_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.port_table.verticalHeader().setVisible(False)
        self.port_table.setShowGrid(False)
        self.port_table.horizontalHeader().setStretchLastSection(True)
        self.port_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.Stretch)
        ports_layout.addWidget(self.port_table, 1)
        self.port_note = QLabel("")
        self.port_note.setStyleSheet("font-size:11.5px; color:#667085;")
        self.port_note.setWordWrap(True)
        ports_layout.addWidget(self.port_note)
        self.tabs.addTab(self.ports_page, "串口")

        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(_mono_font())
        use_rounded_scrollbars(self.log_text)
        self.tabs.addTab(self.log_text, "通信原帧")

        self.config_text = QPlainTextEdit()
        self.config_text.setReadOnly(True)
        self.config_text.setFont(_mono_font())
        use_rounded_scrollbars(self.config_text)
        self.tabs.addTab(self.config_text, "配置")
        return self.tabs

    def _build_footer(self) -> QHBoxLayout:
        row = QHBoxLayout()
        copy = QPushButton("复制报告")
        copy.clicked.connect(self._copy_report)
        row.addWidget(copy)
        export = QPushButton("导出报告…")
        export.clicked.connect(self._export_report)
        row.addWidget(export)
        self.log_dir_btn = QPushButton("打开日志目录")
        self.log_dir_btn.clicked.connect(self._open_log_dir)
        self.log_dir_btn.setEnabled(self.session is not None)
        row.addWidget(self.log_dir_btn)
        row.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("关闭")
        buttons.rejected.connect(self.reject)
        row.addWidget(buttons)
        return row
    # -- data ----------------------------------------------------------
    def _snap_list(self) -> list[Any]:
        value = self._snapshots
        if callable(value):
            try:
                return list(value())
            except Exception:
                return []
        return list(value or [])

    @staticmethod
    def _fmt(value: Any, digits: int = 3) -> str:
        return "—" if value is None else f"{float(value):.{digits}f}"

    def _system_ports(self) -> list[dict] | None:
        """None means the machine could not be enumerated at all."""
        try:
            return list(list_serial_port_info())
        except Exception:
            return None

    def _log_tail(self) -> str:
        if self.session is None:
            return "本次运行没有日志目录。"
        path = getattr(self.session, "raw_path", None)
        if path is None or not path.exists():
            folder = getattr(self.session, "dir", "")
            return f"尚未产生通信原帧。\n{folder}"
        size = path.stat().st_size
        with path.open("rb") as handle:
            handle.seek(max(0, size - 40000))
            data = handle.read().decode("utf-8", errors="replace")
        return f"{path}\n\n{data or '尚未产生通信原帧。'}"

    # -- refresh -------------------------------------------------------
    def refresh(self) -> None:
        snaps = self._snap_list()
        ports = self._system_ports()
        self._ports_known = ports is not None
        self._ports = ports or []
        connected = bool(snaps)
        self._findings = analyze(
            self.cfg, snaps, ports,
            connected=connected, read_only=self.read_only)
        self._fill_kpis(snaps)
        self._fill_issues()
        self._fill_devices(snaps)
        self._fill_ports()
        # Rewriting these every tick jumped the scroll position back to the top
        # while the operator was reading.  Only touch them when the text changed.
        log_tail = self._log_tail()
        if log_tail != self._last_log_tail:
            self._last_log_tail = log_tail
            self._set_text_keeping_scroll(self.log_text, log_tail)
        config_text = config_as_json(self.cfg)
        if config_text != self._last_config_text:
            self._last_config_text = config_text
            self._set_text_keeping_scroll(self.config_text, config_text)
        self.summary.setText(
            "更新于 " + datetime.now().strftime("%H:%M:%S")
            + (f" · 已连接 {len(snaps)} 台设备" if snaps else " · 未连接设备"))
        self.repair_btn.setEnabled(self._repairable())

    @staticmethod
    def _set_text_keeping_scroll(pane, text: str) -> None:
        bar = pane.verticalScrollBar()
        position = bar.value()
        pane.setPlainText(text)
        bar.setValue(min(position, bar.maximum()))

    def _fill_kpis(self, snaps: list[Any]) -> None:
        online = sum(1 for s in snaps if s.online)
        self.kpi_online.setText(f"{online}/{len(snaps)}" if snaps else "0/0")
        errors = sum(1 for f in self._findings if f.severity == SEVERITY_ERROR)
        warns = sum(1 for f in self._findings if f.severity == SEVERITY_WARN)
        self.kpi_issues.setText(f"{errors} 错误 · {warns} 警告")
        latencies = [s.latency_ms for s in snaps
                     if s.online and s.latency_ms is not None]
        self.kpi_latency.setText(
            f"{sum(latencies) / len(latencies):.0f} ms" if latencies else "—")
        self.kpi_ports.setText(str(len(self._ports)))

    def _clear_issues(self) -> None:
        while self.issues_box.count() > 1:          # keep the trailing stretch
            item = self.issues_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _fill_issues(self) -> None:
        self._clear_issues()
        if not self._findings:
            card = QFrame()
            card.setObjectName("issueRow")
            box = QVBoxLayout(card)
            box.setContentsMargins(16, 14, 16, 14)
            box.setSpacing(4)
            head = QLabel("没有发现需要处理的问题")
            head.setObjectName("issueTitle")
            box.addWidget(head)
            note = QLabel("连接、端口和配置都通过了当前检查。")
            note.setObjectName("issueDetail")
            box.addWidget(note)
            self.issues_box.insertWidget(0, card)
            return
        for index, finding in enumerate(self._findings):
            self.issues_box.insertWidget(index, self._issue_card(finding))

    def _issue_card(self, finding: Finding) -> QFrame:
        colour, tint, label = SEVERITY_STYLE.get(
            finding.severity, SEVERITY_STYLE[SEVERITY_INFO])
        card = QFrame()
        card.setObjectName("issueRow")
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        # A short vertical bar reads as a severity stripe; a dot disappeared
        # between two lines of text.
        stripe = QFrame()
        stripe.setFixedWidth(3)
        stripe.setMinimumHeight(30)
        stripe.setStyleSheet(f"background:{colour}; border-radius:2px;")
        row.addWidget(stripe, 0, Qt.AlignTop)
        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(8)
        title = QLabel(finding.title)
        title.setObjectName("issueTitle")
        top.addWidget(title)
        chip = QLabel(label)
        chip.setStyleSheet(
            f"background:{tint}; color:{colour}; border-radius:7px;"
            " padding:1px 8px; font-size:10.5px; font-weight:600;")
        top.addWidget(chip)
        top.addStretch(1)
        text_box.addLayout(top)
        if finding.detail:
            detail = QLabel(finding.detail)
            detail.setObjectName("issueDetail")
            detail.setWordWrap(True)
            text_box.addWidget(detail)
        row.addLayout(text_box, 1)
        if finding.fix == "port_options":
            port_fix = finding.data.get("port_fix")
            picker = FlatCombo()
            picker.addItems(list(getattr(port_fix, "candidates", [])))
            picker.setFixedWidth(120)
            row.addWidget(picker, 0, Qt.AlignVCenter)
            apply_btn = QPushButton("改用")
            apply_btn.setObjectName("issueAction")
            apply_btn.clicked.connect(
                lambda _checked=False, target=finding, box=picker:
                self._apply_picked_port(target, box.currentText()))
            row.addWidget(apply_btn, 0, Qt.AlignVCenter)
        elif finding.fix_hint and finding.fix and finding.fix != "open_settings":
            action = QPushButton(finding.fix_hint)
            action.setObjectName("issueAction")
            action.clicked.connect(
                lambda _checked=False, target=finding: self._apply_fix(target))
            row.addWidget(action, 0, Qt.AlignVCenter)
        return card

    def _fit_device_columns(self) -> None:
        """Fixed widths plus a status column that absorbs the remaining space."""
        viewport = self.device_table.viewport().width()
        if viewport <= 0:
            return
        used = 0
        for index, width in enumerate(self.COLUMN_WIDTHS):
            self.device_table.setColumnWidth(index, width)
            used += width
        last = len(self.COLUMN_WIDTHS)
        self.device_table.setColumnWidth(
            last, max(120, viewport - used - 2))

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        self._fit_device_columns()

    def _fill_devices(self, snaps: list[Any]) -> None:
        devices = {d.id: d for d in self.cfg.devices if d.enabled}
        self.device_table.setRowCount(len(snaps))
        for row, snap in enumerate(snaps):
            dev = devices.get(snap.device_id)
            port = "—"
            if dev:
                port = next(
                    (p.port.strip() or p.id for p in self.cfg.ports
                     if p.id == dev.port_id),
                    dev.port_id or "—",
                )
            mismatch = bool(
                dev and snap.gas and dev.gas and not gas_matches(dev.gas, snap.gas)
            )
            gas = snap.gas or (dev.gas if dev else "—")
            if mismatch:
                gas = f"{dev.gas} → {snap.gas}"
            dev_pct = "—"
            if snap.mass_flow is not None and snap.setpoint is not None:
                base = abs(snap.setpoint) if abs(snap.setpoint) > 1e-12 else 1.0
                dev_pct = f"{abs(snap.mass_flow - snap.setpoint) / base * 100:.2f}"
            status = ", ".join(snap.status) if snap.status else "—"
            if snap.error:
                status += f" / {snap.error}"
            values = [
                dev.label if dev else snap.device_id, snap.unit_id,
                "在线" if snap.online else "离线", gas,
                self._fmt(snap.setpoint), self._fmt(snap.mass_flow), dev_pct,
                self._fmt(snap.latency_ms, 0) if snap.latency_ms else "—",
                status,
            ]
            tooltip = "\n".join([
                f"设备 {snap.device_id} · Unit {snap.unit_id} · 串口 {port}",
                f"体积流量 {self._fmt(snap.volumetric_flow)} · 压力 "
                f"{self._fmt(snap.pressure, 2)} · 温度 "
                f"{self._fmt(snap.temperature, 1)}",
                f"重试 {snap.retry_count} 次 · 固件 {snap.firmware or '—'}",
                snap.raw or "",
            ])
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(tooltip)
                if column == 0:
                    # Needed by the zero-calibration button: the row's display
                    # name is not the device id.
                    item.setData(Qt.UserRole, snap.device_id)
                if column == 2:
                    item.setForeground(QColor("#067647" if snap.online
                                               else "#B42318"))
                if column > 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.device_table.setItem(row, column, item)
        self._fit_device_columns()
        self.device_table.resizeRowsToContents()

    def _fill_ports(self) -> None:
        self.port_table.setRowCount(len(self._ports))
        owners: dict[str, str] = {}
        for port in self.cfg.ports:
            name = (port.port or "").strip().upper()
            if name:
                owners[name] = port.id
        for row, info in enumerate(self._ports):
            device = str(info.get("device", ""))
            vid, pid = info.get("vid"), info.get("pid")
            vidpid = (f"{vid:04X}:{pid:04X}"
                      if isinstance(vid, int) and isinstance(pid, int) else "—")
            purpose = owners.get(device.strip().upper(), "未使用")
            values = (
                device,
                info.get("description", ""),
                vidpid,
                info.get("serial_number", "") or "—",
                purpose,
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value or ""))
                cell.setTextAlignment(Qt.AlignCenter)
                self.port_table.setItem(row, column, cell)
        stale = [f for f in self._findings if "端口不存在" in f.title]
        if stale:
            if all(f.fix == "port" for f in stale):
                hint = "可点上方「一键修复」。"
            elif any(f.fix == "port_options" for f in stale):
                hint = "需要在「问题」页里选择端口。"
            else:
                hint = "请在「问题」页里查看原因。"
            self.port_note.setText(
                f"{len(stale)} 个串口组的 COM 口在这台电脑上找不到，{hint}")
            self.port_note.setStyleSheet("font-size:11.5px; color:#B54708;")
        elif self._ports:
            self.port_note.setText(f"共 {len(self._ports)} 个系统串口。")
            self.port_note.setStyleSheet("font-size:11.5px; color:#667085;")
        elif not getattr(self, "_ports_known", True):
            self.port_note.setText("无法读取串口列表，可能是系统接口异常。")
            self.port_note.setStyleSheet("font-size:11.5px; color:#B54708;")
        else:
            self.port_note.setText("没有找到系统串口，请检查 USB 连接。")
            self.port_note.setStyleSheet("font-size:11.5px; color:#B54708;")

    # -- actions -------------------------------------------------------
    def _repairable(self) -> bool:
        return any(f.fix in ("restart", "reconnect", "port")
                   for f in self._findings)

    def _apply_fix(self, finding: Finding) -> None:
        if finding.fix == "port":
            if self._apply_port_fix(finding.data.get("port_fix")):
                self._restart()
        elif finding.fix in ("restart", "reconnect"):
            self._restart()
        elif finding.fix == "open_settings":
            if self._on_open_settings is not None:
                self._on_open_settings()
        elif finding.fix == "open_device":
            device_id = finding.data.get("device_id")
            if device_id and self._on_open_device is not None:
                self._on_open_device(device_id)
        self.refresh()

    def _apply_picked_port(self, finding: Finding, chosen: str) -> None:
        port_fix = finding.data.get("port_fix")
        if port_fix is None or not chosen:
            return
        port_fix.new_port = chosen
        if self._apply_port_fix(port_fix):
            self._restart()
        self.refresh()

    def _apply_port_fix(self, port_fix) -> bool:
        if port_fix is None or not port_fix.new_port:
            return False
        target = next((p for p in self.cfg.ports if p.id == port_fix.port_id),
                      None)
        if target is None:
            return False
        target.port = port_fix.new_port
        if self._on_save_config is not None:
            self._on_save_config()
        if self.session is not None:
            try:
                self.session.event(
                    "INFO",
                    f"诊断修复：串口组 {port_fix.port_id} 的 "
                    f"{port_fix.old_port} 改为 {port_fix.new_port}。")
            except Exception:
                pass
        return True

    def _restart(self) -> None:
        if self._on_restart is not None:
            self._on_restart()
        elif self._on_reconnect is not None:
            self._on_reconnect()

    def auto_repair(self) -> None:
        """Fix what can be fixed without guessing, then reconnect."""
        fixed: list[str] = []
        for finding in self._findings:
            if finding.fix != "port":
                continue
            port_fix = finding.data.get("port_fix")
            if self._apply_port_fix(port_fix):
                fixed.append(f"{port_fix.old_port}→{port_fix.new_port}")
        self._restart()
        self.refresh()
        if fixed:
            self.summary.setText("已修复：" + "、".join(fixed) + "；正在重连…")
        else:
            self.summary.setText("已发起重连；没有可自动更正的端口。")

    # -- reports -------------------------------------------------------
    def _report_text(self) -> str:
        lines = [
            f"诊断报告  {APP_TITLE} {__version__}",
            f"生成时间  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        ]
        snaps = self._snap_list()
        online = sum(1 for s in snaps if s.online)
        lines.append(f"设备      {online}/{len(snaps)} 在线")
        lines.append("")
        lines.append("== 问题 ==")
        if self._findings:
            for finding in self._findings:
                lines.append(f"[{SEVERITY_STYLE[finding.severity][2]}] "
                             f"{finding.title}")
                if finding.detail:
                    lines.append(f"        {finding.detail}")
        else:
            lines.append("没有发现需要处理的问题。")
        lines.append("")
        lines.append("== 系统串口 ==")
        if self._ports:
            for info in self._ports:
                lines.append(
                    f"{info.get('device', '')} | {info.get('description', '')} | "
                    f"VID:PID={info.get('vid')}:{info.get('pid')} | "
                    f"S/N={info.get('serial_number', '')}")
        else:
            lines.append("未发现系统串口。")
        lines.append("")
        lines.append("== 设备 ==")
        lines.append(" | ".join(self.HEADERS))
        for row in range(self.device_table.rowCount()):
            values = [self.device_table.item(row, c).text()
                      if self.device_table.item(row, c) else ""
                      for c in range(len(self.HEADERS))]
            lines.append(" | ".join(values))
            item = self.device_table.item(row, 0)
            if item is not None and item.toolTip():
                lines.append("     " + item.toolTip().replace("\n", " · "))
        lines.append("")
        lines.append("== 配置（供技术支持排查）==")
        lines.append(config_as_json(self.cfg))
        return "\n".join(lines)

    def _copy_report(self) -> None:
        QGuiApplication.clipboard().setText(self._report_text())
        self.summary.setText("报告已复制到剪贴板")

    def _export_report(self) -> None:
        default = f"diagnostics-{datetime.now().strftime('%Y%m%d-%H%M%S')}.txt"
        from .file_dialog import get_save_file_name

        path = get_save_file_name(
            self, "导出诊断报告", default, "文本文件 (*.txt)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(self._report_text())
            self.summary.setText(f"报告已保存：{path}")
        except OSError as exc:
            self.summary.setText(f"保存失败：{exc}")

    def _open_log_dir(self) -> None:
        folder = getattr(self.session, "dir", None)
        if folder is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
