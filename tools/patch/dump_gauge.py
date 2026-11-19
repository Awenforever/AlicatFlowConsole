from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
lines = p.read_text(encoding='utf-8').split(chr(10))
start = next(i for i, s in enumerate(lines) if s.startswith('class FlowGauge'))
seg = lines[start:start + 420]
for i, line in enumerate(seg):
    if 'paintEvent' in line or 'scale' in line:
        print(start + i + 1, line[:110])