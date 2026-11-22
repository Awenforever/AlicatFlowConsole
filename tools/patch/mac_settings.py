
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


sub('alicat_console/ui/fonts.py',
    '''LATIN_STACK = ("SF Pro Text", "SF Pro Display", "Inter",
               "Segoe UI Variable Text", "Segoe UI")''',
    '''LATIN_STACK = ("SF Pro Text", "SF Pro Display", "Inter",
               "Segoe UI Variable", "Segoe UI Variable Text", "Segoe UI")''')

# Settings dialog gets the mac chrome
t = read('alicat_console/ui/dialogs.py')
marker = '''        self.tabs.addTab(self._build_runtime(), "运行")'''
assert marker in t
t = t.replace(marker, marker + '''

        from .mac_chrome import attach_mac_chrome

        attach_mac_chrome(self, "全局设置")''', 1)
write('alicat_console/ui/dialogs.py', t)
print('settings chrome attached')
