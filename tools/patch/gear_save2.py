
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        wire_before = self._link_signature(self.cfg)''',
    '''        wire_before = copy.deepcopy(self.cfg)''')
sub('''        wire_after = self._link_signature(self.cfg)
        needs_reconnect = wire_before != wire_after''',
    '''        needs_reconnect = self._link_config_changed(wire_before, self.cfg)''')
p.write_text(t, encoding='utf-8')
print('gear save uses the existing link comparison')
