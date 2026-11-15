    def _refresh_dashboard(self) -> None:
        while self._dash_row.count():
            item = self._dash_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._dash_cards = []
        table = getattr(self, "device_table", None)
        if table is None:
            return
        mappings = {m.device_id: m for m in self.cfg.excel.mappings}
        for row in range(table.rowCount()):
            def text(col: int) -> str:
                item = table.item(row, col)
                return item.text() if item else ""
            device_id = text(0)
            label = text(1) or device_id
            unit_id = text(4) or "?"
            port = text(3) or "—"
            unit = text(5) or ""
            full_scale = text(6) or "—"
            mapping = mappings.get(device_id)
            column = (mapping.column if mapping else "") or "未绑定"
            if column != "未绑定" and not self.available_columns:
                column += "（Excel 未加载）"
            snap = None
            if self._snapshot_for is not None:
                try:
                    snap = self._snapshot_for(device_id)
                except Exception:
                    snap = None
            online = bool(getattr(snap, "online", False)) if snap is not None else False
            mark = "●" if online else "○"
            if online:
                actual = getattr(snap, "mass_flow", None)
                target = getattr(snap, "setpoint", None)
                live = "{} / {} {}".format(
                    "—" if actual is None else "{:.1f}".format(actual),
                    "—" if target is None else "{:.1f}".format(target), unit)
            else:
                live = "未连接"
            chip = QPushButton()
            chip.setObjectName("deviceChipCard")
            chip.setCursor(Qt.PointingHandCursor)
            chip.setCheckable(True)
            chip.setText("{} {} · {}\n{}\n{} · 满量程 {} {}".format(
                mark, label, unit_id, live, "来源列 " + column, full_scale, unit))
            chip.setToolTip("{}\n点击打开这台设备的设备设置".format(label))
            chip.clicked.connect(
                lambda _checked=False, dev=device_id: self._edit_device(dev))
            self._dash_row.addWidget(chip)
            self._dash_cards.append(chip)
        self._dash_row.addStretch(1)
        count = table.rowCount()
        self._dash_hint.setText("共 {} 台 · 点卡片直接修改该设备".format(count))
        self._dash_remove_btn.setEnabled(count > 1)

    def _edit_device(self, device_id: str) -> None:
        """Open the per-device dialog for one card and apply its result."""
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        mapping = next(
            (m for m in self.cfg.excel.mappings if m.device_id == device_id), None)
        snap = None
        if self._snapshot_for is not None:
            try:
                snap = self._snapshot_for(device_id)
            except Exception:
                snap = None
        dialog = DeviceConfigDialog(
            self.cfg, device, mapping, self.available_columns, snap, self,
            snapshot_for=self._snapshot_for)
        if not dialog.exec():
            return
        if dialog.result_device is None or dialog.result_mapping is None:
            return
        for index, item in enumerate(self.cfg.devices):
            if item.id == device_id:
                self.cfg.devices[index] = dialog.result_device
                break
        new_mapping = dialog.result_mapping
        new_mapping.associated = bool(new_mapping.column)
        for index, item in enumerate(self.cfg.excel.mappings):
            if item.device_id == device_id:
                self.cfg.excel.mappings[index] = new_mapping
                break
        else:
            self.cfg.excel.mappings.append(new_mapping)
        self._reload_device_rows()

    def _reload_device_rows(self) -> None:
        """Rebuild the hidden device table and the mapping table from cfg."""
        table = getattr(self, "device_table", None)
        if table is None:
            return
        table.setRowCount(0)
        for device in self.cfg.devices:
            self._append_device_row(device)
        mapping_table = getattr(self, "mapping_table", None)
        if mapping_table is not None:
            mapping_table.setRowCount(0)
            for mapping in self.cfg.excel.mappings:
                self._append_mapping_row(mapping.device_id, mapping)
        self._refresh_dashboard()

    def _select_dashboard_row(self, row: int) -> None:
        table = getattr(self, "device_table", None)
        if table is None or not (0 <= row < table.rowCount()):
            return
        table.selectRow(row)
        for index, chip in enumerate(self._dash_cards):
            chip.setChecked(index == row)
