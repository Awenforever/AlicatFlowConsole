"""Compact diagnostics: drop-in replacement for ui.diagnostics_dialog.

Same constructor, live one-second refresh, refresh(), tare_btn and
live_transports, title and tabs.  KPI cards, table rows, issue actions and
footer buttons are data-driven.  Only the pure link-check helpers come from the
old module, so a later re-export of this class there cannot cycle.
"""
from __future__ import annotations

import contextlib
import time
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView, QDialogButtonBox, QFrame, QHeaderView, QHBoxLayout,
    QLabel, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from .. import __version__
from ..config import APP_TITLE, config_as_json, logs_dir
from ..diagnostics import (SEVERITY_ERROR, SEVERITY_INFO, SEVERITY_WARN,
                           Finding, analyze)
from ..models import AppConfig
from ..protocol import gas_matches
from ..transport import list_serial_port_info
from .components import use_rounded_scrollbars
from .device_dialog import FlatCombo
from PySide6.QtWidgets import QApplication
from .diagnostics_dialog import LinkCheckThread, format_link_report
from .fonts import mono_family
from .mac_chrome import MacDialog
from .view_state import deviation_pct

_PAGE_QSS = (Path(__file__).resolve().parents[2] / "assets" / "diagnostics.qss"
             ).read_text(encoding="utf-8")
SEVERITY_STYLE = {SEVERITY_ERROR: ("#F04438", "#FEF3F2", "错误"),
                  SEVERITY_WARN: ("#F79009", "#FFF6ED", "警告"),
                  SEVERITY_INFO: ("#316CF4", "#EFF4FF", "提示")}
DEVICE_HEADERS = ("设备", "Unit", "在线", "气体", "设定", "实际", "偏差 %",
                  "延迟", "状态 / 错误")
DEVICE_WIDTHS = (224, 50, 50, 60, 92, 92, 66, 70)   # last column takes the rest
PORT_HEADERS = ("端口", "描述", "VID:PID", "序列号", "用途")
LINK_TOOLTIP = ("逐个串口做底层体检：适配器身份、能否打开、被动监听、逐台轮询，"
                "并把收到的字节以十六进制记录。")
TARE_TOOLTIP = ("对选中的设备做一次调零（写 EEPROM）。需要零流量、设定值已归零，"
                "且同一设备 10 分钟内只允许一次。")


def _mono_font(size: int = 11) -> QFont:
    font = QFont(mono_family()); font.setStyleHint(QFont.Monospace)
    font.setPixelSize(size); return font


def _pane(size: int = 11) -> QPlainTextEdit:
    pane = QPlainTextEdit(); pane.setReadOnly(True)
    pane.setFont(_mono_font(size)); use_rounded_scrollbars(pane); return pane


