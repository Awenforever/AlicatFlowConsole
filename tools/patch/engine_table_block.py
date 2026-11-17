        setpoint_raw = (info.get("setpoint") or "").strip()
        if setpoint_raw:
            try:
                parsed = parse_setpoint_query(setpoint_raw)
                label = (parsed.get("unit_label") or "").strip()
                if label:
                    snap.unit_label = label
                    if device.unit and label.upper() != device.unit.upper():
                        warnings.append(
                            f"{device.id}: 设备单位显示 {label}，配置为 {device.unit}；"
                            "首次应用前必须核对。"
                        )
            except Exception:
                pass
        # No LS answer means the unit is still unknown.  The ??D* table carries
        # the same information and every firmware generation answers it, so use
        # it as the fallback instead of leaving the card on the configured unit
        # by accident.
        if not snap.unit_label:
            try:
                rows = self.bus.read_data_table(device)
                table = parse_data_table(rows)
                unit = (table.get("mass flow") or table.get("mass") or {}).get(
                    "unit", "")
                if unit and unit != "_":
                    snap.unit_label = unit
                    snap.data_table = table
                    if device.unit and unit.upper() != device.unit.upper():
                        warnings.append(
                            f"{device.id}: 设备数据表单位是 {unit}，配置为 "
                            f"{device.unit}；请核对。"
                        )
            except Exception as exc:
                warnings.append(f"{device.id}: 读取设备数据表失败：{exc}")

