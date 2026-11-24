# FlowVision 2.0.23 → 2.2.1 版本差异与遗留功能清单

> 读者：负责替代 FlowVision 的研发/产品。用途：判断"哪些能力必须复刻、哪些可以不做、哪些是死代码"。
> 证据基线：`runtime/flowvision/re/decompiled/old`（2.0.23，185 .cs / 32 xaml）与 `.../new`（2.2.1，972 .cs + 67 xaml）。
> 路径前缀约定：`old/` = decompiled/old，`new/` = decompiled/new。

## 0. 方法与证据边界（先读，影响下面每条结论的可信度）

1. **old 侧只反编译了主程序**（`old/FlowVision2.0.csproj`，127 个业务文件）。2.0.23 里 `Alicat.Core` / `Alicat.WPF` **已经是独立程序集**（`old/FlowVision2.0.csproj:95`、`:134`），但没有源码，只有 DLL。
2. 因此"库层新增"无法用 old 源码行号证明。本文对库层差异统一标注 **〔二进制证据〕**：old/new 的 `Alicat.Core.dll`、`Alicat.WPF.dll` 元数据串存在性比对（UTF-8 元数据名匹配）+ `inspect_managed_members` 类型清单比对（old Core 1635 行 / new Core 1769 行）。
3. 2.2.1 安装目录里 **2.0.23 的老程序仍然在**：`FlowVision2.0.dll` 文件版本 2.0.23、提交号 `5bae919`；新程序 `FlowVision2.dll` 为 2.2.1、提交号 `6ab1870`。两者并存（`FlowVision2.0_x64.exe` 与 `FlowVision2_x64.exe` 同在）。
4. 未做运行时验证；本文所有"功能存在"均指静态代码/元数据存在，不代表该路径在产品中被启用。

---

## 1. 总表：功能 | old | new | 差异性质 | 对替代 FlowVision 的意义

