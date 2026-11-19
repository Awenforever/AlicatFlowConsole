from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = chr(10).join([
    '            frame = owner.grab()',
    '            local = owner.mapFromGlobal(centre)',
])
assert old in t, 'capture anchor'
new = chr(10).join([
    '            controller = getattr(app, "_flat_tooltip_controller", None)',
    '            popup = getattr(controller, "popup", None)',
    '            popup_visible = bool(popup is not None and popup.isVisible())',
    '            popup_text = popup.label.text() if popup_visible else ""',
    '            frame = owner.grab()',
    '            local = owner.mapFromGlobal(centre)',
])
t = t.replace(old, new, 1)

old2 = chr(10).join([
    '            report.append({"index": index, "window": win_name,',
    '                           "widget": child.__class__.__name__,',
    '                           "text": text, "file": str(path)})',
])
assert old2 in t, 'report anchor'
new2 = chr(10).join([
    '            report.append({"index": index, "window": win_name,',
    '                           "widget": child.__class__.__name__,',
    '                           "text": text, "file": str(path),',
    '                           "popup_visible": popup_visible,',
    '                           "popup_text": popup_text})',
])
t = t.replace(old2, new2, 1)
a.write_text(t, encoding='utf-8')
print('popup state recorded')