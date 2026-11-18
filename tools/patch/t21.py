from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('        proposed = [line for line in (gas_change, unit_change) if line]')
end = t.index('        return notes\n', start) + len('        return notes\n')
block = '''        label = device.label or device.id
        # The operator's rules for a bound column:
        #   unit differs -> never overwrite the instrument, convert instead;
        #   gas differs  -> the column wins, and say so;
        #   neither declared -> the sheet cannot be trusted, ask for a look.
        if gas and normalize_gas(device.gas or "") != gas:
            previous_gas = device.gas or "—"
            device.gas = gas
            notes.append(f"气体 {previous_gas} → {gas}")
            self.show_toast(
                f"{label}: 气体已按来源列覆写为 {gas}。", "ok", 3200)
        if unit and normalize_unit(device.unit) != unit:
            declared = normalize_unit(unit)
            factor = conversion_factor(declared, device.unit)
            mapping = self._mappings.get(device.id)
            if mapping is not None and factor:
                mapping.scale = factor
            notes.append(
                f"来源列 {declared} → 设备 {device.unit}"
                + (f"，软件 ×{factor:g} 换算" if factor else "，倍率未知"))
            self.show_toast(
                f"{label}: 来源列单位 {declared} 与设备 {device.unit} 不同，"
                "软件会自动换算，不改设备单位。", "warn", 3600)
        if not gas and not unit:
            notes.append("来源列未声明单位与气体")
            self.show_toast(
                f"{label}: 来源列没有单位与气体，请自行确认参数是否正确。",
                "warn", 3800)
        elif not unit:
            self.show_toast(
                f"{label}: 来源列没有单位，请自行确认参数是否正确。",
                "warn", 3600)
        elif not gas:
            self.show_toast(
                f"{label}: 来源列没有气体，请自行确认参数是否正确。",
                "warn", 3600)
        return notes
'''
t = t[:start] + block + t[end:]
p.write_text(t, encoding='utf-8')
print('T21 binding rules applied')