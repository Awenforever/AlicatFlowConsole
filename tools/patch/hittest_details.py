
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''                    local = self.mapFromGlobal(QPoint(x, y))
                    edges = edge_at(local.x(), local.y(),
                                    self.width(), self.height())'''
assert old in t, 'local anchor'
new = '''                    local = self.mapFromGlobal(QPoint(x, y))
                    edges = edge_at(local.x(), local.y(),
                                    self.width(), self.height())
                    try:
                        from ..config import app_data_dir as _hd

                        if (_hd() / "layout_debug.flag").exists():
                            with (_hd() / "hit_test.log").open("a", encoding="utf-8") as fh:
                                fh.write(f"g={x},{y} l={local.x()},{local.y()} "
                                         f"wh={self.width()}x{self.height()} "
                                         f"edges={int(edges) if edges else None}\\n")
                    except OSError:
                        pass'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('hit-test details traced')
