from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## H1–H5 实机 residual（2026-11-25 13:46-13:55，wmw）

| 项 | 结果 |
|---|---|
| H1 流量调零 $$V | **PASS**：B/A/E 均返回完整帧，零点变化可读，总量 total 不变 |
| H1 压力调零 $$P | **不支持**：B 返回空/`?`，A/E 0.45 s 超时（GP07 固件无此命令） |
| H2 改气体 | **B PASS**：CH4→N2 回读 N2、恢复 CH4 回读 CH4；A/E 拒绝 `$$W125`（GP07 不支持寄存器写） |
| H4 counts 紧急归零 | **命令路径 PASS**：A/E 按 counts 方言发 0，回读 0；因本来已零，未见动态变化 |
| H5 Modbus tare | **部分**：命令 4 有应答但状态=4（设备拒绝），未完成调零 |

本轮同时修掉两个真实缺陷：PyInstaller 未打包 `alicat_console/data/alicat_gases.json`（导致 exe 里所有气体名都“不在气体表”）；`set_gas` 手拼 `E$$W125=7` 少了 FlowVision 的空格（改为 `build_register_write`）。
'''
p.write_text(t, encoding='utf-8')
print('residual docs updated')
