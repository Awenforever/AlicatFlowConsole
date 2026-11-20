
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        # One source for the colour: the same status tone that paints the
        # badge and the log line.  Negative flow is an error state upstream,
        # so the minus sign and the red can never arrive on different polls.
        actual_color = tone_ink or (
            "#C0322F" if negative
            else (self._accent if state.online else "#98A2B3"))'''
assert old in t, 'colour anchor'
new = '''        # The colour is decided in the same statement that publishes the sign:
        # a negative reading is red on its own (it is not an alarm and writes
        # no log line), everything else follows the status tone.  The spike
        # latch deliberately plays no part, so the two can never disagree.
        actual_color = ("#C0322F" if negative else
                        (tone_ink or (self._accent if state.online
                                      else "#98A2B3")))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('colour and sign share one decision')
