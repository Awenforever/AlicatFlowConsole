from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "bus.py"
text = p.read_text(encoding="utf-8")
old = """    def read_info(self, device: DeviceConfig) -> dict[str, str]:
        t = self._transport(device)
        out: dict[str, str] = {}
        for key, command in (
            ("firmware", build_firmware(device.unit_id)),
            ("control", build_control_variable(device.unit_id)),
            ("setpoint", build_setpoint_query(device.unit_id)),
        ):
            try:
                out[key] = t.transact(command)
            except Exception as exc:
                out[key] = ""
                out[key + "_error"] = str(exc)
        return out"""
new = """    def read_info(self, device: DeviceConfig,
                  timeout_ms: int = 320) -> dict[str, Any]:
        \"\"\"Ask VE / LV / LS for identity; never stall on a firmware that lacks them.

        Some Alicat firmware answers only the poll and ??D*; VE/LV/LS go
        unanswered. With the normal retry profile that cost ~4 s per device, so
        these reads use one attempt and a short timeout, and the caller is told
        which commands the instrument actually supports.
        \"\"\"
        t = self._transport(device)
        out: dict[str, Any] = {"supported": {}, "errors": {}}
        for key, command in (
            ("firmware", build_firmware(device.unit_id)),
            ("control", build_control_variable(device.unit_id)),
            ("setpoint", build_setpoint_query(device.unit_id)),
        ):
            try:
                answer = t.transact(command, timeout_ms=timeout_ms, retries=0)
                out[key] = answer
                out["supported"][key] = bool(answer.strip())
            except Exception as exc:
                out[key] = ""
                out["supported"][key] = False
                out["errors"][key] = str(exc)
        return out"""
assert old in text, "read_info anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("bus.read_info made capability-aware")