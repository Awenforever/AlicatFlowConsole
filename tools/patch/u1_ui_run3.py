
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")

anchor = "        self._last_snapshots = {s.device_id: s for s in snapshots}\n        now = time.monotonic()"
assert anchor in t
t = t.replace(anchor,
    "        self._last_snapshots = {s.device_id: s for s in snapshots}\n"
    "        if self._dwell_recorder is not None:\n"
    "            self._feed_dwell_samples()\n"
    "        now = time.monotonic()", 1)

# insert methods before on_snapshots
methods = open(ROOT / "tools" / "patch" / "dwell_methods.txt", encoding="utf-8").read()
marker = "    def on_snapshots(self, snapshots: list[DeviceSnapshot]) -> None:"
assert marker in t
t = t.replace(marker, methods + marker, 1)
p.write_text(t, encoding="utf-8")
print("dwell runtime wired v3")
