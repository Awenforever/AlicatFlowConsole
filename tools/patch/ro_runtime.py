
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. bus: read-only becomes a live switch
p = ROOT / 'alicat_console' / 'bus.py'
t = p.read_text(encoding='utf-8')
old = '''    def poll_device(self, device: DeviceConfig) -> Frame:'''
assert old in t, 'bus anchor'
new = '''    def set_read_only(self, flag: bool) -> None:
        """Flip the write latch on the live link.

        Restarting the worker for this used to drop every serial port for no
        reason; the flag alone is enough to refuse writes.
        """
        self.read_only = bool(flag)
        for transport in getattr(self, "_transports", {}).values():
            transport.read_only = bool(flag)

    def poll_device(self, device: DeviceConfig) -> Frame:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 2. engine: delegate
p = ROOT / 'alicat_console' / 'engine.py'
t = p.read_text(encoding='utf-8')
old = '''    def poll_all(self) -> list[DeviceSnapshot]:'''
assert old in t, 'engine anchor'
new = '''    def set_read_only(self, flag: bool) -> None:
        self.read_only = bool(flag)
        try:
            self.bus.set_read_only(bool(flag))
        except Exception:
            pass

    def poll_all(self) -> list[DeviceSnapshot]:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 3. worker: queue the toggle instead of rebuilding the thread
p = ROOT / 'alicat_console' / 'worker.py'
t = p.read_text(encoding='utf-8')
old = '''    def manual_setpoint(self, device_id: str, value: float) -> None:'''
assert old in t, 'worker anchor'
new = '''    def set_read_only(self, flag: bool) -> None:
        """Ask the serial thread to flip its write latch; no reconnect."""
        self.read_only = bool(flag)
        self._submit(25, "readonly", bool(flag))

    def manual_setpoint(self, device_id: str, value: float) -> None:'''
t = t.replace(old, new, 1)

old2 = '''                elif action == "manual":'''
assert old2 in t, 'dispatch anchor'
new2 = '''                elif action == "readonly":
                    self._do_read_only(payload)
                elif action == "manual":'''
t = t.replace(old2, new2, 1)

old3 = '''    def _do_manual(self'''
if old3 not in t:
    old3 = '''    def _engine_log'''
new3 = '''    def _do_read_only(self, flag: bool) -> None:
        if self._engine is not None:
            self._engine.set_read_only(bool(flag))
        self._log_local(
            "INFO",
            "已切换到只读模式（链路保持不变）。" if flag else
            "已退出只读模式（链路保持不变）。",
        )

    def _engine_log'''
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('runtime read-only switch wired')
