from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "engine.py"
text = p.read_text(encoding="utf-8")

old = """        snap = self.snapshots[device.id]
        firmware = (info.get("firmware") or "").strip()
        if firmware:
            snap.firmware = firmware
        control_raw = (info.get("control") or "").strip()
        if control_raw:"""
new = """        snap = self.snapshots[device.id]
        supported = info.get("supported") or {}
        firmware = (info.get("firmware") or "").strip()
        if firmware:
            snap.firmware = firmware
        # A firmware that answers only the poll and ??D* is not a fault: say so
        # once, at INFO, instead of reporting three parse failures as warnings.
        if supported and not all(supported.get(k, True)
                                  for k in ("firmware", "control", "setpoint")):
            missing = [label for key, label in (
                ("firmware", "VE"), ("control", "LV"), ("setpoint", "LS"))
                if not supported.get(key, True)]
            self._log(
                "INFO",
                f"{device.label}（Unit {device.unit_id}）：该固件不响应 "
NaN
                "单位与控制变量以配置和轮询为准。",
            )
        control_raw = (info.get("control") or "").strip()
        if control_raw:"""
assert old in text, "read_info head anchor"
text = text.replace(old, new, 1)

old2 = """            except Exception:
                warnings.append(f"{device.id}: 无法解析 LV 响应。")"""
new2 = """            except Exception:
                if supported.get("control", True):
                    warnings.append(f"{device.id}: 无法解析 LV 响应。")"""
assert old2 in text, "lv warning anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("engine read_info tolerates minimal firmware")