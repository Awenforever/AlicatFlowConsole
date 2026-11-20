
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_card_scaling.py')
t = p.read_text(encoding='utf-8')
t = t.replace('''    def test_header_never_overlaps_at_any_scale(self):
        for scale in (1.0, 1.3, 1.6, 1.9):
            card = DeviceCard(DEVICE, 0, view_mode="grid")''',
'''    def test_header_never_overlaps_at_any_scale(self):
        from alicat_console.ui.main_window import DeviceCard

        for scale in (1.0, 1.3, 1.6, 1.9):
            card = DeviceCard(DEVICE, 0, view_mode="grid")''')
t = t.replace('''        self.assertEqual(card.role_emoji.width(), 35)
        self.assertEqual(card.settings_btn.width(), 30)
        self.assertEqual(card.setpoint_box.height(), 36)''',
'''        expected = CardMetrics.base().scaled(1.5)
        self.assertEqual(card.role_emoji.width(), expected.role_mark_w)
        self.assertEqual(card.settings_btn.width(), expected.action_btn)
        self.assertEqual(card.setpoint_box.height(), expected.setpoint_box_h)''')
p.write_text(t, encoding='utf-8')
print('tests fixed')
