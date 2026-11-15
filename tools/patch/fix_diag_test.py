
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_diagnostics.py"
text = p.read_text(encoding="utf-8")
old = '''        snaps = [
            _snap(cfg.devices[0].id, cfg.devices[0].unit_id, True, latency_ms=40),
            _snap(cfg.devices[1].id, cfg.devices[1].unit_id, False),
        ]'''
new = '''        snaps = [
            _snap(cfg.devices[0].id, cfg.devices[0].unit_id, True,
                  latency_ms=40, retry_count=2),
            _snap(cfg.devices[1].id, cfg.devices[1].unit_id, False),
        ]'''
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("test fixed")
