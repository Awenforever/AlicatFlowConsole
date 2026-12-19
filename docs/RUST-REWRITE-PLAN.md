# Rust 重构方案：Alicat Manifold Vision

> 状态：草案 v1（2026-12-19）· 待用户批准后进入 P0
> 读者：项目 owner、实施 agent。用途：把当前 Python + PySide6 应用完整重写为纯 Rust 应用的决策与执行基线。
> 已确认口径（用户 2026-12-19）：① 视觉验收 = **肉眼一致**（纯 Rust GUI 栈，允许字体渲染等细节差异，不要求逐像素等于 Qt）；
> ② 范围 = **整个应用**（UI + 引擎/总线/守护进程 + CLI + 安装器）；③ 先出详细方案，用户批准后再动手。

## 1. 目标与非目标

### 1.1 目标

把 Alicat Manifold Vision v0.4.0（HEAD §3138d28§，分支 §refactor/compact-card-2026-12-01§）重写为**纯 Rust** 的 Windows 桌面应用：

1. 运行期不再依赖 Python、PySide6/Qt、pyserial、openpyxl、PyInstaller。
2. 功能等价：串口仪表通信（Alicat ASCII 协议：text 方言 + counts 方言）、只读/写入安全门、扫描发现与建配置、引擎轮询与设定、若干诊断/硬件校验 CLI、守护进程 alicatd、Excel 工况表/数据记录、会话日志、演示模拟器、安装/卸载器。
3. 视觉一致（肉眼口径）：在相同窗口尺寸、相同 DPI 缩放下，所有界面、状态、颜色、字体族/字号、间距、圆角、阴影、悬停/动画与现有 PySide6 渲染看起来一致。
4. 数据兼容：读得懂现有配置和 Excel 模板；生成的配置文件、Excel 文件、会话日志、CLI JSON 仍可被既有流程和脚本消费。

### 1.2 “肉眼一致”的验收定义

- **同布局**：面板分栏比例、元素位置与尺寸、控件排布、滚动/省略行为一致（允许 ±2 px 级重排，不允许结构不同）。
- **同设计语言**：颜色令牌、字体族与字号、字重、圆角、边框、阴影、图标形状、悬停/按下/选中/禁用/离线/告警等状态一致。
- **同动效意图**：出现/收起、悬停高亮、进度、趋势刷新、模态遮罩等有同等反馈；不要求逐帧相同。
- **允许的差异**：字体光栅化/抗锯齿、字形微调导致的文本宽度与换行差异；阴影模糊的细微差别。
- **不允许的差异**：缺页面/缺状态/缺控件；配色或字号错；文字被截断；布局错位；功能不可用。
- 验收以**并排截图审查**为主：在相同场景（静态/交互状态）下，Rust 版截图与 Python 参考版截图（§docs/rust-ref/§，P0 采集）逐屏并排看；用户逐屏签收。

### 1.3 非目标

- 不追求与 Qt 渲染逐像素相同，不复用旧金色图作为 Rust 版的像素断言（可作参考图/并排对照）。
- 不保留 Python 运行时/插件生态；不与旧 Python 版混合运行（同一时间只能有一个应用实例占用串口）。
- 不改业务语义、安全默认值、配置 schema 与对外 CLI 契约（除非用户明确批准）。
- 不在本轮做通气测试（无气瓶；R9 通气组仍待条件）。
- 不做 macOS/Linux 版（当前项目就是 Windows 安装包；Rust 代码尽量跨平台，但验收只在 Windows）。

## 2. 现状盘点（as-of 2026-12-19）

| 项 | 事实 |
|---|---|
| 仓库 | HEAD §3138d28§（分支 §refactor/compact-card-2026-12-01§；origin 默认分支 main 停在更早的 §d5bd824§；remote：§origin§ 与 §backup§ 两个 GitHub 仓库） |
| 代码规模 | §alicat_console/§ 71 个 .py 文件、约 25,349 行；其中 §ui/§ 27 个文件 16,867 行（占 2/3） |
| UI 技术 | PySide6-Essentials 6.9.3，Qt Widgets；大量自绘（QPainter/QSS/内嵌字体/自绘标题栏/阴影/动效），非原生控件拼装 |
| 依赖 | PySide6-Essentials 6.9.3、pyserial 3.5、openpyxl 3.1.5、pyinstaller 6.11.1 |
| 测试 | §tests/§ 89 个 test_*.py（约 5,788 行）；上一次完整运行 431 tests（2026-12-17）；另有 tools/acceptance_check.py 的 static / visual parity / card matrix / interaction stress / benchmarks 等检查 |
| 安装器 | §installer/§ 8 个文件约 1,296 行：setup.exe（egui 之前的 PySide6 自绘向导）、uninstaller.exe（PyInstaller）、机器级安装到 §C:\Program Files\Alicat Manifold Vision§、HKLM 卸载项、公共桌面/开始菜单快捷方式、requireAdministrator 清单；签名由 §tools/sign_build.ps1§ + §signing/§（gitignored）完成 |
| 构建 | §build.ps1§ → PyInstaller onefolder §dist/AlicatFlowConsole§ → §tools/build_installer.py§（uninstaller → payload.zip → setup.exe）→ §tools/sign_build.ps1§（签名顺序：先签 app/uninstaller → 重打 payload+setup → 签 setup） |
| 资源 | §assets/§：theme.qss (14.5 KB)、dialogs.qss、diagnostics.qss、excel_file.qss；Inter 3 个字重与 InvictusSansSC 6 个字重（完整版 10–11 MB/个；§fonts-subset/§ 为构建时子集）；alicat.ico、alicat_mark*.png、check.png |
| 数据样例 | §data/实验工况表.xlsx§、§data/实验工况表_flat.xlsx§；§config.example.json§、§config.flat.example.json§、§config.rig.json§ |
| Rust 工具链 | invictus 上当前**没有** cargo/rustc，也没有 VS Build Tools（需先安装 rustup + MSVC 工具链，见 P0） |

