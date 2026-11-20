
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        self._append_log("INFO", "布局诊断: " + str(info))'''
assert old in t
new = '''        self._append_log("INFO", "布局诊断: " + str(info))
        print("LAYOUT-DUMP", info, flush=True)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('dump also prints')
