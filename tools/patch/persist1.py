
from pathlib import Path

# 1. model: two new fields
m = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\models.py')
t = m.read_text(encoding='utf-8')
old = '''    ui_trend_window_s: float = 60.0
    ui_sheet_columns: dict[str, dict[str, list[str]]] = field(default_factory=dict)'''
assert old in t, 'model anchor'
new = '''    ui_trend_window_s: float = 60.0
    ui_sheet_columns: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    # Base64 blobs from QMainWindow.saveGeometry()/QSplitter.saveState().
    # Empty on a first launch, which is what picks the default layout.
    ui_window_geometry: str = ""
    ui_splitter_state: str = ""'''
t = t.replace(old, new, 1)
m.write_text(t, encoding='utf-8')

# 2. loader
c = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\config.py')
t = c.read_text(encoding='utf-8')
old2 = '''        ui_trend_window_s=float(data.get("ui_trend_window_s", 60.0) or 60.0),'''
assert old2 in t, 'loader anchor'
new2 = '''        ui_trend_window_s=float(data.get("ui_trend_window_s", 60.0) or 60.0),
        ui_window_geometry=str(data.get("ui_window_geometry", "") or ""),
        ui_splitter_state=str(data.get("ui_splitter_state", "") or ""),'''
t = t.replace(old2, new2, 1)
c.write_text(t, encoding='utf-8')
print('fields added and loaded')
