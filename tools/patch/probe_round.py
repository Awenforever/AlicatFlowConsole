
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")

old = """        for index in range(max(1, samples)):
            for snap in engine.poll_all():"""
new = """        round_ms: list[float] = []
        for index in range(max(1, samples)):
            round_started = time.monotonic()
            for snap in engine.poll_all():"""
assert old in text
text = text.replace(old, new, 1)

old2 = """            if index + 1 < samples:
                time.sleep(max(0.0, interval_ms / 1000.0))"""
new2 = """            round_ms.append((time.monotonic() - round_started) * 1000.0)
            if index + 1 < samples:
                time.sleep(max(0.0, interval_ms / 1000.0))"""
assert old2 in text
text = text.replace(old2, new2, 1)

old3 = """        result["devices"] = devices_out"""
new3 = """        if round_ms:
            ordered = sorted(round_ms)
            steady = ordered[1:] if len(ordered) > 1 else ordered
            result["round_ms_avg"] = round(sum(steady) / len(steady), 1)
            result["round_ms_max"] = round(ordered[-1], 1)
            result["rounds_per_second"] = round(1000.0 / (sum(steady) / len(steady)),
                                               2) if steady else None
        result["devices"] = devices_out"""
assert old3 in text
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("probe reports poll round timing")
