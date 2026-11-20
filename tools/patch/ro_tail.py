
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        self._update_mode_labels()
        self._update_connection_pill()
        self._update_actions()
        if self._identity_known and self.cfg.devices:
            QTimer.singleShot(0, self.connect_clicked)'''
assert old in t, 'tail anchor'
new = '''        self._update_mode_labels()
        self._update_connection_pill()
        self._update_actions()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('read-only toggle no longer schedules a reconnect')
