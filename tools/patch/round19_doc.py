from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 19. 扫描窗与字体审计（2026-11-22 17:20）

- 扫描窗：进度文字、演示徽标、取消/重新扫描按钮合并为**同一行**，进度条在其下方；扫描表 `setShowGrid(False)`（之前改的是设置页的表，改错了对象）；修掉重复定义的 `showEvent`。
- 子窗口红绿灯：对话框只保留**红色关闭点**（黄/绿会对主窗口起作用，已移除）。
- 全局设置新增**应用**按钮：保存但不关窗；“保存”仍是保存并关闭。
- 字体审计：`theme.py` 的玻璃样式与 tooltip 原先把 `Microsoft YaHei UI` 写死，绕过 Inter；已统一为 `Inter → SF Pro → Segoe UI Variable → 雅黑`。等宽字体统一为 `SF Mono → Cascadia Mono → Consolas`，并新增 `mono_family()` 供诊断导出使用。
- 未闭合项：SF Mono / PingFang 在 Windows 上不存在，只能回落到 Cascadia/雅黑；若操作员提供字体文件可再接入。
'''
p.write_text(t, encoding='utf-8')
print('round19 recorded')