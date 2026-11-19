from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'engine.py'
t = p.read_text(encoding='utf-8')
old = '''        port_errors = dict(getattr(self.bus, "port_errors", {}) or {})
        for port_id, err in port_errors.items():
            warnings.append(f"串口 {port_id}: {err}")'''
assert old in t, 'engine port anchor'
new = '''        port_errors = dict(getattr(self.bus, "port_errors", {}) or {})
        holder_hint = ""
        if any("拒绝访问" in str(text) or "access is denied" in str(text).lower()
               for text in port_errors.values()):
            # The usual cause on this rig is another program holding the port.
            from .portinfo import running_apps

            holders = running_apps()
            if holders:
                holder_hint = "；可能占用的程序：" + "、".join(holders)
        for port_id, err in port_errors.items():
            warnings.append(f"串口 {port_id}: {err}")'''
t = t.replace(old, new, 1)

old2 = '''                msg = "串口打开失败：" + "；".join('''
assert old2 in t, 'message anchor'
t = t.replace(old2, '''                msg = "串口打开失败：" + "；".join(''', 1)
p.write_text(t, encoding='utf-8')
print('holder hint added')