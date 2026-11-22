from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_titlebar.py'
t = p.read_text(encoding='utf-8')
marker = '    def test_maximize_toggle_uses_the_work_area(self):'
assert marker in t
block = '''    def test_maximize_to_work_area_matches_available_geometry(self):
        window = self._window()
        window.show()
        self.app.processEvents()
        window.maximize_to_work_area()
        self.app.processEvents()
        screen = window.screen()
        if screen is not None:
            self.assertEqual(window.geometry(), screen.availableGeometry())
        self.assertTrue(getattr(window, "_custom_max", False))
        window._force_close = True
        window.close()

'''
t = t.replace(marker, block + marker, 1)
p.write_text(t, encoding='utf-8')
print('work-area test added')