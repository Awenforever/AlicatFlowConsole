
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# snapshot fields
p = root / "alicat_console" / "models.py"
text = p.read_text(encoding="utf-8")
old = """    # Totalizer (6th numeric field); only frames that carry one expose it.
    total: float | None = None"""
new = """    # Totalizer (6th numeric field); only frames that carry one expose it.
    total: float | None = None
    # Identity the instrument reports about itself, never a label we invent.
    model: str = ""
    serial: str = \"\""""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

# engine: read ??M* once and merge with the data table
p2 = root / "alicat_console" / "engine.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """                rows = self.bus.read_data_table(device)
                snap.table_rows = list(rows)[:40]
                table = parse_data_table(rows)"""
new2 = """                rows = self.bus.read_data_table(device)
                snap.table_rows = list(rows)[:40]
                table = parse_data_table(rows)
                # GP07 puts the nameplate inside ??D*; 10v23 answers ??M*.
                identity = parse_manufacturer(rows)
                if not identity.get("model") or not identity.get("serial"):
                    try:
                        identity.update(parse_manufacturer(
                            self.bus.read_manufacturer(device)))
                    except Exception:
                        pass
                if identity.get("model"):
                    snap.model = identity["model"]
                if identity.get("serial"):
                    snap.serial = identity["serial"]"""
assert old2 in t2, "engine table anchor"
t2 = t2.replace(old2, new2, 1)
t2 = t2.replace("    parse_data_table,", "    parse_data_table, parse_manufacturer,", 1)

old3 = """            total=frame.total,
            data_table=dict(old.data_table) if old else {},"""
new3 = """            total=frame.total,
            data_table=dict(old.data_table) if old else {},
            model=old.model if old else "",
            serial=old.serial if old else "","""
assert old3 in t2, "snapshot carry anchor"
t2 = t2.replace(old3, new3, 1)
p2.write_text(t2, encoding="utf-8")

# bus: manufacturer dump
p3 = root / "alicat_console" / "bus.py"
t3 = p3.read_text(encoding="utf-8")
old4 = "    def read_data_table(self, device: DeviceConfig,"
new4 = '''    def read_manufacturer(self, device: DeviceConfig,
                          timeout_ms: int = 1200) -> list[str]:
        """Read the ??M* nameplate block (model, serial, firmware)."""
        t = self._transport(device)
        return t.transact_lines(
            build_manufacturer(device.unit_id),
            timeout_ms=timeout_ms, max_lines=12, quiet_ms=200,
        )

'''
assert old4 in t3
t3 = t3.replace(old4, new4 + old4, 1)
t3 = t3.replace("    build_data_frame_query, build_shut, build_tare, parse_frame,",
                "    build_data_frame_query, build_manufacturer, build_shut, build_tare,\n    parse_frame,", 1)
p3.write_text(t3, encoding="utf-8")
print("identity captured from the device")
