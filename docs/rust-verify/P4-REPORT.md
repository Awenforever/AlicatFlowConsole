# Rust 重写 · P4 报告（egui/eframe 视觉复刻）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `454fab7`（P3）
> 本报告按轮次追加：**P4a（本文件初版）** 已落地；P4b/P4c 见文末“剩余”。

## P4a：主窗口骨架与主界面（空态 / 演示已连接+Excel 选中态）

### 新增（全部在 alicat-app 内，纯 Rust）

| 文件 | 行数 | 内容 |
|---|---|---|
| src/ui/theme.rs | ~100 | 移植 theme.py 令牌：BG #F5F7FA / SURFACE #FFF / INK #182235 / MUTED #64748B / SUBTLE #98A2B3 / LINE #E2E8F0 / CARD_LINE #E9EEF4 / ACCENT #316CF4 及 soft/info/success/warn/error/muted 徽标色、DEVICE_COLORS 8 色；regular/medium/semibold 三个字重族；浅色 Visuals 与控件间距。 |
| src/ui/fonts.rs | ~45 | 内嵌 assets/fonts-subset 的 Inter Regular/Medium/SemiBold 与 InvictusSansSC Regular/Medium/SemiBold（6 个 ttf，与 Python 安装版同一字体）；Proportional/Monospace/“semibold”/“medium” 家族；解码 assets/alicat_mark.png 为 egui 纹理。 |
| src/ui/widgets.rs | ~260 | 36 个自绘矢量图标（表格/刷新/天线/滑杆/脉冲/播放/锁/帮助/信息/搜索/齿轮/眼睛/链接/靶心/复制/垃圾桶/书/盾/网格/列表/下箭头/火焰/叶片/水滴/波纹/仪表/勾/内存/时钟/秒表/闪电/箭头/对勾圆/圆点/警告/X/电源/下载）；设备气体图标（Air=波纹、C2H4=叶片、其余=火焰）；文本测量与省略号截断、pill/圆角帧绘制、设备着色。 |
| src/ui/state.rs | ~230 | UiState：配置/配置标签/demo/read_only；演示模式 SimulatorBus + Engine（日志回调 → 待处理队列 → 带时间戳日志）；connect/disconnect/poll（200 ms 节拍，poll_now 强制轮询）；load_workbook（复用 core::excel::load_workbook_data + 日志/选中行为）；日志级别过滤与计数；设备搜索/状态过滤；实验时钟。 |
| src/ui/main_view.rs | ~800 | 1400×860 主窗口：无边框标题栏（红黄绿圆点可关闭/最小化/最大化；中置 Alicat 标 + “Alicat Manifold Vision” + “v0.4.0”；空白区拖动/双击最大化）；工具栏（打开 Excel / 重新加载 | 扫描设备 / 全局设置 / 诊断 | 演示模式（激活蓝底）/ 只读模式 | 帮助 / 关于，含悬停/禁用态）；左列：实验工况表卡片（头部进度 “n / N” + 4 图标；真实工作簿表格：Sheet 列 + 当前 sheet 的表头列、固定表头、选中行淡蓝底 + 左侧蓝条、块起点浅蓝条、网格线无、横向/纵向滚动条、滚轮滚动、点击选行）；运行日志卡片（全部/工况/信息/告警/错误计数 chip、级别徽标、等宽时间、复制/清空、滚动）；右列：MFC 设备监控卡片（在线汇总 “4/4 在线”/“未连接”、网格按钮、3 个下拉框 + 搜索框、设备卡片列表、底部 5 个操作按钮：上一工况/下一工况/应用（主蓝）/自动步进/全部归零（红描边））；状态条（未加载工况绿色对勾或当前工况 “101.325kPa 稀释剂 N2 3:1 (富甲烷)” + 实验时钟；右侧 当前工况/实验/上次下发/首尾差/轮询/内存 指标与图标）。设备卡片：左侧色条、气体图标、气体名 semibold 19、下拉小箭头、Unit/铭牌 identity（同 Python _nameplate_detail 逻辑）、在线遥测（温度红图标+°C、压力紫图标+kPa，右对齐布局）、离线“离线”/只读“只读”徽标、图标组（滑杆/横线/齿轮/列表/点阵）、实际流量（设备色 semibold 17）/设定流量/单位、刻度 0.02/0.00/-0.02 与彩色流量条（窄卡自动隐藏）、等待数据。窄窗（1120×720）下按钮宽度自适应、卡片不重叠。 |
| src/ui/mod.rs、snapshot_tests.rs | ~130 | 模块导出；离屏 wgpu 快照与状态测试。 |
| src/main.rs | 改 | `mod ui`；`run_gui(demo, read_only, config, excel)` 用 UiState + MainView（1400×860 无边框窗）；`--excel` 启动即加载；eframe 0.38 `App::ui` 签名适配。 |
| Cargo.toml | 改 | 依赖新增 image 0.25（png，解码内置图标）；dev-dep egui_kittest =0.38.1（wgpu + snapshot）用于离屏渲染。 |

### 可运行交互（演示/模拟器路径，真机未触碰）

