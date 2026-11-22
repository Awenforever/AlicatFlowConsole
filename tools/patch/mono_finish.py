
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


# log view monospace stack
sub('alicat_console/app.py',
    '''        font-family: Consolas, "Cascadia Mono", monospace; font-size: 10.5px;''',
    '''        font-family: "SF Mono", "Cascadia Mono", Consolas, monospace; font-size: 10.5px;''')

# a helper that picks the best installed monospace family
sub('alicat_console/ui/fonts.py',
    '''def install_chinese_font() -> str:''',
    '''def mono_family() -> str:
    """Best available monospace face, macOS-first."""
    available = _available()
    for name in ("SF Mono", "JetBrains Mono", "Cascadia Mono", "Consolas"):
        if name in available:
            return name
    return "Consolas"


def install_chinese_font() -> str:''')

# diagnostics font follows the same choice
sub('alicat_console/ui/diagnostics_dialog.py',
    '''    font = QFont("Cascadia Mono")''',
    '''    from .fonts import mono_family

    font = QFont(mono_family())''')
print('mono stack finished')