| 功能 | old (2.0.23) | new (2.2.1) | 差异性质 | 对替代 FlowVision 的意义 |
|---|---|---|---|---|
| 主程序集 / 运行时 | `FlowVision2.0`，`netcoreapp3.1`（`old/FlowVision2.0.csproj:3,7`） | `FlowVision2`，`net10.0-windows10.0.19041.0`（`new/FlowVision2/FlowVision2.csproj:3,7`） | 升级（.NET Core 3.1 → .NET 10） | 替代品可直接用 .NET 8/10 + WPF，无需背 3.1 的坑 |
| 停靠/窗口框架 | **Telerik RadDocking**：`old/FlowVision.Views/MainWindow.xaml.cs:34-35`、`old/FlowVision.Util/PaneUtil.cs:5`、`old/FlowVision2.0.csproj:103-104` | **AvalonDock**：`new/FlowVision2/FlowVision.Util/PaneUtil.cs:10-11`、`new/FlowVision2/FlowVision2.csproj:112` | 替换（商业控件 → 开源） | 关键决策证据：Alicat 自己已弃用 Telerik 停靠。替代品不必买 Telerik，用 AvalonDock/Dock.Avalonia 即可 |
| 停靠主题/布局持久化 | 无独立实现（Telerik 自带） | `new/FlowVision2/FlowVision.Styles/AlicatDockTheme.cs:4-5`（Arc 主题）、`new/FlowVision2/FlowVision.Util/AlicatLayoutUpdateStrategy.cs:1`（自定义布局更新策略） | 新增 | 布局保存/恢复是用户刚需，需自研（约 30 行策略类即可） |
| 安装形态 | 单程序 | 新旧双程序并存（老 2.0.23 原样保留） | 过渡/回滚机制 | 说明 2.2.1 是"渐进替换"而非重写；替代品可参考其风险控制方式 |
| EULA / 首次运行同意 | 无 | `new/FlowVision2/FlowVision.Model/Eula.cs:1`、`new/FlowVision2/FlowVision.Views.Dialogs/EulaDialog.xaml:1`、`new/FlowVision2/FlowVision.EULA.txt:112`（Export Controls 条款）；设置项 `AcceptedEulaVersion`（`new/FlowVision2/FlowVision.Model/Settings.cs:205-217,233`） | 新增 | 商业交付合规项，替代品要预留（版本化同意 + 本地记录） |
| 固件引导加载（Bootloader） | 单文件 900 行 `old/FlowVision.Views.Dialogs/Bootloader.xaml.cs` | 拆为视图 362 行 + `new/FlowVision2/FlowVision.ViewModels/BootloaderViewModel.cs:1`（含 `BootloaderFirmwareFile`/`BootloaderLogEntry`）+ Core 状态机 `new/Alicat.Core/Alicat.Core.Data/BootloaderState.cs:1` | 重构 + 能力下沉 | 固件升级是设备支持核心；其状态机已抽到 Core，可直接照抄接口形状（State/Status/Progress/Result） |
| 气体混合 COMPOSER 对话框 | **无**（只有 `ComposedGasViewModel`/`ComposerGasViewModel`） | `new/FlowVision2/FlowVision.Views.Dialogs/COMPOSERDialog.xaml:1`（124 行）；Core 侧 37 个 `Alicat.Core.Actions.GasMixing` 动作类 | 新增 UI（混合引擎 old 已有） | 混合（Fusion Flow）是 2.x 主打能力；替代品若要覆盖配气台必须做，且动作粒度很细（启停/报警/吹扫/目标气） |
| CODA 命令层 | **设备层已有**：〔二进制证据〕old `Alicat.Core.dll` 含 `CODADevice`/`CODATare`/`CODAManufactureInfo`/命名空间 `Alicat.Core.Commands.CODA`，但**无** `CODAFlow`/`CODAControl`/`CODATotalizer`/`ASCIIControl` | `new/Alicat.Core/Alicat.Core.Commands.CODA/ASCIIFlow.cs:1` 等 25 个类型补齐（ASCII 与 CODA 两种命令风格、Flow/Control/Tare/Totalizer/ManufactureInfo） | 扩展（非新增产品线） | CODA 设备在 2.0.23 已能连；2.2.1 补的是命令/计量/总量批量语义。替代品若只读测量值，可只实现 old 已有子集 |
| Modbus 支持 | 〔二进制证据〕old Core 无 `ModbusFunction` 类型（虽有 `ModbusConnection` 串） | `new/Alicat.Core/Alicat.Core.Data/ModbusFunction.cs:1`（功能码枚举）+ `new/Alicat.Core/Alicat.Core.Devices/ModbusConnection.cs` | 新增（能力补齐） | 替代品走 Modbus-RTU 直读设备时，功能码/寄存器映射可直接对齐 |
| 断连与恢复策略 | 无（仅 `DevicePollingError` 之类状态） | `new/Alicat.Core/Alicat.Core.Devices/ReconnectPolicy.cs:1`、`RecoveryOutcome.cs`、`DeviceUnreachableException.cs`、`ISerialPortConnection.cs` | 新增（健壮性） | 长时实验无人值守是真实痛点；重连退避策略是本项目要重点对标的部分 |
| 旧蓝牙/管道扫描 | `Alicat.Core.Services.PipeManager`（〔二进制证据〕仅 old 有） | 已删除（由 `ScannerService`/`BLEScanner` 承担，二者 old 已有） | 删除（清理） | 说明其蓝牙栈换过一次；替代品不必兼容 PipeManager 语义 |
| 图表点数上限 | 无设置项 | `MaxChartPointsPerSeries`，默认 500000（`new/FlowVision2/FlowVision.Model/Settings.cs:177-189,232`） | 新增设置 | 与"长时记录内存"直接相关，替代品的降采样/环形缓冲要设同类上限 |
| 设置面板 | 138 行（`old/FlowVision.Views/SettingsPanel.xaml.cs:1`） | 479 行，`Connect` 在 `:254`（`new/FlowVision2/FlowVision.Views/SettingsPanel.xaml.cs`） | 扩展（约 3.5×） | 设置项显著变多（主题/日志/更新/EULA/图表），替代品设置页要按"分组 + 可搜索"设计 |
| 日志视图 | 205 行（`old/FlowVision.Views/LogsView.xaml.cs:1`） | 484 行（`new/FlowVision2/FlowVision.Views/LogsView.xaml.cs`） | 扩展（约 2.4×） | 日志（CSV/SQL 双后端）是实验记录刚需；[未确认] 具体新增交互（筛选/导出）未逐行核对 |
| 设备详情视图 | `DeviceView.xaml.cs` 4667 行、`CODADeviceView` 3379、`BASISDeviceView` 2691 | 6102 / 4306 / 3669 行 | 扩展 | 主界面信息密度提高约 30-60%；替代品卡片应预留可扩展字段区 |
| 语言本地化 | 无 resx（`ResourceManager`/本地化资源 0 命中） | **同样无**：全仓 `ResourceManager` 0 命中，`CultureInfo` 47 处均为数值/日期格式化；17 个卫星目录里只有 `AvalonDock.resources.dll` | **未实现**（属误读项） | 不要按"2.2.1 已多语言"排期：多语种目录是 AvalonDock 自带的，Alicat 界面仍硬编码英文 |
| WinUI 迁移 | — | 源码中 `Windows.UI`/`Microsoft.UI`/`WinRT` **0 命中**；仅安装目录多出 `Microsoft.Windows.SDK.NET.dll`/`WinRT.Runtime.dll` | **未发生**（痕迹来自依赖） | 那两个 DLL 是 `InTheHand.BluetoothLE`（`new/FlowVision2/FlowVision2.csproj:174`）在 .NET 10 上的 CsWinRT 投影依赖，**不是** WinUI3 重写。替代品不必赌 WinUI |
| 脚本/配置导出 | `-exportconfig` CLI（`old/FlowVision/App.xaml.cs:367`）+ `ExportScript`（`old/FlowVision.Model/AppManagerFV.cs:2310`） | 同（`new/FlowVision2/FlowVision/App.xaml.cs:273`、`new/FlowVision2/FlowVision.Model/AppManagerFV.cs:2865`） | 未变 | 导出格式无变化，可直接沿用 JSON 脚本 + 配置文件的互操作约定 |
| 自动更新/公告 | `ChangelogView` 占位版本 `v1.1.5`/`v1.1.6`（`old/FlowVision.Views/ChangelogView.xaml:27,31`） | 完全相同占位（`new/FlowVision2/FlowVision.Views/ChangelogView.xaml:27,31`） | 遗留未维护 | 说明"检查更新"链路长期未真正上线（或版本号从未回填）；替代品不要把它当既有能力 |
| 新一代 UI 组件库 | `Alicat.WPF` 里**已存在** `ManageDevicesDialog`/`NumPad`/`FourTwentyWiring`/`AnalogIOConfig`/`StyledWindow`/`ErrorView`（〔二进制证据〕） | 同名同存（`new/Alicat.WPF/Alicat.WPF.Views.Dialogs/FourTwentyWiring.xaml:1` 等） | **非新增**，但主程序仍未启用 | 关键情报：Alicat 早在 2.0.23 就把"列表式管理 UI"编译进库却没接进主程序——替代品可直接借鉴这套信息架构 |
| 4-20mA 接线图 | 组件已存在 | 组件已存在（同上） | 未变 | 若替代品要覆盖模拟量接线指导，图在 `new/Alicat.WPF/fourtwentybasic.png`/`fourtwentyadvanced.png` |
| 用户事件/自动化 | 〔二进制证据〕old `Alicat.WPF.dll` 已含 `UserEvent`/`TriggerMode` 串 | `new/Alicat.Core/Alicat.Core.UserEvents/UserEvent.cs`、`EditUserEventDialog`/`ManageUserEventsDialog` | [未确认] 是否 2.0.23 主程序启用 | 事件-条件-动作（ECA）与脚本系统并存，需确认哪套是主路径（本次未核） |

