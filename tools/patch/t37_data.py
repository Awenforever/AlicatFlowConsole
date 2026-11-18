from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
module = root / 'alicat_console' / 'ui' / 'help_dialog.py'
entries = {
  '开始使用': [
    ('怎么连接设备？', '点工具栏「扫描设备」。软件按串口配置逐个 Unit 轮询，读到数据即在线。首次使用前请在「全局设置 → 串口」里确认每个串口组的 COM 号或 VID/PID。'),
    ('只读模式是什么意思？', '只读模式下所有写入命令在传输层被拒绝，卡片上的设定值与单位/气体按钮只会记录成待下发，不会真的发给设备。适合看实验、不适合调设备。'),
    ('界面上的数字多久刷新一次？', '轮询 200 ms 一轮，三台设备约 220 ms 走完，界面约 4–5 Hz 更新。'),
  ],
  '读数与物理量': [
    ('表压和绝压有什么区别？', '绝压是设备直接测到的绝对压力（相对真空）。表压 = 绝压 − 启动时捕获的零点，也就是相对当前环境压力的差值。卡片上显示表压，悬浮提示里给出绝压。'),
    ('零点是怎么来的？', '软件启动、还没通气时连续读 8 秒（约 40 次）取平均，作为这台设备本次运行的表压零点。单次读数会把一次随机噪声固化到整场实验里，所以要平均。'),
    ('体积流量和质量流量为什么不一样？', '体积流量是当前温压下的体积；质量流量是折算到标准状态的值。两者之比就是当时的密度比，卡片上的 m/s 是体积流量除以管径得到的流速。'),
    ('读数边缘的符号位是怎么回事？', '负流量表示气体逆着箭头方向走，属于异常，数字变红、减号单独占位。所有带符号的量都预留了符号位，所以数字不会因为符号出现而左右跳动。'),
    ('工作点 %FS 是什么？', '当前流量占该设备满量程的百分比。低于约 5% 时读数噪声占比明显变大，高于约 95% 时接近饱和，两者都会在卡片上提示。'),
  ],
  '写入与 EEPROM 磨损': [
    ('为什么改单位/改气体/调零会有磨损？', 'EEPROM 靠浮栅存储电荷，每次写要加高压把电子穿过氧化层注入或抽走。氧化层每穿一次就积累一点缺陷，大约 10 万～100 万次后击穿，那个存储单元就写不进去了。所以「改单位 / 改气体 / 调零」这类配置写要节制。'),
    ('改设定值会磨损吗？', '不会。设定值是运行期变量，掉电即失，不写入配置区。设定值可以随便调。'),
    ('改单位之后卡片的数字为什么会变？', '设备换了单位，读数、满量程、设定值上限都会跟着换算，软件会把满量程与来源列倍率一起更新，避免把 500 SCCM 当成 500 SLPM 下发。'),
    ('写入是怎么确认的？', '每次写入都带安全前置检查（量程、上限、抖动、节流时间），写完后读回核对；只有回读一致才更新配置，否则整条命令被拒绝并记入日志。'),
    ('调零有什么限制？', '要求零流量、设定值已归零，同一台设备 10 分钟内只允许一次，并且会写 EEPROM。'),
  ],
  '实验工况表': [
    ('来源列绑定后会发生什么？', '来源列声明了气体就按列覆写设备气体并提示；声明了单位但和设备不同，只在软件里换算，不改设备；两样都没声明就提示你自行确认，避免拿错列做实验。'),
    ('为什么表头已经写了单位还要确认？', '表头是表格里的文本，可能过期。软件只把它当提示，不会因为它悄无声息地改设备。'),
    ('设定值和实测值对不上怎么办？', '先看卡片右上角的工作点与延迟，再看「诊断 → 问题」。多数情况是设备离线、单位不匹配或供气不足，诊断页会直接指出是哪一种。'),
  ],
  '诊断与故障': [
    ('链路自检做什么？', '逐个串口做底层体检：适配器身份、能否打开、被动监听、逐台轮询，并把收到的字节以十六进制记录。结果直接显示在诊断窗口下方。'),
    ('通信原帧是什么？', '串口上真实收发的原始字节，逐行带时间戳并标注端口。排查协议问题时看这里，文件在本次会话目录的 raw_serial.log。'),
    ('端口打不开怎么办？', '先确认没有别的程序（FlowVision 等）占着同一个 COM 口，再确认 USB 线没有掉。诊断页会显示每个串口的适配器 VID/PID 与错误原因。'),
    ('数据卡住不刷新？', '看底部「轮询」计数是否在涨、卡片是否显示离线。设备断电或 USB 掉线时引擎会自动重连，重连期间卡片保持灰色而不是显示旧值。'),
  ],
  '数据与文件': [
    ('日志和配置在哪里？', '程序目录下的 AlicatFlowConsole-data：logs/日期时间/ 每次运行一个会话目录，包含 measurements.csv、events.csv、apply_log.csv、raw_serial.log。'),
    ('怎么反馈一个问题？', '把出问题的那个会话目录整个打包发出来，里面有原始帧、事件与实测数据，足以复现绝大多数问题。'),
    ('气体列表从哪来？', '优先读 FlowVision 的气体表（AlicatStandardGases.json 等），读不到时用内置表。内置表在真机上核对之前会被标记为未核对。'),
  ],
}

lines = []
lines.append('"""In-app help: a searchable Q&A sheet, not a manual."""')
lines.append('from __future__ import annotations')
lines.append('')
lines.append('from PySide6.QtCore import Qt')
lines.append('from PySide6.QtWidgets import (')
lines.append('    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,')
lines.append('    QListWidgetItem, QPushButton, QScrollArea, QVBoxLayout, QWidget,')
lines.append(')')
lines.append('')
lines.append('SECTIONS = [')
for section, items in entries.items():
    lines.append('    (%r, [' % section)
    for question, answer in items:
        lines.append('        (%r, %r),' % (question, answer))
    lines.append('    ]),')
lines.append(']')
lines.append('')
module.parent.mkdir(parents=True, exist_ok=True)
module.write_text(chr(10).join(lines), encoding='utf-8')
print('entries written:', sum(len(v) for v in entries.values()))