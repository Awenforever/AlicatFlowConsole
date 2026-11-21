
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


sub('alicat_console/engine.py',
    'import logging\nimport math\nimport time',
    'import logging\nimport math\nimport time\nfrom dataclasses import replace')
sub('alicat_console/engine.py',
    '        self._retry_state: dict[str, dict[str, float]] = {}',
    '        self._retry_state: dict[str, dict[str, float]] = {}\n        self._noise_counts: dict[str, int] = {}')
print('engine init/imports fixed')
