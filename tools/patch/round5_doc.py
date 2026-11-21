from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 10. 第五轮（2026-11-22 02:25）

- 缩放清晰度：界面缩放只允许 0.9 / 1.0 / 1.25 / 1.5 / 1.6（自动值就近取），避开 1.33 这类会糊的分数比。1.25 实测截图 `runtime/scale-125.png`。
- 扫描闪窗：对话框先以 `windowOpacity(0)` 映射，`showEvent` 后再置 1 并已带最终几何；修复后真实桌面帧 `runtime/flash/screen-*.png`（会话 1 抓取）。
- 拖动分隔条：`splitterMoved` 期间只改单元格尺寸、不重排网格；松手 220ms 后一次性重排；`set_ui_scale` 仅在变化 >2% 时重刷样式。18 步拖动探针：3/3 卡片始终可见，画面 ink 最低 0.372（无空白帧），帧图 `runtime/split/drag-00/09/18.png`，日志 `runtime/split/drag.log`。
- 迷你表盘：基准线实测几何 gap=1px（mini bottom 136，label top 138），再下移 8px 会与文字重叠；08px 的下移已在 r33/r34 构建里。
'''
p.write_text(t, encoding='utf-8')
print('round5 recorded')