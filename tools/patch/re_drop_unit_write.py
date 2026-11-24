
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")
p = ROOT / "alicat_console" / "engine.py"
t = p.read_text(encoding="utf-8")
start = t.find("    def change_units(self, device_id: str, unit: str) -> tuple[bool, str]:")
end = t.find("    def ", start + 10)
block = t[start:end]
new_block = '''    def change_units(self, device_id: str, unit: str) -> tuple[bool, str]:
        """Device-side unit writing is retired by operator decision.

        The experiment pipeline converts values from the unit declared in the
        Excel source column; the instrument keeps its factory unit.  Writing
        the device unit was the only path that could leave the device and the
        config disagreeing, and only 6v+ firmware even accepts it.
        """
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return False, f"{device_id}: 没有这台设备"
        target = (unit or "").strip().upper()
        if not target:
            return False, f"{device.label or device_id}: 目标单位为空"
        if self.read_only:
            return False, f"{device.label}: 只读安全模式，未修改设备单位。"
        snap = self.snapshots.get(device.id)
        readback = normalize_unit(getattr(snap, "unit_label", "") if snap else "")
        if readback and same_unit(readback, target):
            device.unit = target
            return True, f"{device.label}: 设备单位已经是 {target}，无需改动。"
        return False, (
            f"{device.label}: 设备单位写入已停用（操作员决策）；"
            f"设备保持 {readback or '原单位'}，Excel 列的 {target} 由软件换算"
        )

'''
t = t[:start] + new_block + t[end:]
p.write_text(t, encoding="utf-8")

# main_window header path: stop requesting a device write
mw = ROOT / "alicat_console" / "ui" / "main_window.py"
m = mw.read_text(encoding="utf-8")
old = '''            elif self.worker is not None and self.connected and not self.read_only:
                self._pending_units[device.id] = unit
                self.worker.change_units(device.id, unit)
                notes.append(
                    f"已请求设备把单位从 {readback or old_unit or '—'} 切到"
                    f" {unit}，等回读确认"
                )'''
new = '''            else:
                notes.append(
                    f"设备保持 {readback or old_unit or '—'}；表头声明的 {unit} "
                    f"由软件换算，不写设备单位"
                )'''
assert old in m
m = m.replace(old, new, 1)
mw.write_text(m, encoding="utf-8")
print("unit writing retired")
