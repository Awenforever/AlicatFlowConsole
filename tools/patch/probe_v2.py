
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'stream_probe.py'
t = p.read_text(encoding='utf-8')

old = '''        streamed = _read_for(ser, 0.4)
        result["bytes"] = len(streamed)
        result["started"] = len(streamed) > 40
        result["sample"] = streamed[:200].decode("ascii", "replace")'''
assert old in t, 'read block'
new = '''        streamed = _read_for(ser, 1.2)
        result["bytes"] = len(streamed)
        result["started"] = len(streamed) > 40
        result["sample"] = streamed[:200].decode("ascii", "replace")
        # If the unit still answers its own address, the start command was
        # ignored; if it went silent, the address did change even when no
        # stream bytes arrived.  That distinction is the whole question.
        ser.reset_input_buffer()
        ser.write((device.unit_id + "\\r").encode())
        time.sleep(0.15)
        echo = ser.read(256)
        result["still_answers"] = echo.startswith(device.unit_id.encode())'''
t = t.replace(old, new, 1)
t = t.replace('"bytes": 0, "restored": False, "baseline": "", "sample": "",',
              '"bytes": 0, "restored": False, "baseline": "", "sample": "",\n              "still_answers": None,')
p.write_text(t, encoding='utf-8')
print('probe now distinguishes ignored vs accepted')
