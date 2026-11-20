
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\dialogs.py')
t = p.read_text(encoding='utf-8')
old = '''    def accept(self) -> None:
        self.choose_selected()
        if not self.selected_devices:
            QMessageBox.information(self, "连接设备", "请至少勾选一台 Alicat 流量计。")
            return
        super().accept()'''
assert old in t, 'accept anchor'
new = '''    def accept(self) -> None:
        # Ticking means connect, leaving a device unticked means disconnect.
        # Ticking nothing is therefore a real request: disconnect everything
        # and give the serial ports back, which is what an operator needs when
        # another program has to take them.
        self.choose_selected()
        self.disconnect_all = not self.selected_devices
        super().accept()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

p2 = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t2 = p2.read_text(encoding='utf-8')
old2 = '''        if not dialog.exec():
            return
        try:
            self._apply_discovered_devices(dialog.selected_devices)'''
assert old2 in t2, 'caller anchor'
new2 = '''        if not dialog.exec():
            return
        if getattr(dialog, "disconnect_all", False):
            self._disconnect_everything("扫描窗口未勾选任何设备")
            return
        try:
            self._apply_discovered_devices(dialog.selected_devices)'''
t2 = t2.replace(old2, new2, 1)

old3 = '''    def _apply_discovered_devices(self, discovered: list) -> None:'''
assert old3 in t2, 'apply anchor'
new3 = '''    def _disconnect_everything(self, reason: str) -> None:
        """Close every port on request: the operator needs them elsewhere."""
        was_connected = bool(self.worker) or self.connected
        if self.worker:
            self.stop_worker()
        self._last_snapshots = {}
        self._update_cards()
        self._update_connection_pill()
        self._update_actions()
        self._append_log(
            "INFO",
            f"{reason}：已断开全部设备并释放串口。",
        )
        self.show_toast(
            "已断开全部设备，串口已释放" if was_connected
            else "当前没有连接，串口本来就空闲",
            "info", 3200,
        )

    def _apply_discovered_devices(self, discovered: list) -> None:'''
t2 = t2.replace(old3, new3, 1)
p2.write_text(t2, encoding='utf-8')
print('empty selection disconnects everything')
