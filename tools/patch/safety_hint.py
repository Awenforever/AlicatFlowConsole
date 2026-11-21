
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')
old = '''        box.addWidget(QLabel(
            "回读容差选“自动”时按量程的 0.1% 计算；关阀后再次应用会自动解除保持。"))'''
assert old in t, 'hint'
new = '''        hint = QLabel(
            "“关断/关阀”只作用于设备内部阀门：设定值归零并下发 HC 关阀，"
            "串口保持连接、设备仍在线可读，不会断开设备或断电。\n"
            "回读容差选“自动”时按量程的 0.1% 计算；关阀后再次应用会自动解除保持。")
        hint.setWordWrap(True)
        hint.setObjectName("statusText")
        box.addWidget(hint)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('hint explains what a closed valve means')
