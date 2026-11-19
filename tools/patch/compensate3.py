from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
t = t.replace('            scale = min(1.60, scale * 1.045)', '            scale = min(1.70, scale * 1.05)', 1)
t = t.replace('        scale = max(0.80, min(1.60, float(scale)))', '        scale = max(0.80, min(1.70, float(scale)))', 1)
p.write_text(t, encoding='utf-8')
print('clamp 1.70, compensation 5%')