
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')

start = t.index('        hint = QLabel(')
end = t.index('        box.addWidget(hint)', start) + len('        box.addWidget(hint)')
fixed = ('        hint = QLabel(\n'
         '            "“关断/关阀”只作用于设备内部阀门：设定值归零并下发 HC 关阀，"\n'
         '            "串口保持连接、设备仍在线可读，不会断开设备或断电。"\n'
         '            "回读容差选“自动”时按量程的 0.1% 计算；关阀后再次应用会自动解除保持。")\n'
         '        hint.setWordWrap(True)\n'
         '        hint.setObjectName("statusText")\n'
         '        box.addWidget(hint)')
t = t[:start] + fixed + t[end:]
p.write_text(t, encoding='utf-8')
print('hint block repaired')