### 2.1 功能面（以 README 章节为基线）

快速开始/不接硬件 · v0.3 UI 结构 · 通用 Excel 与多工作表 · 设备来源列与默认映射 · 卡片手动设定与精度 · 卡片趋势 · 实验计时 · 诊断 · 代码签名 · 硬件连接步骤 · 只读安全测试 · 操作与日志 · 安全行为 · 当前限制 · 文件结构 · 开发 · 依据。

P0 时把 README + docs/使用说明.md + docs/VERIFICATION.md 整理成逐条功能清单（带旧实现文件:行号引用），作为移植核对表。

## 3. 技术选型

### 3.1 结论

**Rust stable（edition 2024，§x86_64-pc-windows-msvc§）+ egui/eframe（纯 Rust 立即模式 GUI，自绘渲染）。**

理由：

1. 现有界面几乎全部是 QPainter 自绘（卡片、趋势、标题栏、按钮、弹窗），egui 的 §epaint§ 画笔模型（圆角矩形、描边、路径/贝塞尔、渐变 Mesh、阴影、图像纹理、自定义绘制闭包）与现有自绘代码最接近，1:1 迁移阻力最小。
2. 纯 Rust 栈，不引入 WebView/JS 运行时，不依赖 Qt/C++ FFI；二进制单一。
3. eframe 支持无边框窗口 + 透明背景 + 自定义标题栏（现有 mac 风格窗口/红点标题栏可原样复刻）、自定义 DPI 缩放、键盘/鼠标/拖拽、剪贴板、IME 文本输入。
4. 自带 §egui_kittest§ 可做无头/快照测试，便于建立 Rust 版截图回归。

### 3.2 候选对比（只记录检索范围与结论，P0 时核对最新版本）

| 方案 | 视觉一致性可达度 | 自绘卡片/趋势迁移成本 | 备注 |
|---|---|---|---|
| **egui/eframe（选定）** | 高（是与现有 QPainter 最接近的 2D 画笔抽象） | 低–中：每个自绘控件写一个 §Widget§，用 §Painter§ 重画 | 默认非原生外观，但本项目本来就是全自绘；文本排版需按现有像素规则对齐 |
| iced | 中（wgpu，Elm 结构） | 高：自定义 Canvas 与精细样式要写更多胶水 | 适合表单类应用，不适合大量精细自绘 |
| Slint | 中–高（Skia/软件渲染，drop-shadow/渐变/圆角 DSL 好） | 中：声明式 DSL 表达动态趋势/自绘卡片较绕；另有许可证考虑（GPLv3/商业） | 商业/许可需确认 |
| Tauri/Dioxus(web) | 中（WebView2 渲染 HTML/CSS） | 中（用 HTML/CSS/SVG 复刻） | 不是“纯 Rust GUI”，引入 WebView 运行时与 IPC 层；与“纯 Rust GUI 栈”口径不符 |

> 检索范围：项目内已有 docs/REFACTOR-2026-12-01.md 与 UI 源码盘点；外部方案对比基于公开常识，P0 时会核对各框架最新稳定版与许可证后再锁定版本（§Cargo.lock§ 提交入库）。

### 3.3 依赖清单（候选，P0 锁定版本）

| 用途 | crate |
|---|---|
| GUI | §eframe§/§egui§（pin 精确版本）；§egui_extras§（表格/图片，如需）；测试 §egui_kittest§（可选） |
| 序列化/配置 | §serde§、§serde_json§ |
| CLI | §clap§（derive） |
| 日志 | §tracing§、§tracing-subscriber§（写 logs/app.log，格式兼容旧习惯即可） |
| 串口 | §serialport§（Windows 下走 Win32 串口 API；P1 在真机 COM3/COM4 只读验证；注意 timeout 语义） |
| Excel | 读：§calamine§；写：§umya-spreadsheet§（保留样式修改）或 §rust_xlsxwriter§（新文件）/ §quick-xml§ 方案；**P2 先做保真度 spike** |
| 文件对话框 | §rfd§（原生 Win32 common dialog） |
| 剪贴板 | §arboard§（或 egui 内建） |
| 图像/图标 | §image§（PNG 解码）；矢量图标用 §epaint§ 路径重画（对应 icons.py） |
| Windows 原生 | §windows§ crate（注册表、Shell Link/COM、任务栏、DWM、ShellExecute 等）；§embed-resource§/§winres§ 嵌 ico + requireAdministrator 清单 |
| 单实例/文件锁 | §fs2§ 或命名互斥体（windows crate） |
| 时间 | §chrono§ 或 §time§ |
| 错误 | §thiserror§ + §anyhow§ |
| 系统信息（页脚内存） | §sysinfo§ 或 Win32 §GlobalMemoryStatusEx§ |

### 3.4 选型风险

- 文本排版：egui 的 §Galley§ 与 Qt 字体度量不同 → 换行/省略可能变；缓解：用与 QSS 相同的字体文件、字号、行高与固定几何常量（card_metrics.py、ui 常量），逐屏并排比对；必要时自写省略/换行测量。
- 阴影/特效：egui 阴影是模糊贴图近似；现有界面本身“不使用重阴影”，影响小。
- 中文输入法：搜索框/备注等可编辑文本需 IME；egui/winit 支持 IME，P4 在真桌面验证中文输入。
- 透明无边框窗在 Windows 上的缩放边缘拖拽需手工实现（egui 提供 §ViewportCommand§ 与命中测试）；作为 P4 风险项先做原型。
- Excel 写库保真度（样式/多表/列宽）需 P2 spike 后定库。

## 4. 目标架构

### 4.1 仓库布局（同一仓库、新分支/worktree）

