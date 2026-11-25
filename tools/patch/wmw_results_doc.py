from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## wmw 上电后实机验证（2026-11-25 12:04-12:17）

| 项 | 结果 |
|---|---|
| 扫描 | COM4=Unit B(CH4)、COM3=Unit E(Air)；Unit A(He) 未出现 |
| probe | 2/2 在线；B 方言=明文、E 方言=刻度；8.27 s |
| setpoint-check | B/E 均回写 0.0000 并读回校验通过 |
| Modbus probe | 从站 1 可读，设定/状态寄存器正常 |
| Modbus setpoint | before=0、readback=0、verified=true |
| Modbus Hold | held 状态出现 HLD，cancel 后恢复空状态，ok=true |
| daemon 10 min | WS 40.9→41.1 MB、private 26.1→26.2 MB、CPU 1.4 s，平稳 |
| FlowVision | 2.0.23/2.2.1 均可启动 |

仍缺：Unit A(He) 未上电/未接线；D4 GUI“已恢复”提示未做（需交互桌面目视）。
'''
p.write_text(t, encoding='utf-8')
print('wmw results recorded')
