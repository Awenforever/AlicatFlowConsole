
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. demo bus answers the two capabilities the engine always asks for
p = ROOT / 'alicat_console' / 'simulator.py'
t = p.read_text(encoding='utf-8')
old = '''    def scan(self) -> list[dict[str, str]]:'''
assert old in t, 'sim anchor'
new = '''    def read_data_table(self, device: DeviceConfig) -> list[str]:
        """The ??D* capability table, in the shape the real bus returns."""
        with self._lock:
            fake = self.devices[device.id]
            unit = (device.unit or "SCCM").upper()
            full = f"{device.full_scale:g}"
            return [
                f"{device.unit_id} D00 NAME_______ TYPE____ MinVAL_ MaxVAL_ UNITS__",
                f"{device.unit_id} D01 Identifier char {device.unit_id} Z _",
                f"{device.unit_id} D02 Pressure signed +000.00 +160.00 PSIA",
                f"{device.unit_id} D03 Temperature signed -010.00 +050.00 C",
                f"{device.unit_id} D04 Volumetric signed +00.000 +{full} {unit}",
                f"{device.unit_id} D05 Mass signed +00.000 +{full} {unit}",
                f"{device.unit_id} D06 Setpoint signed +00.000 +{full} {unit}",
                f"{device.unit_id} D07 Gas char {fake.cfg.gas or 'Air'} Z _",
            ]

    def read_manufacturer(self, device: DeviceConfig) -> list[str]:
        with self._lock:
            fake = self.devices[device.id]
            return [f"{device.unit_id} M00 {fake.cfg.label or device.unit_id}",
                    f"{device.unit_id} M01 S/N DEMO-{device.unit_id}"]

    def scan(self) -> list[dict[str, str]]:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 2. the badge is born attached to its card: it can never become a window
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old2 = '''        self.status_badge = QLabel("离线")'''
assert old2 in t, 'badge anchor'
new2 = '''        # Parented from birth: a layout-less label with no parent turns into a
        # floating top-level window on the desktop (seen in demo mode).
        self.status_badge = QLabel("离线", self)
        self.status_badge.setVisible(False)'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('demo bus capabilities added; badge parented at birth')
