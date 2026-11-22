from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 18. 顶部被桌面工具遮住（2026-11-22 16:00）

现象：启动后窗口顶部的自绘标题条被 MyDockFinder 的 macOS 风格菜单条压住（截图里那条 alicatflowconsole 横条）。
根因：`app.main()` 用 `window.showMaximized()`，无边框窗口被 Qt 铺满**整块屏幕**（0,0,2560,1440），而桌面工具把顶部 36px 与底部 74px 声明为不可用区（`availableGeometry` = (0,36,2560,1330)）。
修复：启动改为 `show()` + `maximize_to_work_area()`（用 availableGeometry）；恢复旧几何后再用 `_fit_to_work_area()` 兜底，越界就夹回可用区。
实测（会话 1，真实屏幕）：window = (0,36,2560,1330)，顶部标题条完整可见，截图 `runtime/work-area-top.png`。
顺带修复：`--screenshot-size` 指定尺寸时不再被最大化覆盖。
'''
p.write_text(t, encoding='utf-8')
print('round18 recorded')