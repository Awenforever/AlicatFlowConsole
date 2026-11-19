from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\blank_noise.py')
t = p.read_text(encoding='utf-8')
old = '''    card.setFixedSize(round(width_px), round(CardBoard.DESIGN_H * scale))
    card.show()
    for _ in range(6):
        app.processEvents()'''
assert old in t, 'anchor'
new = '''    card.setFixedSize(round(width_px), round(CardBoard.DESIGN_H * scale))
    card.show()
    for _ in range(6):
        app.processEvents()
    # Freeze every animation: a moving needle changes the ink by ~1 pp, which
    # is the same size as the effect being measured.
    from PySide6.QtCore import QTimer
    for timer in card.findChildren(QTimer):
        timer.stop()
    for child in card.findChildren(object):
        phase = getattr(child, "_phase", None)
        if isinstance(phase, float):
            child._phase = 0.0
    card.update()
    for _ in range(3):
        app.processEvents()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('measurement freezes animations')