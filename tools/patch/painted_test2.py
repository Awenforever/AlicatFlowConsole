from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_layout_regressions.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def test_painted_dial_stays_just_above_its_label(self):')
end = t.index('    def test_unit_pill_grows_with_the_card(self):')
new = '''    def test_label_hangs_on_the_painted_dial_edge(self):
        card = self._grid_card(1.0)
        mini = card.mini
        label = card.grid_range
        painted = 0.83 * mini.height()
        offset = label.y() - (mini.y() + painted)
        self.assertGreaterEqual(offset, 0.0,
                            f"label starts {-offset:.1f}px inside the dial")
        self.assertLess(offset, 4.0,
                        f"label sits {offset:.1f}px below the dial")
        card.deleteLater()

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('test updated')