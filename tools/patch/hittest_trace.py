
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''                msg = ctypes.cast(
                    int(message),
                    ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == 0x0084:  # WM_NCHITTEST'''
assert old in t, 'cast anchor'
new = '''                msg = ctypes.cast(
                    int(message),
                    ctypes.POINTER(wintypes.MSG)).contents
                try:
                    from ..config import app_data_dir as _dd

                    if (_dd() / "layout_debug.flag").exists() and msg.message == 0x0084:
                        with (_dd() / "hit_test.log").open("a", encoding="utf-8") as fh:
                            fh.write("WM_NCHITTEST\\n")
                except OSError:
                    pass
                if msg.message == 0x0084:  # WM_NCHITTEST'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('hit-test traced')
