from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'Modbus-寄存器速查.md'
t = p.read_text(encoding='utf-8')
old = '- 已实现：`alicat_console/modbus.py`（CRC16、FC03/FC06/FC16 组帧与校验、float 双寄存器编解码），`tests/test_modbus.py` 11 项通过（含内存从站往返、FC16 回显）。'
new = '- 已实现：`alicat_console/modbus.py`（CRC16、FC03/FC06/FC16 组帧与校验、float 编解码，11 项测试）；`alicat_console/modbus_bus.py`（优化读数块轮询、Reading 类型映射、float 设定值、Hold Valve/Tare 命令、固件/序列号读取）；`bus_select.make_bus` 按端口协议选择；设置页串口表新增“协议”列。'
assert old in t
t = t.replace(old, new, 1)
old2 = '- 待做：`ModbusBus`（实现 Engine 需要的 `poll_device/set_setpoint/shut_device/hold_closed/cancel_hold/set_units/read_info`）、配置项（端口协议、从站地址）、真机验证。'
new2 = '- 待做：真机只读验证（台架）；`set_gas` / `set_units` / `scan` 的 Modbus 版本；混合协议总线。'
assert old2 in t
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')

q = ROOT / 'docs' / 'UI-遗留项.md'
s = q.read_text(encoding='utf-8')
old3 = '| M1 | Modbus 支持 | 暂停中 |'
new3 = '| M1 | Modbus 支持 | **离线实现完成**：协议层 + ModbusBus + 端口协议选择 + 11+8 项测试；剩台架只读验证与改气体/改单位命令 |'
assert old3 in s
s = s.replace(old3, new3, 1)
q.write_text(s, encoding='utf-8')
print('docs updated')
