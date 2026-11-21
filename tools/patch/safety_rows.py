
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')

old = '''        field(0, 0, "失败策略", self.failure_combo)
        field(1, 0, "界面崩溃时", self.crash_combo)
        field(0, 2, "轮询间隔", self.poll_ms)
        field(1, 0, "斜坡时间", self.ramp)
        field(1, 2, "回读容差", self.tolerance)
        field(2, 0, "Shut 时关阀", self.hard_shut)'''
assert old in t, 'field block'
new = '''        field(0, 0, "写入失败时", self.failure_combo)
        field(1, 0, "窗口崩溃/失联时", self.crash_combo)
        field(0, 2, "轮询间隔", self.poll_ms)
        field(2, 0, "斜坡时间", self.ramp)
        field(2, 2, "回读容差", self.tolerance)
        field(3, 0, "Shut 时关阀", self.hard_shut)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('safety rows shifted, labels clarified')
