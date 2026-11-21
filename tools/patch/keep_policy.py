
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


# 1. a third crash policy: keep running, touch nothing
sub('alicat_console/daemon.py',
    '''        policy = getattr(self.cfg, "crash_policy", "zero")
        for device in self.cfg.devices:''',
    '''        policy = getattr(self.cfg, "crash_policy", "zero")
        if policy == "keep":
            # Continuity first: the daemon keeps polling and the setpoints keep
            # running, so a window restart does not interrupt a live experiment.
            self._note(f"window lost ({reason}); policy keep: devices untouched")
            return
        for device in self.cfg.devices:''')

sub('alicat_console/config.py',
    '''    if cfg.ui_view_mode not in ("list", "grid"):''',
    '''    if getattr(cfg, "crash_policy", "zero") not in ("zero", "hold", "keep"):
        cfg.crash_policy = "zero"
    if cfg.ui_view_mode not in ("list", "grid"):''')

sub('alicat_console/ui/dialogs.py',
    '''        self.crash_combo.addItem("只关阀，保持设定", "hold")''',
    '''        self.crash_combo.addItem("只关阀，保持设定", "hold")
        self.crash_combo.addItem("保持运行（不动作，实验继续）", "keep")''')
print('keep policy added')
