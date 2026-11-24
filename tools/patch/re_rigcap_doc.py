# -*- coding: utf-8 -*-
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / 'RIG-CAPABILITY.md'
t = p.read_text(encoding='utf-8')
old = '- 存在 `Alicat.Core.Commands.Tare` 及其 `Tare`、`WriteAutoTare`、`WriteReadAutoTare`、`StartTare`、`AbortTare` 实现，对应的设备命令是 **`$$T`**（GP 命令族）。'
new = '- 存在 `Alicat.Core.Commands.Tare` 及其 `Tare`、`WriteAutoTare`、`WriteReadAutoTare`、`StartTare`、`AbortTare` 实现；**流量调零是 `$$V`、压力调零是 `$$P`**（`Flow.cs:56-59`、`Pressure.cs:70-73`），`$$T` 是总量清零（`Totalizer.cs:55-58`）。'
assert old in t
t = t.replace(old, new, 1)
old2 = '''| `$$T` | 调零 / Tare | `Tare` 命令类 + 上文 |
| `$$U` | 切换单位 | `Units` 命令类 |
| `$$V` | （阀门/电压类，未确认） | 仅见字面量 |
| `$$P` | （参数类，未确认） | 仅见字面量 |
| `$$L` | （标签类，未确认） | 仅见字面量 |
| `$$R{0}` / `$$R10` / `$$R76` | **读寄存器/参数** | `ManufactureInfo` 的 `Read*` 方法 |
| `$$W{0}={1}` | **写寄存器/参数** | `Write*` 方法（含 `WriteAutoTare`、`WriteBaudRate`） |'''
new2 = '''| `$$V` | 流量调零 | `Flow.cs:56-59` |
| `$$P` | 压力调零 | `Pressure.cs:70-73` |
| `$$T` | 总量清零（**不是调零**） | `Totalizer.cs:55-58` |
| `$$L` / `$$U` | 屏幕锁 / 解锁 | `Screen.cs:24-31` |
| `$$R{0}` / `$$R10` / `$$R76` | **读寄存器/参数** | `ManufactureInfo` 的 `Read*` 方法 |
| `$$W{0}={1}` | **写寄存器/参数** | `Write*` 方法（含 `WriteAutoTare`、`WriteBaudRate`） |
| `FPS 1 0 0 <组> <单位ID>` | 改默认单位（6v+ 才有） | `Measurement.cs:478-490` |'''
assert old2 in t, 'command table not found'
t = t.replace(old2, new2, 1)
old3 = '- `["Only 6v+ devices can change default units."]` → **改单位需要 6v 以上固件**。A/E 是 GP07（≈7v），B 是 10v23，三台都满足。'
new3 = '- `["Only 6v+ devices can change default units."]` → **改默认单位需要 6v+ 固件（FPS 命令）**；B 是 10v23 满足，A/E 是 GP07（无数字 6v+ 版本），**不满足**，软件应按能力闸门拒绝并退回软件换算。'
assert old3 in t
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('rig capability doc corrected')