class DiagnosticsDialog(MacDialog):
    """Live device/port/frame inspection with the fixes that are safe here."""

    HEADERS = DEVICE_HEADERS
    COLUMN_WIDTHS = DEVICE_WIDTHS

    def __init__(self, cfg: AppConfig, snapshots, session=None, parent=None, *,
                 on_restart: Callable[[], None] | None = None,
                 on_reconnect: Callable[[], None] | None = None,
                 on_open_settings: Callable[[], None] | None = None,
                 on_open_device: Callable[[str], None] | None = None,
                 on_save_config: Callable[[], None] | None = None,
                 on_tare: Callable[[str], None] | None = None,
                 read_only: bool = False):
        super().__init__(parent)
        self.setWindowTitle("诊断"); self.resize(1180, 720)
        self.cfg, self.session, self._snapshots = cfg, session, snapshots
        self._on_restart, self._on_reconnect = on_restart, on_reconnect
        self._on_open_settings, self._on_open_device = on_open_settings, on_open_device
        self._on_save_config, self._on_tare = on_save_config, on_tare
        self.read_only = bool(read_only)
        self._ports, self._ports_known = [], True
        self._findings, self._link_thread = [], None
        self._last_log_tail = self._last_config_text = None
        self._tare_waiting = False
        self.setStyleSheet(_PAGE_QSS)
        root = QVBoxLayout(self); root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10); root.addLayout(self._build_header())
        root.addLayout(self._build_kpis()); root.addWidget(self._build_tabs(), 1)
        # The link-check result belongs in the window: a modal box opened
        # behind this dialog, so pressing 链路自检 looked like a no-op.
        self.link_panel = _pane(10)
        self.link_panel.setVisible(False); self.link_panel.setMaximumHeight(190)
        root.addWidget(self.link_panel); root.addLayout(self._build_footer())
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)
        self.finished.connect(lambda _code: self.timer.stop())
        self.refresh()

    # -- construction --------------------------------------------------
    @staticmethod
    def _button(text: str, slot, name: str = "", tooltip: str = "") -> QPushButton:
        button = QPushButton(text)
        if name: button.setObjectName(name)
        if tooltip: button.setToolTip(tooltip)
        button.clicked.connect(slot); return button

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout(); row.setSpacing(8)
        self.summary = QLabel("")        # the title and tabs say the rest
        self.summary.setStyleSheet("font-size:11.5px; color:#667085;")
        row.addWidget(self.summary); row.addStretch(1)
        self.repair_btn = self._button(
            "一键修复", self.auto_repair, "primary",
            "重试连接，并把不存在的 COM 口换成系统里的对应端口")
        self.link_btn = self._button("链路自检", self._start_link_check, "", LINK_TOOLTIP)
        self.tare_btn = self._button("零点校验", self._start_tare, "", TARE_TOOLTIP)
        self.tare_btn.setEnabled(False)
        for button in (self.repair_btn, self.link_btn, self.tare_btn):
            row.addWidget(button)
        return row

    def _build_kpis(self) -> QHBoxLayout:
        row = QHBoxLayout(); row.setSpacing(10)
        for caption, attr in (("在线设备", "kpi_online"), ("需要关注", "kpi_issues"),
                              ("平均延迟", "kpi_latency"), ("系统串口", "kpi_ports")):
            card = QFrame(); card.setObjectName("kpiCard"); card.setFixedHeight(56)
            box = QVBoxLayout(card)
            box.setContentsMargins(14, 8, 14, 8); box.setSpacing(1)
            value = QLabel("—"); value.setObjectName("kpiValue"); box.addWidget(value)
            caption = QLabel(caption); caption.setObjectName("kpiLabel")
            box.addWidget(caption); row.addWidget(card, 1)
            setattr(self, attr, value)
        return row

    @staticmethod
    def _table(headers, center_from: int = 0) -> QTableWidget:
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(list(headers)); use_rounded_scrollbars(table)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.verticalHeader().setVisible(False); table.setShowGrid(False)
        for index in range(center_from, len(headers)):
            header = table.horizontalHeaderItem(index)
            if header is not None: header.setTextAlignment(Qt.AlignCenter)
        return table

    def _build_tabs(self) -> QTabWidget:
        self.tabs = QTabWidget()
        self.issues_page = QWidget(); self.issues_page.setObjectName("issuesPage")
        issues_layout = QVBoxLayout(self.issues_page)
        issues_layout.setContentsMargins(8, 8, 8, 8)
        self.issues_area = QScrollArea(); self.issues_area.setObjectName("issuesScroll")
        self.issues_area.setWidgetResizable(True)
        self.issues_area.setFrameShape(QFrame.NoFrame)
        self.issues_host = QWidget(); self.issues_box = QVBoxLayout(self.issues_host)
        self.issues_box.setContentsMargins(0, 8, 0, 4); self.issues_box.setSpacing(8)
        self.issues_box.addStretch(1); self.issues_area.setWidget(self.issues_host)
        issues_layout.addWidget(self.issues_area)
        self.tabs.addTab(self.issues_page, "问题")
        self.device_table = self._table(self.HEADERS, center_from=1)
        self.device_table.setWordWrap(True)
        self.device_table.horizontalHeader().setStretchLastSection(False)
        self.device_table.itemSelectionChanged.connect(self._update_tare_state)
        self.tabs.addTab(self.device_table, "设备")
        # A hidden tab page keeps a stale viewport width; refit when it shows.
        self.tabs.currentChanged.connect(
            lambda _index: QTimer.singleShot(0, self._fit_device_columns))
        self.ports_page = QWidget(); ports_layout = QVBoxLayout(self.ports_page)
        ports_layout.setContentsMargins(0, 0, 0, 0); ports_layout.setSpacing(8)
        self.port_table = self._table(PORT_HEADERS)
        self.port_table.horizontalHeader().setStretchLastSection(True)
        self.port_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        ports_layout.addWidget(self.port_table, 1)
        self.port_note = QLabel("")
        self.port_note.setStyleSheet("font-size:11.5px; color:#667085;")
        self.port_note.setWordWrap(True); ports_layout.addWidget(self.port_note)
        self.tabs.addTab(self.ports_page, "串口")
        self.log_text = _pane(); self.tabs.addTab(self.log_text, "通信原帧")
        self.config_text = _pane(); self.tabs.addTab(self.config_text, "配置")
        return self.tabs

    def _build_footer(self) -> QHBoxLayout:
        row = QHBoxLayout()
        for text, slot, attr, enabled in (
                ("复制报告", self._copy_report, None, True),
                ("导出报告…", self._export_report, None, True),
                ("打开日志目录", self._open_log_dir, "log_dir_btn",
                 self.session is not None)):
            button = QPushButton(text)
            button.clicked.connect(slot); button.setEnabled(enabled)
            if attr: setattr(self, attr, button)
            row.addWidget(button)
        row.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Close).setText("关闭")
        buttons.rejected.connect(self.reject); row.addWidget(buttons)
        return row

    # -- refresh -------------------------------------------------------
    def _snap_list(self) -> list[Any]:
        value = self._snapshots
        if not callable(value): return list(value or [])
        try:
            return list(value())
        except Exception:
            return []

    @staticmethod
    def _fmt(value: Any, digits: int = 3) -> str:
        return "—" if value is None else f"{float(value):.{digits}f}"

    def _log_tail(self) -> str:
        if self.session is None: return "本次运行没有日志目录。"
        path = getattr(self.session, "raw_path", None)
        if path is None or not path.exists():
            return f"尚未产生通信原帧。\n{getattr(self.session, 'dir', '')}"
        with path.open("rb") as handle:
            handle.seek(max(0, path.stat().st_size - 40000))
            data = handle.read().decode("utf-8", errors="replace")
        return f"{path}\n\n{data or '尚未产生通信原帧。'}"

    #: Port enumeration walks the Windows registry and takes ~14 ms; once a
    #: second is far more often than ports appear, so it is memoised.
    PORT_REFRESH_S = 5.0

    def _port_info(self):
        now = time.monotonic()
        cached = getattr(self, "_port_cache", None)
        if cached is not None and now - cached[0] < self.PORT_REFRESH_S:
            return cached[1]
        try:
            ports = list(list_serial_port_info())
        except Exception:
            ports = None                        # enum failed: skip port checks
        self._port_cache = (now, ports)
        return ports

    def refresh(self) -> None:
        snaps = self._snap_list()
        ports = self._port_info()
        self._ports_known, self._ports = ports is not None, ports or []
        self._findings = analyze(self.cfg, snaps, ports, connected=bool(snaps),
                                 read_only=self.read_only)
        self._fill_kpis(snaps); self._fill_issues()
        self._fill_devices(snaps); self._fill_ports()
        log_tail, config_text = self._log_tail(), config_as_json(self.cfg)
        if log_tail != self._last_log_tail:
            self._last_log_tail = log_tail
            self._set_text_keeping_scroll(self.log_text, log_tail)
        if config_text != self._last_config_text:
            self._last_config_text = config_text
            self._set_text_keeping_scroll(self.config_text, config_text)
        self.summary.setText("更新于 " + datetime.now().strftime("%H:%M:%S")
                            + (f" · 已连接 {len(snaps)} 台设备" if snaps
                               else " · 未连接设备"))
        self.repair_btn.setEnabled(any(f.fix in ("restart", "reconnect", "port")
                                       for f in self._findings))
        if self._tare_waiting and self.tare_btn.isEnabled():
            self._tare_waiting = False    # main_window re-enables after tare
        self._update_tare_state()

    @staticmethod
    def _set_text_keeping_scroll(pane: QPlainTextEdit, text: str) -> None:
        bar = pane.verticalScrollBar(); position = bar.value()
        pane.setPlainText(text); bar.setValue(min(position, bar.maximum()))

    def _fill_kpis(self, snaps: list[Any]) -> None:
        self.kpi_online.setText(
            f"{sum(1 for s in snaps if s.online)}/{len(snaps)}" if snaps else "0/0")
        errors = sum(1 for f in self._findings if f.severity == SEVERITY_ERROR)
        warns = sum(1 for f in self._findings if f.severity == SEVERITY_WARN)
        self.kpi_issues.setText(f"{errors} 错误 · {warns} 警告")
        latencies = [s.latency_ms for s in snaps
                     if s.online and s.latency_ms is not None]
        self.kpi_latency.setText(f"{sum(latencies) / len(latencies):.0f} ms"
                                 if latencies else "—")
        self.kpi_ports.setText(str(len(self._ports)))

    # -- issues --------------------------------------------------------
    def _clear_issues(self) -> None:
        while self.issues_box.count() > 1:          # keep the trailing stretch
            widget = self.issues_box.takeAt(0).widget()
            if widget is not None: widget.deleteLater()

    def _fill_issues(self) -> None:
        # Rebuilding the cards every tick cost ~11 ms; they only change when
        # the findings do.
        signature = tuple((f.severity, f.title, f.detail, f.fix_hint)
                          for f in self._findings)
        if signature == getattr(self, "_issues_signature", None):
            return
        self._issues_signature = signature
        self._clear_issues()
        if not self._findings:
            self.issues_box.insertWidget(0, self._issue_card(
                Finding(SEVERITY_INFO, "没有发现需要处理的问题",
                        "连接、端口和配置都通过了当前检查。"), empty=True))
            return
        for index, finding in enumerate(self._findings):
            self.issues_box.insertWidget(index, self._issue_card(finding))

    def _issue_card(self, finding: Finding, empty: bool = False) -> QFrame:
        colour, tint, label = SEVERITY_STYLE.get(
            finding.severity, SEVERITY_STYLE[SEVERITY_INFO])
        card = QFrame(); card.setObjectName("issueRow")
        row = QHBoxLayout(card); row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(12)
        if not empty:                    # a bar reads as a severity stripe
            stripe = QFrame(); stripe.setFixedWidth(3); stripe.setMinimumHeight(30)
            stripe.setStyleSheet(f"background:{colour}; border-radius:2px;")
            row.addWidget(stripe, 0, Qt.AlignTop)
        text_box = QVBoxLayout(); text_box.setSpacing(2)
        top = QHBoxLayout(); top.setSpacing(8)
        title = QLabel(finding.title); title.setObjectName("issueTitle")
        top.addWidget(title)
        if not empty:
            chip = QLabel(label); chip.setStyleSheet(
                f"background:{tint}; color:{colour}; border-radius:7px;"
                " padding:1px 8px; font-size:10.5px; font-weight:600;")
            top.addWidget(chip)
        top.addStretch(1); text_box.addLayout(top)
        if finding.detail:
            detail = QLabel(finding.detail); detail.setObjectName("issueDetail")
            detail.setWordWrap(True); text_box.addWidget(detail)
        row.addLayout(text_box, 1)
        if finding.fix == "port_options":
            picker = FlatCombo()
            picker.addItems(list(getattr(finding.data.get("port_fix"),
                                         "candidates", [])))
            picker.setFixedWidth(120); row.addWidget(picker, 0, Qt.AlignVCenter)
            apply_btn = QPushButton("改用"); apply_btn.setObjectName("issueAction")
            apply_btn.clicked.connect(
                lambda _c=False, target=finding, box=picker:
                self._apply_picked_port(target, box.currentText()))
            row.addWidget(apply_btn, 0, Qt.AlignVCenter)
        elif finding.fix and finding.fix_hint:
            action = QPushButton(finding.fix_hint)
            action.setObjectName("issueAction")
            action.clicked.connect(lambda _c=False, target=finding:
                                   self._apply_fix(target))
            row.addWidget(action, 0, Qt.AlignVCenter)
        return card

    # -- device table --------------------------------------------------
    def _port_label(self, device) -> str:
        if device is None: return "—"
        return next((p.port.strip() or p.id for p in self.cfg.ports
                     if p.id == device.port_id), device.port_id or "—")

    def _device_row(self, device, snap) -> tuple[list[str], str]:
        mismatch = bool(device and snap.gas and device.gas
                        and not gas_matches(device.gas, snap.gas))
        gas = snap.gas or (device.gas if device else "—")
        if mismatch: gas = f"{device.gas} → {snap.gas}"
        # Same definition as the device cards (relative to the setpoint, or a
        # full-scale share when the setpoint is zero).  This used to divide by
        # 1.0 for a zero setpoint, so a 100 SCCM reading was reported as
        # 10000 %.
        dev = deviation_pct(device, snap) if device is not None else None
        deviation = "—" if dev is None else f"{dev:.2f}"
        status = ", ".join(snap.status) if snap.status else "—"
        if snap.error: status += f" / {snap.error}"
        values = [device.label if device else snap.device_id, snap.unit_id,
                  "在线" if snap.online else "离线", gas,
                  self._fmt(snap.setpoint), self._fmt(snap.mass_flow), deviation,
                  self._fmt(snap.latency_ms, 0) if snap.latency_ms else "—", status]
        tooltip = "\n".join([
            f"设备 {snap.device_id} · Unit {snap.unit_id} · 串口 {self._port_label(device)}",
            f"体积流量 {self._fmt(snap.volumetric_flow)} · 压力 "
            f"{self._fmt(snap.pressure, 2)} · 温度 {self._fmt(snap.temperature, 1)}",
            f"重试 {snap.retry_count} 次 · 固件 {snap.firmware or '—'}",
            snap.raw or ""])
        return values, tooltip

    def _fill_devices(self, snaps: list[Any]) -> None:
        devices = {d.id: d for d in self.cfg.devices if d.enabled}
        self.device_table.setRowCount(len(snaps))
        for row, snap in enumerate(snaps):
            values, tooltip = self._device_row(devices.get(snap.device_id), snap)
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value)); item.setToolTip(tooltip)
                # The zero-calibration button needs the id, not the shown label.
                if column == 0: item.setData(Qt.UserRole, snap.device_id)
                if column == 2:
                    item.setForeground(QColor("#067647" if snap.online else "#B42318"))
                if column > 0: item.setTextAlignment(Qt.AlignCenter)
                self.device_table.setItem(row, column, item)
        self._fit_device_columns(); self.device_table.resizeRowsToContents()

    def _fit_device_columns(self) -> None:
        """Fixed widths plus a status column that absorbs the remaining space."""
        viewport = self.device_table.viewport().width()
        if viewport <= 0: return
        for index, width in enumerate(self.COLUMN_WIDTHS):
            self.device_table.setColumnWidth(index, width)
        self.device_table.setColumnWidth(
            len(self.COLUMN_WIDTHS),
            max(120, viewport - sum(self.COLUMN_WIDTHS) - 2))

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event); self._fit_device_columns()

    # -- ports ---------------------------------------------------------
    def _fill_ports(self) -> None:
        self.port_table.setRowCount(len(self._ports))
        owners = {(p.port or "").strip().upper(): p.id for p in self.cfg.ports
                  if (p.port or "").strip()}
        for row, info in enumerate(self._ports):
            device = str(info.get("device", ""))
            vid, pid = info.get("vid"), info.get("pid")
            vidpid = (f"{vid:04X}:{pid:04X}" if isinstance(vid, int)
                      and isinstance(pid, int) else "—")
            values = (device, info.get("description", ""), vidpid,
                      info.get("serial_number", "") or "—",
                      owners.get(device.strip().upper(), "未使用"))
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value or ""))
                cell.setTextAlignment(Qt.AlignCenter)
                self.port_table.setItem(row, column, cell)
        stale = [f for f in self._findings if "端口不存在" in f.title]
        fixes = {f.fix for f in stale}
        if stale:
            hint = ("可点上方「一键修复」。" if fixes == {"port"} else
                    "需要在「问题」页里选择端口。" if "port_options" in fixes
                    else "请在「问题」页里查看原因。")
            self._port_note(f"{len(stale)} 个串口组的 COM 口在这台电脑上找不到，{hint}", True)
        elif self._ports:
            self._port_note(f"共 {len(self._ports)} 个系统串口。", False)
        elif not self._ports_known:
            self._port_note("无法读取串口列表，可能是系统接口异常。", True)
        else:
            self._port_note("没有找到系统串口，请检查 USB 连接。", True)

    def _port_note(self, text: str, warn: bool) -> None:
        self.port_note.setText(text)
        self.port_note.setStyleSheet(
            "font-size:11.5px; color:%s;" % ("#B54708" if warn else "#667085"))

    # -- actions -------------------------------------------------------
    def _apply_fix(self, finding: Finding) -> None:
        fix, data = finding.fix, finding.data
        if fix == "port":
            if self._apply_port_fix(data.get("port_fix")): self._restart()
        elif fix in ("restart", "reconnect"):
            self._restart()
        elif fix == "open_settings" and self._on_open_settings is not None:
            self._on_open_settings()
        elif fix == "open_device" and data.get("device_id") and self._on_open_device:
            self._on_open_device(data["device_id"])
        self.refresh()

    def _apply_picked_port(self, finding: Finding, chosen: str) -> None:
        port_fix = finding.data.get("port_fix")
        if port_fix is None or not chosen: return
        port_fix.new_port = chosen
        if self._apply_port_fix(port_fix): self._restart()
        self.refresh()

    def _apply_port_fix(self, port_fix) -> bool:
        if port_fix is None or not port_fix.new_port: return False
        target = next((p for p in self.cfg.ports if p.id == port_fix.port_id), None)
        if target is None: return False
        target.port = port_fix.new_port
        if self._on_save_config is not None: self._on_save_config()
        if self.session is not None:
            with contextlib.suppress(Exception):
                self.session.event(
                    "INFO", f"诊断修复：串口组 {port_fix.port_id} 的 "
                    f"{port_fix.old_port} 改为 {port_fix.new_port}。")
        return True

    def _restart(self) -> None:
        if self._on_restart is not None: self._on_restart()
        elif self._on_reconnect is not None: self._on_reconnect()

    def auto_repair(self) -> None:
        """Fix what can be fixed without guessing, then reconnect."""
        fixed = [f"{pf.old_port}→{pf.new_port}" for finding in self._findings
                 if finding.fix == "port"
                 and (pf := finding.data.get("port_fix")) is not None
                 and self._apply_port_fix(pf)]
        self._restart(); self.refresh()
        self.summary.setText("已修复：" + "、".join(fixed) + "；正在重连…" if fixed
                             else "已发起重连；没有可自动更正的端口。")

    # -- link self-check ----------------------------------------------
    def _start_link_check(self) -> None:
        if getattr(self, "_link_thread", None) is not None: return
        self.link_btn.setEnabled(False); self.link_btn.setText("自检中…")
        self.link_panel.setPlainText("正在自检串口，约需 5-10 秒…")
        self.link_panel.setVisible(True)
        self._link_thread = LinkCheckThread(
            self.cfg, self, live=getattr(self, "live_transports", None))
        self._link_thread.report_ready.connect(self._on_link_report)
        self._link_thread.finished.connect(self._on_link_done)
        self._link_thread.start()

    def _on_link_done(self) -> None:
        self.link_btn.setEnabled(True); self.link_btn.setText("链路自检")
        thread = getattr(self, "_link_thread", None); self._link_thread = None
        if thread is not None: thread.deleteLater()

    def _detach_link_check(self) -> None:
        """Let a running self-check outlive this dialog.

        The thread is parented to the dialog, and Qt aborts the process when a
        QThread object is destroyed while still running.  Closing 诊断 during
        the 5-10 s serial self-check did exactly that."""
        thread = getattr(self, "_link_thread", None)
        self._link_thread = None
        if thread is None or not thread.isRunning():
            return
        try:
            thread.report_ready.disconnect()
            thread.finished.disconnect()
        except (RuntimeError, TypeError):
            pass
        from ..thread_guard import keep_alive

        keep_alive(thread)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._detach_link_check()
        super().closeEvent(event)

    def reject(self) -> None:
        self._detach_link_check()
        super().reject()

    def _on_link_report(self, payload) -> None:
        text = format_link_report(payload)
        if payload.get("error"):
            text += "\n\n自检本身出错：" + payload["error"]
        # Keep the artefact: a report someone can paste into a ticket.
        try:
            path = logs_dir() / "link-check.json"
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                            encoding="utf-8")
            text += f"\n\n报告已保存：{path}"
        except Exception:
            pass
        self.link_panel.setPlainText(text); self.link_panel.setVisible(True)
        self.summary.setText(
            "链路自检：" + ("全部正常" if payload.get("ok") else "有端口未通过"))

    # -- zero calibration ---------------------------------------------
    def _selected_device_id(self) -> str:
        table = getattr(self, "device_table", None)
        if table is None or table.currentRow() < 0: return ""
        item = table.item(table.currentRow(), 0)
        return "" if item is None else str(item.data(Qt.UserRole) or "")

    def _update_tare_state(self) -> None:
        self.tare_btn.setEnabled(
            not self._tare_waiting and not self.read_only
            and self._on_tare is not None and bool(self._selected_device_id()))

    def _start_tare(self) -> None:
        device_id = self._selected_device_id()
        if not device_id or self._on_tare is None or self.read_only: return
        name = next((d.label or d.id for d in self.cfg.devices
                     if d.id == device_id), device_id)
        box = QMessageBox(self)
        box.setWindowTitle("零点校验"); box.setIcon(QMessageBox.Warning)
        box.setText(f"将对该设备执行一次调零（写 EEPROM）：{name}")
        box.setInformativeText(
            "调零前请确认：\n  1. 设定值已归零，设备没有在控制；\n"
            "  2. 气源已关断，流量读数为零。\n\n"
            "调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，"
            "同一设备 10 分钟内只允许一次。\n\n继续吗？")
        yes = box.addButton("调零", QMessageBox.AcceptRole)
        box.setDefaultButton(box.addButton("取消", QMessageBox.RejectRole))
        box.exec()
        if box.clickedButton() is not yes: return
        self._tare_waiting = True; self.tare_btn.setEnabled(False)
        self._on_tare(device_id)

    # -- reports -------------------------------------------------------
    def _report_text(self) -> str:
        snaps = self._snap_list(); online = sum(1 for s in snaps if s.online)
        lines = [f"诊断报告  {APP_TITLE} {__version__}",
                 f"生成时间  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                 f"设备      {online}/{len(snaps)} 在线", "", "== 问题 =="]
        if not self._findings:
            lines.append("没有发现需要处理的问题。")
        for finding in self._findings:
            lines.append(f"[{SEVERITY_STYLE[finding.severity][2]}] {finding.title}")
            if finding.detail: lines.append(f"        {finding.detail}")
        lines += ["", "== 系统串口 =="]
        lines += [f"{i.get('device', '')} | {i.get('description', '')} | "
                  f"VID:PID={i.get('vid')}:{i.get('pid')} | "
                  f"S/N={i.get('serial_number', '')}" for i in self._ports] \
            or ["未发现系统串口。"]
        lines += ["", "== 设备 ==", " | ".join(self.HEADERS)]
        for row in range(self.device_table.rowCount()):
            lines.append(" | ".join(
                self.device_table.item(row, c).text()
                if self.device_table.item(row, c) else ""
                for c in range(len(self.HEADERS))))
            item = self.device_table.item(row, 0)
            if item is not None and item.toolTip():
                lines.append("     " + item.toolTip().replace("\n", " · "))
        lines += ["", "== 配置（供技术支持排查）==", config_as_json(self.cfg)]
        return "\n".join(lines)

    def _copy_report(self) -> None:
        QGuiApplication.clipboard().setText(self._report_text())
        self.summary.setText("报告已复制到剪贴板")

    def _export_report(self) -> None:
        from .file_dialog import get_save_file_name

        default = f"diagnostics-{datetime.now().strftime('%Y%m%d-%H%M%S')}.txt"
        path = get_save_file_name(self, "导出诊断报告", default, "文本文件 (*.txt)")
        if not path: return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(self._report_text())
            self.summary.setText(f"报告已保存：{path}")
        except OSError as exc:
            self.summary.setText(f"保存失败：{exc}")

    def _open_log_dir(self) -> None:
        folder = getattr(self.session, "dir", None)
        if folder is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
