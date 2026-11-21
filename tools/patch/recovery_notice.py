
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


# a run marker tells the next launch whether the last one ended cleanly
sub('alicat_console/app.py',
    '    window._instance_lock = lock\n    _install_heartbeat(app)',
    '''    window._instance_lock = lock
    _install_heartbeat(app)
    from .config import app_data_dir as _data_dir

    _marker = _data_dir() / "session.running"
    _recovered = _marker.exists()
    try:
        _marker.write_text("running", encoding="utf-8")
    except OSError:
        _recovered = False
    if _recovered:
        window._recovered_run = True''')

# the window explains the recovery once it is actually on screen
sub('alicat_console/ui/main_window.py',
    '''    def _dump_layout(self) -> None:''',
    '''    def _announce_recovery(self) -> None:
        """Tell the operator the last run ended badly, once."""
        if not getattr(self, "_recovered_run", False):
            return
        self._recovered_run = False
        message = "上次运行未正常退出，已重新接管设备；设定值请确认后再继续。"
        try:
            self._append_log("WARN", message)
        except Exception:
            pass
        try:
            self.show_toast(message, "warn", 8000)
        except Exception:
            pass

    def _dump_layout(self) -> None:''')

sub('alicat_console/ui/main_window.py',
    '''        QTimer.singleShot(4000, self._dump_layout)''',
    '''        QTimer.singleShot(4000, self._dump_layout)
        QTimer.singleShot(1200, self._announce_recovery)''')

# a clean exit removes the marker, so the next launch stays quiet
sub('alicat_console/ui/main_window.py',
    '''            self.stop_worker()
            self.session.close()
            event.accept()
            return''',
    '''            self.stop_worker()
            self.session.close()
            try:
                from ..config import app_data_dir

                (app_data_dir() / "session.running").unlink(missing_ok=True)
            except OSError:
                pass
            event.accept()
            return''')
print('recovery marker and announcement wired')
