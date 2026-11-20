
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\persist_probe.py')
t = p.read_text(encoding='utf-8')
old = '''print("dragged flag:", getattr(second, "_splitter_dragged", None),
      "split_state_saved:", bool(getattr(second.cfg, "ui_splitter_state", "")))'''
assert old in t
new = '''from PySide6.QtCore import QByteArray
state = second.cfg.ui_splitter_state
print("state len:", len(state), "b64 ok:", bool(state))
ok = second.main_split.restoreState(QByteArray.fromBase64(state.encode()))
print("manual restoreState ->", ok, "sizes after:", second.main_split.sizes())'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe restores by hand')
