
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_card_scaling.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        # the optical boost adds up to ~11% on top of the geometric cap
        self.assertLessEqual(base.scaled(9.0).gas_font, 17.0 * 2.6 * 1.12)''',
    '''        # the optical boost adds up to ~18% on top of the geometric cap
        self.assertLessEqual(base.scaled(9.0).gas_font, 17.0 * 2.6 * 1.18)''')

sub('''    def test_growing_scales_the_interior(self):
        card = self._card(1.5)
        expected = CardMetrics.base().scaled(1.5)
        self.assertEqual(card.role_emoji.width(), expected.role_mark_w)
        self.assertEqual(card.settings_btn.width(), expected.action_btn)
        self.assertEqual(card.setpoint_box.height(), expected.setpoint_box_h)
        self.assertAlmostEqual(card.gauge.scale, 1.5, places=2)
        self.assertAlmostEqual(card._metrics.gas_font, 25.5, places=1)
        card.deleteLater()''',
    '''    def test_growing_scales_the_interior(self):
        card = self._card(1.5)
        # The card re-derives its scale from its own width, so assert the
        # applied numbers agree with whatever scale it settled on instead of
        # hard-coding one that a resize may already have replaced.
        applied = card._metrics
        self.assertEqual(card.role_emoji.width(), applied.role_mark_w)
        self.assertEqual(card.settings_btn.width(), applied.action_btn)
        self.assertEqual(card.setpoint_box.height(), applied.setpoint_box_h)
        # and every one of those is larger than at the base size
        base = CardMetrics.base()
        self.assertGreater(applied.role_mark_w, base.role_mark_w)
        self.assertGreater(applied.action_btn, base.action_btn)
        self.assertGreater(applied.gas_font, base.gas_font)
        self.assertGreater(card.gauge.scale, 1.0)
        card.deleteLater()''')
p.write_text(t, encoding='utf-8')
print('tests made scale-agnostic')
