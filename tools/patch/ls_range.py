
from pathlib import Path

# 1. dataclass gains the range/unit read from LS
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\discovery.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''    setpoint_raw: str = ""
    decimals: int = 4''',
    '''    setpoint_raw: str = ""
    # From LS: "<unit> <setpoint> <valve?> <full scale> <unit text>", which is
    # how a freshly scanned device brings its own range with it.
    full_scale: float | None = None
    unit: str = ""
    decimals: int = 4''')

sub('''def _candidate_bauds(cfg: AppConfig, port: str) -> list[int]:''',
    '''def parse_setpoint_query(raw: str) -> tuple[float | None, str]:
    """Full scale and unit text from the LS answer, or (None, "")."""
    tokens = str(raw or "").split()
    if len(tokens) < 4:
        return None, ""
    try:
        scale = float(tokens[-2])
    except ValueError:
        return None, ""
    unit = tokens[-1].strip()
    if scale <= 0:
        return None, unit
    return scale, unit


def _candidate_bauds(cfg: AppConfig, port: str) -> list[int]:''')

sub('''        info_raw = _read_info(transport, letter)
        result.devices.append(DiscoveredDevice(''',
    '''        info_raw = _read_info(transport, letter)
        full_scale, unit_text = parse_setpoint_query(
            info_raw.get("setpoint", ""))
        result.devices.append(DiscoveredDevice(''')

sub('''            setpoint_raw=info_raw.get("setpoint", ""),
            decimals=infer_setpoint_decimals(line, frame.setpoint_index),''',
    '''            setpoint_raw=info_raw.get("setpoint", ""),
            full_scale=full_scale,
            unit=unit_text,
            decimals=infer_setpoint_decimals(line, frame.setpoint_index),''')
p.write_text(t, encoding='utf-8')

# 2. a scanned device keeps the range it reported
q = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = q.read_text(encoding='utf-8')
old = '''                device = DeviceConfig(
                    id=device_id,
                    label=f"{item.gas or 'Alicat'} {item.unit_id} · {port_cfg.port or 'demo'}",
                    gas=item.gas or "Air",
                    port_id=port_cfg.id,
                    unit_id=item.unit_id.upper(),
                    unit="SCCM",
                    full_scale=0.0,
                    max_setpoint=0.0,'''
assert old in t, 'new device anchor'
new = '''                scanned_scale = float(getattr(item, "full_scale", None) or 0.0)
                device = DeviceConfig(
                    id=device_id,
                    label=f"{item.gas or 'Alicat'} {item.unit_id} · {port_cfg.port or 'demo'}",
                    gas=item.gas or "Air",
                    port_id=port_cfg.id,
                    unit_id=item.unit_id.upper(),
                    unit=(getattr(item, "unit", "") or "SCCM").upper(),
                    full_scale=scanned_scale,
                    max_setpoint=scanned_scale,'''
t = t.replace(old, new, 1)

old2 = '''                    notes="扫描创建；必须先确认满量程/单位，未确认前禁止应用",'''
assert old2 in t, 'notes anchor'
new2 = '''                    notes=("扫描创建；读数来自设备 LS"
                           if scanned_scale > 0 else
                           "扫描创建；必须先确认满量程/单位，未确认前禁止应用"),'''
t = t.replace(old2, new2, 1)
q.write_text(t, encoding='utf-8')
print('LS range carried into the new device')