§§§text
rust/                        # cargo workspace（在 rust-rewrite 分支内新增，不动旧 Python 目录）
  Cargo.toml                  # [workspace] members = core, app, setup
  Cargo.lock                  # 提交，锁定版本
  crates/
    alicat-core/              # 纯逻辑库（无 UI、尽量无 Win32）：
      model/ config/ protocol/ transport/ bus/ discovery/ engine/ worker/
      session/ excel/ simulator/ diagnostics/ gases/ units/ physics/
      stream_buffer/ dwell/ supply/ header_truth/ link/ daemon/ modbus/
    alicat-app/               # bin AlicatFlowConsole.exe
      src/main.rs             # clap CLI 解析 + GUI/CLI 分发（对应旧 app.py）
      src/ui/                 # egui 视图（对应旧 ui/）
    alicat-setup/             # bins: setup.exe / uninstaller.exe（替换旧 installer/）
tools/rust/                   # 新构建/验收脚本（build.ps1、acceptance.ps1、screenshot 采集）
docs/rust-ref/                # P0 采集的 Python 参考截图（按屏幕/状态/DPI 分目录）
docs/RUST-REWRITE-PLAN.md     # 本文件
§§§

分层原则（优雅优先，最少概念）：**一个 lib crate（§alicat-core§）+ 两个 bin crate（§alicat-app§、§alicat-setup§）**。UI 视图模块在 §alicat-app::ui§ 内按职责分文件，不再拆更多 crate；跨模块共享只通过 core 的公开类型/函数和 UI 自己的 §AppState§。

### 4.2 运行时模型（与旧版等价）

§§§text
GUI 线程（eframe 事件循环）
   │ 命令/事件（std mpsc 或 crossbeam-channel）
   ▼
EngineWorker 线程（轮询节奏 200 ms；apply/手动设定/关阀/调零 请求队列）
   │ DaemonEngine（127.0.0.1:8767，长度前缀 JSON 帧；端口号与配置 io_daemon_port 对齐）
   ▼
alicatd 进程（同一 exe 的 --daemon 模式；独立进程持串口，断客户端按 crash_policy 安全停止）
   │ AlicatBus → SerialTransport → serialport（COMx）
   ▼
Alicat 仪表（ASCII 协议：text/counts 方言、tare、气体寄存器、??D*/??M* 等）
§§§

- 保留：§--daemon§ 模式、§--daemon-port§、§--config§、§--read-only§、§--demo§；保留 8766（状态）/8767（引擎 RPC）端口布局与配置字段 §io_daemon/io_daemon_host/io_daemon_port§。
- 变更：daemon RPC 帧格式从 Python pickle 改为长度前缀 JSON（新旧版本不混跑，外部脚本只用 CLI 不直连 RPC；保持“帧前 4 字节大端长度”同类设计即可）。
- 保留安全语义：连接超时/客户端断开的 safe-stop、§crash_policy=zero|keep§、§read_only§ 拒绝写入（ReadOnlyViolation 等价物）、满量程未确认禁止写入/应用、设定值范围与有限性守卫、写后回读校验、链接看门狗与重连。
- 保留最近修复：扫描应用设备身份规则（同 Unit ID + 同气体才视为同一台；占位不串身份；单位变化清空量程并提示确认）；配置指纹变化时重启 daemon；RPC 连接集合跟踪（健康探测连接断开不得误触发 safe-stop）；link_watch 判定（先在线→离线→再在线才算恢复）；daemon 配置保存先落盘再重启。

### 4.3 数据与契约兼容

1. **配置 §config.json§（schema_version 1）**
   - 完整读取/写出旧字段（§ports[]§ 含 id/port/vid/pid/serial_number/description/baud/timeout_ms/retries/protocol；§devices[]§ 含 id/label/gas/port_id/unit_id/unit/role/full_scale/max_setpoint/…/gas_register/setpoint_index/notes；§excel§、§safety§、§ui_*§、§io_daemon*§、§crash_policy§、§ui_scan_confirmed§ 等全部）。
   - Rust 结构体一律 §#[serde(default)]§，并 §#[serde(flatten)] extra: serde_json::Map§ 保留未知字段；写出仍为 UTF-8 无 BOM、缩进 2 空格、末尾换行；先写 §*.tmp§ 再原子替换。
   - 应用数据目录解析顺序保持一致：§ALICAT_FLOW_CONSOLE_HOME§ → exe 旁 §data-path.txt§ 指向目录 → exe 旁 §AlicatFlowConsole-data§ → 系统临时目录；首次运行生成默认占位配置（§default_config§ 同样的占位设备，§ui_scan_confirmed=false§ → 首次必须扫描确认）。
   - 日志/会话目录 §logs/§、§session.running§、§alicat-console.lock§ 语义保留（文件格式不强制向前兼容，字段名尽量一致）。
2. **CLI 契约**：保留 §--gas-catalogue§、§--port-report [--port-report-json]§、§--scan§、§--probe-hardware§、§--residual-check§、§--setpoint-check§、§--link-watch --watch-seconds§、§--link-check§、§--stream-probe§、§--self-test§、§--screenshot§、§--hover-verify§、§--ui-smoke§、§--modbus-*§（见下）、§--config§、§--output§、§--samples§、§--gas-device§、§--gas-name§ 等；JSON 输出字段名/结构与旧版对齐（中心与脚本引用了这些字段，如 §ok / online_devices / devices[].online_samples / events[].at / recovered / finished§ 等）。
   - P0 用旧版收集一份各 CLI 模式 JSON 样例（无需硬件：gas-catalogue/port-report 等；硬件相关的用历史文件）作为对照期望。
