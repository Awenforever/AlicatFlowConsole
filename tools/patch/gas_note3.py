
from pathlib import Path

p = Path(pathlib_path := r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = Path(pathlib_path).read_text(encoding='utf-8')
old = '''        if self.gas_button.text() != (self.device.gas or "气体"):
            self.gas_button.setText(self.device.gas or "气体")
            self._sync_gas_width()
        self.gas_button.setToolTip("选择气体")'''
assert old in t, 'gas tooltip anchor'
new = '''        if self.gas_button.text() != (self.device.gas or "气体"):
            self.gas_button.setText(self.device.gas or "气体")
            self._sync_gas_width()
        # A gas that has not been written yet is information, not a fault: the
        # setpoint is an expectation, the frame reports what the meter is set
        # to, and preflight refuses to apply until they agree.
        self.gas_button.setToolTip(state.gas_note or "选择气体")'''
t = t.replace(old, new, 1)
Path(pathlib_path).write_text(t, encoding='utf-8')
print('gas note shown in the gas tooltip')
