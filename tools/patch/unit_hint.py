
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        card._declared_unit = (getattr(mapping, "unit", "") or "") if mapping else ""'''
assert old in t, 'make card anchor'
new = '''        card._declared_unit = (getattr(mapping, "unit", "") or "") if mapping else ""
        if card._declared_unit:
            from ..units import normalize_unit
            device_unit = normalize_unit(device.unit or "")
            if device_unit and device_unit != card._declared_unit:
                factor = card._display_factor()
                self._append_log(
                    "INFO",
                    f"{device.label}: 表头声明 {card._declared_unit}，设备单位 "
                    f"{device_unit}；显示与写入按 {factor:g} 换算。")
            else:
                self._append_log(
                    "INFO",
                    f"{device.label}: 表头单位 {card._declared_unit} 与设备一致，"
                    "无需换算。")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('conversion hint added')
