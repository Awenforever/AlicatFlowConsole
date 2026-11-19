from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\element_ink.py')
t = p.read_text(encoding='utf-8')
old = '    image = card.grab().toImage()'
new = '''    print(f"    card {card.width()}x{card.height()} requested {width_px}"
          f" ui_scale={getattr(card, '_ui_scale', None)}"
          f" gauge_scale={getattr(getattr(card, 'gauge', None), 'scale', None)}")
    image = card.grab().toImage()'''
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('patched')