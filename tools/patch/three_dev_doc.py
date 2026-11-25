from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## 三设备复测（2026-11-25 13:02-13:14）

He 通讯线重插后：Unit A(He) 出现在 COM3，与 Air(E) 共链；CH4(B) 在 COM4。

| 项 | 结果 |
|---|---|
| probe | **3/3 在线**；B=明文、A/E=刻度 |
| setpoint-check | 三台均回写 0.0000 并读回 verified |
| daemon 10 min | WS 41.2→41.3 MB、private 26.6→26.7 MB、CPU 1.6 s，平稳 |
| 桌面启动 | 1920x1080 下窗口完整可见，底部未被任务栏遮挡（wmw 实测截图） |
| D4 | 桌面自动化启动 GUI 后未自动连上 daemon（显示未连接/尚未扫描设备），弹窗未被触发；需按正常流程连接设备后再验证 |
'''
p.write_text(t, encoding='utf-8')
print('three-device results recorded')
