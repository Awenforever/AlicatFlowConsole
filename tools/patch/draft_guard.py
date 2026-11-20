
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\device_dialog.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        self._drafts: dict[str, DeviceConfig] = {}''',
    '''        self._loading = True          # the form is not readable until built
        self._drafts: dict[str, DeviceConfig] = {}''')

sub('''        self._select_device(device.id)''',
    '''        self._select_device(device.id)
        self._loading = False''')

sub('''    def _stash_current(self) -> None:
        """Keep this page's edits so a chip switch does not throw them away."""
        if self.device is None:
            return''',
    '''    def _stash_current(self) -> None:
        """Keep this page's edits so a chip switch does not throw them away."""
        if self.device is None or getattr(self, "_loading", False):
            return''')
p.write_text(t, encoding='utf-8')
print('stash is inert while the dialog is still building')
