
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 1. the card knows which unit the sheet declares
sub('''    def display_unit(self) -> str:''',
    '''    def declared_unit(self) -> str:
        unit = getattr(self, "_declared_unit", "") or ""
        return unit

    def _display_factor(self) -> float:
        """Declared unit / device unit, so every number on the card agrees."""
        declared = self.declared_unit()
        device_unit = normalize_unit(self.device.unit or "")
        if not declared or not device_unit or declared == device_unit:
            return 1.0
        factor = conversion_factor(device_unit, declared)
        return float(factor) if factor else 1.0

    def _to_display(self, value):
        if value is None:
            return None
        return float(value) * self._display_factor()

    def display_unit(self) -> str:''')

# 2. display_unit prefers the declared unit
sub('''        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")''',
    '''        declared = self.declared_unit()
        if declared:
            return declared.lower()
        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")''')

# 3. convert the numbers that reach the gauge, mini gauge and setpoint box
sub('''            self.gauge.set_values(state.actual, state.setpoint,
                                 self.device.full_scale, self.tolerance_pct,''',
    '''            self.gauge.set_values(self._to_display(state.actual),
                                 self._to_display(state.setpoint),
                                 self._to_display(self.device.full_scale),
                                 self.tolerance_pct,''')
sub('''                self.mini.set_values(state.actual, state.setpoint,
                                     self.device.full_scale,''',
    '''                self.mini.set_values(self._to_display(state.actual),
                                     self._to_display(state.setpoint),
                                     self._to_display(self.device.full_scale),''')
p.write_text(t, encoding='utf-8')
print('card converts to the declared unit')
