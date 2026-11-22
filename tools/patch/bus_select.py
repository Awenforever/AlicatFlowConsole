
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:60])
    write(path, t.replace(old, new, 1))


sub('alicat_console/models.py',
    '''    timeout_ms: int = 450
    retries: int = 2''',
    '''    timeout_ms: int = 450
    retries: int = 2
    # "ascii" (Alicat text protocol) or "modbus" (RTU).  A session uses one
    # protocol for all of its ports; mixing them is a later concern.
    protocol: str = "ascii"''')

sub('alicat_console/worker.py',
    '''            else:
                bus = AlicatBus(self.cfg, raw_logger=self.session.raw,
                                read_only=self.read_only)''',
    '''            else:
                from .bus_select import make_bus

                bus = make_bus(self.cfg, read_only=self.read_only,
                               raw_logger=self.session.raw)''')
write('alicat_console/bus_select.py', '''"""Pick the bus implementation for a configuration."""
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
''')
print('port protocol and bus selection wired')
