
from pathlib import Path
p = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console") / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
old = '''                )
            else:
                self._pending_units[device.id] = unit
                reason = "只读模式" if self.read_only else "未连接设备"
                notes.append(
                    f"单位 {unit} 已记录为待下发（{reason}，未写入设备）"
                )
        return notes'''
new = '''                )
        return notes'''
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("duplicate else removed")
