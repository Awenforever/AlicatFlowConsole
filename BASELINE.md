# Alicat Flow Console UI 重构基线

## 基线 v0.3.0（当前，2026-11-17）

- 基线名称：`baseline-v0.3.0-ui`
- 冻结日期：2026-11-17
- 当前版本：0.3.0
- 角色：UI 打磨完成、可进入「真实设备连接」阶段的功能基线。本文件下方列出的行为契约全部有效。

### 交付物

- 源码基线：Git 标签 `baseline-v0.3.0-ui`
- 可运行包：`dist/AlicatFlowConsole-v0.3.0-win64.zip`
- ZIP SHA-256：`72D0E7CB31AD6990FC3C3AE4493A0F19BD8F0B20FD82368DAE8C959E63777BD7`
- ZIP 大小：39,321,160 bytes
- exe SHA-256：`2F7B231BB249C02DACA8574D30234445C7722F0FB7537A8FC612173E1BDAD392`
- exe 签名：本机测试 CA，`Get-AuthenticodeSignature = Valid`
- 测试：`python -m unittest discover -s tests -q` → 155 tests OK
- 部署验证：VM `win11-test` 内 exe-sha 一致，`--self-test` 退出码 0

### 相对 v0.2.0 的界面变更（第 1–9 项问题单）

- 布局：三个平级板块（实验工况表 / 运行日志 / MFC 设备监控）；运行日志不再嵌套在工况表卡片内。
- 下拉框：全部为 FlatCombo，圆角无白角/黑角、无阴影，开→关→开切换正确，首次展开即完整高度。
- 卡片：列表卡片高度固定 116 px，告警占用预留带（18 px），出现告警不改变卡片高度；网格卡片随尺寸等比缩放（0.90–1.18），宽面板自动 3 列。
- 读数：实际值 <1 显示 3 位小数、1–10 两位、≥10 一位；单位（读数/设定/满量程/表盘）全卡同源。
- 告警文案：网格只显示「流量偏差 X%（超出 ±T%）」，供气异常句子只进 tooltip；列表显示偏差 + 供气句子。供气异常时两个视图都带偏差统计。
- 状态栏：字体统一 Microsoft YaHei UI 11 px，图标-文字间距 8 px，右侧无底色、每项带彩色图标、`|` 分隔，内存为 QLabel 实现（与相邻项同字体）。
- 图标语义：只读=挂锁、首尾差=区间双向箭头、健康=对勾/警告三角/叉号圆随状态变化。
- 扫描设备窗口：无「只读扫描」徽标与措辞，仅演示模式显示徽标。

### 进入真实设备阶段前须保留的契约（已有实现，改动不得破坏）

- 只读模式在**传输层**拦截非白名单命令（`transport.is_read_only_command`），不只是 UI 禁用。
- 所有写入先过 `Engine.preflight()`；失败即中止，不写任何设备。
- 设定值按设备精度 half-up 取整后再写入，并回读校验；失败按 `safety.on_failure` 处置。
- `safety.ramp_seconds > 0` 时按 0.1 s 步长线性爬坡，不是一次性跳到目标。
- 安全归零锁（safe_latch）：归零后未重新确认前禁止再次应用。
- 工作线程串行执行写/轮询（PriorityQueue），应用与归零优先于轮询，避免多串口并发冲突。
- 关闭窗口前确认是否归零；应用中禁止关闭。
- 双路日志：`ui.log` 与 `apply_log.csv`；会话日志可复盘。

## 历史基线 v0.2.0（2026-11-04）

- 基线名称：`baseline-v0.2.0-ui`
- 冻结日期：2026-11-04
- 当前版本：0.2.0
- 角色：这是进入下一轮 UI 重构前的功能基线；后续 UI 可以重做，但本文件列出的行为契约不能丢失。

### 交付物

