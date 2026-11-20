
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# --- negative flow becomes a real error state: badge, list entry and the
#     reading colour all come from one assignment of tone.
p = ROOT / 'alicat_console' / 'ui' / 'view_state.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    critical = bool(snap.critical_status)''',
    '''    critical = bool(snap.critical_status)
    # Flow against the arrow is a fault in its own right.  Making it a state
    # value means the badge, the alert line and the number colour are decided
    # once, in the same update, instead of each latching on its own clock.
    negative = snap.mass_flow is not None and float(snap.mass_flow) < 0''')

sub('''    if critical:
        alarms.append("设备故障：" + ", ".join(snap.critical_status))''',
    '''    if negative:
        alarms.append(f"负流量 {float(snap.mass_flow):.3f}"
                      f"（逆着流向，属故障信号）")
    if critical:
        alarms.append("设备故障：" + ", ".join(snap.critical_status))''')

sub('''        tone = "error" if critical or snap.error or flow_state == "alarm" else (''',
    '''        tone = "error" if (negative or critical or snap.error
                           or flow_state == "alarm") else (''')

sub('''        if mismatch:
            text = "气体待同步"
        elif critical:''',
    '''        if negative:
            text = "负流量"
        elif mismatch:
            text = "气体待同步"
        elif critical:''')
p.write_text(t, encoding='utf-8')

# --- the reading colour is now exactly the state tone (plus the sign) ---
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        # A negative reading is red in its own right: it means flow against the
        # arrow, which is a fault signal regardless of the tone.
        actual_color = "#C0322F" if (spike or negative) else (
            tone_ink or (self._accent if state.online else "#98A2B3"))'''
assert old in t, 'colour anchor'
new = '''        # One source for the colour: the same status tone that paints the
        # badge and the log line.  Negative flow is an error state upstream,
        # so the minus sign and the red can never arrive on different polls.
        actual_color = tone_ink or (
            "#C0322F" if negative
            else (self._accent if state.online else "#98A2B3"))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('negative flow drives tone, badge, alert and colour')
