
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\protocol.py')
t = p.read_text(encoding='utf-8')
old = '''    raw = (line or "").replace("\\x00", "").strip()
    if not raw:
        raise ProtocolError("空响应")'''
assert old in t, 'raw anchor'
new = '''    raw = (line or "").replace("\\x00", "").strip()
    if not raw:
        raise ProtocolError("空响应")
    # A cheap USB bridge can flip bytes inside a frame.  Anything outside
    # printable ASCII means the line was damaged on the way in; treating such a
    # frame as data turned a stray byte into a "gas mismatch" alarm.
    if any(not (0x20 <= ord(ch) <= 0x7E) for ch in raw):
        raise ProtocolError(f"响应含无效字节，疑似串口噪声：{raw[:80]!r}")'''
t = t.replace(old, new, 1)

old2 = '''    gas = tokens[idx] if idx < len(tokens) else ""
    idx += 1 if gas else 0'''
assert old2 in t, 'gas anchor'
new2 = '''    gas = tokens[idx] if idx < len(tokens) else ""
    if gas and not gas.replace("-", "").isalnum():
        raise ProtocolError(f"气体字段损坏：{gas!r}")
    idx += 1 if gas else 0'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('parse_frame rejects damaged lines')
