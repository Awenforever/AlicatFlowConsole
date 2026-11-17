
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# worker: tare action + signal
p = root / "alicat_console" / "worker.py"
text = p.read_text(encoding="utf-8")
old = """    units_finished = Signal(str, bool, str)  # device_id, ok, message"""
new = """    units_finished = Signal(str, bool, str)  # device_id, ok, message
    tare_finished = Signal(str, bool, str)   # device_id, ok, message"""
assert old in text
text = text.replace(old, new, 1)

old2 = """    def change_units(self, device_id: str, unit: str) -> None:"""
new2 = """    def tare(self, device_id: str) -> None:
        self._submit(4, "tare", (device_id,))

    def change_units(self, device_id: str, unit: str) -> None:"""
assert old2 in text
text = text.replace(old2, new2, 1)

old3 = """                elif action == "units":
                    self._do_units(payload)"""
new3 = """                elif action == "units":
                    self._do_units(payload)
                elif action == "tare":
                    self._do_tare(payload)"""
assert old3 in text
text = text.replace(old3, new3, 1)

old4 = """    def _do_units(self, payload) -> None:"""
new4 = """    def _do_tare(self, payload) -> None:
        assert self.engine is not None
        device_id = payload[0]
        ok, message = self.engine.tare_device(device_id, confirm_zero_flow=True)
        self.tare_finished.emit(device_id, ok, message)
        self.snapshots_changed.emit(self.engine.snapshot_list())

    def _do_units(self, payload) -> None:"""
assert old4 in text
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")
print("worker exposes tare")
