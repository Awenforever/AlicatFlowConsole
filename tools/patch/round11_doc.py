from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 17. 剩余项（2026-11-22 15:05）

- **高度阈值加迟滞**：`HEIGHT_HYSTERESIS = 28`。实测（面板 480 宽）：room -71.7 → 列表；room +23.1（小于 28）→ **仍列表**；room +83.1 → 回网格。不会在临界高度抖动。
- **手动列表视图启动被覆盖**：`showEvent → _restore_layout()` 首次启动无条件 `_set_view_mode("grid")`，把手动保存的列表视图改回网格。已改为仅当非手动选择时回退网格。
- **早期宽度误判**：面板尚未布局时宽度接近 0，宽度规则会把列表改回网格；`_check_panel_view_mode` 现在要求面板宽度 ≥ 200 才做判断。
- 列表视图窄/宽截图：`runtime/list-narrow.png`（480）、`runtime/list-wide.png`（1572，会话 1 真实屏幕渲染）。宽面板下内容左对齐、趋势线占满剩余宽度，未发现裁切。

### 观察（未改）

宽面板列表视图左侧信息块固定、趋势线很长，留白较多；这是列表布局的固有形态，若要更像 macOS Finder 的列布局，需要重排列定义，留待单独一轮。
'''
p.write_text(t, encoding='utf-8')
print('round11 recorded')