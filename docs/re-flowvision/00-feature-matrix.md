# FlowVision 2.x 逆向：功能清单与集成研判（v0.2）

> 读者：项目负责人 / 审批人。用途：决定 Alicat Manifold Vision 复刻 FlowVision 的边界。
> 证据：`runtime/flowvision/re/decompiled/{old,new}`（2.0.23 主程序 185 .cs；2.2.1 三程序集 972 .cs + 67 xaml）；细节见 `agents/core-protocol.md`、`agents/ui-features.md`、`agents/old-vs-new.md`。标〔推断〕者未经真机验证。
> 结论先行：FlowVision 的功能远比实验所需宽，真正缺口集中在「设备侧参数（气体/单位/调零/总量）」「长时趋势」「传输健壮性」三块；脚本、配气、BLE/CODA/BASIS、校准、固件升级、模拟 IO 不建议集成。

## 1. FlowVision 能力全景（按使用面）

### 1.1 传输与协议（Alicat.Core）

- 协议族只有 3 种：Alicat 老 ASCII、BASIS ASCII、CODA（ASCII/Modbus RTU）；不存在按 M/MC/MCR/EPC 型号分支，能力靠固件版本+寄存器位判定（`DeviceType.cs:3-9`、`ManufactureInfo.cs:464-478`）。
- 老 ASCII 特性：`\r` 结尾、8N1、DTR/RTS 关；打开时写 3 个换行并等 100 ms；默认超时 500 ms、存在性 250 ms、表命令 1200 ms；失步后静默排空；单一事务队列（`Connection.cs:16-30,399-405`、`SerialPortConnection.cs:63-77,124-146`）。
- 寄存器直访：`$$R<n>` / `$$W<n>=<v>`（`Registers.cs:42,68`）。
- 设点归一化：Alicat 64000 counts、BASIS v1 4000 counts、CODA 直接 float 寄存器；负/双向 ≥6.14（`Control.cs:275-300`）。
- 恢复策略：连续 5 次错误→恢复；1 s 起指数退避、上限 8 s、4 次探测、3 次“不存在”→不可达；Modbus 串口自愈会枚举所有 COM（`Device.cs:226-305`、`ReconnectPolicy.cs:22-72`）。
- 能力闸门：批量总量 ≥4.29、设点斜坡 ≥7.11、控制优化 ≥10.13、流量/压力平均 ≥10.5 用 `DCA`、NTP 6v+、COMPOSER ≥5（`Control.cs:146-181`、`Flow.cs`、`Pressure.cs`、`STP.cs`）。

### 1.2 设备命令（老 ASCII，实验可直接用到）

| 命令 | 作用 | 备注 |
|---|---|---|
| 数字行 / `SR` | 设点 / 斜坡（≥7.11） | 我们已有设点，无斜坡 |
| `$$V` / `$$P` | 流量/压力调零（去皮） | 写 EEPROM，需限频 |
| `$$T` | 总量清零 | 我们只读 total |
| `TB 1 [v]` | 批量总量（≥4.29） | 批量配气场景 |
| `FPS 1 0 0 <group> <unitID>` | 改默认单位（6v+） | 我们只有 Modbus 写单位 |
| 气体：`??G*` 表 + 寄存器 125/46 | 读气体；写气体走寄存器 | 我们 `set_gas` 未实现 |
| `DCA 4/2 [ms]` | 流量/压力平均时间 | 高级 |
| `$$L` / `$$U` | 屏幕锁/解锁 | 防误触 |
| `DV 1 <id>[:unit]...` | 自定义数据帧（最多 13 项） | 高级 |
| `FPS/FPF` | 满量程/单位读写 | 我们读满量程靠配置 |
| `LCTR` 系列 | PID 自整定/响应分析 | 高级 |
| Bootloader 命令 | 固件烧写 | 高风险，不建议 |

### 1.3 界面与工作流（FlowVision2/Alicat.WPF）