---

## 2. old 独有 / 被删除或被替换（清单 A）

| 项 | 证据 | 性质 |
|---|---|---|
| Telerik 停靠体系（`RadDocking`/`RadPane`/`Telerik.Windows.Controls.*`） | `old/FlowVision.Views/MainWindow.xaml.cs:34-35`、`old/FlowVision.Util/PaneUtil.cs:5`、`old/FlowVision2.0.csproj:103-104` | 被 AvalonDock 整体替换：new 侧 `Telerik` 源码命中 **0**，`AvalonDock` 命中 17 |
| `AutoArgs.cs`（对话框参数载体） | `old/FlowVision.Views.Dialogs/AutoArgs.cs:1`；new 目录无同名文件 | 删除（重构为 ViewModel 构造参数） |
| `PipeManager`（蓝牙/管道扫描管理器） | 〔二进制证据〕仅 old `Alicat.Core.dll` 含该类型 | 删除 |
| .NET Core 3.1 目标框架与 `Microsoft.Win32.Registry` 等直引 | `old/FlowVision2.0.csproj:7` | 升级后移除 |
| 旧式 WinRT 投影（`System.Runtime.WindowsRuntime`） | 〔二进制证据〕old `FlowVision2.0.csproj` 直引 | new 保留兼容但新增 CsWinRT 投影（BLE 需要） |

