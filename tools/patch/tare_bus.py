from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "protocol.py"
text = p.read_text(encoding="utf-8")
anchor = "def build_data_frame_query(unit_id: str) -> str:"
block = (
    'def build_tare(unit_id: str) -> str:\n'
    '    """Re-zero the flow sensor (GP command ``$$T``).\n'
    "\n"
    "    This writes the device EEPROM, so it is deliberately NOT part of\n"
    "    is_read_only_command() and every caller must pass the engine guards.\n"
    '    """\n'
    '    return unit_id.strip().upper() + "$$T"\n'
    "\n"
    "\n"
)
assert anchor in text
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "bus.py"
t2 = p2.read_text(encoding="utf-8")
anchor2 = "    def read_data_table(self, device: DeviceConfig,"
block2 = (
    "    def tare_device(self, device: DeviceConfig) -> str:\n"
    '        """Send the zero/tare command; the engine owns every precondition."""\n'
    "        self._check_write()\n"
    "        return self._transport(device).transact(build_tare(device.unit_id))\n"
    "\n"
)
assert anchor2 in t2
t2 = t2.replace(anchor2, block2 + anchor2, 1)
t2 = t2.replace("    build_data_frame_query, build_shut, parse_frame,",
                "    build_data_frame_query, build_shut, build_tare, parse_frame,", 1)
p2.write_text(t2, encoding="utf-8")
print("tare wired through protocol and bus")