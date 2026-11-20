
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        self.status_badge.setVisible(show_badge)
        if badge_tone == "info":'''
assert old in t, 'badge anchor'
new = '''        if badge_tone == "info":'''
t = t.replace(old, new, 1)

old2 = '''        elif badge_tone == "error":
            # 告警 = the severe state, red.
            self.status_badge.setText("告警")

        if self.is_grid:'''
assert old2 in t, 'chain anchor'
new2 = '''        elif badge_tone == "error":
            # 告警 = the severe state, red.
            self.status_badge.setText("告警")

        # The text is final here, so the badge can be shown and, in a tile,
        # floated into the free band under the action buttons.
        self.status_badge.setVisible(show_badge or badge_tone == "ok" and False)
        self.status_badge.setVisible(show_badge)
        if self.is_grid and show_badge:
            self._place_status_badge()
            QTimer.singleShot(0, self._place_status_badge)

        if self.is_grid:'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('badge shown after its text is final, then floated')