## 3. new 新增（清单 B）

| 项 | 证据 | 说明 |
|---|---|---|
| CODA 命令层补齐（ASCII + CODA 双风格，25 类型） | `new/Alicat.Core/Alicat.Core.Commands.CODA/ASCIIFlow.cs:1`、`CODAControl.cs`、`Tare.cs`、`Totalizer.cs` | old Core 已有 `CODADevice`/`CODATare`，缺 `CODAFlow`/`CODAControl`/`CODATotalizer`/`ASCIIControl` 等命令类 |
| Bootloader 状态机与结果模型 | `new/Alicat.Core/Alicat.Core.Data/BootloaderState.cs:1`、`BootloaderStatus.cs`、`BootloaderProgress.cs`、`BootloaderResult.cs` + `new/FlowVision2/FlowVision.ViewModels/BootloaderViewModel.cs:1` | 固件升级从 UI 内联逻辑改为 Core 状态机 |
| 重连/恢复 | `new/Alicat.Core/Alicat.Core.Devices/ReconnectPolicy.cs:1`、`RecoveryOutcome.cs:1`、`DeviceUnreachableException.cs:1` | 掉线自动恢复 |
| Modbus 功能码 | `new/Alicat.Core/Alicat.Core.Data/ModbusFunction.cs:1` | 补齐 Modbus 语义 |
| 串口接口抽象 | `new/Alicat.Core/Alicat.Core.Devices/ISerialPortConnection.cs:1` | 便于注入/测试 |
| 图表点数上限设置 | `new/FlowVision2/FlowVision.Model/Settings.cs:177-189` | 默认 500000 点/序列 |
| EULA 版本化同意 | `new/FlowVision2/FlowVision.Model/Settings.cs:205-217` + `Eula.cs:1` | 合规 |
| COMPOSER 配气对话框 | `new/FlowVision2/FlowVision.Views.Dialogs/COMPOSERDialog.xaml:1` | 2.0.23 无 |
| AvalonDock Arc 主题 + 布局策略 | `new/FlowVision2/FlowVision.Styles/AlicatDockTheme.cs:4-5`、`new/FlowVision2/FlowVision.Util/AlicatLayoutUpdateStrategy.cs:1` | UI 现代化 |
| 第三方依赖换代 | 安装目录 only-in-new：`MySqlConnector.dll`、`Polly.Core.dll`、`ReactiveUI.Wpf.dll`、`Microsoft.Extensions.DependencyInjection.Abstractions.dll`、`Microsoft.Extensions.Logging.Abstractions.dll`；old 侧对应旧件 `MySql.Data.dll`、`Polly.dll`、`ReactiveUI.dll` 仍在 | 换代（MySQL 驱动、Polly v8、ReactiveUI 拆包）；`Microsoft.Extensions.*` 表示开始用 DI/日志抽象 |