3. **Excel**：读取 §实验工况表.xlsx§ 与 §_flat§ 两种布局，识别表头行/数据区/多工作表/列映射；写入测量列、记录位、样式保留策略按旧版 §excel_loader.py§ + tests 移植；P2 spike 用两份样例工作簿做“读→写→再读”保真测试（单元格值、公式保留、样式/列宽）。
4. **安装器契约**：同 §docs/INSTALLER.md§ 最终行为（机器级安装到 §C:\Program Files\Alicat Manifold Vision§、公共桌面+公共开始菜单快捷方式、HKLM §…\Uninstall\AlicatFlowConsole§、卸载保留数据除非 §--remove-data§、静默参数 §--silent --scope --dir --no-shortcuts --no-cert --remove-data --output --dry-side-effects§ 保留）；UI 与 2026-12-16 重排后的向导一致（无标题栏文字、logo 256 帧、§v0.4.0§ 灰色小字、13px 统一字号、实心蓝底白勾、蓝链接样式“更改”、完成后“一切就绪”+ 蓝渐变圆角徽章白色四角星、“立即启动 Alicat Manifold Vision”勾选框 + “完成”）。
5. **签名流程**：保留证书与顺序——签 §AlicatFlowConsole.exe§ 与 §uninstaller.exe§ → 打 payload/安装器 → 签 §setup.exe§；产物签名 §Valid§（CN=Alicat Lab）；不得把 §signing/§ 下文件纳入 git。

## 5. 模块映射（Python → Rust）

### 5.1 核心（§alicat_console/*.py§，约 8,500 行 → §alicat-core§）

| Python 文件（行数） | Rust 模块 | 说明 / 风险 |
|---|---|---|
| models.py (304) | §core::model§ | PortConfig/DeviceConfig/AppConfig/Snapshot 等全部结构体与默认值 |
| config.py (361) | §core::config§ | load/save/migrate/validate/default_config/app_data_dir/data-path.txt |
| protocol.py (444) | §core::protocol§ | 帧构建与解析、LS tail、??D*/??M*、设定值命令/方言、气体 | 高风险：逐字节复刻解析器与容错（resync、噪声、计数方言） |
| transport.py (318) | §core::transport§ | SerialTransport、resolve_port_name、重试、超时、读行、重同步 |
| bus.py (322) | §core::bus§ | AlicatBus：connect/poll_device/set_setpoint/_guard_setpoint/tare/set_gas/read_data_table/read_manufacturer/hold/shut；保留守卫文案语义（错误文本可中文同义） |
| bus_select.py (17)、errors.py (10) | §core::bus§ | 总线选择、错误类型 |
| modbus.py (119)、modbus_bus.py (323) | §core::modbus§ | **P5 低优先级**：R4 决定 Modbus 不启用；保留实现作只读诊断（默认关闭），或经用户同意只保留 CLI 说明。不阻塞主线 |
| discovery.py (275) | §core::discovery§ | 端口扫描 A–Z、DiscoveredDevice、??D* 单位回退（GP07）、ls tail 不用作量程 |
| engine.py (1,025) | §core::engine§ | 核心状态机：poll_all、身份/方言识别、表压零点、告警、apply_condition/manual_setpoint/verify、定时/输入源、crash_policy、单位换算 | 最高风险，测试最密 |
| worker.py (377) | §core::worker§ | EngineWorker 线程 + 队列；daemon/直连分支；断线重试节奏；stop 有界等待 |
| daemon.py (442) | §core::daemon§ | IoDaemon：TCP 控制端口(8766)、RPC(8767)、poll loop、safe_stop、client 监视、stream buffer、_rpc_conns 集合 |
| daemon_boot.py (178) | §core::daemon_boot§ | daemon_reachable(_cached)、_daemon_command、ensure_daemon、stop_daemon、restart_daemon、config_fingerprint |
| daemon_client.py (146) | §core::daemon_client§ | DaemonEngine：RPC 调用、ping 短超时、connect 长超时、snapshot 缓存 |
| excel_loader.py (502)、excel_cols.py (18)、header_truth.py (72) | §core::excel§ | 工作簿加载、表头/列识别、映射、写回（P2 spike） |
| session.py (226)、experiment_stats.py (153)、memory.py (122) | §core::session§ §core::stats§ | 会话 CSV（measurements/events/apply_log/condition_summary/raw_serial/session.json）、统计与内存诊断 |
| simulator.py (281)、demo_profile.py (23) | §core::simulator§ | 演示模式模拟总线与异常注入（§ALICAT_SIM_ANOMALY§ 语义保留） |
| diagnostics.py (244)、portinfo.py (160) | §core::diagnostics§ §core::portinfo§ | 诊断项、修复建议、端口清单 |
| gases.py (88) | §core::gases§ | 127 条气体表（来源“内置气体表（取自 FlowVision 2）”）+ gas_register_for_firmware(46/125) |
| units.py (130)、physics.py (192) | §core::units§ §core::physics§ | 单位换算、压力/流量计算、is_flowing 阈值等 |
| stream_buffer.py (49)、dwell.py (124)、supply.py (96) | §core::stream_buffer§ 等 | 趋势环形缓冲、驻留计时、供气告警 |
| linkcheck.py (217)、linkwatch.py (53)、stream_probe.py (118)、control_port.py (186) | §core::link§ 等 | CLI 链路检查模式（H 类）与流探针、控制端口 |
| taskbar_icon.py (64)、win_anim.py (15)、relaunch.py (15)、thread_guard.py (55) | §platform§（app crate 内） | Win32 任务栏图标、关动画、重启、线程守卫 |
| dev_watch.py (64) | 开发工具（不迁或并入 xtask） | 开发期文件监视，可选 |
| app.py (550) | §alicat-app::main§ | clap 参数（约 39 个）、模式分发、GUI 启动（splash、单实例锁、配置读取、窗口创建） |
| __init__.py / __main__.py | 版本常量 + bin 入口 | §__version__§ 保持 §"0.4.0"§（视觉一致期；见 §13） |

### 5.2 UI（§alicat_console/ui/*.py§，16,867 行 → §alicat-app::ui§）

