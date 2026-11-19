from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = chr(10).join([
    '        target = None',
    '        for card in getattr(window, "cards", {}).values():',
    '            label = getattr(card, "actual", None)',
    '            if label is not None and label.isVisible():',
    '                target = label',
    '                break',
])
assert old in t, 'target anchor'
new = chr(10).join([
    '        target = None',
    '        cards = getattr(window, "cards", {})',
    '        cards = cards.values() if hasattr(cards, "values") else cards',
    '        for card in cards:',
    '            label = getattr(card, "actual", None)',
    '            if label is not None:',
    '                target = label',
    '                break',
    '        if target is None:',
    '            from PySide6.QtWidgets import QLabel',
    '            for label in window.findChildren(QLabel):',
    '                text = (label.text() or "").strip()',
    '                if text and text.replace(".", "").isdigit() and label.isVisible():',
    '                    target = label',
    '                    break',
])
t = t.replace(old, new, 1)
t = t.replace('    QTimer.singleShot(2500, hover)', '    QTimer.singleShot(4500, hover)', 1)
a.write_text(t, encoding='utf-8')
print('target lookup relaxed')