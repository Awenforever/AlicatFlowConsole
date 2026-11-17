
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "engine.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "tare_engine_block.py").read_text(encoding="utf-8")
anchor = "    def shut_all(self) -> ShutResult:"
assert anchor in text, "anchor"
text = text.replace(anchor, block + anchor, 1)

old = """        self._retry_state: dict[str, dict[str, float]] = {}"""
new = """        self._retry_state: dict[str, dict[str, float]] = {}
        # Last successful tare per device; protects the EEPROM from a loop.
        self._tare_at: dict[str, float] = {}"""
assert old in text, "init anchor"
text = text.replace(old, new, 1)

text = text.replace(
    "    build_setpoint,\n    DeviceRejectedError,",
    "    build_setpoint, build_tare,\n    DeviceRejectedError,", 1)
p.write_text(text, encoding="utf-8")
print("engine.tare_device added")
