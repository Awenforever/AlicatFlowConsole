from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")
old = """        conn = engine.connect()
        result["connect_ok"] = bool(conn.connected)"""
new = """        connect_started = time.monotonic()
        conn = engine.connect()
        result["connect_ms"] = round((time.monotonic() - connect_started) * 1000.0, 1)
        result["connect_ok"] = bool(conn.connected)"""
assert old in text, "connect anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("probe reports connect_ms")