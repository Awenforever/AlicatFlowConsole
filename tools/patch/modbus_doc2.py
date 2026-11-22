from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / 'Modbus-寄存器速查.md'
t = p.read_text(encoding='utf-8')
t = t.replace('- 已实现：`alicat_console/modbus.py`（CRC16、FC03/FC06 组帧与校验、float 双寄存器编解码），`tests/test_modbus.py` 9 项通过（含内存从站往返）。', '- 已实现：`alicat_console/modbus.py`（CRC16、FC03/FC06/FC16 组帧与校验、float 双寄存器编解码），`tests/test_modbus.py` 11 项通过（含内存从站往返、FC16 回显）。')
t += '''

## 命令（Engine 需要的几个）

| 命令 | Command ID | 参数 |
|---|---|---|
| No Operation（分隔重复命令） | 0 | 忽略 |
| Hold Valve(s)（保压/关阀） | 6 | 0=取消保压恢复闭环；1=全部关阀；2=保持当前位置 |
| Query Reading Type（运行时把 Reading 映射到物理量） | 28 | 见手册 p.40（2 压力、5 温度、6 体积流量、7 质量流量…） |

命令下发用 FC16 写：旧式（地址 999=ID、1000=参数）或 10v07+ 新式（1001–1002=ID、1003–1004=参数，4 字节）；然后读状态寄存器确认。
'''
p.write_text(t, encoding='utf-8')
print('doc updated')