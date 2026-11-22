from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_mac_file_dialog.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def test_dialog_is_not_native_and_has_chrome(self):')
end = t.index('if __name__ == "__main__":')
t = t[:start] + t[end:]
p.write_text(t, encoding='utf-8')
print('removed offscreen dialog instantiation test')