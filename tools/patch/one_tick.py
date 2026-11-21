
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:60])
    write(path, t.replace(old, new, 1))


# 1. one glyph only: reuse the health check for the daemon
sub('alicat_console/ui/components.py',
    '''        # Daemon state lives at the very left: one glyph, no words.  The
        # tooltip carries the detail, because the footer is already dense.
        self.daemon_icon = self._icon_label("dot", "#98A2B3", 13)
        self.daemon_icon.setToolTip("界面直接管理串口")
        row.addWidget(self.daemon_icon)
        self._daemon_state = "local"''',
    '''        # The left-most tick IS the daemon state: no second glyph, no words.
        # The tooltip carries the detail, because the footer is already dense.
        self._daemon_state = "local"''')

sub('alicat_console/ui/components.py',
    '''    def set_daemon_state(self, state: str, tooltip: str) -> None:''',
    '''    def set_daemon_state(self, state: str, tooltip: str) -> None:
        """Reuse the leading tick: green check, red cross, blinking dot."""''')

sub('alicat_console/ui/components.py',
    '''        changed = state != self._daemon_state
        self._daemon_state = state
        self.daemon_icon.setToolTip(tooltip)''',
    '''        changed = state != self._daemon_state
        self._daemon_state = state
        self.health_icon.setToolTip(tooltip)''')

sub('alicat_console/ui/components.py',
    '''        self.daemon_icon.setPixmap(_icon(name, color, size).pixmap(size, size))
        self.daemon_icon.setFixedSize(size, size)''',
    '''        self.health_icon.setPixmap(_icon(name, color, 15).pixmap(15, 15))
        self.health_icon.setFixedSize(15, 15)''')

# the condition tone may only paint the tick while the daemon does not own it
sub('alicat_console/ui/components.py',
    '''    def set_health(self, tone: str) -> None:''',
    '''    def set_health(self, tone: str) -> None:
        if getattr(self, "_daemon_state", "local") != "local":
            return  # the tick belongs to the daemon while it is in charge''')

# 2. the empty-state hint follows the table viewport on every resize
sub('alicat_console/ui/main_window.py',
    '''        if (event.type() == QEvent.Type.Resize
                and getattr(self, "table", None) is not None
                and obj is self.table.viewport()):''',
    '''        if (event.type() == QEvent.Type.Resize
                and getattr(self, "table", None) is not None
                and obj is self.table.viewport()):
            self._position_table_empty()''')

# 3. toolbar lines up with the panel's outer edge
sub('alicat_console/ui/main_window.py',
    'toolbar.layout().setContentsMargins(18, 4, 18, 4)',
    'toolbar.layout().setContentsMargins(10, 4, 10, 4)')
print('single daemon tick, hint follows the viewport, toolbar aligned')
