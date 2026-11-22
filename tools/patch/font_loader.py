
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'fonts.py'
t = p.read_text(encoding='utf-8')

old = '''BUNDLED = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf")'''
assert old in t
new = '''BUNDLED = ("Inter-Regular.ttf", "Inter-Medium.ttf", "Inter-SemiBold.ttf")
# Any extra face the operator drops here is registered too: SF Pro / PingFang
# are licensed for macOS only, so we never ship them, but loading a file the
# operator placed on their own machine is their call.
FONT_SUFFIXES = (".ttf", ".otf", ".ttc")'''
t = t.replace(old, new, 1)

old2 = '''        for name in BUNDLED:
            path = directory / name
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))'''
assert old2 in t
new2 = '''        for name in BUNDLED:
            path = directory / name
            if path.is_file():
                QFontDatabase.addApplicationFont(str(path))
        for path in sorted(directory.iterdir()):
            if path.suffix.lower() in FONT_SUFFIXES and path.name not in BUNDLED:
                QFontDatabase.addApplicationFont(str(path))'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('loader accepts operator-supplied faces')