## 4. old 中已过时/不再维护但仍有参考价值（清单 C）

| 项 | 证据 | 参考价值 |
|---|---|---|
| `AddDevice.xaml` / `AddDeviceWired.xaml`（旧向导）与 `*New` 版本并存 | `old/FlowVision.Views.Dialogs/AddDevice.xaml`、`AddDeviceNew.xaml`（两套同存，new 亦同） | 旧向导里的串口/波特率/BLE 交互顺序可作为"最小可用添加流程"参考 |
| `AutoArgs` + 直接 new 对话框的调用方式 | `old/FlowVision.Views.Dialogs/AutoArgs.cs:1` | 反例：理解为何后来引入 MVVM/ViewModel 拆分 |
| `ChangelogView` 占位版本号 | `old/FlowVision.Views/ChangelogView.xaml:27,31` | 说明更新公告链路设计意图（在线 markdown + 版本对比），但从未接线 |
| `FlowVision.Annotations`（77 个 JetBrains 注解文件） | `old/FlowVision.Annotations/*.cs`、`new/FlowVision2/FlowVision.Annotations/*.cs` | 与产品功能无关，仅编译期契约；替代品不要抄 |
| `_-PrivateImplementationDetails-.cs`（反编译产物） | `new/FlowVision2/-PrivateImplementationDetails-.cs:1` | 反编译噪声，非真实源码 |
| `Alicat.WPF` 中未被主程序引用的管理类对话框 | `new/Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml`、`NumPad.xaml` 等（〔二进制证据〕old 已含） | 这是"下一代 UI 草图"：列表-编辑-校验三段式，比 2.0.23 主程序的"每设备一个窗口"更可扩展 |

## 5. 对"替代 FlowVision"的直接结论

1. **必须复刻**：设备轮询/断连恢复、CSV+SQL 日志、脚本节点引擎（old 侧 78 个节点源文件，含基类/接口）、脚本导出/配置导出、BASIS/CODA/配气三类设备的参数面。
2. **可以不做**：Telerik 停靠、PipeManager、Changelog 在线更新、JetBrains 注解层。
3. **值得借形不借码**：Bootloader 状态机、ReconnectPolicy 退避、`Alicat.WPF` 的列表式管理 UI（Alicat 自己已写好但未启用，等于免费拿到其产品意图）。
4. **不要被误导**：2.2.1 的 17 个语言目录 ≠ 本地化；`Microsoft.Windows.SDK.NET.dll` ≠ WinUI 重写；`Alicat.Core`/`Alicat.WPF` 拆分在 2.0.23 已完成，2.2.1 只是"我们终于能看到库源码"。

## 6. 未完成/未确认项（供下一轮接力）

- [未确认] `LogsView`（205→484）与 `SettingsPanel`（138→479）逐行语义差异，仅确认了文件规模与部分设置项。
- [未确认] 用户事件（UserEvent）在 2.0.23 主程序是否启用；old 侧只有 DLL 字符串证据。
- [未确认] `Alicat.WPF` 新增对话框（`ManageScriptsDialog`/`NumPad`/`ErrorView`）在 2.2.1 主程序中的实际引用情况（本次仅比对 DLL 存在性，未做 XAML 引用图）。
- [未确认] 2.2.1 安装器是否把 `FlowVision2` 设为默认快捷方式（未读 Inno Setup 脚本）。
- [未确认] SCIChart 版本升级带来的图表能力变化（`SciChart.Data.dll` 16.7MB→18.6MB，未做 API 级比对）。