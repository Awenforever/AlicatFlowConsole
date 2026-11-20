
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\tree_card.py')
t = p.read_text(encoding='utf-8')
old = '''card.update()
card.grab().save(str(out))'''
assert old in t
new = '''card.update()
print("  gas_button:", card.gas_button.geometry(), "text", repr(card.gas_button.text()))
print("  identity  :", card.identity.geometry(), "text", repr(card.identity.text()),
      "visible", card.identity.isVisible())
print("  settings  :", card.settings_btn.geometry())
print("  source    :", card.source_btn.geometry())
print("  grip      :", card.drag_handle.geometry())
print("  frame     :", card._scale_frame.geometry())
print("  gauge     :", card.gauge.geometry())
print("  meta y    :", card.temp_label.mapTo(card, card.temp_label.rect().topLeft()))
card.grab().save(str(out))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('tree probe prints geometry')
