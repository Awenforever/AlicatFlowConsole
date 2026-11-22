
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# A. coloured meta icons again (they carry meaning: heat / pressure / flow)
sub('alicat_console/ui/main_window.py',
    '''            glyph = {"temp_icon": "thermometer", "press_icon": "pressure",
                     "wind_icon": "wind"}[name]
            size = int(m.meta_icon)
            label.setPixmap(icon(glyph, "#98A2B3", size).pixmap(size, size))''',
    '''            glyph, tint = {"temp_icon": ("thermometer", "#EF4444"),
                           "press_icon": ("pressure", "#7C3AED"),
                           "wind_icon": ("wind", "#3B82F6")}[name]
            size = int(m.meta_icon)
            label.setPixmap(icon(glyph, tint, size).pixmap(size, size))''')

# B. the source button must match its neighbours exactly
sub('alicat_console/ui/main_window.py',
    '''        self.source_btn.setFixedSize(20, 20)''',
    '''        self.source_btn.setFixedSize(20, 20)
        self.source_btn.setIconSize(QSize(15, 15))''')
print('colored icons + source icon size')
