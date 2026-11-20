
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

old = '''    def _manual_setpoint_requested(self, device_id: str, text: str) -> None:'''
assert old in t, 'manual anchor'
new = '''    def _run_control_step(self, device_id: str, value: float,
                          hold_s: float) -> None:
        """One step from the loopback control port.

        It goes through the same manual-setpoint path the UI uses, so every
        safety check, log line and session record applies; the only addition is
        the automatic return to zero after hold_s seconds.
        """
        from PySide6.QtCore import QTimer

        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        text = f"{value:.{max(0, int(device.decimals))}f}"
        self._append_log(
            "INFO",
            f"控制口：{device.label} → {text} {device.unit}"
            f"（{hold_s:g} 秒后自动归零）",
        )
        self._manual_setpoint_requested(device_id, text)
        if hold_s > 0:
            QTimer.singleShot(int(hold_s * 1000),
                              lambda: self._auto_zero(device_id))

    def _auto_zero(self, device_id: str) -> None:
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return
        self._append_log("INFO", f"控制口：{device.label} 自动归零。")
        self._manual_setpoint_requested(device_id, "0")

    def _manual_setpoint_requested(self, device_id: str, text: str) -> None:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('control step wired to the manual path')
