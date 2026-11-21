from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
anchor = '    window._instance_lock = lock'
assert anchor in t
add = ('    window._instance_lock = lock' + chr(10) +
       '    _flash_dir = os.environ.get("ALICAT_FLASH_DIR")' + chr(10) +
       '    if _flash_dir:' + chr(10) +
       '        _flash_probe(window, _flash_dir)')
t = t.replace(anchor, add, 1)
p.write_text(t, encoding='utf-8')
print('hook wired')