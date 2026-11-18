from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")

# T28: dashboard follows the poll loop instead of its own timer
p = root / "alicat_console" / "ui" / "dialogs.py"
t = p.read_text(encoding="utf-8")
old = """    def showEvent(self, event) -> None:  # noqa: N802 (Qt naming)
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
        super().closeEvent(event)"""
new = """    def refresh_live(self) -> None:
        # Called by the main window on every snapshot batch: the dashboard is
        # a view of the same data the cards show, so it must not run a clock
        # of its own.
        if self.isVisible():
            self._refresh_dashboard()"""
assert old in t, "timer block anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")

# main window: push snapshots into the open settings dialog
p2 = root / "alicat_console" / "ui" / "main_window.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """        dialog.reset_buffers_requested.connect(self._reset_buffers)
        if not dialog.exec():
            return"""
new2 = """        dialog.reset_buffers_requested.connect(self._reset_buffers)
        self._settings_dialog = dialog
        try:
            accepted = dialog.exec()
        finally:
            self._settings_dialog = None
        if not accepted:
            return"""
assert old2 in t2, "settings exec anchor"
t2 = t2.replace(old2, new2, 1)

old3 = """        self._append_trends(snapshots, now)"""
new3 = """        self._append_trends(snapshots, now)
        dialog = getattr(self, "_settings_dialog", None)
        if dialog is not None:
            dialog.refresh_live()"""
assert old3 in t2, "snapshots anchor"
t2 = t2.replace(old3, new3, 1)
p2.write_text(t2, encoding="utf-8")
print("T28 applied")