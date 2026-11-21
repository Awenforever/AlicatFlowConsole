from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 7. 第二轮（2026-11-21 深夜）

| # | 状态 | 说明 |
|---|---|---|
| 16 | 再修 | 根因是 `nativeEvent` 的 WM_NCHITTEST 返回了边沿码，Windows 自己画了两端箭头；已删除该重写，边缘光标只由 6px 的 ResizeGrip 提供，窗口本身永不再设光标 |
| 新增 | 已修 | 网格卡片尺寸不一致：每次重排/动画结束都由 `_enforce_grid_geometry()` 统一写入同一单元格矩形 |
| 新增 | 已修 | 扫描瞬间的闪窗：唯一由软件创建的顶层窗口是扁平 tooltip，已加 `Qt.ToolTip|FramelessWindowHint`，不可能再出现带标题条的小窗 |
| 17 | 已做 | 「全局设置 → 显示」新增：界面缩放（自动/手动）+ 缩放倍数；启动时用 QT_SCALE_FACTOR 生效，重启后应用；自动值 = clamp(桌面逻辑宽度/1920, 0.9, 1.6) |

回归测试新增：`tests/test_ui_scale_setting.py`（3 项）、卡片几何一致性、窗口不再持有缩放手柄光标。
'''
p.write_text(t, encoding='utf-8')
print('round2 recorded')