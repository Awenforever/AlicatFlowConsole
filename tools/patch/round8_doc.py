from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 13. 第八轮（2026-11-22 11:40）

- 迷你表盘与满量程文字：标签改为挂在**表盘绘制边缘下方 1px**（实测表盘只画到控件高度的约 0.83，之前按控件底对齐会多出约 10px 空隙）。截图 `runtime/final-main.png`。
- 彩色元数据图标恢复（温度红 / 表压紫 / 流速蓝），并随卡片缩放重绘。
- 扫描表恢复无网格线（`setShowGrid(False)`）。
- 最大化改用 `screen.availableGeometry()`（尊重 MyDockFinder 等外壳声明的工作区）。
- 网格单元宽度上限 `MAX_CELL_W=520`；分隔条拖动结束后重新做一次自动视图判定。
- 缩放比例改为按**目标单元格**计算（原来先改宽度再按旧宽度算，导致内容先变小再变大）。
- 清理了重复的 `_on_splitter_moved` 定义（第二份覆盖了原有的表格冻结逻辑）。

### 仍未完成

- Excel 打开对话框仍是系统对话框，图标不是 macOS 风格（需要自绘 QFileDialog 与图标提供器）。
- “高度塞不下两行就切列表”的规则只做了宽度上限与松手后判定，未按高度算。
- 放大过程中内容单调增的最终视觉验证（已改计算顺序，需拖动录屏确认）。
'''
p.write_text(t, encoding='utf-8')
print('round8 recorded')