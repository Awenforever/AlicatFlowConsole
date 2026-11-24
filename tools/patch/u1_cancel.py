
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
if "_cancel_dwell" in t and "def _cancel_dwell" not in t:
    helper = '''    def _cancel_dwell(self, reason: str) -> None:
        """Drop a running hold window without writing a summary."""
        if self._dwell_recorder is None:
            return
        self._dwell_recorder = None
        self._dwell_timer.stop()
        self._dwell_ticker.stop()
        self._append_log("INFO", f"{reason}\uff1a\u5df2\u53d6\u6d88\u4fdd\u6e29\u7a97\u53e3\u3002")

'''
    marker = "    def set_auto_step(self, enabled: bool) -> None:"
    assert marker in t
    t = t.replace(marker, helper + marker, 1)
    p.write_text(t, encoding="utf-8")
    print("cancel helper added")
else:
    print("already ok")