- 源码基线：Git 标签 `baseline-v0.2.0-ui`（本文件所在的提交）
- 可运行包：`dist/AlicatFlowConsole-v0.2.0-win64.zip`
- 基线副本：`baseline/AlicatFlowConsole-v0.2.0-win64.zip`
- ZIP SHA-256：`926C64ED107AD5924EEA2DB394B9E96C7372AFCA1F1CDC3D44470185C8EE5D7A`
- ZIP 大小：39,057,983 bytes
- exe 签名：本机测试 CA，`Get-AuthenticodeSignature = Valid`，DigiCert 时间戳存在
- 注意：本机测试签名不等于公开信任；SmartScreen 首次启动仍可能提示。

## 视觉基线

重构前的关键截图已复制到 `baseline/screens/`：

- `list.png`：列表卡片、来源按钮位置、无“实际”、Qv 无单位；
- `grid.png`：网格卡片与紧凑来源按钮；
- `manual-focus.png`：手动设定焦点态与状态栏提示；
- `table-align.png`：工况表头/单元格色条对齐放大图。

## 不可丢失的功能内核

### 数据与工况
- 读取 `data/实验工况表.xlsx`：318 条工况、6 个 sheet、blocked 布局。
- 支持 flat / blocked 布局，支持源表头、序号、压力、配比、空值。
- 设备到 Excel 列的映射、倍率、偏移、空值策略、来源列切换。
- 工况切换（上一/下一）、当前行、已做/已生效/已归零状态、进度 1/318。
- 工况应用：每台设备目标换算、满量程检查、应用耗时、首尾差、apply_log.csv。
- Excel 重新加载、配置持久化、演示模式、只读模式。

### 设备与协议
- Alicat ASCII 帧解析：压力、温度、体积流量、质量流量、设定值、气体、状态。
- 串口扫描 A–Z、自动识别气体/P/T/流量/固件/控制变量/型号；
- 首次使用扫描，后续启动自动连接；离线自动退避重试并输出诊断日志。
- Unit/COM 映射、多设备、配置增删、卡片顺序持久化。
- 只读命令白名单；禁止任意设备设置写入。
- 写操作只允许应用设定值和全部归零（SHUT）；所有写入前做预检。
- 安全归零锁：归零后未重新确认前禁止再次应用；手动设定同样受锁限制。
- 设备精度从 raw setpoint 字段推断；扫描框显示精度；无法推断时保留配置值。
- 所有目标值按设备精度进行 half-up 四舍五入后再检查上限和写入。
- 手动设定：单卡输入、✓/Enter 确认、Esc 取消、回读校验、失败原因日志。

### 运行与诊断
- 工作线程串行调度，避免多串口并发冲突；应用/归零优先于轮询。
- 诊断页：设备状态、P/T/Qv、偏差、延迟、重试、固件、串口枚举、通信原帧、配置、健康检查、复制报告、打开日志目录。
- 供气衰减/气体不一致/状态码/离线等异常检测。
- 日志双路：ui.log 与 apply_log.csv。
- 打包：PyInstaller one-folder portable ZIP；数据与文档随包。

## 当前 UI 行为（视觉可重构，交互逻辑不能凭空删除）

