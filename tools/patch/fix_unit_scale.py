
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "excel_loader.py"
t = p.read_text(encoding="utf-8")
old = '''def _declared_to_device(value: float, mapping, device) -> float:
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
    return converted'''
new = '''def _declared_to_device(value: float, mapping, device) -> float:
    """Return the device target; the mapping scale already did the conversion.

    The column header only *declares* its unit.  Binding a column sets the
    mapping scale to the declared-to-device factor, so converting here as well
    multiplied the target twice (0.2 slpm became 200 sccm and then 200 000).
    This now only refuses a declaration that cannot be converted at all.
    """
    from .units import conversion_factor, normalize_unit

    declared = normalize_unit(getattr(mapping, "unit", "") or "")
    device_unit = normalize_unit(getattr(device, "unit", "") or "")
    if declared and device_unit and declared != device_unit:
        if conversion_factor(declared, device_unit) is None:
            raise ValueError(
                f"{getattr(mapping, 'device_id', '')}: 无法把 {declared} 换算成 "
                f"{device_unit}")
    return value'''
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("double conversion removed")
