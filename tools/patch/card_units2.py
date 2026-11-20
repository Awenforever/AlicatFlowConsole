
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''    def display_unit(self) -> str:''',
    '''    def declared_unit(self) -> str:
        return getattr(self, "_declared_unit", "") or ""

    def _display_factor(self) -> float:
        """Declared unit / device unit, so every number on the card agrees."""
        from ..units import conversion_factor, normalize_unit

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

sub('''        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")''',
    '''        declared = self.declared_unit()
        if declared:
            return declared.lower()
        snap = getattr(self, "_last_snap", None)
        readback = normalize_unit(getattr(snap, "unit_label", "") or "")''')

sub('''            self.gauge.set_values(state.actual, state.setpoint,
                                  self.device.full_scale, self.tolerance_pct,
                                  self.display_unit(), self._accent,
                                  window=window)''',
    '''            self.gauge.set_values(self._to_display(state.actual),
                                  self._to_display(state.setpoint),
                                  self._to_display(self.device.full_scale),
                                  self.tolerance_pct,
                                  self.display_unit(), self._accent,
                                  window=window)''')

sub('''                self.mini.set_values(state.actual, state.setpoint,
                                     self.device.full_scale,
                                     self.display_unit(), self._accent,
                                     window)''',
    '''                self.mini.set_values(self._to_display(state.actual),
                                     self._to_display(state.setpoint),
                                     self._to_display(self.device.full_scale),
                                     self.display_unit(), self._accent,
                                     window)''')
p.write_text(t, encoding='utf-8')
print('card displays the declared unit')
