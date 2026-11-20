
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_card_scaling.py')
t = p.read_text(encoding='utf-8')
t = t.replace('''            card = DeviceCard(DEVICE, 0, view_mode="grid")
            width = int(round(300 * scale))
            card.resize(width, int(round(222 * scale)))
            card.set_ui_scale(scale)
            self.app.processEvents()''',
'''            card = DeviceCard(DEVICE, 0, view_mode="grid")
            width = int(round(300 * scale))
            card.setFixedSize(width, int(round(222 * scale)))
            card.show()
            card.set_ui_scale(scale)
            for _ in range(4):
                self.app.processEvents()''')
p.write_text(t, encoding='utf-8')
print('overlap test shows the card')
