from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
old = '| R4 | 设定值方言'
i = t.index(old)
j = t.index('\n', i)
t = t[:i] + '| R4 | ~~设定值方言按 Unit ID 硬编码~~ **已实现**：新设备默认 `auto`，连接时用只读 VE 应答探测（10v23→明文，GP07→刻度），结果写入日志与 `dialect_notes`；模拟器补齐同一探测 | 剩余：结果不写盘（每次连接重新探测，代价一次事务）；**真机验证待台架开机** |' + t[j:]
t += '''

## 台架相关 residual（2026-11-22 夜，台架不可达）

台架 `desktop-vilq6f0`（100.97.69.64）状态：Tailscale offline（last seen 3m），ICMP 3×timeout，SSH 22 timeout，`tailscale ping` 无回包 → 视为关机。以下必须在台架开机后做：

| ID | 事项 | 离线已完成的部分 |
|---|---|---|
| D1 | 真串口：扫描 → 连接 → 设定下发 → 断流/断连恢复 | 逻辑与模拟器路径已验证；部署/演练脚本可复用 `tools/drill/daemon_drill.py` |
| D2 | daemon 长跑内存（曾报 2.2 GB） | 有本地内存观测入口；需真机长时间观测 |
| D3 | `io_daemon` 是否默认随窗口启动 | 待操作员决定 |
| D4 | daemon 模式“已恢复”提示 | 有 `test_recovery_notice.py` 覆盖；需真机确认 |
| R5 | 表压零点重连策略（重连后是否重新取零） | 待操作员决定 |
| M1 | Modbus 支持 | 暂停中 |
'''
p.write_text(t, encoding='utf-8')
print('residual updated')