
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) remove the old dialog class, re-export the new one
p = root / "alicat_console" / "ui" / "dialogs.py"
lines = p.read_text(encoding="utf-8").splitlines(True)
start = next(i for i, l in enumerate(lines) if l.startswith("class DiagnosticsDialog(QDialog):"))
end = next(i for i, l in enumerate(lines) if i > start and l.startswith("class "))
print("removing lines", start + 1, "->", end)
del lines[start:end]
text = "".join(lines)
text = text.rstrip("\n") + "\n\n\nfrom .diagnostics_dialog import DiagnosticsDialog  # noqa: E402\n"
p.write_text(text, encoding="utf-8")

# 2) main window: pass the repair callbacks
m = root / "alicat_console" / "ui" / "main_window.py"
mt = m.read_text(encoding="utf-8")
old = '''    def open_diagnostics(self) -> None:
        dialog = DiagnosticsDialog(
            self.cfg,
            lambda: list(self._last_snapshots.values()),
            self.session,
            self,
        )
        dialog.exec()
'''
new = '''    def open_diagnostics(self) -> None:
        dialog = DiagnosticsDialog(
            self.cfg,
            lambda: list(self._last_snapshots.values()),
            self.session,
            self,
            on_restart=self.connect_clicked,
            on_reconnect=self.reconnect_devices,
            on_open_settings=self.open_settings,
            on_open_device=self.open_device_config,
            on_save_config=self._persist_config,
        )
        dialog.exec()
        # A repair inside the dialog may have edited the config; make sure the
        # new definition reaches the cards even when the dialog was closed
        # without a reload.
        self._update_cards()
        self._update_actions()
'''
assert old in mt
mt = mt.replace(old, new, 1)
m.write_text(mt, encoding="utf-8")
print("wired")