- 主窗口无连接/断开按钮；首次扫描确认后自动连接。
- 顶部工况摘要条已移除；工况名/压力/进度/应用状态/连接/轮询在底部状态栏。
- 上一/下一/应用/全部归零嵌在右侧设备面板底部，不占独立整行。
- 设备卡片列表/网格两种视图；卡片固定高度（列表 136 / 网格 198）。
- 卡片状态只用彩色圆点，不写“在线”文字；无动态高度。
- 卡片趋势：实际流量（设备色）+ 温度（灰蓝），约 5 分钟，无坐标轴。
- 卡片顶部：六点拖动柄 + 三竖线来源列按钮（16×16，悬停/按下/选中反馈）。
- 卡片来源列选择：点按钮后点左侧表头；卡片不重复写来源列。
- 拖动：浮动卡片跟随光标；其他卡片 145ms OutCubic 让位；列表仅上下，网格上下左右；松手按趋势落到最近语义位置。
- 卡片设定值可编辑：✓/Enter 确认，Esc 取消；输入框聚焦时卡片/输入框蓝框、状态栏提示，左侧工况表 W/S/↑/↓/Enter 快捷键暂停。
- 焦点在工况表时，Enter 应用当前工况；表格有蓝色焦点边框。
- 卡片不显示“实际”标签；数值直接显示。
- Qv 只显示数值，不借用设定值的 SCCM/SLPM 单位（协议不单独回报 Qv 单位）。
- 工况表表头设备色条与单元格色条均 4px，底色 tint 0.88；列几何一致。
- 快捷键：W/↑ 上一工况，S/↓ 下一工况，Enter 应用，F12 归零；按钮不标快捷键。
- 只读模式禁用应用/归零/手动设定；只切换预览。

## 代码边界

UI 重构应优先改 `alicat_console/ui/`，不要在没有回归测试的情况下改下面这些内核契约：

- `alicat_console/protocol.py`：帧解析、只读白名单、精度/舍入、命令构造。
- `alicat_console/engine.py`：连接状态、应用预检、写值、回读、安全锁、手动设定。
- `alicat_console/worker.py`：优先级队列、线程边界、信号。
- `alicat_console/bus.py` / `simulator.py` / `transport.py`：串口/模拟传输。
- `alicat_console/excel_loader.py` / `models.py` / `config.py`：工况、设备、配置模型。
- `alicat_console/discovery.py` / `supply.py` / `session.py`：扫描、供气诊断、会话。

## 测试与验收

源码测试：

    .venv\Scripts\python.exe -m unittest discover -s tests -q

当前结果：**29 tests OK**（test_core / test_discovery / test_precision）。

关键 UI smoke（均需在 headless/offscreen 下可跑）：

- `tools/ui_smoke.py`：318 条工况、连接、应用、归零。
- `tools/ui_drag_smoke.py`：来源按钮位置、无“实际”、Qv 无单位、拖动目标/动画/live reorder。
- `tools/ui_manual_setpoint_smoke.py`：手动值 123.456789 → 123.4568、焦点隔离、✓ 图标、卡片高度 136。
- `tools/ui_grid_smoke.py`：网格卡片 209/210×198。
- `tools/ui_source_pick_smoke.py`：来源列选择。
- `tools/ui_shortcut_smoke.py`、`ui_scan_smoke.py`、`ui_settings_smoke.py`、`ui_readonly_smoke.py`、`ui_disconnect_smoke.py`、`ui_reconnect_smoke.py`、`ui_supply_smoke.py`。

包验收：

- VM 上 `--ui-smoke` / `--self-test` 返回 0；318 条工况、4/4 设备、应用/归零正常。
- 本机签名状态 Valid；SmartScreen 仍是已知限制。

## 已知限制

- 无真实 Alicat 硬件；串口/重连测试依赖模拟器或无效 COM。
- SmartScreen 无法用自签名彻底消除；需要 OV/EV 或 Azure Trusted Signing。
- Qv 单位未由协议独立提供，因此当前不标单位。
- 卡片拖动使用 QDrag + 30ms 光标采样 + 145ms 布局动画；真实硬件环境仍应在目标机器上做一次人工拖动验收。
- 本基线不包含未来 UI 设计稿；只锁定功能与交互契约。

## 重构规则

1. UI 可以重排/重绘，但本文件“不可丢失的功能内核”逐项保留。
2. 改内核前先补回归测试；至少保持 29 项测试通过。
3. 每次视觉改动后跑对应 UI smoke，并保存一张基线截图。
4. 不把“未知发布者/SmartScreen”当作已解决。
5. 新 UI 完成后，以 `git diff baseline-v0.2.0-ui` 为审查边界。
