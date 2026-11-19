from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 1. the pressure pair was never in the scaling path at all
sub('''        self.pressure_label = AdaptiveLabel("—")
        self.pressure_label.setStyleSheet("font-size:9.5px; color:#667085;")''',
    '''        self.pressure_label = AdaptiveLabel("—")
        self._scaled(lambda s: self.pressure_label.setStyleSheet(
            f"font-size:{round(9.5 * s, 1)}px; color:#667085;"))''')
sub('''        self.pressure_sign = QLabel("")
        self.pressure_sign.setFixedWidth(5)
        self.pressure_sign.setStyleSheet(
            "font-size:9.5px; color:#667085;")''',
    '''        self.pressure_sign = QLabel("")
        self.pressure_sign.setFixedWidth(5)
        self._scaled(lambda s: self.pressure_sign.setFixedWidth(
            self._px(5, s)))
        self._scaled(lambda s: self.pressure_sign.setStyleSheet(
            f"font-size:{round(9.5 * s, 1)}px; color:#667085;"))''')

# 2. the card scale must reach the tile ratio (up to 460/300 = 1.53)
sub('        scale = max(0.86, min(1.45, float(scale)))',
    '        scale = max(0.80, min(1.60, float(scale)))')

# 3. the gauge clamp must reach the same ceiling
sub('        scale = max(0.8, min(1.6, float(scale)))',
    '        scale = max(0.8, min(1.60, float(scale)))')

p.write_text(t, encoding='utf-8')
print('pressure pair scaled, clamps aligned to 1.60')