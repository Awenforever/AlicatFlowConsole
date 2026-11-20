
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\persist_probe.py')
t = p.read_text(encoding='utf-8')
old = '''second = open_window("second ")'''
assert old in t
new = '''second = open_window("second ")
print("dragged flag:", getattr(second, "_splitter_dragged", None),
      "split_state_saved:", bool(getattr(second.cfg, "ui_splitter_state", "")))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe prints the splitter guard')
