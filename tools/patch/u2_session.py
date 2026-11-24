
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "session.py"
t = p.read_text(encoding="utf-8")

old = '        self.apply_path = self.dir / "apply_log.csv"'
new = '        self.apply_path = self.dir / "apply_log.csv"\n        self.summary_path = self.dir / "condition_summary.csv"'
assert old in t
t = t.replace(old, new, 1)

old = '        self._apply = self.apply_path.open("w", newline="", encoding="utf-8-sig")'
new = ('        self._apply = self.apply_path.open("w", newline="", encoding="utf-8-sig")\n'
       '        self._summary = self.summary_path.open("w", newline="", encoding="utf-8-sig")')
assert old in t
t = t.replace(old, new, 1)

old = """        self._measurement_fields = list(self._measurement_writer.fieldnames)"""
new = """        self._summary_writer = csv.DictWriter(
            self._summary,
            fieldnames=[
                "timestamp", "condition", "device_id", "unit_id", "unit",
                "target", "mean", "min", "max", "std", "setpoint_mean",
                "deviation_pct", "samples", "window_s",
            ],
        )
        self._measurement_fields = list(self._measurement_writer.fieldnames)"""
assert old in t
t = t.replace(old, new, 1)

old = """        self._apply_writer.writeheader()"""
new = """        self._apply_writer.writeheader()
        self._summary_writer.writeheader()"""
assert old in t
t = t.replace(old, new, 1)

old = """        self._events.flush()
        self._apply.flush()"""
new = """        self._events.flush()
        self._apply.flush()
        self._summary.flush()"""
assert old in t
t = t.replace(old, new, 1)

# add writer method before "def close(" if present else append
anchor = t.find("    def close(")
method = '''    def condition_summary(self, condition: str, rows: list[dict],
                          window_s: float) -> None:
        """One row per device: what the flow did while the condition held."""
        with self._lock:
            if self._closed:
                return
            stamp = datetime.now().isoformat(timespec="milliseconds")
            for row in rows:
                self._summary_writer.writerow({
                    "timestamp": stamp,
                    "condition": condition,
                    "device_id": row.get("device_id", ""),
                    "unit_id": row.get("unit_id", ""),
                    "unit": row.get("unit", ""),
                    "target": row.get("target", ""),
                    "mean": row.get("mean", ""),
                    "min": row.get("min", ""),
                    "max": row.get("max", ""),
                    "std": row.get("std", ""),
                    "setpoint_mean": row.get("setpoint_mean", ""),
                    "deviation_pct": row.get("deviation_pct", ""),
                    "samples": row.get("samples", ""),
                    "window_s": round(float(window_s), 3),
                })
            self._summary.flush()

'''
if anchor < 0:
    raise SystemExit("no close() in session")
t = t[:anchor] + method + t[anchor:]
p.write_text(t, encoding="utf-8")
print("session summary writer added")
