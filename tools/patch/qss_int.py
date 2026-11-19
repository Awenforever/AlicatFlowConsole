import re
from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')

# a QSS font size must be an integer: "23.8px" is not accepted by Qt, and the
# widget silently falls back to its default size (which is why the setpoint
# text never grew with the tile).
pattern = re.compile(r"round\(([0-9.]+) \* s, 1\)")
count = len(pattern.findall(t))
t = pattern.sub(lambda m: f"max(1, int(round({m.group(1)} * s)))", t)
p.write_text(t, encoding='utf-8')
print('QSS font sizes are integers now:', count)