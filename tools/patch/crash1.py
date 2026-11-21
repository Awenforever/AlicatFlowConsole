
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def write(path, text):
    (ROOT / path).write_text(text, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, f"{path}: {old[:60]!r}"
    write(path, t.replace(old, new, 1))


# ---- crash forensics: a crash must leave a file, not silence -------------
sub('alicat_console/app.py',
    'import os\nimport sys',
    'import faulthandler\nimport os\nimport sys')

sub('alicat_console/app.py',
    '''    app.setApplicationName("AlicatFlowConsole")''',
    '''    app.setApplicationName("AlicatFlowConsole")
    _install_crash_handlers()''')
print('app hooks inserted (part 1)')
