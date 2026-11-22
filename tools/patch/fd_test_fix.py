from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_mac_file_dialog.py'
t = p.read_text(encoding='utf-8')
t = t.replace('            self.assertTrue(dialog.testOption(dialog.DontUseNativeDialog))', '            from PySide6.QtWidgets import QFileDialog' + chr(10) + '            self.assertTrue(dialog.testOption(QFileDialog.DontUseNativeDialog))')
p.write_text(t, encoding='utf-8')
print('test fixed')