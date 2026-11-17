
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

old = """    def _refresh_dashboard(self) -> None:"""
new = '''    def showEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().showEvent(event)
        # The dashboard shows live readings now, so it has to keep up with the
        # poll loop while the window is open instead of freezing at open time.
        timer = getattr(self, "_dash_timer", None)
        if timer is None:
            from PySide6.QtCore import QTimer

            timer = QTimer(self)
            timer.setInterval(1000)
            timer.timeout.connect(self._refresh_dashboard)
            self._dash_timer = timer
        timer.start()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        timer = getattr(self, "_dash_timer", None)
        if timer is not None:
            timer.stop()
        super().closeEvent(event)

    def _refresh_dashboard(self) -> None:'''
assert old in text, "refresh anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("dashboard refreshes while open")
