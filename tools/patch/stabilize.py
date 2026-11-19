
from pathlib import Path

# 1. force set_ui_scale to apply (its early-return guard was leaving cards in
#    two different states depending on call history: the bimodal readings)
for name in ('blank_sweep.py', 'blank_metric.py'):
    p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools') / name
    t = p.read_text(encoding='utf-8')
    old = '    card.set_ui_scale(scale)'
    if old in t:
        t = t.replace(old, '    card._ui_scale = -1.0   # bypass the delta guard\n    card.set_ui_scale(scale)', 1)
        p.write_text(t, encoding='utf-8')
        print(name, 'forces the scale to apply')

# 2. the median must use all runs
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\blank_sweep.py')
t = p.read_text(encoding='utf-8')
old = '    results[width] = median(runs[1:])       # drop the warm-up render'
assert old in t
t = t.replace(old, '    results[width] = median(runs)', 1)
p.write_text(t, encoding='utf-8')
print('median uses every run')
