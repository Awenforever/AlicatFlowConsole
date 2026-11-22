"""Pick the bus implementation for a configuration."""
from __future__ import annotations

from .bus import AlicatBus
from .modbus_bus import ModbusBus
from .models import AppConfig


def uses_modbus(cfg: AppConfig) -> bool:
    """True when every port that has an enabled device speaks Modbus."""
    ports = {d.port_id for d in cfg.devices if getattr(d, "enabled", True)}
    selected = [p for p in cfg.ports if p.id in ports]
    if not selected:
        return False
    return all(getattr(p, "protocol", "ascii").lower() == "modbus"
               for p in selected)


def make_bus(cfg: AppConfig, read_only: bool = False, raw_logger=None):
    if uses_modbus(cfg):
        return ModbusBus(cfg, raw_logger=raw_logger, read_only=read_only)
    return AlicatBus(cfg, raw_logger=raw_logger, read_only=read_only)
