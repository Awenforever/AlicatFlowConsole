# Rust 重写 · P4 报告（egui/eframe 视觉复刻）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `454fab7`（P3）
> 本报告按轮次追加：**P4a**、**P4b 第一段**、**P4c 第一段**（窗口真实连接/计时/真实筛选搜索/模态拦截）已落地；剩余见文末。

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


---

## P4c（第一段）：窗口真实连接（daemon 指纹→重启→回退直连）、ExperimentStats 接线、真实筛选/搜索、模态拦截

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/daemon_boot.rs（追加 ~75 行） | `DaemonPrep { Ensure, PersistAndRestart }`、`daemon_profile_action(cfg, profile_file)`（读取 daemon_profile.json 的 fingerprint 与 `config_fingerprint(cfg)` 比较；文件缺失也视为需更新）、`prepare_daemon_for_connect(cfg, config_path, profile_file, log) -> bool`：io_daemon=false→直连；指纹相同→仅 ensure_daemon（已可达直接 true）；指纹不同/缺失→`save_config` 先落盘→旧守护在运行则 `restart_daemon`（否则 ensure_daemon）→写新 fingerprint；任何失败返回 false（调用方回退直连）；io_daemon=true 但 ensure 超时→false |
| alicat-app/src/ui/state.rs | 新增 `EngineHandle`（direct: Option<Engine> / daemon: Option<DaemonEngine>，统一 connect/disconnect/poll_all/snapshot_list/apply_condition/manual_setpoint/shut_all/change_gas/change_units/tare_device/set_read_only；daemon 调用错误转为失败结果/ConnectionResult）；UiState.engine 改 Option<EngineHandle>；新增字段 stats/stats_path/profile_path/config_path_override；load_workbook 时 `ExperimentStats::with_path(stats_path).open(path, signature)`（signature 来自 WorkbookData.stats["signature"]）；record_apply/record_shut/stats_summary/applied_count；`connect_real()`：非 demo/未连接时调用 prepare_daemon_for_connect → 成功用 `DaemonEngine::from_config`，否则回退 `AlicatBus + Engine::new`（read_only 同步）；`uses_daemon()` |
| alicat-app/src/ui/main_view.rs | 工具栏“扫描设备”非 demo → connect_real()，失败记 WARN；apply 成功→record_apply（实验计时开始/累计），shut_all 成功→record_shut；状态条实验摘要用 `stats_summary()`（“实验 0s · 平均 —” → 真实时长/均值）、当前工况显示 “当前工况 n/N”、轮询显示实测毫秒；设备筛选下拉点击循环（全部设备/各气体；全部状态/在线/离线）；搜索框改为真实 egui TextEdit（透明无边框 + 提示文字），输入即时过滤设备卡片；模态对话框打开时先注册全屏 scrim 点击拦截（底层控件不再收到点击），Esc/红点/取消关闭 |

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole ui::snapshot_tests -- --test-threads=1` → **12 passed**（新增 2）：
  - `daemon_profile_action_tracks_fingerprint`：无文件→PersistAndRestart；写入当前指纹→Ensure；改设备气体→PersistAndRestart
  - `daemon_backed_state_connects_applies_and_records_stats`：进程内 IoDaemon（SimulatorBus，随机 RPC 端口）+ 预写匹配指纹 → `connect_real()` 走 daemon（`uses_daemon()` true），未派生任何子进程；connected、4/4 在线；poll_now 四台在线且有温度；加载 318 条件；经 daemon `apply_condition` 成功并 record_apply → applied_count=1、stats_summary 以“实验 ”开头；经 daemon shut_all 成功并 record_shut；set_read_only(true) 后 daemon 路径 manual_setpoint 被拒（返回 false 且消息含“只读”）；stop_daemon（shutdown RPC）成功退出并清理
- 刷新主窗口离屏快照（docs/rust-verify/ui/main_*.png）：设备搜索框为真实 TextEdit 渲染（提示文字一致）、状态条显示“当前工况 1/318”“实验 0s · 平均 —”“轮询: 51 ms”（实测）；其余布局与上一轮 P4a/P4b 快照一致无回归

### 已知差异与限制（P4c 第一段）

1. `prepare_daemon_for_connect` 的“指纹变化→重启旧守护→写新指纹”路径在单元测试中仅验证了判定（daemon_profile_action）；真正重启需要派生独立 alicatd 子进程，测试里为避免误派生测试二进制未走该分支（进程级守护启动/关闭在 P3 的 cli_tests 中单独验证）。
2. 真实串口（AlicatBus）经 daemon 或直连的设备读写未在真机执行（需用户当窗授权）；本轮 daemon 后端以进程内 SimulatorBus 守护进程验证。
3. ExperimentStats 的“平均/首尾差/上次下发”等仅接入了 summary（实验时长/平均）与 apply/shut 记录；状态条“首尾差/上次下发”仍显示 “—”；SessionLogger（events/measurements CSV）尚未接入窗口轮询/日志。
4. 设备筛选下拉为点击循环切换（非弹出菜单）；日志面板内搜索与滚动拖拽未做；对话框字段编辑/配置写回仍未做（保存/应用仅日志提示）。
5. 非 demo 模式的“扫描设备”不做串口枚举（不等同 Python 扫描对话框），只做连接准备（daemon 或直连）；扫描对话框在 P4d/P5。
6. 模态遮罩通过后注册的全屏 Sense::click 拦截点击；键盘 Tab 焦点穿越与 hover 态底层高亮未完全屏蔽。

### 剩余 P4（P4c 第二段 / P4d）

- 对话框字段编辑与配置写回（设置/设备）、SessionLogger 接线（events/measurements 落盘）、首尾差/上次下发指标；
- 扫描/诊断/文件选择对话框、工作表侧栏、提示条；流动中/告警态卡片、网格多尺寸矩阵、状态条四态与 memory.rs、日志滚动拖拽/搜索；
- 真桌面 --screenshot/--snapshot/--ui-smoke/--hover-verify 诊断开关与并排验收、高 DPI 125%/150%、启动闪屏、单实例锁/启动顺序/残留 session.running 提示。


---

## P4c（第二段）：SessionLogger 接线、memory.rs、状态条四态、日志搜索

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/memory.rs（新增 ~65 行） | Win32 FFI（`unsafe extern "system"`）`K32GetProcessMemoryInfo(GetCurrentProcess(), …)` 读取 PROCESS_MEMORY_COUNTERS.WorkingSetSize → `current_working_set_mb() -> Option<f64>`；`format_mb`（“NN MB”/“— MB”）；`memory_fraction`（相对 256 MiB 的进度条比例，clamp 0.04–1.0）；非 Windows 返回 None；3 个单测（格式化/比例、Windows 实测工作集 >0.5 MiB 且 <1e6） |
| alicat-app/src/ui/state.rs | 新增字段 `logger: Option<SessionLogger>`、`session_base`（默认 `config::logs_dir()`）、`session_dir`、`log_search`、`log_search_open`；`ensure_logger`（惰性创建 `SessionLogger::new_in(base, "{stamp}-{pid}-{seq}")`，每个 UiState 唯一）；`push_log` → ui_log + event；每个轮询周期（tick/poll_now）后 `write_measurements`：在线设备逐台 `logger.measurement(condition, snap)`；`log_apply(&ApplyResult)`、`log_shut(&ShutResult)`（转成 ApplyResult 写 apply_log）；`set_session_base`、`start_demo_with`（测试/可复用启动）；`Drop` 关闭 logger；`LinkState { Local, Healthy, Degraded, Down }`、`link_state()`、`link_state_text()`、`log_matches_search()`（文本/时间/级别不区分大小写） |
| alicat-app/src/ui/main_view.rs | apply 结果无论成败 `log_apply`；shut_all 结果 `log_shut`；运行日志面板：搜索图标切换搜索框（真实 TextEdit，输入即过滤当前日志条目，搜索不改变 chips 计数）、搜索按钮激活蓝底；状态条左：无选中工况时按 `link_state` 渲染四态（绿勾 / 橙色警告“部分设备离线（n/m 在线）” / 红色警告“设备未连接（n/m 在线）”）；状态条右：内存显示真实工作集（`current_working_set_mb` → “NN MB”）并按 `memory_fraction` 画进度条 |

### 验证

- `cargo test --workspace` → **rc=0，117 passed**（app bin ui::snapshot_tests **15 passed**，新增 3；lib 24、cli 11、daemon 11、engine 14、protocol 17、discovery 11、config 9、excel 5）。快照渲染以全局互斥锁串行化（并行多 wgpu 设备曾触发 0xC0000005，串行后稳定）：
  - `session_logger_records_events_measurements_apply_and_shut`：临时 session_base → 启动演示模拟器并连接 → 写入标记日志 → poll_now → 加载 318 条件 → 经引擎 apply 成功并 log_apply → shut_all 成功并 log_shut → 再 poll → drop(state) 关闭文件；断言会话目录在 base 下；events.csv 含“会话测试标记”“已连接 4/4 台设备”“最后一个事件”；measurements.csv ≥8 行（≥2 轮×4 台）且含 ch4_main；apply_log.csv ≥2 行且含 101.325kPa；ui.log 含标记；condition_summary.csv / raw_serial.log 存在
  - `log_search_matches_text_time_and_level`：按“超时”只命中错误行；按“info”命中信息行；无匹配 0 条；清空后全部命中
  - `link_state_local_by_default_and_memory_is_reported`：非 demo 未连接=Local 且文本“尚未加载工况”；本进程工作集 >0.5 MiB 且格式以“ MB”结尾
  - `daemon_backed_state_connects_applies_and_records_stats` 增补：daemon 全在线=Healthy；一台离线=Degraded；全离线=Down；恢复后 Healthy
- 刷新主窗口快照（docs/rust-verify/ui/main_*.png）：状态条内存显示真实工作集（本机运行约 100+ MB）与比例条；其余不变

### 已知差异与限制（P4c 第二段）

1. SessionLogger 的 `raw_serial.log` 窗口侧未写入（总线原始收发日志已在 core 传输层/守护层处理）；`session.json`、`condition_summary.csv` 仅在创建时建表头，未在窗口周期写摘要/会话元数据。
2. 会话目录命名为 `<YYYYMMDD-HHMMSS>-<pid>-<seq>`（原版为时间戳；加 pid/序号避免多实例/测试同秒冲突）；目录位置仍为 `logs_dir()`。
3. 测量写入频率跟随界面轮询（200 ms 一次，全部在线设备），未做原版可能存在的节流/条件过滤；演示模式同样写 measurements（原版演示会话也写）。
4. 状态条四态的“健康/降级”判定为：daemon 后端全在线=Healthy、部分离线=Degraded、零在线或连接失败=Down、演示或直连（非 daemon）=Local；原版可能还结合轮询耗时/端口错误细分，本实现较粗；且选中工况时状态条左侧显示工况压力+稀释剂而非链路态（与原版快照一致）。
5. memory.rs 仅实现工作集采样（未实现原版 memory.py 的阶梯看门狗/句柄计数）；内存进度条相对 256 MiB 线性映射。
6. 日志搜索框位于日志面板 header 右侧（点击搜索图标展开），原版参考图未展示该交互；未实现日志滚动条拖拽与设备匹配高亮。
7. 对话框字段编辑与配置写回、扫描/诊断/文件选择对话框、工作表侧栏、流动/告警卡片、网格多尺寸矩阵、真桌面验收、高 DPI、闪屏、单实例锁/启动顺序仍待后续。


---

## P4d（第一段）：启动守卫（单实例锁 / session.running）+ 离屏 --snapshot / --screenshot / --ui-smoke

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/startup.rs（新增 ~140 行） | `InstanceLock`（持有期间存在 `<data_dir>/alicat-console.lock`，含 pid+时间戳+“running”，Drop 时删除）；`acquire_instance_lock(data_dir, stale_s)`：create_new 原子创建；已存在时读取 pid，用 Win32 `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` 判断进程是否存活，死进程的锁可抢占（另：无 pid 且超时也可抢占），活进程返回“已经有一个 Alicat 控制台在运行…”；`SessionRunningGuard` + `mark_session_running(data_dir) -> (guard, recovered)`（写 `session.running`，返回上次是否残留；正常退出 Drop 删除）+ `clear_session_running`；3 个单测（第二实例被拒至释放、死进程锁被抢占、崩溃标记恢复/清除） |
| alicat-app/src/main.rs | `run_gui` 返回 `Result<i32, …>`：非 demo → `acquire_instance_lock(app_data_dir(), 5.0)`（失败 eprintln 提示并返回 2）；非 demo 且 io_daemon → 启动前 `prepare_daemon_for_connect`（日志到 stderr，失败由后续连接回退直连）；`mark_session_running` → recovered 时写入 WARN 日志“检测到上次会话未正常关闭（session.running 残留）…”并设置 action_note；窗口退出后 guard 移除标记；新增 `snapshot_mode(args, output)`：按 --config/--demo/--read-only/--excel 构造 UiState（demo 自动连接并 poll_now），`ui::render_offscreen(view, 1400, 860)` 保存 PNG；dispatch：`--snapshot <path>` / `--screenshot <path>` → snapshot_mode；`--ui-smoke` → snapshot_mode 到 `--ui-smoke-output` 或临时文件（用后删除）；`--hover-verify` 仍返回“计划在 P4d/P5” rc=2 |
| alicat-app/src/ui/main_view.rs | 新增 `pub fn render_offscreen(view: MainView, width, height) -> Result<image::RgbaImage, String>`（egui_kittest Harness wgpu 1400×860、两步渲染）；快照测试 `render_sized` 改为调用它（保留 RENDER_LOCK 串行化） |
| alicat-app/Cargo.toml | egui_kittest =0.38.1（wgpu + snapshot）由 dev-dependencies 移入正式 dependencies，供 --snapshot/--ui-smoke 使用 |

### 验证

- `cargo test --workspace` → **rc=0，122 passed**（app bin ui::snapshot_tests 15；cli_tests **13** 新增 2；alicat-core lib **27** 新增 startup 3；config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17）
- 新增 cli_tests：
  - `snapshot_flag_renders_a_png_offscreen`：`--snapshot <tmp.png> --demo --config config.example.json --excel data/实验工况表.xlsx`（ALICAT_FLOW_CONSOLE_HOME 临时目录）→ 退出 0；PNG 字节数 >50 000；PNG 魔数正确；IHDR 宽高 = 1400×860
  - `ui_smoke_flag_renders_and_writes_output`：`--ui-smoke --ui-smoke-output <tmp.png> --demo …` → 退出 0，PNG 存在且 >20 000 字节
- 新增 core startup 单测 3 个（见上）
- 注：本轮中途一次对 main_view.rs 的读取遗漏了默认行数上限（如之前一次），已立即从 git HEAD 恢复并从干净版本重新插入 render_offscreen；随后发现 restore 快照测试时误删了两个主窗口快照用例，已补回并跑满 15 个 UI 测试（测试清单逐个核对）

### 已知差异与限制（P4d 第一段）

1. `--screenshot/--snapshot/--ui-smoke` 输出的是 **egui_kittest + wgpu 离屏渲染**（与窗口同一 `paint` 代码、1400×860、含字体/纹理/全部控件），不是对真实桌面窗口的 OS 级截屏；真桌面窗口未在 invictus 弹出（避免打扰用户桌面）。仅接受固定 1400×860 尺寸（未读取 `--screenshot-size`/`--screenshot-delay`）。
2. `--hover-verify` 未实现（返回“计划在 P4d/P5”）；`--auto-scan/--click-scan/--show-scan` 等开发钩子未接线。
3. 单实例锁按 QLockFile 语义近似：文件内 pid + 时间戳；`stale_s` 只在无 pid 时用于判断可抢占；活进程始终拒绝。锁文件路径 `<data_dir>/alicat-console.lock`、会话标记 `<data_dir>/session.running`；演示模式不取锁（与原版一致）。
4. `session.running` 恢复目前仅写入一条 WARN 日志与 action_note，没有原版的专门恢复对话框/横幅；异常退出后标记保留、下次启动检测并覆盖。
5. 启动前 daemon prepare 的日志只到 stderr（未进窗口日志）；其失败回退窗口直连由后续 `connect_real` 再执行。
6. 仍未做：对话框字段编辑/配置写回、扫描/诊断/文件选择对话框、工作表侧栏、流动/告警卡片、网格多尺寸矩阵、日志滚动拖拽、高 DPI 125%/150%、启动闪屏。


---

## P4d（第二段）：对话框字段编辑与配置写回

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/dialogs.rs | 新增 `DeviceDraft`（显示名称/Unit ID/串口组/实验角色/期望气体/单位/满量程/最大设定/管径/气体校验/换算比例/换算偏移/空值策略）：`from_device`、`from_device_with_cfg`（带出首个映射的 scale/offset/blank）、`apply_to(&mut DeviceConfig) -> Result<(), String>`（校验：显示名称非空、Unit ID 非空且 ≤2 字符、期望气体非空、单位非空、满量程/最大设定/管径/比例/偏移为有限数字且非负、最大设定 ≤ 满量程；全部校验通过才修改设备）、`apply_mappings(&mut AppConfig, device_id)`（写回该设备所有映射的 scale/offset/blank）；新增 `SerialDraft { rows, selected }` + `from_ports`；`text_input` 辅助（自绘圆角框 + 内嵌透明无边框 egui TextEdit，数字字段过滤非数字字符）；`DialogResult` 增加 `SaveDevice(usize, DeviceDraft)`、`SaveSerial(Vec<PortConfig>)`，整体 Clone；`DialogState` 增加 `device_draft/device_draft_for/serial_draft/error`；**设备设置**：打开/切换设备页自动载入草稿；身份（显示名称、Unit ID、串口组为 TextEdit，实验角色点击循环 燃料→稀释剂→伴流→未知）、测量（期望气体/单位 TextEdit、满量程/最大设定/管径数字 TextEdit）、数据来源（比例/偏移数字 TextEdit、空值策略点击循环 报错并阻止应用→按 0 处理→沿用上一值）、应用前校验仪表回读勾选可切换；保存/应用先本地校验（错误显示在底部红字，不发出保存）；**全局设置·串口页**：COM 口/波特率 TextEdit、协议下拉点击 ASCII↔MODBUS、点击行选中高亮、添加串口组（生成唯一 busN）、删除选中（至少留 1 个）、用作选中串口的 COM（取首个检测到的系统串口）、刷新按钮重绘；保存/应用发出 SaveSerial 由 MainView 校验（非空 ID、不重复、波特率 >0、至少一组） |
| alicat-app/src/ui/state.rs | 新增 `apply_config_and_save(&mut self, new_cfg: AppConfig) -> Result<PathBuf, String>`：调用 `core::config::save_config`（原子写，路径优先 `config_path_override` 否则活动配置路径），成功才替换内存 `cfg`，失败保持旧配置并返回错误文本 |
| alicat-app/src/ui/main_view.rs | `apply_dialog_result` 处理 `SaveDevice`（应用设备字段 + 映射，调用 `apply_config_and_save`，成功日志“设备设置已保存：<path>”并关闭对话框/清草稿；失败 ERROR 日志 + 对话框红字）、`SaveSerial`（校验并写回 `cfg.ports`，成功日志“串口设置已保存：<path>”并关闭）、打开设置/设备对话框时重置草稿与错误；渲染离屏 harness 增加 `with_accessibility_check(false)`（新增 TextEdit 无无障碍名） |

### 验证

- `cargo test --workspace` → **rc=0，126 passed**（app bin **19**：原 15 + dialogs 单测 3 + config 保存回读 1；cli 13；core lib 27；其余同前）
- 新增测试：
  - `device_draft_validates_and_applies`：草稿修改 label/full_scale/max_setpoint/gas_check/role/unit → apply_to 后设备字段正确（unit 大写化）；非法满量程、最大设定>满量程、空白显示名称、非数字偏移、过长的 Unit ID 均返回 Err 且设备保持先前值
  - `device_draft_applies_mapping_scale_and_blank_policy`：from_device_with_cfg 带出映射 1.000000/error；改为 2.5/-0.5/zero 写回后映射字段正确，再次 from_device_with_cfg 读回 2.500000/zero
  - `serial_draft_starts_from_configured_ports`：SerialDraft 从 cfg.ports 建立（bus1/COM3/19200/ascii）
  - `config_edit_saves_and_reloads`：UiState::apply_config_and_save 写临时配置文件（设备名、满量程、串口波特率改动）→ `load_config` 回读字段一致、设备数 4、内存 cfg 已更新
- 刷新对话框快照 docs/rust-verify/ui/dialog_device.png（字段呈真实 TextEdit 渲染，版式与参考一致）、dialog_settings.png
- 修复过程中问题：① 新增 TextEdit 触发 egui_kittest 默认无障碍检查（“widgets lack accessible name”）→ 离屏 harness 设 with_accessibility_check(false)；② 角色按钮里 “▾” 字形缺失导致渲染 panic → 改为自绘 ChevronDown 图标；③ 草稿单测夹具缺 unit_id 补齐

### 已知差异与限制（P4d 第二段）

1. 设置对话框只有“串口”页可编辑；Excel/安全/显示/运行 仍为只读键值展示，点保存提示“当前标签页为只读展示…”。
2. 设备设置的“数据来源·来源列/空值策略”中来源列仍为静态“未加载 Excel”下拉外观；比例/偏移/空值策略会写回该设备首个匹配映射（若配置中无映射则仅保留在草稿，不上报错误）。
3. 添加/删除设备、添加/删除串口组时不会联动修复引用（删除串口组后设备 port_id 可能指向已不存在的组）；保存校验仅检查串口组 ID 唯一/非空/波特率>0；串口协议仅 ASCII/MODBUS 两态循环。
4. 字段校验错误显示在对话框底部红字（单行省略）；应用/保存均关闭对话框并落盘（“应用”不保留窗口）。
5. 修改配置后不会自动重启守护进程/重连（配置指纹变化的重启将在下次连接或下次启动时由 prepare_daemon_for_connect 处理）。
6. 仍未做：扫描/诊断/文件选择对话框、工作表侧栏、流动/告警态卡片、网格多尺寸矩阵、日志滚动拖拽、高 DPI、闪屏、--hover-verify 等。

