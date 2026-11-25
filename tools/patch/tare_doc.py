from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## H1/H5 复核（2026-11-25 14:47-14:55，逆向后修正）

- **H5 Modbus 调零 PASS**：FlowVision 的 `SpecialCommand(4,1)` 用 PDU 999 写两个 ushort，然后轮询设备状态寄存器 1201–1202（PDU 1200）的“调零运行中”位。此前我把运行位读成 PDU 1201（偏一），并把通用状态块当成命令结果，才出现“状态 4”。修正后命令完成、回读 ok。
- **H1 压力调零**：对 B/A/E 发 `$$P` 在 450 ms 与 1500 ms 均无应答；FlowVision 自己也是 500 ms 超时（`Pressure.Tare()`），同帧格式的 `$$V` 正常。结论：这三台 MFC 只支持流量调零，压力调零不是本机能力（H1 的验收项“流量零点/总量不变”已全部 PASS）。
- 代码修正：`ModbusBus.tare_device` 改走 old-style 两寄存器命令 + 1200 运行位轮询；ASCII 调零超时提到 1500 ms。
'''
p.write_text(t, encoding='utf-8')
print('docs updated')
