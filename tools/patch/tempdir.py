
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'config.py'
t = p.read_text(encoding='utf-8')
old = '''    try:
        candidates.append(Path(tempfile.gettempdir()) / APP_NAME)
    except OSError:
        pass'''
assert old in t
new = '''    # Asking tempfile for the temp dir is expensive when TEMP is a large or
    # network folder (600+ stat calls, ~0.7 s here).  The environment variable
    # is the same answer without the probing.
    temp_root = os.environ.get("TEMP") or os.environ.get("TMP")
    if temp_root:
        candidates.append(Path(temp_root) / APP_NAME)
    else:
        try:
            candidates.append(Path(tempfile.gettempdir()) / APP_NAME)
        except OSError:
            pass'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('temp dir no longer probed at startup')
