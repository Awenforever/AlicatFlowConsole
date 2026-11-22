from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 20. 最大化状态与桌面工具（2026-11-22 18:50）

上一版用 `show()` + `setGeometry(availableGeometry)`：窗口虽然落在可用区，但**不是原生最大化**，Windows 视其为普通窗口（Win11 圆角、外壳装饰、最大化图标状态都不对，MyDockFinder 还额外画了一条标题栏）。
而原生 `showMaximized()` 在窗口**尚未 show 之前**调用会落到 (0,0)，压住桌面工具菜单条。
修复：先 `show()` 再 `showMaximized()`（原生最大化），标题栏按钮同样用原生最大/还原。
会话 1 实测：`geometry=(0,24,2560,1330)`、`isMaximized=True`（24px 即桌面工具菜单栏高度，窗口在其下方）。
'''
p.write_text(t, encoding='utf-8')
print('round20 recorded')