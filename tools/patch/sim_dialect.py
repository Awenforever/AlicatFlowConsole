
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'simulator.py'
t = p.read_text(encoding='utf-8')
old = '''    def read_info(self, device: DeviceConfig) -> dict[str, str]:'''
assert old in t
new = '''    def detect_setpoint_dialect(self, device: DeviceConfig) -> str:
        """Mirror AlicatBus: a replied VE means a plain text setpoint."""
        try:
            info = self.read_info(device)
        except Exception:
            return "counts"
        return "text" if str(info.get("firmware") or "").strip() else "counts"

    def read_info(self, device: DeviceConfig) -> dict[str, str]:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('simulator dialect detection added')
