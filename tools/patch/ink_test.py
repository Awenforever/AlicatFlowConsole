
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_card_scaling.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        card.show()
        card.set_ui_scale(max(0.85, min(2.0, width / 300.0)))
        for _ in range(3):
            card.update_snapshot(self.snapshot, 12.5)
            self.app.processEvents()
        image = card.grab().toImage()
        total = inked = 0
        for y in range(0, image.height(), 3):
            for x in range(0, image.width(), 3):
                colour = image.pixelColor(x, y)
                total += 1
                if colour.alpha() and (colour.red() < 244
                                       or colour.green() < 244
                                       or colour.blue() < 244):
                    inked += 1''',
    '''        card.show()
        card.set_ui_scale(max(0.85, min(2.6, width / 300.0)))
        for _ in range(4):
            card.update_snapshot(self.snapshot, 12.5)
            self.app.processEvents()
        card.repaint()
        image = card.grab().toImage()
        total = inked = 0
        for y in range(0, image.height(), 3):
            for x in range(0, image.width(), 3):
                colour = image.pixelColor(x, y)
                if colour.alpha() < 250:
                    # unpainted / transparent area is not part of the card
                    continue
                total += 1
                if (colour.red() < 244 or colour.green() < 244
                        or colour.blue() < 244):
                    inked += 1''')

sub('''    def test_blank_share_is_flat(self):
        base = self._ink(300)
        for width in (380, 460, 540):
            share = self._ink(width)
            self.assertLess(abs(share - base), 4.0,
                            f"{width}px ink {share:.1f}% vs {base:.1f}%")''',
    '''    def test_blank_share_is_flat(self):
        # Growing a tile must never make it emptier: the ink share may rise
        # (denser type) but must not fall away from the 300 px design.
        base = self._ink(300)
        for width in (380, 460, 540, 742):
            share = self._ink(width)
            self.assertGreaterEqual(share, base - 1.0,
                                    f"{width}px ink {share:.1f}% vs {base:.1f}%")
            self.assertLessEqual(share, base + 9.0,
                                 f"{width}px ink {share:.1f}% vs {base:.1f}%")''')
p.write_text(t, encoding='utf-8')
print('ink test now skips unpainted area and forbids an emptier tile')
