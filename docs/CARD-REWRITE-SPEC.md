# DeviceCard 紧凑重写规格（2026-12-01）

> 读者：后续实现者 / refactor agent。用途：在保留现有 UI 与交互前提下，把 1,771 行的 DeviceCard 替换为紧凑实现。
> 当前分支：`refactor/compact-card-2026-12-01`；旧实现保留为回退，未删除。

## 视觉基准

`tools/card_gallery.py` 生成：

- list：`artifacts/cards/list-<device>.png`，逻辑尺寸 599×116（150% 抓图 899×174）
- grid：`artifacts/cards/grid-<device>.png`，逻辑尺寸 223×165（150% 抓图 335×248）
- manifest：`artifacts/cards/manifest.json`

## 必须保留的公开 API（MainWindow 使用）

- 数据/状态：`device`、`port_label`、`mapping`、`update_snapshot`、`set_mapping`、`set_trend`、`set_unit`、`set_connecting`
- 交互状态：`set_drag_active`、`set_manual_enabled`、`set_source_pick`、`set_grid_height`、`set_ui_scale`
- 信号：`configure_requested`、`gas_change_requested`、`source_change_requested`、`source_pick_requested`、`unbind_requested`、`source_drag_started/moved/finished`、`unit_change_requested`、`manual_setpoint_requested`、`manual_editing_changed`
- 子控件：`drag_handle`、`setpoint_box`（MainWindow 会直接访问）
- 尺寸：list 116、grid 165/219 逻辑高度；宽度随 board 拉伸。

## 设计约束

- 卡片背景、左色条、圆角、hover/pulse 外框、告警条、来源/设置/气体按钮位置必须保持；
- list 与 grid 的既有相对布局、字号层级、颜色 token 不变；
- 告警条出现不得改变卡片高度；grid 仪表/迷你仪表与判定点保留；
- 拖动、来源列拖拽、气体菜单、设定值编辑、单位菜单、右键菜单行为不变。

## 实现策略

1. 用一个 `QWidget` 的 `paintEvent` 绘制静态背景、圆角、左色条、文字/读数/迷你仪表；
2. 保留少量交互子控件（gas/source/settings/drag/setpoint/trend），不把所有内容拆成独立 QLabel；
3. 用集中 hit-test 处理 source/settings/gas 等点击，信号与旧 API 对齐；
4. 目标代码量 < 800 行（旧 1,771 行），并用 golden + 现有卡片测试验收；
5. 只有新实现通过截图/测试后才删除旧实现；删除留到目标完成后统一清理。
