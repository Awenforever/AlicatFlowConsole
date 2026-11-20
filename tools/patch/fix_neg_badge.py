
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# ---------- 1. negative flow is NOT an alarm ----------
p = ROOT / 'alicat_console' / 'ui' / 'view_state.py'
t = p.read_text(encoding='utf-8')
steps = [
 ('''    critical = bool(snap.critical_status)
    # Flow against the arrow is a fault in its own right.  Making it a state
    # value means the badge, the alert line and the number colour are decided
    # once, in the same update, instead of each latching on its own clock.
    negative = snap.mass_flow is not None and float(snap.mass_flow) < 0''',
  '''    critical = bool(snap.critical_status)'''),
 ('''    if negative:
        alarms.append(f"负流量 {float(snap.mass_flow):.3f}"
                      f"（逆着流向，属故障信号）")''', '''    pass'''),
 ('''        tone = "error" if (negative or critical or snap.error
                           or flow_state == "alarm") else (''',
  '''        tone = "error" if (critical or snap.error
                           or flow_state == "alarm") else ('''),
 ('''        if negative:
            text = "负流量"
        elif mismatch:''', '''        if mismatch:'''),
]
for old, new in steps:
    assert old in t, old[:60]
    t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# ---------- 2. grid badge goes under the action buttons ----------
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        top.addWidget(self.status_badge)
        actions = QHBoxLayout()'''
assert old in t, 'badge anchor'
t = t.replace(old, '''        if not self.is_grid:
            top.addWidget(self.status_badge)
        actions = QHBoxLayout()''', 1)

old = '''        actions.addWidget(self.drag_handle)
        top.addLayout(actions)'''
assert old in t, 'actions anchor'
t = t.replace(old, '''        actions.addWidget(self.drag_handle)
        if self.is_grid:
            # Under the action buttons: the top line stays name + unit, and no
            # state text can ever land on top of them in a narrow tile.
            right_col = QVBoxLayout()
            right_col.setContentsMargins(0, 0, 0, 0)
            right_col.setSpacing(1)
            right_col.addLayout(actions)
            right_col.addWidget(self.status_badge, 0, Qt.AlignRight)
            top.addLayout(right_col)
        else:
            top.addLayout(actions)''', 1)
p.write_text(t, encoding='utf-8')
print('negative alarm reverted; grid badge moved under the buttons')
