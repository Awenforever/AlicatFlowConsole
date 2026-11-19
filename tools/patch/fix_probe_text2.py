from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tools' / 'probe_tooltip_in_window.py'
lines = p.read_text(encoding='utf-8').split(chr(10))
for i, line in enumerate(lines):
    if 'FlowGauge' in line and 'child.__class__' in line:
        indent = line[:len(line) - len(line.lstrip())]
        lines[i] = indent + 'if "主仪表盘" in (child.toolTip() or ""):'
        break
p.write_text(chr(10).join(lines), encoding='utf-8')
print('target switched to tooltip text')