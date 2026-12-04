"""Data models shared by the Alicat console.

No Qt imports here: the core must be testable headlessly.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


STATUS_CODES = {
    "ADC", "EXH", "HLD", "LCK", "MOV", "OPL", "OVR",
    "POV", "TMF", "TOV", "VOV",
}


def gas_register_for_firmware(firmware: str) -> int:
    """Gas-id register by firmware family: GP07 uses 46, 10v+ uses 125.

    Both numbers come from FlowVision's own register traffic.  Scanning a
    device records its firmware, so the register is chosen from the
    instrument instead of being typed by hand (typing one number for all
    units is why gas changes on the GP07 pair used to be refused).
    """
    text = (firmware or "").strip().upper()
    if text.startswith("GP"):
        return 46
    return 125



CRITICAL_STATUS = {"ADC", "OPL"}


def link_health(snapshots) -> tuple[str, int, int]:
    """(state, online, total) for a set of device snapshots.
    
    "ready" only when every device answered; this rule was written out
    three times (twice in the worker, once in the window) and drifted.
    """
    rows = list(snapshots or ())
    total = len(rows)
    online = sum(1 for snap in rows if getattr(snap, "online", False))
    return ("ready" if total and online == total else "degraded",
            online, total)


@dataclass
class PortConfig:
    id: str
    port: str = ""
    vid: str = ""
    pid: str = ""
    serial_number: str = ""
    description: str = ""
    baud: int = 19200
    timeout_ms: int = 450
    retries: int = 2
    # "ascii" (Alicat text protocol) or "modbus" (RTU).  A session uses one
    # protocol for all of its ports; mixing them is a later concern.
    protocol: str = "ascii"


@dataclass
class DeviceConfig:
    id: str
    label: str
    gas: str
    port_id: str
    unit_id: str
    unit: str = "SCCM"
    # Experiment role: fuel / diluent / coflow / unknown.  This is
    # configured per device, never inferred from the gas name.
    role: str = "unknown"
    full_scale: float = 0.0
    max_setpoint: float = 0.0
    pipe_diameter_mm: float = 0.0
    decimals: int = 4
    gas_check: bool = True
    strict_control_check: bool = False
    enabled: bool = True
    # How this unit takes a setpoint.  "text" is <unit>S<value> (newer
    # firmware); "counts" is <unit> <integer> scaled to setpoint_counts
    # (the GP07 firmware, and what FlowVision actually sends).
    # 0 = derive from unit_id (A=1 .. Z=26); set explicitly when the
    # instrument's Modbus slave address was changed from the unit letter.
    slave_address: int = 0

    # "auto" means: read VE on connect and let the instrument answer decide
    # between a plain text setpoint and a raw count.  Hard-coding "text" here
    # silently defeated that detection for every newly scanned device.
    setpoint_mode: str = "auto"
    setpoint_counts: float = 64000.0
    # Register holding the gas id: 46 on the GP07 units, 125 on the newer
    # firmware (both recovered from FlowVision's own register traffic).
    gas_register: int = 0
    setpoint_index: int = 4
    notes: str = ""


@dataclass
class MappingConfig:
    device_id: str
    column: str
    header: str = ""
    # Unit the Excel column is written in; empty means "already device units".
    unit: str = ""
    scale: float = 1.0
    offset: float = 0.0
    blank: str = "error"
    enabled: bool = True


@dataclass
class ExcelConfig:
    path: str = ""
    layout: str = "auto"
    sheets: list[str] = field(default_factory=list)
    header_token: str = ""
    header_row: int = 0
    data_start_row: int = 0
    data_end_row: int | None = None
    pressure_column: str = ""
    mixture_column: str = ""
    sequence_column: str = ""
    condition_id_column: str = ""
    mappings: list[MappingConfig] = field(default_factory=list)
    header_signature: str = ""


@dataclass
class SafetyConfig:
    on_failure: str = "shut_all"
    poll_interval_ms: int = 200
    verify_tolerance: float = 0.0
    ramp_seconds: float = 0.0
    shut_on_exit: str = "prompt"
    max_retries: int = 2
    require_all_online: bool = True
    hard_shut: bool = True


@dataclass
class AppConfig:
    schema_version: int = 1
    profile_name: str = "default"
    ports: list[PortConfig] = field(default_factory=list)
    devices: list[DeviceConfig] = field(default_factory=list)
    excel: ExcelConfig = field(default_factory=ExcelConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    ui_card_order: list[str] = field(default_factory=list)
    ui_view_mode: str = "list"
    # True once the operator picks a view explicitly: the panel-width rule then
    # stops overriding that choice.
    ui_view_mode_manual: bool = False
    ui_gauge_tolerance_pct: float = 2.0
    # First launch requires an explicit scan.  Once a scan/connection
    # succeeds, later launches reconnect to the saved device list
    # automatically; a lost device is retried by the worker.
    ui_scan_confirmed: bool = False
    ui_trend_window_s: float = 60.0
    ui_sheet_columns: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    # Base64 blobs from QMainWindow.saveGeometry()/QSplitter.saveState().
    # Empty on a first launch, which is what picks the default layout.
    ui_window_geometry: str = ""
    ui_splitter_state: str = ""
    # P1: the window can be a client of alicatd instead of owning the ports.
    io_daemon: bool = True
    io_daemon_host: str = "127.0.0.1"
    io_daemon_port: int = 8767
    # What a lost window means for the rig: zero the setpoints and hold the
    # valves (safe) or keep the last setpoints running (continuous).
    crash_policy: str = "zero"
    # Whole-window zoom.  "auto" scales with the logical desktop width so a
    # 4K panel does not leave 12 px text on a 3840 px canvas; "manual" uses
    # ui_scale.  Applied at startup via QT_SCALE_FACTOR, so it needs a restart.
    ui_scale_mode: str = "auto"
    ui_scale: float = 1.0
    # Empty means <data dir>/excel-backups; the 关于 dialog can point it
    # somewhere else when the operator keeps backups on another disk.
    excel_backup_dir: str = ""


@dataclass
class Condition:
    index: int
    condition_id: str
    sheet: str
    pressure_kpa: float | None
    mixture: str
    sequence: str
    source_row: int
    block_index: int
    raw: dict[str, float | None]
    targets: dict[str, float]
    source_values: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    #: Seconds to hold this condition before the next one (Excel column).
    dwell_seconds: float | None = None

    @property
    def display_name(self) -> str:
        bits = [self.sheet]
        if self.mixture:
            bits.append(self.mixture)
        if self.sequence:
            bits.append("#" + str(self.sequence))
        return " · ".join(bits)


@dataclass
class WorkbookData:
    path: str
    layout: str
    conditions: list[Condition]
    sheets: list[str] = field(default_factory=list)
    headers: dict[str, list[str]] = field(default_factory=dict)
    display_columns: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    max_by_device: dict[str, float] = field(default_factory=dict)
    stats: dict[str, Any] = field(default_factory=dict)
    #: Header of the column that supplies each condition's dwell time.
    dwell_column: str = ""


@dataclass
class Frame:
    unit_id: str
    numeric: list[float]
    gas: str
    status: list[str]
    raw: str
    setpoint_index: int = 4
    warnings: list[str] = field(default_factory=list)

    @property
    def total(self) -> float | None:
        """Totalizer reading; only frames that carry a 6th number have one."""
        return self.numeric[5] if len(self.numeric) > 5 else None

    @property
    def pressure(self) -> float | None:
        return self.numeric[0] if len(self.numeric) > 0 else None

    @property
    def temperature(self) -> float | None:
        return self.numeric[1] if len(self.numeric) > 1 else None

    @property
    def volumetric_flow(self) -> float | None:
        return self.numeric[2] if len(self.numeric) > 2 else None

    @property
    def mass_flow(self) -> float | None:
        return self.numeric[3] if len(self.numeric) > 3 else None

    @property
    def setpoint(self) -> float | None:
        if 0 <= self.setpoint_index < len(self.numeric):
            return self.numeric[self.setpoint_index]
        return None

    @property
    def critical_status(self) -> list[str]:
        return [s for s in self.status if s in CRITICAL_STATUS]


@dataclass
class DeviceSnapshot:
    device_id: str
    unit_id: str
    online: bool = False
    setpoint: float | None = None
    mass_flow: float | None = None
    volumetric_flow: float | None = None
    pressure: float | None = None
    temperature: float | None = None
    gas: str = ""
    status: list[str] = field(default_factory=list)
    raw: str = ""
    error: str = ""
    latency_ms: float | None = None
    firmware: str = ""
    control_variable: str = ""
    unit_label: str = ""
    decimals: int = 4
    retry_count: int = 0
    next_retry_s: float | None = None
    # Totalizer (6th numeric field); only frames that carry one expose it.
    total: float | None = None
    # Absolute pressure the meter read while the rig was still vented; the
    # gauge reading is measured against it.
    gauge_zero: float | None = None
    # Identity the instrument reports about itself, never a label we invent.
    model: str = ""
    serial: str = ""
    # Parsed ??D* capability table: variable -> unit/min/max.  The only
    # identity source on firmwares that do not answer VE/LV/LS.
    data_table: dict = field(default_factory=dict)
    table_rows: list = field(default_factory=list)

    @property
    def critical_status(self) -> list[str]:
        return [s for s in self.status if s in CRITICAL_STATUS]


@dataclass
class ApplyEntry:
    device_id: str
    label: str
    target: float | None
    readback: float | None
    actual: float | None
    unit: str
    unit_id: str = ""
    actual_start: float | None = None
    status: list[str] = field(default_factory=list)
    error: str = ""
    latency_ms: float | None = None
    # Raw ASCII exchanger for this device, so a bench session can be replayed:
    # the exact command sent and the exact frame the instrument answered.
    command: str = ""
    frame: str = ""


@dataclass
class ApplyResult:
    success: bool
    message: str
    condition: Condition | None = None
    entries: list[ApplyEntry] = field(default_factory=list)
    duration_ms: float = 0.0
    skew_ms: float | None = None
    fail_safe_message: str = ""
    timestamp: str = ""


@dataclass
class ShutResult:
    success: bool
    message: str
    entries: list[ApplyEntry] = field(default_factory=list)
    partial: bool = False
    timestamp: str = ""


@dataclass
class ConnectionResult:
    connected: bool
    message: str
    snapshots: list[DeviceSnapshot] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)