
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\floor_check.py')
t = p.read_text(encoding='utf-8')
old = '''pix = board.grab()
pix.save(str(ROOT / "runtime" / "board-floor.png"))
print("saved board-floor.png")'''
assert old in t
new = '''pix = board.grab()
pix.save(str(ROOT / "runtime" / "board-floor.png"))
# The card on its own, animations frozen: no selection ring, no needle drift.
for timer in first.findChildren(QTimer):
    timer.stop()
for child in first.findChildren(object):
    if isinstance(getattr(child, "_phase", None), float):
        child._phase = 0.0
first.setSelected(False) if hasattr(first, "setSelected") else None
first.update()
for _ in range(3):
    app.processEvents()
first.grab().save(str(ROOT / "runtime" / "floor-card.png"))
print("saved board-floor.png and floor-card.png")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('floor check saves the card alone')
