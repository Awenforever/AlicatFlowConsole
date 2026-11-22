from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''    def _prebuild_settings_dialog(self) -> None:
        if getattr(self, "_prebuilt_settings", None) is not None:
            return
        if getattr(self, "_settings_dialog", None) is not None:
            return'''
assert old in t
new = '''    def _prebuild_settings_dialog(self) -> None:
        if getattr(self, "_prebuilt_settings", None) is not None:
            return
        if getattr(self, "_settings_dialog", None) is not None:
            return
        if not self.isVisible():
            return
        from PySide6.QtGui import QGuiApplication
        if QGuiApplication.platformName() == "offscreen":
            return'''
t = t.replace(old, new, 1)
old2 = '''    def _prebuild_device_dialog(self) -> None:
        if getattr(self, "_prebuilt_device", None) is not None:
            return'''
assert old2 in t
new2 = '''    def _prebuild_device_dialog(self) -> None:
        if getattr(self, "_prebuilt_device", None) is not None:
            return
        if not self.isVisible():
            return
        from PySide6.QtGui import QGuiApplication
        if QGuiApplication.platformName() == "offscreen":
            return'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('prebuild guarded')
