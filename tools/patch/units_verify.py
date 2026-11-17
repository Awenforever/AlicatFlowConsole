
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "engine.py"
text = p.read_text(encoding="utf-8")
old = """        readback = ""
        try:
            info = self.bus.read_info(device)
            readback = (parse_setpoint_query(info.get("setpoint") or "")
                        .get("unit_label") or "").strip()
        except Exception as exc:
            self._log("WARN", f"{device.label}: 切换后无法回读单位：{exc}")"""
new = """        readback = ""
        try:
            info = self.bus.read_info(device)
            readback = (parse_setpoint_query(info.get("setpoint") or "")
                        .get("unit_label") or "").strip()
            if not readback:
                # GP07 firmware never answers LS, so confirm the switch from
                # the ??D* table instead of reporting a failure that is not one.
                rows = self.bus.read_data_table(device)
                table = parse_data_table(rows)
                readback = (table.get("mass flow") or table.get("mass") or {})
                readback = (readback.get("unit") or "").strip()
                if readback:
                    snap_table = self.snapshots.get(device.id)
                    if snap_table is not None:
                        snap_table.data_table = table
                        snap_table.unit_label = readback
                    self._log(
                        "INFO",
                        f"{device.label}: 以设备数据表单位 {readback} 作为回读确认"
                        "（该固件不响应 LS）。",
                    )
        except Exception as exc:
            self._log("WARN", f"{device.label}: 切换后无法回读单位：{exc}")"""
assert old in text, "change_units anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("change_units verifies via ??D*")
