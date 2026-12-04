"""Configuration loading, validation, and app-data locations."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .models import (
    AppConfig, DeviceConfig, ExcelConfig, MappingConfig, PortConfig,
    SafetyConfig,
)
import contextlib

APP_NAME = "AlicatFlowConsole"
# What the operator sees.  Paths keep using APP_NAME so升级不会搬走数据目录。
APP_TITLE = "Alicat Manifold Vision"
CONFIG_SCHEMA_VERSION = 1
ROLES = ("fuel", "diluent", "coflow", "unknown")
# One-time role materialisation for the shipped default experiment profile.
# Runtime role decisions must come from DeviceConfig.role, never from gas.
DEFAULT_ROLE_BY_DEVICE_ID = {
    "ch4_main": "fuel",
    "c2h4_500": "fuel",
    "n2_250": "diluent",
    "ch4_coflow": "coflow",
}


def _data_pointer_file() -> Path:
    # Remembers the chosen data directory.  It sits next to the program, not
    # inside the data directory, so moving the data does not move the note.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "data-path.txt"
    return Path(__file__).resolve().parent.parent / "data-path.txt"


def set_data_dir(path) -> Path:
    # Persist a new data directory; the next start uses it.
    target = Path(path).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    _data_pointer_file().write_text(str(target.resolve()), encoding="utf-8")
    return target


def remembered_data_dir():
    # The directory saved by set_data_dir(), when it still exists.
    note = _data_pointer_file()
    try:
        raw = note.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path if path.is_dir() else None

def app_data_dir() -> Path:
    """Return a writable portable data directory.

    A portable folder next to the exe is easier to back up than AppData and
    avoids environments where a sandbox blocks writes to the user profile.
    Override with ALICAT_FLOW_CONSOLE_HOME for tests or shared lab PCs.
    """
    candidates: list[Path] = []
    override = os.environ.get("ALICAT_FLOW_CONSOLE_HOME")
    if override:
        candidates.append(Path(override))
    remembered = remembered_data_dir()
    if remembered is not None:
        candidates.append(remembered)
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / (APP_NAME + "-data"))
    else:
        candidates.append(Path(__file__).resolve().parent.parent / "runtime")
    # A task or service can inherit a broken TEMP; asking tempfile for a
    # directory then raises before the portable folder is even tried.
    # Asking tempfile for the temp dir is expensive when TEMP is a large or
    # network folder (600+ stat calls, ~0.7 s here).  The environment variable
    # is the same answer without the probing.
    temp_root = os.environ.get("TEMP") or os.environ.get("TMP")
    if temp_root:
        candidates.append(Path(temp_root) / APP_NAME)
    else:
        with contextlib.suppress(OSError):
            candidates.append(Path(tempfile.gettempdir()) / APP_NAME)
    for path in candidates:
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return path
        except OSError:
            continue
    # Last resort: temp is normally writable.  If the environment is broken
    # enough that even this fails, fall back to the executable's own folder
    # (or the cwd when running from source) rather than crashing at start-up.
    try:
        path = Path(tempfile.gettempdir()) / APP_NAME
    except OSError:
        path = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
                else Path.cwd()) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def logs_dir() -> Path:
    path = app_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return app_data_dir() / "config.json"


def default_config() -> AppConfig:
    """A safe starting profile for the user's four MFCs.

    Unit IDs and COM ports are deliberately placeholders: the user must
    confirm them via scan before connecting real hardware.
    """
    ports = [
        PortConfig(id="bus1", port="", baud=19200, timeout_ms=450, retries=2),
    ]
    devices = [
        DeviceConfig(
            id="ch4_main",
            label="CH4 主流量 (500 SCCM)",
            gas="CH4",
            port_id="bus1",
            unit_id="A",
            unit="SCCM",
            role="fuel",
            full_scale=500.0,
            max_setpoint=500.0,
            decimals=4,
            notes="铭牌 MC-L-500 ... CH4；Unit ID/COM 待确认",
        ),
        DeviceConfig(
            id="c2h4_500",
            label="C2H4 (500 SCCM)",
            gas="C2H4",
            port_id="bus1",
            unit_id="B",
            unit="SCCM",
            role="fuel",
            full_scale=500.0,
            max_setpoint=500.0,
            decimals=4,
            notes="铭牌 21-1-02-0-500-500-DB9M-25-KM7100；手写乙烯",
        ),
        DeviceConfig(
            id="n2_250",
            label="N2 稀释剂 (250 SCCM)",
            gas="N2",
            port_id="bus1",
            unit_id="C",
            unit="SCCM",
            role="diluent",
            full_scale=250.0,
            max_setpoint=250.0,
            decimals=4,
            notes="铭牌 21-1-00-1-250-250-25-KM7100；气体待确认",
        ),
        DeviceConfig(
            id="ch4_coflow",
            label="Air co-flow (2 SLPM)",
            gas="Air",
            port_id="bus1",
            unit_id="D",
            unit="SCCM",
            role="coflow",
            full_scale=2000.0,
            max_setpoint=2000.0,
            decimals=4,
            notes="伴流实际为空气；Unit ID/角色待确认",
        ),
    ]
    # A fresh profile shares no assumptions with any particular workbook: no
    # column is bound until the operator picks one on the device or in 全局设置.
    mappings = [
        MappingConfig(device_id="ch4_main", column=""),
        MappingConfig(device_id="c2h4_500", column=""),
        MappingConfig(device_id="n2_250", column=""),
        MappingConfig(device_id="ch4_coflow", column=""),
    ]
    excel = ExcelConfig(mappings=mappings)
    return AppConfig(
        schema_version=CONFIG_SCHEMA_VERSION,
        profile_name="default",
        ports=ports,
        devices=devices,
        excel=excel,
        safety=SafetyConfig(),
    )


def _filtered(cls: Any, data: dict[str, Any]) -> Any:
    allowed = set(cls.__dataclass_fields__.keys())
    return cls(**{k: v for k, v in data.items() if k in allowed})


def config_from_dict(data: dict[str, Any]) -> AppConfig:
    ports = [_filtered(PortConfig, p) for p in data.get("ports", [])]
    devices = [_filtered(DeviceConfig, d) for d in data.get("devices", [])]
    ex = data.get("excel", {}) or {}
    mappings = [_filtered(MappingConfig, m) for m in ex.get("mappings", [])]
    excel = _filtered(ExcelConfig, {**ex, "mappings": mappings})
    safety = _filtered(SafetyConfig, data.get("safety", {}) or {})
    return AppConfig(
        schema_version=int(data.get("schema_version", CONFIG_SCHEMA_VERSION)),
        profile_name=str(data.get("profile_name", "default")),
        ports=ports,
        devices=devices,
        excel=excel,
        safety=safety,
        ui_card_order=list(data.get("ui_card_order", []) or []),
        ui_view_mode=str(data.get("ui_view_mode", "list") or "list"),
        io_daemon=bool(data.get("io_daemon", True)),
        io_daemon_host=str(data.get("io_daemon_host", "127.0.0.1")),
        io_daemon_port=int(data.get("io_daemon_port", 8767) or 8767),
        crash_policy=str(data.get("crash_policy", "zero") or "zero"),
        ui_scale_mode=str(data.get("ui_scale_mode", "auto") or "auto"),
        ui_scale=float(data.get("ui_scale", 1.0) or 1.0),
        ui_view_mode_manual=bool(data.get("ui_view_mode_manual", False)),
        ui_gauge_tolerance_pct=float(data.get("ui_gauge_tolerance_pct", 2.0) or 2.0),
        ui_scan_confirmed=bool(data.get("ui_scan_confirmed", False)),
        ui_trend_window_s=float(data.get("ui_trend_window_s", 60.0) or 60.0),
        ui_window_geometry=str(data.get("ui_window_geometry", "") or ""),
        ui_splitter_state=str(data.get("ui_splitter_state", "") or ""),
        ui_sheet_columns={
            str(key): {
                str(sheet): [str(letter) for letter in (letters or [])]
                for sheet, letters in (sheet_columns or {}).items()
            }
            for key, sheet_columns in (data.get("ui_sheet_columns", {}) or {}).items()
        },
    )


class ConfigError(Exception):
    """The configuration file exists but cannot be used."""


#: The file the running window was actually loaded from.  The daemon must be
#: started with the same profile: without it a `--config rig.json` window
#: talked to a daemon serving the default app-data profile, which is a
#: different set of buses and unit ids.
_ACTIVE_CONFIG_PATH: Path | None = None


def active_config_path() -> Path | None:
    """The config file this process loaded, if any."""
    return _ACTIVE_CONFIG_PATH


def load_config(path: str | Path | None = None) -> AppConfig:
    global _ACTIVE_CONFIG_PATH
    p = Path(path) if path else config_path()
    _ACTIVE_CONFIG_PATH = p.resolve()
    if not p.exists():
        cfg = default_config()
        save_config(cfg, p)
        return cfg
    # utf-8-sig: a config written by Notepad or PowerShell may carry a BOM,
    # and json.load refuses it — the app then died at startup with a raw
    # traceback dialog instead of opening.
    try:
        with p.open("r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(
            f"配置文件无法解析：{p}\n{exc}\n"
            "请修复该 JSON，或删除它让程序重新生成默认配置。"
        ) from exc
    cfg = config_from_dict(data)
    migrate(cfg)
    return cfg


def save_config(cfg: AppConfig, path: str | Path | None = None) -> Path:
    p = Path(path) if path else config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(asdict(cfg), ensure_ascii=False, indent=2)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(payload + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return p


def migrate(cfg: AppConfig) -> None:
    if not cfg.schema_version:
        cfg.schema_version = CONFIG_SCHEMA_VERSION
    # v0.3.x used a 1 s UI poll.  The dashboards now support 5 Hz sampling;
    # migrate older profiles once while still allowing an explicit slower
    # value via the safety page.
    if cfg.safety.poll_interval_ms > 500:
        cfg.safety.poll_interval_ms = 200
    for d in cfg.devices:
        if d.max_setpoint <= 0 and d.full_scale > 0:
            d.max_setpoint = d.full_scale
        if d.unit_id:
            d.unit_id = d.unit_id.strip().upper()[:1]
        # A role and a gas are the operator's statements about a channel;
        # migration must never invent or rewrite either one from a device id.
        if (d.role or "").strip().lower() not in ROLES:
            d.role = "unknown"
        else:
            d.role = d.role.strip().lower()
    for p in cfg.ports:
        if p.baud <= 0:
            p.baud = 19200


def validate_config(cfg: AppConfig) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not cfg.devices:
        errors.append("没有配置任何设备。")
    if getattr(cfg, "crash_policy", "zero") not in ("zero", "keep"):
        cfg.crash_policy = "zero"
    if cfg.ui_view_mode not in ("list", "grid"):
        errors.append("设备视图必须是 list 或 grid。")
    if not (0.1 <= cfg.ui_gauge_tolerance_pct <= 50):
        errors.append("流量显示容差必须在 0.1%–50% 之间。")
    if not (20.0 <= float(cfg.ui_trend_window_s) <= 300.0):
        errors.append("趋势窗口必须在 20–300 秒之间。")
    if not cfg.ports:
        errors.append("没有配置任何串口。")

    port_ids = [p.id for p in cfg.ports]
    if len(port_ids) != len(set(port_ids)):
        errors.append("串口 ID 有重复。")
    device_ids = [d.id for d in cfg.devices]
    if len(device_ids) != len(set(device_ids)):
        errors.append("设备 ID 有重复。")

    used_unit_ids: set[tuple[str, str]] = set()
    for d in cfg.devices:
        if d.role not in ROLES:
            errors.append(f"设备 {d.id} 的角色无效：{d.role}。")
        if d.port_id not in port_ids:
            errors.append(f"设备 {d.id} 引用了不存在的串口 {d.port_id}。")
        if not d.unit_id or len(d.unit_id) != 1 or not d.unit_id.isalpha():
            errors.append(f"设备 {d.id} 的 Unit ID 必须是单个字母 A-Z。")
        key = (d.port_id, d.unit_id.upper())
        if key in used_unit_ids:
            errors.append(f"同一串口上 Unit ID 重复：{d.unit_id}。")
        used_unit_ids.add(key)
        if d.full_scale <= 0:
            errors.append(f"设备 {d.id} 的满量程必须大于 0。")
        if d.max_setpoint <= 0:
            errors.append(f"设备 {d.id} 的最大设定值必须大于 0。")
        if d.full_scale > 0 and d.max_setpoint > d.full_scale:
            warnings.append(f"设备 {d.id} 的最大设定值超过满量程。")
        if not d.gas:
            warnings.append(f"设备 {d.id} 未填写气体。")

    enabled = [d for d in cfg.devices if d.enabled]
    mapped: dict[str, int] = {}
    seen_columns: set[str] = set()
    for m in cfg.excel.mappings:
        if not m.enabled:
            continue
        if m.device_id not in device_ids:
            errors.append(f"映射引用了不存在的设备 {m.device_id}。")
        if not m.column:
            # No column = nothing is bound; unbound devices are not duplicates.
            continue
        if m.column in seen_columns:
            # A source column belongs to exactly one device; two devices
            # reading the same column would both be driven by one number.
            errors.append(
                f"Excel 列 {m.column} 被多个设备关联；请先解除其中一个（"
                f"卡片来源图标右键 → 解除来源列绑定）。"
            )
        seen_columns.add(m.column)
        mapped[m.device_id] = mapped.get(m.device_id, 0) + 1
        if m.blank not in ("error", "zero", "hold"):
            errors.append(f"设备 {m.device_id} 的空值策略无效：{m.blank}。")

    for d in enabled:
        if mapped.get(d.id, 0) == 0:
            warnings.append(
                f"受控设备 {d.id} 还没有 Excel 来源列；应用前需要在卡片或映射页选择。"
            )
        elif mapped[d.id] > 1:
            errors.append(f"受控设备 {d.id} 被多个 Excel 列映射。")

    for p in cfg.ports:
        if not p.port and not (p.vid or p.pid or p.serial_number or p.description):
            warnings.append(f"串口 {p.id} 尚未指定 COM 口或 USB 匹配条件；连接前需要在设置里填写。")

    if cfg.safety.on_failure not in ("shut_all", "hold"):
        errors.append("失败策略必须是 shut_all 或 hold。")
    return errors, warnings


def config_as_json(cfg: AppConfig) -> str:
    return json.dumps(asdict(cfg), ensure_ascii=False, indent=2)



