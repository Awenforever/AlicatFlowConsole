
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
start = next(i for i, l in enumerate(lines) if l.startswith("    def _place_alert_overlay"))
# find the "        frame = getattr(self, \"_scale_frame\", None)" line after start
frame_idx = next(i for i in range(start, len(lines))
                 if "_scale_frame" in lines[i] and "getattr" in lines[i])
lines[start:frame_idx] = [
    '    def _place_alert_overlay(self) -> None:\n',
    '        """Pin the grid alert strip into the gap under the setpoint."""\n',
    '        if not self.is_grid:\n',
    '            # A list card reserves a real layout row for the strip, so\n',
    '            # there is nothing to place by hand.\n',
    '            return\n',
]
p.write_text("".join(lines), encoding="utf-8")
print("overlay list branch removed")
