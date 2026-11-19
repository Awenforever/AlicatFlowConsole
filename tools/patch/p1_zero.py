from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
e = root / 'alicat_console' / 'engine.py'
t = e.read_text(encoding='utf-8')

old = chr(10).join([
    '        if len(window) >= 2 and (now - started >= self.ZERO_WINDOW_S',
    '                                 or len(window) >= 60):',
    '            self._zero_pressure[device_id] = mean',
])
assert old in t, 'finalize anchor'
new = chr(10).join([
    '        if len(window) >= 2 and (now - started >= self.ZERO_WINDOW_S',
    '                                 or len(window) >= 60):',
    '            kpa = mean * 6.894757',
    '            if not (self.AMBIENT_MIN_KPA <= kpa <= self.AMBIENT_MAX_KPA):',
    '                # A rig that is already pressurised or pumped down at',
    '                # start-up would otherwise have that pressure frozen in as',
    '                # "ambient", offsetting every gauge value for the session.',
    '                self._zero_pressure[device_id] = None',
    '                self._log(',
    '                    "WARN",',
    '                    f"{device_id}: 启动读数 {mean:.3f} PSIA（{kpa:.1f} kPa）"',
    '                    f"不在大气压 {self.AMBIENT_MIN_KPA:.0f}–"',
    '                    f"{self.AMBIENT_MAX_KPA:.0f} kPa 范围内，本次不采用为"',
    '                    "零点；表压显示 —。若台架启动时已带压或已抽真空，"',
    '                    "这是预期行为。",',
    '                )',
    '                return None',
    '            self._zero_pressure[device_id] = mean',
])
t = t.replace(old, new, 1)

anchor = '    ZERO_WINDOW_S = 8.0'
assert anchor in t, 'window const anchor'
extra = chr(10).join([
    '    ZERO_WINDOW_S = 8.0',
    '    # Absolute pressure a vented rig can plausibly sit at: sea level to',
    '    # roughly 1500 m, with weather on top.  A reading outside it means the',
    '    # rig is not at ambient and must not become the gauge reference.',
    '    AMBIENT_MIN_KPA = 80.0',
    '    AMBIENT_MAX_KPA = 110.0',
])
t = t.replace(anchor, extra, 1)
e.write_text(t, encoding='utf-8')
print('zero plausibility guard added')