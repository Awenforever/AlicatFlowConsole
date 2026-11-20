
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def cut(old):
    global t
    assert old in t, old[:80]
    t = t.replace(old, '', 1)


cut('''        try:
            from ..config import app_data_dir

            if (app_data_dir() / "layout_debug.flag").exists():
                with (app_data_dir() / "native_trace.log").open(
                        "a", encoding="utf-8") as fh:
                    fh.write(f"evt={event_type!r} msg={type(message).__name__}\\n")
        except OSError:
            pass
''')

cut('''                try:
                    from ..config import app_data_dir as _dd

                    if (_dd() / "layout_debug.flag").exists() and msg.message == 0x0084:
                        with (_dd() / "hit_test.log").open("a", encoding="utf-8") as fh:
                            fh.write("WM_NCHITTEST\\n")
                except OSError:
                    pass
''')

cut('''                    try:
                        from ..config import app_data_dir as _hd

                        if (_hd() / "layout_debug.flag").exists():
                            with (_hd() / "hit_test.log").open("a", encoding="utf-8") as fh:
                                fh.write(f"g={x},{y} l={local.x()},{local.y()} "
                                         f"wh={self.width()}x{self.height()} "
                                         f"edges={int(edges) if edges else None}\\n")
                    except OSError:
                        pass
''')

cut('''        try:
            from ..config import app_data_dir

            if (app_data_dir() / "layout_debug.flag").exists():
                with (app_data_dir() / "resize_trace.log").open(
                        "a", encoding="utf-8") as fh:
                    fh.write(f"request {int(edges)}\\n")
        except OSError:
            pass
''')
p.write_text(t, encoding='utf-8')
print('traces removed')
