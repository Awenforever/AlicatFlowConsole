
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''    def set_demo_mode(self, checked: bool) -> None:
        if self._switching_mode:
            return'''
assert old in t
new = '''    def set_demo_mode(self, checked: bool) -> None:
        if self._switching_mode:
            # Dropping the request is fine, but the button must go back to the
            # real state: a checked box that was never applied made 扫描设备
            # probe real COM ports while the window claimed to be in demo mode.
            self.action_demo.blockSignals(True)
            self.action_demo.setChecked(self.demo)
            self.action_demo.blockSignals(False)
            self._append_log("INFO", "模式正在切换，演示开关已复位，请稍后再试。")
            return'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('demo toggle resync applied')
