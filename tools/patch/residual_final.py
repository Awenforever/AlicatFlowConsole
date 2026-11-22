from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
old = '| R5 | ~~表压零点的重连策略~~ **已确认**：零点=软件启动、设备连接后连续 N 秒读数的平均；重连不重取。实现补上「连续性」：两次样本间隔 > `ZERO_GAP_S`（2 s）时窗口重启，已冻结的零点永不重取 | 语义已定，代码已按此收敛 |'
new = '| R5 | ~~表压零点的重连策略~~ **已确认**：零点=每次建立连接（首次或重连）后连续 N 秒读数的平均；重连即重取。实现：恢复连接时清空旧零点并在生成快照前重新开窗；样本间隔 > `ZERO_GAP_S`（2 s）窗口重启 | 代码与测试已按此收敛 |'
assert old in t
t = t.replace(old, new, 1)
old2 = '- R5 现状：零点窗口从该设备**第一个压力样本**开始计时（不是软件启动时刻），窗口 8 秒或 60 个样本，期间用滑动均值。'
new2 = '- R5 现状：每次连接/重连后从该设备第一个压力样本开始计时，窗口 8 秒或 60 个样本，期间用滑动均值；重连会先清空旧零点。'
assert old2 in t
t = t.replace(old2, new2, 1)
old3 = '| R5 | 表压零点重连策略（重连后是否重新取零） | 待操作员决定 |'
new3 = '| R5 | 表压零点重连策略 | **已决定**：重连算连接，重连后重新取零点；代码与测试已完成 |'
assert old3 in t
t = t.replace(old3, new3, 1)
old4 = '| M1 | Modbus 支持 | **离线实现完成**：协议层 + ModbusBus + 端口协议选择 + 11+8 项测试；剩台架只读验证与改气体/改单位命令 |'
new4 = '| M1 | Modbus 支持 | **离线实现完成**：协议层 + ModbusBus + 从站扫描 + 设定值/关阀/保压/改单位命令 + 端口协议选择；剩台架只读验证与改气体命令（需设备侧气体编号表） |'
assert old4 in t
t = t.replace(old4, new4, 1)
p.write_text(t, encoding='utf-8')
print('residual doc finalised')
