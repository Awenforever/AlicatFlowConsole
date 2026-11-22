from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_layout_regressions.py'
t = p.read_text(encoding='utf-8')
start = t.index('    def test_full_scale_label_never_overlaps_the_mini_dial(self):')
end = t.index('    def test_label_hangs_on_the_painted_dial_edge(self):')
new = '''    def test_full_scale_label_is_not_pushed_far_from_the_dial(self):
        card = self._grid_card(1.8)
        mini = card.mini
        label = card.grid_range
        offset = label.y() - (mini.y() + 0.83 * mini.height())
        self.assertGreaterEqual(offset, 0.0)
        self.assertLess(offset, 6.0)
        card.deleteLater()

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('overlap test replaced')