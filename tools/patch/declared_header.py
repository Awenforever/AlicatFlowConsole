    def _declared_from_header(self, device, header: str,
                              column: str | None = None,
                              interactive: bool = True) -> list[str]:
        """Propose the gas/unit the source column declares, then ask.

        The header is a useful hint when a sheet is hand-maintained — a
        mismatched gas is usually noticed halfway through a run — but it is
        still only text in a spreadsheet.  It never rewrites a device silently:
        the operator sees exactly what would change and confirms it.
        """
        notes: list[str] = []
        candidates = [header]
        if column:
            for cond in self.conditions[:40]:
                value = cond.source_values.get(column)
                if value is None:
                    continue
                text = str(value).strip()
                if text:
                    candidates.append(text)
        gas = next((found for found in (detect_gas(text) for text in candidates)
                    if found), None)
        unit = next((found for found in (detect_unit(text) for text in candidates)
                     if found), None)
        gas_change = (f"气体 {device.gas or '—'} → {gas}"
                      if gas and normalize_gas(device.gas or "") != gas else "")
        unit_change = ""
        if unit and normalize_unit(device.unit) != unit:
            unit_change = f"单位 {device.unit} → {unit}"
        proposed = [line for line in (gas_change, unit_change) if line]
        if not proposed:
            return notes
        if not interactive:
            return ["表头建议：" + "；".join(proposed) + "（需在界面确认后才会应用）"]
        text = ("来源列表头「{}」与当前设备定义不一致：\n\n{}\n\n"
                "是否按表头修改这台设备？").format(
            header, "\n".join(proposed))
        reply = QMessageBox.question(
            self, "按表头修改设备定义？", text,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return ["已保留原定义，忽略表头建议：" + "；".join(proposed)]
        if gas and normalize_gas(device.gas or "") != gas:
            notes.append(f"气体 {device.gas or '—'} → {gas}")
            device.gas = gas
        if unit:
            old_unit = normalize_unit(device.unit)
            snap = self._last_snapshots.get(device.id)
            readback = normalize_unit(getattr(snap, "unit_label", ""))
            if same_unit(readback, unit):
                device.unit = unit
                mapping = self._mappings.get(device.id)
                if mapping is not None:
                    mapping.scale = 1.0
                notes.append(f"设备单位已是 {unit}，配置同步为 {unit}")
            elif self.worker is not None and self.connected and not self.read_only:
                self._pending_units[device.id] = unit
                self.worker.change_units(device.id, unit)
                notes.append(
                    f"已请求设备把单位从 {readback or old_unit or '—'} 切到"
                    f" {unit}，等回读确认"
                )
            else:
                self._pending_units[device.id] = unit
                reason = "只读模式" if self.read_only else "未连接设备"
                notes.append(
                    f"单位 {unit} 已记录为待下发（{reason}，未写入设备）"
                )
        return notes
