from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
old = '| D1 | 真串口：扫描 → 连接 → 设定下发 → 断连恢复 | **PASS（2026-11-23 14:03，1/4 设备）**：COM12/Unit B 在线 5/5、延迟 31 ms；同一设定值回写并读回 0.0 校验通过；软件断开重连 3 轮均在线。COM11/COM13 适配器未接，其余 3 台未覆盖 |'
new = '| D1 | 真串口：扫描 → 连接 → 设定下发 → 断连恢复 | **PASS（2026-11-23 17:12，3/4 设备）**：B/A/E 全部 5/5 在线（31–47 ms）；三台同一设定值回写并读回 0.0 校验通过（含 GP07 刻度方言）；断开重连后 3 台恢复。C2H4/F 由操作员拔除 |'
assert old in t
t = t.replace(old, new, 1)
old2 = '| D2 | daemon 长跑内存（曾报 2.2 GB） | **PASS（10 分钟）**：WS 39.5→39.6 MB、private 24.9→25.8 MB、CPU 0.4 s，无增长尖峰；更长时长与多设备待补 |'
new2 = '| D2 | daemon 长跑内存（曾报 2.2 GB） | **PASS（3 设备 10 分钟）**：WS 39.4→39.5 MB、private 24.9→25.8 MB、CPU 0.5 s，无尖峰 |'
assert old2 in t
t = t.replace(old2, new2, 1)
old3 = '| M1 | Modbus 支持 | **PASS（读+写）**：COM12/从站 1/10v23，types=[2,3,4,5,37,9] 与实现一致；读 14.77 PSIA、19.65 °C；FC16 回写设定值 0 并读回校验。剩：改气体命令（需设备侧气体编号表）、多设备/关阀命令 |'
new3 = '| M1 | Modbus 支持 | **读 PASS**：从站 1/10v23，types=[2,3,4,5,37,9]；FC16 设定值回写 14:58 曾 PASS，17:40 复测出现“应答超时”；已加读/写各一次重试，**待台架复电后复测**；Hold Valve 命令待复测 |'
assert old3 in t
t = t.replace(old3, new3, 1)
t += '''

## 台架状态（2026-11-23 17:40 之后）

- 台架再次离线（Tailscale last seen 12m），r62（含 Modbus 重试）未部署；复电后先跑：modbus-probe → modbus-setpoint-check → modbus-hold-check。
- R4 自动方言已真机验证：B(10v23)=明文、A/E(GP07)=刻度。
'''
p.write_text(t, encoding='utf-8')
print('doc updated')