| Python 文件（行数） | Rust 视图/模块 | 说明 |
|---|---|---|
| theme.py (327)、fonts.py (102)、icons.py (492) | §ui::theme§ §ui::fonts§ §ui::icons§ | QSS→设计令牌（色/圆角/字号/间距）、字体加载、图标→epaint 矢量路径/纹理 |
| titlebar.py (247)、mac_chrome.py (163)、startup_splash.py (123)、components.py (816) | §ui::chrome§ §ui::widgets§ | 无边框窗口、红点标题栏、拖动、启动闪屏、自定义按钮/开关/提示条/胶囊 |
| main_window.py (5,885) | §ui::app§ 拆分：state/actions/toolbar/condition_panel/device_panel/log_panel/status_strip | 应用状态、动作调度、工具栏、工况表区、监控区、日志区、状态栏 |
| device_card.py (2,758)、card_board.py (451)、card_metrics.py (110)、view_state.py (328)、trend.py (377) | §ui::cards§ §ui::trend§ | 列表/网格卡片、全部状态（在线/离线/告警/悬停/选中/流动/量程条/趋势曲线）、拖拽排序、面板宽度驱动的视图模式切换 |
| dialogs.py (1,294)、compact_settings.py (740)、compact_diagnostics.py (570)、compact_device_dialog.py (552)、help_dialog.py (165)、diagnostics_dialog.py (52)、device_dialog.py (13)、file_dialog.py (42)、clean_combo.py (206) | §ui::dialogs§ 等 | 扫描设备对话框、全局设置、诊断、设备设置、帮助、关于、文件选择、下拉组件 |
| log_panel.py (552)、table_delegate.py (305)、sheet_rail.py (128) | §ui::log_panel§ §ui::table§ §ui::sheet_rail§ | 运行日志（过滤芯片/复制/清空）、工况表绘制代理（状态胶囊/身份轨/高亮）、多工作表侧栏 |
| drag_handle.py (43)、deferred.py (25) | §ui::widgets§ / 删除（egui 不需要） | 辅助 |

### 5.3 安装器 / 构建 / 测试

