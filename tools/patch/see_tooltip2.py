from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = chr(10).join([
    '    def finish():',
    '        print(json.dumps(report, ensure_ascii=False))',
    '        app.quit()',
])
assert old in t, 'finish anchor'
new = chr(10).join([
    '    def finish():',
    '        try:',
    '            Path(str(path) + ".json").write_text(',
    '                json.dumps(report, ensure_ascii=False, indent=2),',
    '                encoding="utf-8")',
    '        except Exception:',
    '            pass',
    '        app.quit()',
])
t = t.replace(old, new, 1)

# also record why the grab failed, if it did
old2 = '            report["saved"] = bool(pixmap.save(path, "PNG"))'
assert old2 in t
new2 = chr(10).join([
    '            report["grab_null"] = bool(pixmap.isNull())',
    '            report["grab_size"] = [pixmap.width(), pixmap.height()]',
    '            report["saved"] = bool(pixmap.save(path, "PNG"))',
])
t = t.replace(old2, new2, 1)
a.write_text(t, encoding='utf-8')
print('report file added')