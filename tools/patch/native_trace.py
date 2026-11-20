
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        try:
            if (getattr(self, "_title_bar", None) is not None
                    and not self.isMaximized() and not self.isFullScreen()):'''
assert old in t, 'native anchor'
new = '''        try:
            from ..config import app_data_dir

            if (app_data_dir() / "layout_debug.flag").exists():
                with (app_data_dir() / "native_trace.log").open(
                        "a", encoding="utf-8") as fh:
                    fh.write(f"evt={event_type!r} msg={type(message).__name__}\\n")
        except OSError:
            pass
        try:
            if (getattr(self, "_title_bar", None) is not None
                    and not self.isMaximized() and not self.isFullScreen()):'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('native events traced')
