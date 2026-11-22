from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_layout_regressions.py'
t = p.read_text(encoding='utf-8')
marker = '    def test_unit_pill_grows_with_the_card(self):'
assert marker in t
block = '''    def test_painted_dial_stays_just_above_its_label(self):
        import math

        card = self._grid_card(1.0)
        mini = card.mini
        label = card.grid_range
        h, w = mini.height(), mini.width()
        painted_bottom = (mini.y() + 0.58 * h
                          + 0.46 * min(w, h) * math.sin(math.radians(60)))
        metrics = label.fontMetrics()
        text_top = label.y() + (label.height() - metrics.height()) / 2
        gap = text_top - painted_bottom
        self.assertGreaterEqual(gap, 0.0,
                            f"dial paints into the label by {-gap:.1f}px")
        self.assertLess(gap, 12.0, f"dial sits {gap:.1f}px above its label")
        card.deleteLater()

'''
t = t.replace(marker, block + marker, 1)
p.write_text(t, encoding='utf-8')
print('painted-gap test added')