- 主窗口：无边框自绘 + 左侧 60px 导航（Devices/Logs/Charts/Scripts/Variables/Terminals/Settings）+ AvalonDock 多文档停靠 + 左抽屉 Toolbox/Settings 复用。
- 设备设置（DeviceAdvancedDialogNew，74 引用）：Connection / Measurements（6 个单位、平均时间、STP/NTP）/ Control（设定源与类型、阀偏置、斜坡、PID、自动调零）/ Totalizer / Memory（Save Setpoint/Save Gas）；**5 个分区各自 Apply/Cancel**。
- 图表（ChartView，121 KB 代码 + SciChart 商业库）：默认 50 ms 采样、每序列上限 500000 点，可编辑序列/轴。
- 日志：CSV（路径、分卷、跳过校验、日期格式、累计列）+ DB（连接串/表名）；日志视图可创建/管理/自动续记。
- 终端：串口直连、波特率、超时覆盖、实时通信、字体/字号、清屏、复制终端。
- 添加设备：活跃版 AddDeviceNew（有线/蓝牙），旧版 AddDevice/Wired 是死代码；有线支持 Device ID 区间 + 波特率区间 + 端口多选 + 端口占用检查。
- 设置项：Run on Login、Check Updates、Auto-Resume Logs、Log Serial Data、**Dark Mode 默认开**、Compact Menu、Polling Control、Extended Device IDs、Bootloader、Master Reset（无确认，危险）、EULA。
- 其他：脚本节点引擎（78 类值/条件/动作）、用户事件（ECA）、自定义变量、配气 COMPOSER（**Core 有全套动作，UI 引用为 0，属死代码**）、模拟 IO（AIOUSB）、校准、固件升级、EULA/更新。
- 本地化：**没有**。67 xaml、0 resx，全部英文硬编码；17 个语言目录只是 AvalonDock 资源。

## 2. 与 Alicat Manifold Vision 的对照与建议

> 我们已有的优势（不要重造）：Excel 工况驱动、多 sheet/来源列、安全归零与恢复锁、只读模式、诊断页/原始帧、按运行目录的 measurements/events/apply 日志、daemon、自检、离线模拟。

| FlowVision 能力 | 我们现状 | 建议 | 理由 |
|---|---|---|---|
| 传输健壮性（打开时序/失步恢复/超时分级/探测重试） | 基本事务+重试；无 3 换行/排空/分级超时 | **必须（后端）** | 现网掉线/脏帧的主要来源，成本低收益高 |
| 恢复退避 1–8 s、4 探测、3 次不存在 | 0.5/1/2/4/5 s 退避 | **必须（对齐数值）** | 长时无人值守；避免过早判死 |
| `$$R/$$W` 寄存器直访 | 无 | **必须（底座）** | 气体/单位/PID/STP 都靠它；先只读白名单 |
| 设备侧改气体 | `set_gas` 未实现（Modbus 1199 已定位） | **必须** | 多气体实验的核心；ASCII/Modbus 两条路 |
| 设备侧改单位（`FPS`） | 仅 Modbus 写单位 | **必须** | 换单位是常态；与 EEPROM 磨损权衡 |
| 调零 `$$V`/`$$P` | Modbus tare_device 已有，无 UI | **必须** | 零点漂移影响数据；限频（10 min/次） |
| 总量清零 `$$T`/类型 | 只读 total | **必须（低复杂度）** | 批量/累计实验 |
| 屏幕锁 `$$L/$$U` | 无 | **可选** | 防误触，非数据路径 |
| 批量总量 `TB` / 斜坡 `SR` | 无 | **可选** | 仅在批量配气/缓变实验需要 |
| 流量/压力平均 `DCA` | 无 | **可选** | 噪声/响应权衡，高级 |
| PID 读写 | 无 | **可选（只读优先）** | 整定需求不确定；误写风险 |
| STP/NTP 参考条件 | 无（仅有 v_std 估算） | **可选** | 科研换算；需确认实验是否用标况 |
| 自定义数据帧 `DV` | 固定解析 | 不集成 | 特殊固件才需要 |
| 控制优化/LCTR | 无 | 不集成 | 高级、需真机、专有流程 |
| BLE / BASIS / CODA / Molbox / MixModule | 无 | 不集成 | 实验室设备是 Alicat 串口 MFC |
| 配气 COMPOSER | 无 | 不集成 | 无 MixModule 硬件；且 FlowVision 自己也没接 UI（死代码） |
| 校准 / 模拟 IO / 固件升级 | 无 | 不集成 | 需标准器/硬件/高风险，厂家工具更合适 |
| 脚本 / 用户事件 / 自定义变量 | Excel 驱动序列 | 不集成 | 我们的实验模型更贴合；避免第二套自动化 |
| CSV 日志（连续） | measurements.csv 已连续 | 保持 | 已覆盖；可选补列选择/分卷 |
| DB 日志 | 无 | 不集成 | 无需求证据 |
| 日志管理/自动续记 | 按运行目录 | 可选 | 现有目录已可追溯 |
| 长时图表（多序列/轴/导出） | 仅卡片 60 s 曲线 | **推荐（UI，先做数据层）** | 长实验趋势对比是真需求；属 UI 改动，留 residual |
| 终端（交互串口） | 原始帧日志+诊断 | 可选（只读终端） | 排障够用；交互终端价值有限 |
| 深色模式 | 无 | 可选（UI） | 小而美优先；非必需 |
| 停靠布局/主题/EULA/更新/登录启动 | 无 | 不集成 | 与实验无关 |

