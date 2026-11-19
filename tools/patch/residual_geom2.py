from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = chr(10).join([
    '        self._append_log(',
    '            "INFO",',
    '            f"窗口 {self.width()}x{self.height()} 分栏 {sizes} 面板 "',
    '            + " ".join(panels),',
    '        )',
])
assert old in t, 'geometry log anchor'
new = chr(10).join([
    '        screen = self.screen()',
    '        geometry = screen.geometry() if screen is not None else None',
    '        central = self.centralWidget()',
    '        dpr = self.devicePixelRatioF()',
    '        self._append_log(',
    '            "INFO",',
    '            f"窗口 {self.width()}x{self.height()} @{self.x()},{self.y()} "',
    '            f"DPR{dpr:.2f} 屏幕 {geometry.width() if geometry else 0}x"',
    '            f"{geometry.height() if geometry else 0} 中央 "',
    '            f"{central.width() if central else 0} 分栏 {sizes} 面板 "',
    '            + " ".join(panels),',
    '        )',
])
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('geometry log enriched')