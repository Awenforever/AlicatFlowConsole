
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")

# 1) ctor parameter
old = """                 on_save_config: Callable[[], None] | None = None,
                 read_only: bool = False):"""
new = """                 on_save_config: Callable[[], None] | None = None,
                 on_tare: Callable[[str], None] | None = None,
                 read_only: bool = False):"""
assert old in text, "ctor anchor"
text = text.replace(old, new, 1)
text = text.replace("        self._on_save_config = on_save_config",
                    "        self._on_save_config = on_save_config\n        self._on_tare = on_tare", 1)

# 2) remember which device each row is
old2 = """            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(tooltip)"""
new2 = """            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(tooltip)
                if column == 0:
                    # Needed by the zero-calibration button: the row's display
                    # name is not the device id.
                    item.setData(Qt.UserRole, snap.device_id)"""
assert old2 in text, "row anchor"
text = text.replace(old2, new2, 1)

# 3) header button
old3 = """        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        return row"""
new3 = """        self.tare_btn = QPushButton("零点校验")
        self.tare_btn.setToolTip(
            "对选中的设备做一次调零（写 EEPROM）。需要零流量、设定值已归零，"
            "且同一设备 10 分钟内只允许一次。")
        self.tare_btn.setEnabled(False)
        self.tare_btn.clicked.connect(self._start_tare)
        row.addWidget(self.tare_btn)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        return row

    def _selected_device_id(self) -> str:
        table = getattr(self, "device_table", None)
        if table is None:
            return ""
        row = table.currentRow()
        if row < 0:
            return ""
        item = table.item(row, 0)
        if item is None:
            return ""
        return str(item.data(Qt.UserRole) or "")

    def _start_tare(self) -> None:
        device_id = self._selected_device_id()
        if not device_id or self._on_tare is None:
            return
        name = device_id
        for device in self.cfg.devices:
            if device.id == device_id:
                name = device.label or device_id
        answer = QMessageBox.warning(
            self, "零点校验",
            f"将对该设备执行一次调零（写 EEPROM）：\n\n{name}\n\n"
            "调零前请确认：\n"
            "  1. 设定值已归零，设备没有在控制；\n"
            "  2. 气源已关断，流量读数为零。\n\n"
            "调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，"
            "同一设备 10 分钟内只允许一次。\n\n继续吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.tare_btn.setEnabled(False)
        self._on_tare(device_id)"""
assert old3 in text, "header anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("diagnostics dialog gained a zero-calibration button")