## 3. 建议的最优清单（v0.2 初稿，待独立评审）

### 3.1 必须（非 UI，先实施）

1. 传输层加固：打开时序（3 换行+100 ms）、DTR/RTS 关、默认 500 ms/探测 250 ms/表 1200 ms、失步排空、事务串行化。
2. 恢复策略对齐：5 次错误进入恢复、1→8 s 指数退避、4 次探测、3 次不存在判不可达。
3. 通用寄存器读写 `$$R/$$W`（只读先行；写操作白名单+限频）。
4. 设备侧参数写：气体（ASCII 寄存器 125/46 + Modbus 1199）、单位（`FPS`/Modbus 65300+offset）、调零（`$$V`/`$$P`/Modbus 命令 4）、总量清零（`$$T`）、屏幕锁（`$$L/$$U`）。
5. 长时趋势数据层：按设备环形缓冲（可配置窗口/点数），为图表 UI 预留；不改现有卡片。
6. 协议/命令文档 + 单测（fake transport）+ 只读模式白名单扩展。

### 3.2 可选（视实验需求，未定）

- 批量总量 `TB`、设点斜坡 `SR`、平均时间 `DCA`、PID 只读、STP/NTP 只读。
- 只读交互终端（复用现有 raw 帧与诊断）。

### 3.3 不集成（明确砍掉）

- BLE/BASIS/CODA/Molbox/MixModule、配气、校准、模拟 IO、固件升级、脚本/事件引擎、DB 日志、停靠/主题/EULA/更新/登录启动、自定义数据帧。

## 4. UI 改动清单（留待逐项审批，不实施）

- U1 长时图表视图（多序列、时间窗、导出）。
- U2 设备操作区扩展（气体/单位/调零/总量按钮，需防误触确认）。
- U3 深色模式（若采纳）。
- U4 终端视图（若采纳）。
- U5 设备设置按能力动态生成 + 单一提交（替代 FlowVision 的五分区半提交）。

## 5. 待确认（决定 3.2 边界）

1. 实验是否使用压力控制/STP-NTP/总量计/PID？
2. 换气/换单位是否必须在软件内完成？
3. 长时图表最小形态：单图多线 + CSV 导出是否够？
4. 是否接受设备侧写 EEPROM（气体/单位/调零的磨损）？

## 6. RE 直接发现的现有实现问题（需修复）

| # | 问题 | 证据 | 影响 |
|---|---|---|---|
| B1 | `build_tare` 发的是 `$$T`（总量清零），不是调零 | `protocol.py:166-172`；FlowVision：`Totalizer.cs:57` 才是 `$$T`，流量调零是 `$$V`（`Flow.cs:58`）、压力调零是 `$$P`（`Pressure.cs:72`） | 现场“调零”实际清掉总量，流量零点未变 |
| B2 | `build_unit_select` 发 `$$<单位名>`（如 `B$$SLPM`） | `protocol.py:152-163`；FlowVision 改默认单位是 `FPS 1 0 0 <组> <单位ID>`（`Measurement.cs:484`）；`$$` 后跟的是已知功能码（V/P/T/L/U），不是单位名 | 换单位很可能一直无效；需按 FPS 重写 |
| B3 | 只读白名单允许 `$$R`，但没有 `FPS`/`$$V`/`$$P`/`$$T`/`$$L` 分类 | `transport.py:24-26` | 新增写命令必须同步白名单，否则只读模式会放行/误拒 |
| B4 | 读取固定 6 字段；FlowVision 支持 `??D*`/`DV` 自适应列 | `protocol.py:201-282` | 特殊固件/高分辨率帧可能解析错位；属健壮性风险 |

## 7. 实施计划（评审后执行）

- 非 UI（先做）：B1/B2/B3 修复；传输加固（打开时序/分级超时/失步排空）；恢复退避对齐；`$$R/$$W` 底座；气体/单位/调零/总量/屏幕锁；长时趋势数据层；单测与文档。
- UI（residual，逐项审批）：U1–U5。