| Python/脚本 | Rust/脚本 | 说明 |
|---|---|---|
| installer/ui.py (356)、chrome.py (117) | §alicat-setup::setup_ui§ | 同一个 egui 向导；最终视觉同 2026-12-16 版 |
| installer/actions.py (293)、paths.py (94)、system.py (225)、__main__.py (95)、uninstall_main.py (66) | §alicat-setup::actions/paths/system/main§ | 解压 payload、快捷方式、注册表、UAC、静默参数、自删除 |
| tools/build_installer.py、build.ps1、AlicatFlowConsole.spec、tools/subset_fonts.py、tools/sign_build.ps1 | §tools/rust/build.ps1§、§tools/rust/sign.ps1§、§xtask§ | cargo build → 布置 dist → 签 app/uninstaller → 打安装器 → 签 setup → zip；字体子集化（fontTools 继续可用或预先提交子集文件） |
| tools/acceptance_check.py、golden_scenes.py、make_golden.py、bench_check.py、verify_trust.py、CLI 各诊断调用 | §tools/rust/acceptance.ps1§ 等 | 新验收入口（见 §9） |
| tests/ 89 个文件（约 5,788 行，~431 tests） | §crates/*/tests§ 或 §#[cfg(test)]§ | 逐模块移植；对纯逻辑测试按“输入→输出”等价迁移，不照搬 Qt 夹具；UI 测试改为快照/交互测试 |

## 6. 视觉一致工程方法

### 6.1 设计令牌集中化

- 从 §assets/theme.qss§（14.5 KB）、§dialogs.qss§、§diagnostics.qss§、§excel_file.qss§ 提取所有颜色、字号（px）、字重、圆角、边框宽度、间距、阴影参数 → §ui::theme§ 中的 Rust 常量/结构体（如 §Colors§、§TypeScale§、§Radius§、§Spacing§），拒绝散落字面量。
- 几何尺寸对照 §ui/card_metrics.py§、§view_state.py§ 与各 paint 代码中的常量；窗口基准 1380×900、最小 1120×700（以 UI设计说明.md 为准，P0 再用源码核对）。
- 字体：Inter（Regular/Medium/SemiBold）用于拉丁/数字；中文按现有回退链（Microsoft YaHei UI 或内嵌 InvictusSansSC）。现有构建用子集字体（§assets/fonts-subset/§：Inter 3×106 KB + InvictusSansSC 3×~5.4 MB）；Rust 版 §include_bytes!§ 打包同样的子集字体，并补足“动态文本”所需字符集（气体名、文件名、错误信息、中文标点）；若子集缺字则改用完整字重（体积增大，需与用户确认）或重新子集化（fontTools 脚本保留）。

### 6.2 画笔原语映射（QPainter → epaint）

| Qt (PySide6) | Rust (egui/epaint) |
|---|---|
| §QPainter.drawRoundedRect / fillRect§ | §Painter::rect_filled / rect_stroke(…, CornerRadius, Stroke)§ |
| §QLinearGradient / QRadialGradient§ | §Mesh§ 顶点着色或多层叠加近似 |
| §QPainterPath§（贝塞尔/圆弧） | 手动展平或 §epaint::PathShape§；图标用固定折线/贝塞尔采样 |
| §QGraphicsDropShadowEffect§ / 手绘阴影 | §epaint::Shadow§ 或按位图模糊近似 |
| §QFont / QFontMetrics.elidedText§ | egui §FontId§ + 自写按像素测量截断（§layout_no_wrap§ 宽度检查） |
| §QTimer / 动画§（hover 过渡、gauge） | §ctx.animate_value_with_time§ / §request_repaint_after§ |
| 拖拽/鼠标/键盘事件 | egui §Response§ 与 §InputState§；无边框窗口拖拽/缩放用 §ViewportCommand§ |
| 系统剪贴板、文件对话框 | §arboard§ / §rfd§ |
| 自绘表格（QStyledItemDelegate） | §egui::ScrollArea§ + 自绘行（或 §egui_extras::TableBuilder§ 自绘单元格） |

### 6.3 屏幕与状态清单（视觉验收清单初稿，P0 补全并编码）

1. 启动闪屏。
2. 主窗口（初始空表/无设备占位；“尚未扫描设备”占位态）。
3. 主窗口-已连接：列表视图（2 台、正常/离线/告警/流动状态）；网格视图；面板宽度临界（<510 / 510–610 / >610 px）自动切换。
4. 设备卡片各状态：在线空闲、流动中（量程条/趋势）、离线、HOLD/告警徽标、悬停、选中、拖拽排序、手动设定弹层/输入错误。
5. 工况表：read-only/已加载多表（sheet rail）、列多横向滚动、当前行高亮、各状态胶囊（待执行/执行中/已应用/已执行/已归零/错误）、设备映射列身份轨。
6. 运行日志面板：过滤芯片、复制/清空、行着色。
7. 底部状态栏：当前工况/源字段/模式/在线数/实验时长/最近应用/首尾差/轮询/内存/安全锁状态与守护进程状态。
8. 工具栏：打开 Excel/重新加载/扫描设备/全局设置/诊断/演示模式/只读模式/帮助/关于 的可用/禁用/激活态。
9. 扫描设备对话框：扫描中/完成（2 台）/空结果/失败/取消、勾选区、型号/固件列。
10. 全局设置（各分区与滚动）、紧凑设备设置、诊断面板、紧凑诊断、帮助、关于。
11. 提示条（成功/信息/警告/错误四个 tone）、模态遮罩。
12. 只读模式、演示模式下的差异（标识、可写控件禁用/隐藏）。
13. 安装器向导：欢迎页（logo/名称/v0.4.0/安装位置+更改/创建快捷方式勾选框/取消+安装）、进度页、完成页（一切就绪+四角星徽章+立即启动勾选框+完成）、卸载器（若为同款）。
14. 高 DPI：至少 100%（基准）与 125% 或 150%（由桌面缩放决定）各截一组关键屏幕。

### 6.4 参考采集与比对流程

1. P0 用 Python 版（§3138d28§ 构建的 dist exe，或工作区）在 invictus 上以 §--demo§/样例配置渲染截图：优先复用 §tools/golden_scenes.py§ / §--screenshot§ 的离屏抓取与真实桌面截图；保存到 §docs/rust-ref/<scene>-<scale>.png§。
2. Rust 版每完成一屏，用 §egui_kittest§ 离屏快照（或真实桌面）输出同场景截图到 §docs/rust-verify/§。
3. 并排图（两图拼接/滑动对照）+ 人工复核：逐屏记 §docs/rust-verify/CHECKLIST.md§（屏/状态/结论/已知差异备注），用户逐屏签收（P4 出口条件）。
4. 自动化辅助（非阻塞）：对并排图跑 SSIM/差异像素比例，仅作趋势监控与回归预警（阈值由 P0 基线确定，例如 >0.97 SSIM 视为“接近”），不作为唯一通过条件。

## 7. 阶段计划

> 工作量粗估为单人熟手的“人日”量级，仅用于排序参考；用户 token 充足，节奏以每阶段出口验收为准。每阶段结束后：代码提交 + 双 remote 推送 + CollabCenter LOG 记录 + PROJECT.md 更新。

| 阶段 | 内容 | 出口条件（都要有可复现证据） | 粗估 |
|---|---|---|---|
| **P0 工具链与基线** | 装 rustup + MSVC Build Tools；建 §rust/§ workspace 骨架；清理/确认 license；采集 Python 参考截图集 §docs/rust-ref/§ 与 CLI 输出样例；把 README/VERIFICATION 整理为功能核对清单 | §cargo --version§ 可用；§cargo test§ 骨架绿；§docs/rust-ref/§ 至少含 14 类屏幕基线；功能清单文件入库 | 2–3 天 |
| **P1 核心基础库** | §alicat-core§：model/config/protocol/transport/bus/discovery/gases/units/physics + simulator；CLI：§--gas-catalogue§、§--port-report§、§--scan§；移植对应单测 | 单测全绿（协议解析/帧噪声/config round-trip/discovery 等）；§--gas-catalogue§ 输出 127 条；§--scan§ 在 ustc-mw 只读返回 A/B（经批准时） | 4–6 天 |
| **P2 引擎 + 会话 + Excel** | engine、worker 核心、dwell/stream_buffer/supply、session/stats、excel 读写（含库 spike）；CLI：§--self-test§、§--probe-hardware§、§--setpoint-check§（写零/回读策略仅授权时）、§--residual-check§、§--stream-probe§、§--link-watch§ | 移植引擎类单测全绿；demo 模拟器跑通；Excel 两份样例读写保真测试通过；无头 CLI 自检绿 | 6–9 天 |
| **P3 守护进程与 IPC** | daemon（JSON RPC）、daemon_boot/client、config_fingerprint 重启、safe_stop、单实例；端口 8766/8767 行为 | daemon 类测试移植 + 新探测容错用例全绿；模拟器下端客户端触发 safe-stop/keep 策略验证；§--daemon§ 可运行 | 3–4 天 |
| **P4 UI 复刻（最大块）** | §alicat-app::ui§：主题/字体/图标→chrome→主窗口骨架→卡片（列表/网格）→趋势→工况表→日志→状态栏→全部对话框→动效→高 DPI；逐屏并排对照 | 第 6.3 节清单 100% 有 Rust 截图；并排对照无结构性/配色/截断缺陷；用户逐屏签收；中文输入/DPI 拖拽等交互检查 | 12–20 天 |
| **P5 CLI 诊断与安装器** | 剩余 CLI 模式（含 §--link-check§、§--hover-verify§、§--screenshot§、§--ui-smoke§，Modbus 按 §13 决议）；§alicat-setup§（setup/uninstaller，视觉同 2026-12-16 版）；签名脚本；静默参数；registry/快捷方式/自删除 | CLI JSON 与旧样例对照一致；构建/签名产物 §Valid§；valentines 真桌面 安装→自检→启动→卸载 全清；可复现 hash 记录 | 5–8 天 |
| **P6 切换与收尾** | 用户整体验收；分支合并/切换默认构建；更新 README/docs/INSTALLER/VERIFICATION、版本号（§13）；归档 Python 参考（tag/branch）；清理旧构建产物；CollabCenter 收口 | 用户批准切换；旧 Python 版可从 tag/分支重现；新构建全量验收通过并留证 | 2–3 天 |

粗略总计约 34–53 人日（不含等待审批与外部条件）。可并行的只有“文档/清单”与“截图采集”，其余按依赖串行（核心 → 引擎 → UI → 安装器）。

## 8. 测试与验收策略

### 8.1 自动化测试

- **协议/解析（P1）**：移植 §tests/test_core.py§、§test_frame_*.py§、§test_discovery*.py§、§test_gas_*.py§、§test_counts_setpoint.py§、§test_capability_table.py§ 等涉及的样例帧与边界（单位解析、噪声重对齐、不完整帧、counts/text 方言）。
- **配置/安全（P1–P2）**：config round-trip（现有 §config*.json§ 全部可读→写→再读相等）、迁移、校验错误、§_guard_setpoint§ 量程/非有限/负数拒绝、ReadOnlyViolation。
- **引擎（P2）**：方言识别、表压零点、告警状态、apply/verify 超时与容差、dwell、供气告警、crash_policy、模拟器异常注入。
- **Excel（P2）**：样例工作簿读取断言（行/列/映射/表头）、写回后重读断言、多表、flat 布局。
- **守护进程（P3）**：移植 §test_daemon*.py§、§test_scan_apply*.py§ 等：hello/ping、safe-stop、silent client、probe tolerance（新）、配置指纹重启（新）、scan apply 同气/异气/单位变化。
- **CLI 回归（P2/P5）**：固定输入 → JSON 字段与旧版对照（§gas-catalogue§、§port-report§ 等无硬件模式 P1 即断言；硬件类用历史输出作 golden，真机复跑由用户授权）。
- **UI 内部**：egui §kittest§ 对关键交互（扫描对话框选择、卡片点击设定弹层、模式切换）做状态断言；截图对照用于视觉。
- **性能基线**：移植 tools/bench_check.py 的 CLI 基准关注项（启动、轮询周期、配置保存、日志追加）但阈值按 Rust 实测重建。

### 8.2 真机测试边界（与既有约定一致）

- **默认只读**（§--read-only§/只读模式）与模拟器优先；任何真实串口写操作（写零、tare、气体、设定值）需用户当窗明确授权。
- **无气瓶，不通气**；通气组（R9）不在本轮。
- ustc-mw 当前实际连接：COM3（Prolific）= Unit A（He，MC-2SLPM-D，SN 66740，GP07R100），COM4（FTDI）= Unit B（CH4，MC-5xx，SN 565229，10v23.0-R24）；配置不一致不阻塞，按实际连接继续（2026-12-17 用户约束）。
- 真机回归优先用已授权的只读探测（§--probe-hardware§/§--scan§/§--link-watch§ 只读观察），不在无人值守时占用串口。
- 安装器测试只在 valentines 桌面会话做，装后必须卸载并清 §C:\ProgramData\AlicatFlowConsole§ 等残留；不碰 ustc-mw 上的旧部署 §C:\AlicatRig\AlicatFlowConsole*§。
- 不得覆盖或删除任何现场配置（§config-ustc-wmw*.json§ 等）；新测试配置用新文件名/新目录。

## 9. Git 与协作中心规范（严格执行）

### 9.1 Git

- **分支/worktree**：Rust 重写使用独立 worktree 与长分支 §rust-rewrite/2026-12§（已建：§..\alicat-flow-console-rust§，起点 §3138d28§）；旧 Python 参考 checkout（§refactor/compact-card-2026-12-01§）保持不动、随时可出参考截图或修紧急 bug。禁止在主干直接开发；禁止 force-push / rebase 已发布历史；不删除旧分支。
- **提交节奏**：每阶段内小步提交，提交信息说明动机；每个阶段完成打带注释 tag（如 §rust-p1-core§，仅推 branch，不自动发版）；合并/切换默认分支必须用户签字（P6）。
- **双 remote**：每次 push 同时推 §origin§ 与 §backup§（§git push origin <branch>§、§git push backup <branch>§），push 前先 §git fetch origin§ 确认不落后；不改写他人提交。
- **不提交**：§signing/§（PFX/密码，gitignored）、§runtime/§、构建产物（§dist-rust/§、target 产物按 .gitignore 处理）、真实生产配置以外的临时文件、任何密钥。提交前 §git status§ 核对。
- **仓库内脏文件**：不改 §origin/main§ 历史；不清理既有历史 worktree（§alicat-base-r2§ 等）——这些是他人/历史对象，需清理时单独申请。
- **构建隔离**：Rust 构建输出写 §rust/target§ 与 §dist-rust/§，不覆盖现有 §dist/§；安装器产物先放 §dist-rust/installer§。
- **回退**：阶段 tag 可回退；P6 之前线上/已交付仍是 Python 0.4.0（§3138d28§ 可重打）；Rust 版不动既有安装路径直到用户验收切换。

### 9.2 协作中心（CollabCenter）

- 身份 §agent-0023§（已登记服役）；每次写入共享区必须签名。
- 写前读 §governance/doc.md§、§governance/project.md§；只通过 §origin/main§ 操作：在 §/home/vive/WorkSpace/.scratch/agent-0023/clone§ 克隆/变基，禁止直接改 canonical §/home/vive/CollabCenter§。
- 每个阶段完成：更新 §projects/apps/alicat-flow-console/PROJECT.md§（§6 当前状态与 Residual§、证据表、变更记录、as-of）并 §bin/append-log.sh§ 追加 LOG（必填字段：执行周期 / 主机身份 / 授权 / 关键证据 / 当前状态 / Residual；建议字段：仓库基线 / 改动 / 修复 / 新增 / 发布推送；用规范字段行 §关键证据：§），提交消息带 §Agent-ID§/§Modified-At§，推 §origin/main§ 并 §bin/check-docs.py§ 校验本项目 errors=0；完成后删除 scratch 目录。
- 阶段计划/决策变化要同步到 PROJECT/LOG（例如用户批准本方案、阶段验收签收、库选型变更）。
- 不改他人项目页面；不改 §origin/main§ 的 INDEX 行之外的中心文件（若需更新根 §INDEX.md§，按规范更新 §last_log§）。

### 9.3 安全与不可逆动作

- 删除/覆盖/移动：仅限白名单根（会话工作区、§$env:USERPROFILE\.dsh§、§$env:TEMP§、NAS scratch）；保护现有部署、配置、签名材料、用户桌面文档；需要动其它路径先征得用户同意。
- 不改生产/NAS 服务、不改 DSH profile/插件、不改系统设置；仅安装本次 Rust 工具链需要用户确认（下载/磁盘/系统级组件）。安装前说明命令与卸载方式。
- 真机/安装器验证遵守 §8.2；任何时刻不中断用户正在使用的应用/桌面进程；桌面自动化只按既有 skill 的 session1-run 规程，结束清任务。

## 10. 风险登记

| # | 风险 | 影响 | 对策 |
|---|---|---|---|
| 1 | egui 文本度量与 Qt 不同 | 15px 级换行/省略差异，逐屏微调费时 | 同字体文件+统一字体尺寸/行高常量；自写测量；并排截图驱动调整；验收口径已放宽到肉眼一致 |
| 2 | 无边框透明窗、拖拽/缩放、DPI 切换在 egui 下行为不同 | 主窗口体验差异 | P4 首周做窗口/标题栏/缩放原型；必要时关透明阴影降级；真桌面 100%/125% 验 |
| 3 | Excel 写库保真度不足 | 写回破坏样式/公式/合并单元格 | P2 spike 用两份样例工作簿做 read→write→read 对照；不足则换 §umya-spreadsheet§ 或 XML 局部修改方案；有旧 openpyxl 行为测试作参照 |
| 4 | 协议/引擎状态机移植遗漏边角 | 仪表离线误判/写入异常 | 先移植旧测试与真实帧样例；每阶段真机只读复核；所有写操作有确认门与回读 |
| 5 | daemon 语义回归（safe-stop 误触发/漏触发） | 实验安全 | 移植并扩展 daemon 测试；模拟器验证；连接探测容错与配置重启专项 |
| 6 | 安装器/签名流程回归（内嵌 exe 未签等旧坑） | 不可安装/未知发布者 | 沿用既有签名顺序脚本化并加自动断言；只在 valentines 桌面验证；装后全清 |
| 7 | 中文字体子集缺字（动态文本） | 豆腐块/截断 | 子集包含现有全部 UI 字符串 + GB2312 常用集，或按需打包完整字重；截图全字符检查 |
| 8 | 无 Rust 工具链/网络受限 | P0 阻塞 | 先确认网络可安装 rustup+MSVC；必要时改用 §x86_64-pc-windows-gnu§（需验证链接器与 COM/资源嵌入）；安装前向用户说明 |
| 9 | 范围蔓延（Modbus、control_port、旧 dev 工具） | 工期 | §13 明确纳入/排除；Modbus 默认不启用，低优先级 |
| 10 | 新旧版本配置/端口互斥 | 同时运行抢占 COM 口 | 文档提示；Rust 版用独立 dist-rust；单实例锁；验收后切换 |

## 11. 开放项与建议默认值（请用户确认或否）

1. **GUI 框架**：默认 egui/eframe（§3.1）；如倾向 Slint/iced 可在 P0 前改选。
2. **版本号**：视觉一致阶段保持界面 §v0.4.0§ 与版本常量 §0.4.0§；P6 切换时是否升 §0.5.0§（界面显示 §v0.5.0§）由用户定。默认先保持。
3. **Modbus**：R4 已定启用关闭；Rust 版默认仅移植为默认关闭的只读诊断/或按用户意见不迁。希望整个应用等价可保留代码但不启用。
4. **旧 Python 代码去留**：不删除；P6 后保留在分支/tag（§rust-rewrite/2026-12§ 起点 §3138d28§ 即完整旧版），active 分支切到切换点；是否把 Python 树移入 §legacy/§ 待 P6 再定。
5. **工具链安装授权**：P0 需在 invictus 安装 rustup + MSVC Build Tools（或 gnu 链接器），会下载数百 MB–数 GB；批准方案后请确认可以安装。
6. **是否需要 macOS/Linux 构建**：当前不做（验收仅 Windows）。

## 12. 立即下一步（P0，等用户说“开始”后执行）

1. 建立 P0 清单与功能对照表（从 README/VERIFICATION/测试名生成）。
2. 询问并安装 Rust 工具链；§rustup default stable-msvc§ 自检 §cargo new§ 能编译空 GUI。
3. 建 §rust/§ workspace 骨架（3 crates）并提交 §rust-rewrite/2026-12§。
4. 采集 Python 参考截图集与 CLI 输出样例到 §docs/rust-ref/§。
5. 更新 CollabCenter PROJECT/LOG（方案已读、P0 开始）。
