from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## H6 传输恢复（2026-11-25 15:22-15:25，wmw，物理拔插 He 线）

单进程 `--link-watch` 记录到完整边沿：

| t (s) | 设备 | 状态 | 证据 |
|---|---|---|---|
| 60.7 | He/A | 掉线 | `应答不完整：收到 47 字节但没有结束符`（失步/残帧，被正确丢弃） |
| 72.5 | He/A | 恢复 | 无需重启进程，无需重开串口 |
| 73.6 → 82.7 | He/A | 再次掉线→恢复 | 接触抖动期间继续自愈 |

**H6 PASS**：打开握手/失步排空/重连均在同一会话内完成，未出现脏帧卡死，也未触发重开串口。

## U4 累计列显隐（2026-11-25）

- 设备与数据源仪表盘的“累计”列改为按可用性显隐：没有任何设备提供累计值时，表头与行单元格都不占宽度。
'''
p.write_text(t, encoding='utf-8')
print('docs updated')
