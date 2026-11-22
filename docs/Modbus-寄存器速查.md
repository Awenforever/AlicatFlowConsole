# Modbus 寄存器速查（Alicat，2026-11-23）

来源：`DOC-MANUAL-MODBUS.pdf` Rev.7（2024-11，`runtime/pdf/modbus.txt` 为提取文本）。
必读规则：**手册的“寄存器编号”= 实际地址 + 1**；报文里用地址。

## 优化读数块（浮点，推荐轮询）

| 读数 | 寄存器编号 | 地址 | 类型 |
|---|---|---|---|
| 设定值（读/写） | 1010–1011 | 1009–1010 | 4 字节 float |
| 报警状态 | 1199 | 1198 | 2 字节 bitfield |
| 气体编号 | 1200 | 1199 | 2 字节 uint |
| 设备状态 | 1201–1202 | 1200–1201 | 4 字节 bitfield |
| Reading 1..20 | 1203–1242 | 1202–1241 | 每项 4 字节 float |

- 无效读数：整数为 -2147483648，浮点为 NaN（`ffffffff`）。
- 一次 FC03 读 1202 起 40 个寄存器即可拿到 20 个读数。

## 整数读数块

- Reading 1 起始 1250–1251；按 10^(-该读数小数寄存器) 缩放。
- 小数寄存器：Reading N 的 decimals = `1411 + 12*(N-1)`。
- 设定值小数寄存器 1651；压力小数寄存器 1675。

## 读数信息块

Reading N 信息起始 `1400 + 12*(N-1)`：
type（+0）、source（+1）、min（+2..3）、max（+4..5）、units（+10）、decimals（+11）。
`type` 对应手册 Appendix A 的统计量（质量流量/压力/温度/体积流量…），可用它把 Reading 编号映射到物理量，而不必按机型硬编码。

## 异常码

1 非法功能码；2 非法寄存器地址；3 非法数据值；4 从站故障；6 从站忙。

## 代码现状

- 已实现：`alicat_console/modbus.py`（CRC16、FC03/FC06 组帧与校验、float 双寄存器编解码），`tests/test_modbus.py` 9 项通过（含内存从站往返）。
- 待做：`ModbusBus`（实现 Engine 需要的 `poll_device/set_setpoint/shut_device/hold_closed/cancel_hold/set_units/read_info`）、配置项（端口协议、从站地址）、真机验证。
- 安全：写设定值与关阀属于真实动作，接入 Engine 前必须先在台架只读验证读数块与 Reading 类型映射。
