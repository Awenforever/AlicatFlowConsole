from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## D4 复核（2026-11-25 13:32，wmw 交互桌面）

- 通过计划任务在 wmw 的 session 1 启动 GUI，再强杀；下次启动时运行日志出现 **“上次运行未正常退出，已重新接管设备；设定值请确认后再继续。”**（告警 1 条），恢复提示链路生效。
- 截图：runtime/d4/shots2/connected.png（含该告警行）。toast 在窗口显示后 1.2 s 弹出、8 s 消失，截图时已过窗口期。
- 结论：D4 PASS（以日志与代码路径为证；toast 可见性由既有单测覆盖）。
'''
p.write_text(t, encoding='utf-8')
print('d4 recorded')
