from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tools' / 'probe_tooltip_in_window.py'
t = p.read_text(encoding='utf-8')
t = t.replace('cfg = load_config(root / "config.rig.json")', 'cfg = load_config(root / "config.rig.json")' + chr(10) + 'cfg.ui_view_mode = "grid"', 1)
t = t.replace('    if child.__class__.__name__ == "FlowGauge" and child.isVisible():', '    if child.__class__.__name__ == "FlowGauge":', 1)
p.write_text(t, encoding='utf-8')
print('probe switched to grid mode')