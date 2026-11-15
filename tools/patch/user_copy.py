
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")

pairs = [
    # The parsing rule is our problem, not the operator's.
    ('"数据文件", "任何 Excel 都按同一套规则读：识别表头行，下面的行依次是一组工况")',
     '"数据文件", "每台设备从这张表的一列取值")'),
    ('        parse_box.addWidget(QLabel(\n'
     '            "文件请从主窗口工具栏的「打开 Excel」加载或更换；这里只决定每台设备读哪一列。"))',
     '        parse_box.addWidget(QLabel(\n'
     '            "要换文件，请用主窗口工具栏的「打开 Excel」。"))'),
    ('"列映射", "给设备选一列即表示它读这一列；留空则不参与")',
     '"列映射", "选中哪一列，设备就读哪一列；留空表示不读")'),
    # Colour rules and protocol commands are implementation details.
    ('        box.addWidget(QLabel(\n'
     '            "满刻度假定为流量计满量程；实际值在容差内用设备身份色，超出时变暗，只有告警才用红色。"))',
     '        box.addWidget(QLabel("超出容差视为未到位。"))'),
    ('        box.addWidget(QLabel(\n'
     '            "回读容差填“自动”时取 max(0.01, 0.1% 量程)；关阀后下一次应用会自动发 C 取消 hold。"))',
     '        box.addWidget(QLabel(\n'
     '            "回读容差选“自动”时按量程的 0.1% 计算；关阀后再次应用会自动解除保持。"))'),
    ('        box.addWidget(QLabel(\n'
     '            "超过 1.5 GB 记一条告警并把轮询降到 1 Hz；超过 2.5 GB 停止曲线采集。"))',
     '        box.addWidget(QLabel(\n'
     '            "内存偏高时会自动降频轮询，再高则停止曲线采集。"))'),
    ('        box.addWidget(QLabel(\n'
     '            "倍率把列值换算成设备单位：列是 SCCM、设备是 SLPM 时填 0.001，反之填 1000。"))',
     '        box.addWidget(QLabel(\n'
     '            "列值与设备单位不同时，用倍率换算（SCCM→SLPM 填 0.001）。"))'),
]
for old, new in pairs:
    if old not in text:
        print("MISS:", old[:60].replace("\n", " "))
        continue
    text = text.replace(old, new)
p.write_text(text, encoding="utf-8")
print("copy updated")
