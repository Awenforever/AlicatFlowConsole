
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

old = """            on_save_config=self._persist_config,
            read_only=self.read_only,
        )
        dialog.exec()"""
new = """            on_save_config=self._persist_config,
            on_tare=self._tare_from_diagnostics,
            read_only=self.read_only,
        )
        self._diagnostics_dialog = dialog
        dialog.exec()
        self._diagnostics_dialog = None"""
assert old in text, "dialog anchor"
text = text.replace(old, new, 1)

old2 = """    def on_units_finished(self, device_id: str, ok: bool, message: str) -> None:"""
new2 = """    def _tare_from_diagnostics(self, device_id: str) -> None:
        \"\"\"Ask the worker to tare; it runs on the serial thread, not the UI.\"\"\"
        if self.read_only:
            self._append_log("WARN", "只读安全模式：未执行零点校验。")
            return
        self.worker.tare(device_id)

    def on_tare_finished(self, device_id: str, ok: bool, message: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        label = device.label if device else device_id
        self._append_log("INFO" if ok else "ERROR", message)
        if self.session is not None:
            try:
                self.session.event(
                    "zero_check", device=device_id, ok=bool(ok),
                    detail=message,
                )
            except Exception:
                pass
        dialog = getattr(self, "_diagnostics_dialog", None)
        if dialog is not None:
            try:
                dialog.tare_btn.setEnabled(True)
                dialog.refresh()
            except Exception:
                pass
        self._refresh_status()

    def on_units_finished(self, device_id: str, ok: bool, message: str) -> None:"""
assert old2 in text, "units anchor"
text = text.replace(old2, new2, 1)

old3 = """        self.worker.units_finished.connect(self.on_units_finished)"""
new3 = """        self.worker.units_finished.connect(self.on_units_finished)
        self.worker.tare_finished.connect(self.on_tare_finished)"""
assert old3 in text, "connect anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("main window wires tare end to end")
