# Rust 重写 · P4 报告（egui/eframe 视觉复刻）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `454fab7`（P3）
> 本报告按轮次追加：**P4a**（主窗口）与 **P4b 第一段**（网格/只读态/4 个对话框）已落地；剩余见文末。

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


---

## P4b（第一段）：网格视图、只读/未扫描态、对话框（帮助/设置/设备/关于）

### 新增/改动

| 文件 | 内容 |
|---|---|
| src/ui/dialogs.rs（新增 ~530 行） | Dialog 枚举与尺寸（Help 752×640、About 560×388、Settings 984×807、Device 752×623）；通用对话框边框/红点标题/ghost·primary 按钮/输入框·下拉框/文本换行；**帮助**（6 个专题：开始使用/读数与物理量/写入与 EEPROM 磨损/实验工况表/诊断与故障/数据与文件，可点击切换，每专题问答卡片；开始使用三段问答来自参考图，其余按已有文档整理）；**全局设置**（设备与数据源表 11 列 + 添加/删除设备 + 每行“设置”→ 打开设备对话框；标签页 串口/Excel/安全/显示/运行 可切换；串口页=已配置串口表 + 协议下拉 + 添加/删除串口组 + 系统检测到的串口真实枚举（portinfo::present_ports）+ 刷新/用作选中 COM；其余标签页=当前配置键值只读展示）；**设备设置**（4 台设备标签页可切换；仪表回读 8 格（气体/单位/设定/实际/固件/控制变量/状态/错误，在线时取真实快照值）；身份（显示名称/Unit ID/串口组/实验角色）；数据来源（来源列/比例/偏移/空值策略）；测量（期望气体/单位/满量程/最大设定/管径/应用前校验仪表回读）；取消/应用/保存——保存仅提示配置写回在 P4c 接入）；**关于**（内置 Alicat 标、版本 v0.4.0、纯 Rust 重写说明） |
| src/ui/main_view.rs | ViewMode 切换（Action::ToggleGrid：列表↔网格，右栏比例 0.449↔0.353，头部图标 Grid↔List，demo/连接时蓝色否则灰色）；未扫描占位（非 demo 且未连接：虚线圆角框 + “尚未扫描设备”，无筛选行与操作条）；网格模式筛选行=2 下拉（130 宽）+ 搜索框；网格卡片绘制 paint_device_grid_tile（色条/气体图标/名称/Unit 标识/齿轮·列表·点阵图标/设定行/240° 弧形量程仪表（灰轨+设备色弧+圆点端帽，零值最小可视弧 20%）/大数值 semibold 26/单位/右侧全量程小表盘（弧+指针+轮毂）/底部遥测）；模态对话框叠加（半透明遮罩 + 居中阴影，Esc/红点关闭；dialog_only 模式供参考尺寸快照）；工具栏 全局设置/帮助/关于 打开对应对话框；Device(i) 打开设备对话框 |
| src/ui/state.rs | ViewMode 枚举（按 cfg.ui_view_mode 初始化 grid/list）；toggle_demo 退出日志改“已退出演示模式：演示设备与连接已清理。”；set_read_only 增日志“只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。”/“只读安全模式已关闭：写入控制已恢复。” |
| src/ui/mod.rs | 暴露 dialogs 模块与 Dialog；恢复测试模块声明 |

### 验证

- `cargo test --workspace` → **rc=0，110 passed**（原 100 + 新增 UI 测试 6）；其中 `ui::snapshot_tests` **10 passed**（空态、演示+Excel 选中、网格、只读/退出演示、1120×720、状态流、帮助/设置/设备/关于 4 个对话框）
- 新增参考尺寸离屏 wgpu 快照（docs/rust-verify/ui/）：
  - main_demo_excel_grid.png（1400×860，2×2 网格卡片，对参考 docs/rust-ref/main_demo_excel_grid.png）
  - main_readonly.png（1400×860，只读激活 + 尚未扫描设备虚线占位 + 退出演示/只读开启日志，对参考 main_demo_readonly.png）
  - dialog_help.png（752×640，对参考 dialog_help.png）
  - dialog_settings.png（984×807，对参考 dialog_settings.png；设备行用 config.example.json，串口页列出本机真实串口）
  - dialog_device.png（752×623，对参考 dialog_device.png；设备为 CH4 主流量 (500 SCCM)）
  - dialog_about.png（560×388，无参考图，自拟）
- 并排核对：网格态右栏比例（877/481 → 本实现 0.353）、2 列 167 高卡片、弧形仪表/大数值/全量程小表盘/底部遥测与参考一致；只读态工具栏“只读模式”蓝底激活、“演示模式”恢复普通、虚线占位居中文字一致；设置/帮助/设备对话框的标题红点、标签页下划线、按钮位置与字号层级与参考一致。

### 已知差异与限制（P4b 第一段）

1. 对话框中的输入框/下拉框为**视觉复制**（不可编辑/不展开）；标签页、帮助专题、设备标签页、串口协议等切换是真实交互；字段编辑与配置写回、应用/保存落盘在 P4c 接入。
2. 对话框内“应用/保存”点击后仅写一条信息日志并关闭（未修改配置）；“取消/红点/Esc”关闭对话框。
3. 帮助的 6 个专题中仅“开始使用”三段问答来自参考图；其余专题问答按项目文档内容编写，字句与原版可能不同（不影响视觉结构）。
4. 网格卡片的弧形仪表在零流量时保留 20% 最小可视彩色弧（参考图演示零值同样可见彩色弧段）；全量程小表盘为自绘近似。
5. 设置对话框“系统检测到的串口”列出运行主机真实枚举（本机 COM1/COM3 等），与参考截图的 COM3/COM1/COM4 可能因主机不同而不同；端口描述来自 serialport crate。
6. 关于对话框没有参考截图，按主题风格自拟；标题栏红点/按钮样式与其它对话框一致。
7. 主窗口叠加对话框时遮罩层暂不吞掉底层点击（模态拦截在 P4c 补全）；真桌面窗口仍未弹出验证（离屏渲染为准）。
8. 只读/未扫描占位条件：demo 或 connected 为真时显示设备卡片，否则显示“尚未扫描设备”虚线占位（与参考空态/只读态一致）。

### 剩余 P4（P4c）

- 对话框字段编辑（设置/设备）与配置写回（core::config 保存）、模态点击拦截；
- 扫描对话框/诊断对话框/文件选择对话框/工作表侧栏/提示条；
- 流动中/告警态卡片（G3 后半）、网格多尺寸矩阵（G4 后半）、状态条四态（G1）与真实内存采样（memory.rs）；日志滚动拖拽/搜索；
- 窗口侧 _prepare_daemon_for_connect（配置指纹→先落盘→restart_daemon→失败回退直连）、DaemonEngine 作为真实设备后端、SessionLogger/ExperimentStats 接线、真桌面 --screenshot 并排验收、高 DPI 125%/150%、启动闪屏。

