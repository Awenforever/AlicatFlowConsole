from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\zoom_probe.py')
t = p.read_text(encoding='utf-8')
old = '''    card.set_ui_scale(scale)
    card.setFixedSize(round(DESIGN_W * scale), round(DESIGN_H * scale))'''
new = '''    card.set_grid_height(round(DESIGN_H * scale))
    card.set_ui_scale(scale)
    card.setFixedWidth(round(DESIGN_W * scale))'''
assert old in t
t = t.replace(old, new, 1)
old2 = '''    pix = card.grab()
    card.close()'''
new2 = '''    print(f"  scale {scale:.2f}: card {card.width()}x{card.height()}")
    pix = card.grab()
    card.close()'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('probe now uses set_grid_height')