- 演示模式下真实创建 SimulatorBus+Engine 并 connect → poll_all 每 200 ms，快照/日志真实更新。
- 应用 / 全部归零 / 上一工况 / 下一工况 / 滚动 / 选行 / 日志筛选 / 复制 / 清空 / 只读开关 / 演示开关 均已接线（只读或未连接时按钮禁用；Engine 只读栅格二次拦截）。
- 打开 Excel/重新加载：使用 `--excel` 或配置 Excel 路径（原生文件对话框尚未接入，点击打开时若路径为空会记录一条信息日志）。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole ui::snapshot_tests -- --test-threads=1` → **4 passed**：
  - snapshot_main_empty_demo：1400×860 离屏 wgpu 渲染（egui_kittest 0.38.1，默认 wgpu 软件适配器优先）→ docs/rust-verify/ui/main_empty_demo.png
  - snapshot_main_demo_excel_selected：演示模拟器已连接 4/4 + 加载 data/实验工况表.xlsx（318 条件）→ docs/rust-verify/ui/main_demo_excel_selected.png
  - snapshot_small_window_layout：1120×720 自适应布局 → docs/rust-verify/ui/main_small_1120x720.png
  - demo_state_flow_and_workbook：演示连接 online 4/4、poll_now 后四台均有温度/压力；日志计数 ≥2；加载工作簿 318 条、选中第 1 条 sheet=101.325kPa、source_values 含合并单元格 C 列；只读开关；关闭演示断开连接。
- 渲染方式：egui_kittest `Harness::builder().wgpu().with_size(1400,860).build_ui_state(view.paint)` + `harness.render()`（真实 egui 布局/字体/纹理/着色器管线，非手工拼图）；与 Python 参考 `docs/rust-ref/main_demo_empty.png`、`main_demo_excel_selected.png` 肉眼并排核对。
- 并排核对结论（P4a）：双栏比例（左 747 / 右 609 / 边距 16 / 间隔 12）、卡片圆角 14 与 1px 边线、标题栏/工具栏分组与激活态、工况表列与选中行、日志面板 chips、设备卡片（色条/图标/标题/铭牌/遥测/流量条/数值/刻度）与底部操作条、状态条布局高度一致；中文使用同款 Invictus Sans SC。

### 与参考图的已知差异（P4a）

1. 设备卡片处于“在线”时参考图（main_demo_excel_selected.png）不显示状态徽标（仅离线显示“离线”、只读显示“只读”），本实现已按此实现（首版曾误加“在线”徽标）。
2. 演示配置标签：参考截图使用演示配置的气体铭牌（CH4 · MC-L-500 · 500 SCCM / C2H4 · 21-1-02-0-500-500 · #470593 / N2 · 21-1-00-1-250-250 · #61953 / Air · MFC 2 SLPM）；快照测试以 config.example.json 为底并套用这组演示标签做对照，config.example.json 本身的“CH4 主流量 (500 SCCM)”等标签未改。
3. 模拟器压力为 101.3 kPa（Rust SimulatorBus 初始化值），参考演示图为 0.0 kPa；因此在线卡片显示 “101.3 kPa”，遥测布局改为右对齐以保证不重叠。日志内容/条数（参考 “全部 10”，实测 7–8 条）与时间为运行时真实值。
4. 图标为自绘矢量（36 个），与 Qt 图标库形状接近但非逐像素；标题栏红黄绿圆点可交互（关闭/最小化/最大化）。
5. 表格列宽按首列 Sheet 66 / 序号 54 / 压力 92 / 稀释剂 128 / 其余表头宽+26（≥80）；单元格值把多行文本（如 “N2\n\n\n3:1 (富甲烷)”）折叠为单行显示（与参考 “N2 3:1 (富甲烷)” 一致）。
6. 日志面板最后一行在参考图中完整显示，本实现可见域略多一行（底部半行被裁剪）；表格底部横向滚动条常显与否取决于内容宽度。
7. 状态条右侧指标（当前工况/实验/上次下发/首尾差/轮询/内存）目前为静态/近似值（轮询显示实测耗时毫秒），尚未接 ExperimentStats/SessionLogger/真实进程内存。
8. 真桌面 eframe 窗口未在 invictus 桌面实际弹出验证（避免打扰用户桌面）；以同一 `paint` 代码在 egui_kittest wgpu 离屏渲染为准。`--screenshot/--snapshot/--ui-smoke/--hover-verify` 诊断开关仍返回“计划在 P4”。

### 剩余 P4（后续轮次）

- **P4b 对话框与其余屏**：全局设置 / 设备设置 / 帮助 / 关于 / 扫描对话框 / 诊断 / 文件选择；工作表侧栏（多 sheet 切换）；网格视图（G12）、只读态（G13）、流动中/告警态卡片（G3 后半）、状态条四态（G1）；真实内存采样（memory.rs）；日志面板滚动拖拽与搜索。
- **P4c 窗口接线与验收**：窗口侧 `_prepare_daemon_for_connect`（配置指纹→先落盘→restart_daemon→失败回退直连）；DaemonEngine 作为真实设备后端；SessionLogger/ExperimentStats/SessionLogger 接入；真桌面截图（--screenshot）与参考图并排验收；高 DPI 125%/150%；启动闪屏。
- **P5**：安装器向导三页/卸载器、诊断与 Modbus、剩余 CLI 诊断开关；之后 P6 切换收口。

