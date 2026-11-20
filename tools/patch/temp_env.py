
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\config.py')
t = p.read_text(encoding='utf-8')
old = '''    candidates.append(Path(tempfile.gettempdir()) / APP_NAME)
    for path in candidates:'''
assert old in t, 'candidates anchor'
new = '''    # A task or service can inherit a broken TEMP; asking tempfile for a
    # directory then raises before the portable folder is even tried.
    try:
        candidates.append(Path(tempfile.gettempdir()) / APP_NAME)
    except OSError:
        pass
    for path in candidates:'''
t = t.replace(old, new, 1)

old2 = '''    # Last resort: temp is normally writable.
    path = Path(tempfile.gettempdir()) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path'''
assert old2 in t, 'last resort anchor'
new2 = '''    # Last resort: temp is normally writable.  If the environment is broken
    # enough that even this fails, fall back to the executable's own folder
    # (or the cwd when running from source) rather than crashing at start-up.
    try:
        path = Path(tempfile.gettempdir()) / APP_NAME
    except OSError:
        path = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
                else Path.cwd()) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path'''
t = t.replace(old2, new2, 1)

if "import sys" not in t.split("\n\n")[0]:
    pass
p.write_text(t, encoding='utf-8')
print('data dir survives a broken TEMP')
