from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\zoom_probe.py')
t = p.read_text(encoding='utf-8')
old = '''    card.set_grid_height(round(DESIGN_H * scale))
    card.set_ui_scale(scale)
    card.setFixedWidth(round(DESIGN_W * scale))'''
new = '''    card.set_grid_height(round(DESIGN_H * scale))
    card.set_ui_scale(scale)'''
assert old in t
t = t.replace(old, new, 1)
old2 = '''    card.update_snapshot(snap, 400.0)
    card.show()'''
new2 = '''    card.update_snapshot(snap, 400.0)
    # Last, so nothing in the card can clamp the design box away.
    card.setFixedSize(round(DESIGN_W * scale), round(DESIGN_H * scale))'''
assert old2 in t
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('probe fixes the box after the content')