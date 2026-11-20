
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    def _request_resize(self, edges) -> bool:
        """Ask the window manager to resize; split out so it can be tested."""
        handle = self.windowHandle()''',
    '''    def _request_resize(self, edges) -> bool:
        """Ask the window manager to resize; split out so it can be tested."""
        try:
            from ..config import app_data_dir

            if (app_data_dir() / "layout_debug.flag").exists():
                with (app_data_dir() / "resize_trace.log").open(
                        "a", encoding="utf-8") as fh:
                    fh.write(f"request {int(edges)}\\n")
        except OSError:
            pass
        handle = self.windowHandle()''')
p.write_text(t, encoding='utf-8')
print('resize requests are traced')
