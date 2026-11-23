from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
old = '| D1 | 真串口：扫描 → 连接 → 设定下发 → 断流/断连恢复 | 逻辑与模拟器路径已验证；部署/演练脚本可复用 `tools/drill/daemon_drill.py` |'
new = '| D1 | 真串口：扫描 → 连接 → 设定下发 → 断连恢复 | **PASS（2026-11-23 14:03，1/4 设备）**：COM12/Unit B 在线 5/5、延迟 31 ms；同一设定值回写并读回 0.0 校验通过；软件断开重连 3 轮均在线。COM11/COM13 适配器未接，其余 3 台未覆盖 |'
assert old in t
t = t.replace(old, new, 1)
old2 = '| D2 | daemon 长跑内存（曾报 2.2 GB） | 有本地内存观测入口；需真机长时间观测 |'
new2 = '| D2 | daemon 长跑内存（曾报 2.2 GB） | **PASS（10 分钟）**：WS 39.5→39.6 MB、private 24.9→25.8 MB、CPU 0.4 s，无增长尖峰；更长时长与多设备待补 |'
assert old2 in t
t = t.replace(old2, new2, 1)
old3 = '| D4 | daemon 模式“已恢复”提示 | 有 `test_recovery_notice.py` 覆盖；需真机确认 |'
new3 = '| D4 | daemon 模式“已恢复”提示 | 单测覆盖；**需交互桌面会话确认**（台架当前无 GUI 会话） |'
assert old3 in t
t = t.replace(old3, new3, 1)
old4 = '| M1 | Modbus 支持 | **离线实现完成**：协议层 + ModbusBus + 从站扫描 + 设定值/关阀/保压/改单位命令 + 端口协议选择；剩台架只读验证与改气体命令（需设备侧气体编号表） |'
new4 = '| M1 | Modbus 支持 | **PASS（读+写）**：COM12/从站 1/10v23，types=[2,3,4,5,37,9] 与实现一致；读 14.77 PSIA、19.65 °C；FC16 回写设定值 0 并读回校验。剩：改气体命令（需设备侧气体编号表）、多设备/关阀命令 |'
assert old4 in t
t = t.replace(old4, new4, 1)
t += '''

## 台架环境观察（2026-11-23）

- 仅 **COM12**（FTDI，S/N ABBCDSQPA）存在；COM11 与 COM13 适配器未接入 → 4 台中只有 CH4 Unit B 在线。
- R4 自动方言在真机 B（10v23）上识别为“明文”。
- Modbus 从站地址默认 **1**，与 ASCII Unit 字母无关（B 也在 1）。
'''
p.write_text(t, encoding='utf-8')
print('bench results recorded')
