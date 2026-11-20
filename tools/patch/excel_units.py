
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'excel_loader.py'
t = p.read_text(encoding='utf-8')

# both places that turn a cell into a target
old1 = '''                    target = float(raw) * float(mapping.scale) + float(mapping.offset)'''
assert old1 in t, 'first target'
new1 = '''                    target = _declared_to_device(
                        float(raw) * float(mapping.scale) + float(mapping.offset),
                        mapping, device_map.get(mapping.device_id))'''
t = t.replace(old1, new1, 1)

old2 = '''                    target = float(raw) * float(mapping.scale) + float(mapping.offset)'''
if old2 in t:
    t = t.replace(old2, new1, 1)

old3 = '''def _allow_negative('''
assert old3 in t, 'helper anchor'
new3 = '''def _declared_to_device(value: float, mapping, device) -> float:
    """Convert a value written in the column's unit into the device's unit."""
    from .units import convert_flow, normalize_unit

    declared = normalize_unit(getattr(mapping, "unit", "") or "")
    device_unit = normalize_unit(getattr(device, "unit", "") or "")
    if not declared or not device_unit or declared == device_unit:
        return value
    converted = convert_flow(value, declared, device_unit)
    if converted is None:
        raise ValueError(
            f"{getattr(mapping, 'device_id', '')}: 无法把 {declared} 换算成 "
            f"{device_unit}")
    return converted


def _allow_negative('''
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('declared units converted to device units at target time')
