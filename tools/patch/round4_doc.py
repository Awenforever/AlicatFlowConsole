from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 9. 第四轮（2026-11-22 01:20）

- 迷你表盘：基准线卡片往下平移 8px（间距 9px → 1px）；放大时按 `max(1, 9*s-8)` 递增。
- 扫描闪窗：会话 1 内逐 1ms 抓真实桌面（`runtime/flash/screen-*.png`）+ 控件级时间线（`runtime/flash/probe.log`）。
  结论：从 6ms 起唯一存在的窗口就是 `DeviceScanDialog`（1120x620，710,376），此前是原生窗口按平台默认尺寸被映射出来的一帧。
  修复：对话框 `setMinimumSize(1120,620)`，并在 `exec()` 里于原生窗口存在后再次 `resize`。
- 演示模式：切换进行中再次点开关会被丢弃，但按钮已被勾上，导致下一次扫描走真实串口。现在丢弃请求时把按钮复位到真实状态并记日志。
'''
p.write_text(t, encoding='utf-8')
print('round4 recorded')