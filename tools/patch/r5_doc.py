from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
i = t.index('| R5 | 表压零点的重连策略')
j = t.index('\n', i)
t = t[:i] + '| R5 | ~~表压零点的重连策略~~ **已确认**：零点=软件启动、设备连接后连续 N 秒读数的平均；重连不重取。实现补上「连续性」：两次样本间隔 > `ZERO_GAP_S`（2 s）时窗口重启，已冻结的零点永不重取 | 语义已定，代码已按此收敛 |' + t[j:]
t = t.replace('| D3 | `io_daemon` 是否默认随窗口启动 | 待操作员决定 |', '| D3 | `io_daemon` 默认随窗口启动 | **决策已定**：台架演练（D1/D2/D4）通过后改默认开启；之前保持关闭 |')
p.write_text(t, encoding='utf-8')
print('R5 and D3 recorded')