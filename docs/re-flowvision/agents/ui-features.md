# FlowVision 界面与工作流清单（UI Features）

> 读者：alicat-flow-console（FlowVision 替代实现）的开发者与 agent。
> 用途：把反编译源码里的 WPF 界面、对话框、命令与样式资产登记成可执行的功能清单，回答「要不要做 / 做到什么程度 / 有什么坑」。
> 唯一事实来源：runtime/flowvision/re/decompiled/new（只读，未修改任何仓库文件）。所有「文件:行号」均相对 decompiled/new。
> 覆盖：FlowVision2（命名空间 FlowVision，主程序）+ Alicat.WPF（共享控件/样式/旧对话框）。不覆盖设备协议层（见协议文档）。
> 统计基线：972 个 .cs、67 个 .xaml、**0 个 .resx**。

## 0. 源码结构与读法（先看这节，否则 A/B 两节的「旧/新」会看错）

### 0.1 三个程序集

| 程序集 | 角色 | 证据 |
|---|---|---|
| Alicat.Core | 协议、设备、数据、日志、脚本引擎，无 WPF | 目录只有命令/设备/数据/服务等子目录 |
| Alicat.WPF | 共享控件、转换器、样式字典、**上一代对话框** | Alicat.WPFstyles*、Alicat.WPFAlicat.WPF.Views.Dialogs* |
| FlowVision2 | 主程序（命名空间 FlowVision），本报告主体 | FlowVision2FlowVision.Views*、FlowVision2ViewModels* |

### 0.2 UI 是「两代并存」

- 活跃代：AddDeviceNew 是 **Window + MVVM**，内嵌 AddDeviceWiredNew 与 AddDeviceBluetooth 两个 UserControl（FlowVision2FlowVision.Views.DialogsAddDeviceNew.xaml:47,50；AddDeviceNew.xaml.cs:15,27-30）。
- 旧代：AddDevice 与 AddDeviceWired 是 UserControl，code-behind 各 95 KB / 96 KB，**全树无调用点**（grep「new AddDevice(」=0，「ShowUniqueChildWindow<AddDevice>」=0；类声明见 AddDeviceWired.xaml.cs:35）→ 判定死代码，不要照抄。
- 同类双份还有：Alicat.WPF 的 ManageDevicesDialog / ManageScriptsDialog / EditDeviceDialog / EditScriptDialog / DeviceAdvancedDialog(10.9 KB xaml + 300 KB cs) 等旧对话框，与 FlowVision2 的 New 版并存；旧版是否仍有调用点**未逐一核实**（本次未展开）。

### 0.3 架构风格：半个 MVVM

- MVVM 基础设施自研且极薄：BaseViewModel（仅 INotifyPropertyChanged，FlowVision2FlowVision.ViewModelsBaseViewModel.cs:9-64）、RelayCommand / RelayCommand<T>（CanExecuteChanged 靠 CommandManager.RequerySuggested，无主动通知，RelayCommand.cs:12-44,52-84）、WindowStateManager（只管左抽屉，WindowStateManager.cs:11-42）。
- 绝大多数界面仍是 code-behind + 集中式管理器：各视图统一暴露 Connect(AppManagerFV)（Toolbox.xaml.cs:597、SettingsPanel.xaml.cs:254、AddDeviceNew.xaml.cs:27、TerminalView.xaml.cs:1000 起），业务在 AppManagerFV（241 KB）里。
- 结论：只有 3 个新对话框（添加设备 / Bootloader / 控件优化）是 MVVM；其余是事件接线。替代实现不要继承「半个 MVVM」，要么全 MVVM，要么全命令式。

### 0.4 频率判断的方法与基线

频率判断 = **整树 grep 引用数**（含类型定义行、XAML、csproj 自身命中，属粗代理）+ 该功能在主工作流中的位置。实测计数：

Toolbox 53 ｜ DeviceAdvancedDialogNew 74 ｜ CODADeviceAdvancedDialogNew 54 ｜ BASISDeviceAdvancedDialogNew 50 ｜ DeviceView 24 ｜ EditLogDialogNew 24 ｜ LogsView 22 ｜ Bootloader 22 ｜ COMPOSERDialog 21 ｜ EditChartDialogNew 21 ｜ EditScriptDialogNew 20 ｜ TerminalView 18 ｜ ScriptView 18 ｜ EditChartSeriesDialogNew 17 ｜ EulaDialog 16 ｜ SettingsPanel 16 ｜ ChartView 16 ｜ EditUserEventDialog 16 ｜ ControlOptimizationDialog 13 ｜ EditDeviceDialog 12 ｜ AnalogIOConfigDialog 11 ｜ EditCustomValueDialogNew 9 ｜ AddDevice 8 ｜ AddDeviceNew 8 ｜ AddDeviceWired 7 ｜ ManageLogsDialog 7 ｜ AddDeviceWiredNew 6 ｜ AddDeviceBluetooth 6 ｜ EditBASISDeviceDialog 6 ｜ EditCODADeviceDialog 6 ｜ ManageDevicesDialog 6 ｜ ManageScriptsDialog 6 ｜ ManageCustomValuesDialog 6 ｜ ManageUserEventsDialog 6 ｜ ManageIODevicesDialog 6。

图例（下表通用）：
- 依赖硬件：**是** = 无设备/连接完全不可用；**间接** = 需要设备数据或连接才「用得上」，界面可离线打开；**否** = 纯 UI/设置。
- 集成建议：**必须**（缺了替代实现不成工作流）/ **可选**（按目标场景取舍）/ **不集成**（死代码、空实现、风险大于价值、商业依赖）。

## A. 主窗口与主视图

### A.1 MainWindow：壳层（自绘窗 + 停靠 + 抽屉）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 无边框自绘窗 + WindowChrome | 顶部 40px 可拖拽标题区，1px 灰边框，Win32 窗口按钮自绘 | CaptionHeight=40；边框色 #FF808080；TitlebarVersionText 硬编码 v2.0.0 | 否 | 高（全屏常驻） | 必须。自绘窗要连带测 DPI 缩放/最大化/多屏（FlowVision2FlowVision.ViewsMainWindow.xaml:2-5,11,121） |
| 左侧 60px 导航轨 + 7 入口 | Devices / Logs / Charts / Scripts / Variables / Terminals 竖排图标+9px 文字，底部 Settings | 列宽固定 60；每项带 Left 弹出 ToolTip | 否 | 高 | 必须。这是全局工作流枢纽（MainWindow.xaml:14,27,38,49,60,71,82,94） |
| 顶栏（40px） | 品牌、版本、Beta 徽标、通知按钮、最小化/还原/最大化/关闭 | BetaPanel、NotificationsButton 默认 Collapsed；DownloadProgressBar Value=80（设计态残留） | 否 | 中 | 可选。通知/下载控件是空壳，可省（MainWindow.xaml:106-151,122,138-146） |
| AvalonDock 停靠区 | 多文档标签、浮动窗、分隔条，所有视图都作为 LayoutAnchorable 承载 | AllowMixedOrientation=True；GridSplitter 7px；主题 AlicatDockTheme | 否 | 高 | 必须。多图表/多终端并行是这个软件的核心用法（MainWindow.xaml:167-171） |
| 左抽屉复用 Toolbox + SettingsPanel | 同一实例在抽屉里切换显示，MinWidth=280 | Toolbox 与 SettingsPanel 叠放同格（后者覆盖前者） | 否 | 高 | 可选。可改为固定侧栏，但要保留「同一面板两用」的状态复位（MainWindow.xaml:154-160；WindowStateManager.cs:21-25） |
| 右抽屉 | MinWidth=350 / MaxWidth=500 空 Grid | **未实现**，无内容 | 否 | 低 | 不集成（MainWindow.xaml:161-163） |
| 背景水印 | 600px 品牌图，右下角，Opacity 0.11 | 0.11 | 否 | 低 | 可选（MainWindow.xaml:166） |
| 导航点击接线 | 7 个 NavTileClicked + Toolbox.Navigate(type) 切换列表 | — | 否 | 高 | 必须（MainWindow.xaml.cs:1958-1964,627,642） |
| 视图注入点 | SettingsPanel.Connect(manager) / Toolbox.Connect(manager) | — | 否 | 高 | 必须（MainWindow.xaml.cs:1570,1972） |
| 停靠面板激活 | 从 LayoutAnchorable 找到父 Pane 并激活 | — | 否 | 中 | 可选（MainWindow.xaml.cs:2381） |

### A.2 Toolbox：左栏项目列表（导航 + 增删改入口）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 6 类导航项数据源 | 按 DeviceType 分别订阅 Devices（Alicat/BASIS/CODA）、Terminals（仅 Modbus/BlueGiga/USConverters 连接）、Logs、Charts、Scripts、Variables | 每类一次 reactive 订阅，随窗口关闭 Dispose | 是（列表靠设备对象） | 高（53 引用） | 必须。注意 Terminals 只列三种连接类型（Toolbox.xaml.cs:630,650,670,690,702,726） |
| 搜索过滤 | 大小写不敏感 contains，限定当前 tab | 空串=全显；只匹配当前 NavItemType | 否 | 高 | 必须（Toolbox.xaml.cs:1201-1214；Toolbox.xaml:45） |
| 「+」新建项分发 | Terminals→直接开新终端并关抽屉；Devices→AddDeviceNew；其余→命名对话框 | 对话框预填「New + 单数类型名」，全选文本 | 否 | 高 | 必须（Toolbox.xaml.cs:1144-1177） |
| Variables 五类 | Numeric Expression / Condition Expression / Numeric Variable / Condition Variable / Device Variable | 固定 5 项（另含 CODA Device Variable 仅显示用） | 否 | 中 | 可选。表达式/变量体系工作量大，按是否做脚本决定（Toolbox.xaml.cs:617-624,1241-1287） |
| 双击编辑 / 单击查看 | Device→DeviceAdvancedDialogNew；BASIS/CODA 各自 Advanced 版；Log→EditLogDialogNew | 单例窗口（ShowUniqueChildWindow） | 是 | 高 | 必须（Toolbox.xaml.cs:640,660,680,711） |
| 项副标题 | 「DeviceID - ConnectionName」/ 变量类型名 | 无连接则空串 | 间接 | 中 | 可选（Toolbox.xaml.cs:1217-1239） |
| 列表容器样式 | ListViewItem 去背景去模板，仅留 ContentPresenter | MinWidth 280 | 否 | 中 | 可选（Toolbox.xaml:55-68） |

### A.3 SettingsPanel：设置侧栏

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| Run on Login | 写 HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Run，值名 FlowVision2.0 | 勾选态直接读注册表实际存在性；勾上写当前 exe 路径 | 否 | 低 | 不集成。替代实现应交给安装器/任务计划，别写 Run 键（SettingsPanel.xaml.cs:318-319,336,343-350） |
| Check For Updates | 开关，默认开 | 默认 true | 否 | 低 | 不集成（更新服务未核实）（Settings.cs:230；SettingsPanel.xaml.cs:342,399-406） |
| Auto-Resume Logs | 启动时恢复上次运行中的日志 | 默认 false | 间接 | 中 | 可选。日志是核心资产，这个开关有用（Settings.cs:225；SettingsPanel.xaml.cs:359-366） |
| Log Serial Data | 把串口读写原始数据写成 CSV | 默认 false | 是 | 中 | 可选。现场排障价值高（Settings.cs:224；SettingsPanel.xaml.cs:351-358） |
| Dark Mode | 明暗主题切换 | **默认 true（默认深色）** | 否 | 高 | 可选。默认值反直觉，若沿用需确认与产品预期一致（Settings.cs:226；SettingsPanel.xaml.cs:367-374） |
| Compact Menu | 紧凑/完整导航切换 | 默认 false | 否 | 低 | 不集成（Settings.cs:227；SettingsPanel.xaml.cs:383-390） |
| Polling Control 显示 | 是否显示轮询控制按钮 | 默认 false | 间接 | 低 | 可选（Settings.cs:228；SettingsPanel.xaml.cs:391-398） |
| Extended Device IDs | 允许设备 ID 含特殊字符 | 默认 false | 是（影响设备 ID 解析） | 低 | 可选。属协议口径，先确认替代实现是否支持（Settings.cs:229；SettingsPanel.xaml.cs:375-382） |
| Open Bootloader | 打开固件升级对话框 | 无 | 是 | 低 | 可选（见 B.7）（SettingsPanel.xaml.cs:407-413） |
| Master Reset | 恢复出厂设置 | 按钮直接调用 Manager.MasterReset()，此 lambda 内无确认框；内部是否二次确认**未核实** | 间接 | 低 | 不集成。危险动作，替代实现应改成显式命令 + 二次确认（SettingsPanel.xaml.cs:414-417） |
| License / Third-Party Notices | 打开 EULA、第三方声明 | 无 | 否 | 低 | 可选，合规需要（SettingsPanel.xaml.cs:418-441；EulaDialog.xaml.cs:106-132） |
| Feedback | 打开 alicat.com 联系页（硬编码 URL） | https://www.alicat.com/about-us/contact-us/ | 否 | 低 | 不集成（SettingsPanel.xaml.cs:442-453） |
| Restart / New Instance | Restart 置 RestartOnClose 后关窗；New Instance 再启动一份 | 无 | 否 | 低 | 可选（SettingsPanel.xaml.cs:454-476） |
| Changelog 入口 | 点版本号打开版本变更视图 | — | 否 | 低 | 可选（SettingsPanel.xaml.cs:324-335；ChangelogView.xaml） |

### A.4 TerminalView：裸串口终端

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 端口 + 波特率 + Connect | 选端口/波特率后建立 Modbus 串口连接 | 波特率取 BaudRates.Standard 五档 {9600,19200,38400,57600,115200}，**默认 19200**；端口来自 ModbusConnection.Ports | 是 | 高（18 引用） | 必须。裸终端是现场排障主力面（TerminalView.xaml:16-28；TerminalView.xaml.cs:1015-1027） |
| 超时覆盖 | 勾选后用手填超时替代默认，仅对 Modbus 生效 | 默认文本 1000 ms；勾选才显示输入框；非 Modbus 忽略 | 是 | 中 | 可选。建议直接做成可见设置而非隐藏开关（TerminalView.xaml:35-38；TerminalView.xaml.cs:494,1029-1036） |
| Auto Clear Input | 每次发送后清空输入框 | **默认勾选** | 是 | 中 | 可选（TerminalView.xaml:45；.cs:476,617） |
| Show Live Communication | 显示设备侧实时通信 | 默认不勾 | 是 | 中 | 可选（TerminalView.xaml:50；.cs:477,1107-1111） |
| 清屏 / 字体切换 / 字号± / 复制终端 | 快捷键 Shift+Backspace 清屏；字体 Consolas↔Proxima | 字号与字体不入设置，重启回默认 | 是 | 中 | 可选（TerminalView.xaml:56-60；.cs:1048-1059） |
| 输入 + Send | 发送一行命令，Enter 亦可 | 输出区只读、Consolas 13 | 是 | 高 | 必须（TerminalView.xaml:64,95-96） |
| 浮动连接面板 | 仅「浮动连接」显示端口/波特率，且浮动连接不能复制终端 | 由 DeviceManager.FloatingConnections 判定 | 是 | 中 | 可选（TerminalView.xaml.cs:1012-1014） |

### A.5 LogsView：数据记录视图

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 日志卡片流 | 每个日志一块卡片，竖排 WrapPanel 自动换列 | MinWidth 400 / MinHeight 200；卡片内容由 code-behind 生成（20.8 KB） | 间接（记录设备数据） | 高（22 引用） | 必须。数据记录是这个软件的核心价值，但卡片布局细节**未展开核实**（LogsView.xaml:2,25） |
| 顶栏标题 + 齿轮 | 标题「Logs」+ 右侧 EditLogs | EditLogs 默认 **Collapsed**（死控件，点击只挂了一个处理器） | 否 | 低 | 不集成。编辑入口实际在 Toolbox 双击 / EditLogDialogNew（LogsView.xaml:9-20；LogsView.xaml.cs:247） |

### A.6 ChartView：实时曲线（★ 商业库依赖）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| SciChart 曲面 + FastLine 序列 | 代码构造 SciChartSurface、FastLineRenderableSeries、XyDataSeries<TimeSpan,double> | 依赖 SciChart（ABT Software，商业授权）；单文件 code-behind 121 KB | 间接 | 高（16 引用） | **不集成（不可直接移植）**。功能必须，但实现要自绘/换开源库（ChartView.xaml.cs:1743,928-946） |
| 采样率 Rate | 图表刷新间隔，ms | **默认 50 ms**（TimeSpan.FromMilliseconds(50)），文本框解析为 int | 间接 | 高 | 必须。50 ms 意味着 ~20 Hz 重绘，是性能设计的硬约束（ChartView.xaml:174；ChartView.xaml.cs:1552,557） |
| 8 个显示开关 | 自动跟随 X、自动缩放 Y、标签、图例、拖拽平移、范围选择器、X 轴缩放、Y 轴缩放 | 前 5 个 + 两个缩放默认勾选；范围选择器默认不勾 | 否 | 中 | 可选。按目标用户裁剪（ChartView.xaml:177-186） |
| 缩放/复位/框选/保存图片/刷新/复制 | 保存图片=Surface.ExportToBitmapSource + SaveFileDialog | PNG；其余无参数 | 否 | 中 | 「保存图片」可选（导出证据用），其余可选（ChartView.xaml:189-195；ChartView.xaml.cs:2377-2378） |
| 每序列点数上限 | MaxPointsPerSeries = max(设置值, 1000) | 默认 500000，最小 1000；常量见 Settings | 否 | 高 | 必须。这是内存/丢点行为的边界，替代实现要定同口径（FlowVision2FlowVision.ModelSettings.cs:30-32,232；ChartView.xaml.cs:1739） |
| 状态灯 + 错误文案 | 序列错误（ChartSeriesError）显示在标题行 | StatusLight 9×9；ErrorDetail 默认 Collapsed | 间接 | 中 | 可选（ChartView.xaml:156-157） |

### A.7 ScriptView：脚本运行视图

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| Run / Stop Script | 运行脚本，运行中把 Run 换成 Stop、显示 Elapsed | 无超时；运行态切换按钮可见性 | 是（脚本操作设备） | 中（18 引用） | 可选。取决于是否做脚本体系（ScriptView.xaml:26-41；ScriptView.xaml.cs:230-232） |
| 重复运行确认 | 同一脚本已在其它窗口运行时弹 Yes/No 确认 | 文案：Running a Script multiple times may produce conflicts | 是 | 低 | 可选。这是真实事故防线，做脚本就该有（ScriptView.xaml.cs:138-142） |
| Elapsed 计时 | 运行时长，天/时/分/秒 | 初始 00:00:00 | 否 | 中 | 可选（ScriptView.xaml:42-45；.cs:165） |
| Device Timing 弹层 | 运行脚本时延迟或暂停全体设备轮询 | Delay 默认 0 ms；Stop 开关默认关；文案明示「not saved on exit」 | 是 | 低 | 可选。设计上很聪明（脚本独占串口），但状态不持久（ScriptView.xaml:48-67,58,63） |
| 时间戳开关 | 每行加时间戳 | 默认关 | 否 | 中 | 可选（ScriptView.xaml:68） |
| 清屏/字体/字号/复制脚本 | 与终端一致 | — | 否 | 中 | 可选（ScriptView.xaml:69-73） |
| 进度输出区 | 只读 TextBox，Consolas 13，行高 16 | — | 否 | 高 | 必须（若做脚本）。可观测性是脚本可用前提（ScriptView.xaml:77） |

## B. 对话框

### B.0 添加设备族：先分清死代码

| 项 | 结论 | 证据 |
|---|---|---|
| 活跃：AddDeviceNew | Window + MVVM，四状态向导，内嵌 Wired/BT 两个 UserControl | AddDeviceNew.xaml.cs:15,27-30；AddDeviceNew.xaml:47,50；Toolbox.xaml.cs:1154 |
| 活跃：AddDeviceWiredNew | 有线录入表单（ID/波特率可区间、端口多选） | AddDeviceWiredNew.xaml:20-266 |
| 活跃：AddDeviceBluetooth | 原生 BLE + BlueGiga BB9 双列表 | AddDeviceBluetooth.xaml:15-104 |
| 死代码：AddDevice / AddDeviceWired | UserControl，95 KB / 96 KB code-behind，全树 0 调用点 | AddDeviceWired.xaml.cs:35,2030；grep「new AddDevice(」=0 |

### B.1 AddDeviceNew：添加设备向导

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 入口二选一 | 有线 / 蓝牙两个 140×140 大按钮 | NothingSelected 时显示 | 是 | 高（8 引用） | 必须等价流程（AddDeviceNew.xaml:28-45） |
| 五状态机 | NothingSelected→WiredSelected→BluetoothSelected→SelectionOverlayShown→AddingOverlayShown | 靠布尔属性 + 转换器切面板，无显式状态枚举 | 是 | 高 | 必须。状态机清晰，值得照结构重写（AddDeviceNew.xaml:28,46,49,52,99） |
| 搜索结果多选 | 列表项：勾选框 + DeviceID + Model + ConnectionName；底部按钮文案 ActionVerb，CanContinue 控制可用 | 支持多选后一次加入 | 是 | 高 | 必须（AddDeviceNew.xaml:57-97） |
| 添加中遮罩 | 转圈 / 成功对勾 / AlertRemove 失败图标 + AddingStatus + Cancel | 三态：AddingDevice、AddSuccessful、CancelVisible | 是 | 高 | 必须（AddDeviceNew.xaml:99-123） |
| 返回 | 从子面板退回二选一 | BackVisible 控制 | 否 | 中 | 可选（AddDeviceNew.xaml:125-130） |
| 关闭时 BLE 清理 | 关窗时找出 Gatt.IsConnected 的设备并逐个 GATT.Disconnect，同时恢复扫描 | 先 ScanToggleAction(true) 再断开 | 是 | 必须 | **必须复刻**。否则 BLE 连接泄漏、下次扫描扫不到（AddDeviceNew.xaml.cs:32-55） |
| 有线：Device ID 区间 | 单值/区间切换，起止两个输入框 | ToggleDeviceIDRange；HasDeviceIDRange | 是 | 高 | 必须。现场批量加设备靠这个（AddDeviceWiredNew.xaml:20-53） |
| 有线：波特率区间 | 起止两个下拉，支持枚举区间 | 取 BaudRates.Standard 五档，**默认选中 19200** | 是 | 高 | 必须（AddDeviceWiredNew.xaml:67-96；AddDeviceViewModel.cs:3843-3863） |
| 有线：端口多选覆盖层 | Available Ports 列表 + 全选/反选 + 刷新 + Confirm | 1 个→显示端口名；全选→显示「All Ports」；0 个→视为错误 | 是 | 高 | 必须（AddDeviceWiredNew.xaml:190-266；AddDeviceViewModel.cs:3866-3881） |
| 有线：可选名 + 高级区 | 默认收起，展开才出现 Name 与 Timeout | Timeout **默认 350 ms**；Name 可空（占位 optional） | 是 | 中 | 可选（AddDeviceWiredNew.xaml:129-131,162-164,181-187；AddDeviceViewModel.cs:2534） |
| 记住最近串口 | 添加成功后写入 Settings.MostRecentCOMPort | 默认空串 | 是 | 中 | 可选（AddDeviceViewModel.cs:1470；Settings.cs:231） |
| 端口占用检查 | 加设备前判断端口已被 FlowVision 其它设备占用 | PortIsInUse(...) | 是 | 高 | 必须。否则会出现两个设备抢一个 COM 口（AddDeviceViewModel.cs:702） |
| 蓝牙面板 | 原生 BLE 列表（RSSI 信号格 + Name/Model/Serial，Model/Serial 有 updating 小转圈）+ BB9 列表 + 「Searching for devices...」+ STOP + Scan Again + 自定义名 + Add | 双传输并存 | 是 | 中 | 可选。只用串口的替代实现可整段砍掉（AddDeviceBluetooth.xaml:15-104） |

### B.2 DeviceAdvancedDialogNew：设备设置（全树 74 引用，最重要的设置面）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 左导航 + 右内容 | 五个分区：Connection / Measurements / Control / Totalizer / Memory | NavMenu 为 ListView，SelectedItem.Tag 送进 ContentPresenter | 是 | 高（74 引用） | 必须，但**建议改成按设备能力动态生成**，别照抄固定五分区（DeviceAdvancedDialogNew.xaml:31-40,282） |
| Connection | 设备名、连接类型（隐藏）、COM 口、波特率、Device ID、Polling Rate(ms)、「Save values to device」开关 | 该开关 **默认 False**；连接类型 ComboBox 常驻 Collapsed | 是 | 高 | 必须（DeviceAdvancedDialogNew.xaml:43-56） |
| Measurements：单位 | 压力/温度/体积流量/质量流量/总体积/总质量 六个下拉 | 6 个单位下拉 | 是 | 高 | 必须（DeviceAdvancedDialogNew.xaml:80-85） |
| Measurements：平均 | Flow Avg (ms) / Pressure Avg (ms) | 两个文本框 | 是 | 中 | 可选（DeviceAdvancedDialogNew.xaml:93-94） |
| Measurements：STP / NTP | STP（°C / ATM）、NTP（°C / ATM） | 4 个文本框 | 是 | 中 | 可选。标准状态换算是气体流量核心概念（DeviceAdvancedDialogNew.xaml:97-108） |
| Control：设定源与类型 | Setpoint Source、Setpoint Type | — | 是 | 高 | 必须（DeviceAdvancedDialogNew.xaml:131-132） |
| Control：Valve Offset | 阀门零点偏移百分比，超大字号输入（28px） | 无范围限制在 XAML，靠后端校验 | 是 | 中 | 可选（DeviceAdvancedDialogNew.xaml:140-141） |
| Control：Setpoint Ramp Rate | 设定值斜坡速率 + 流量单位 + 时间单位下拉 | 三件套：数值、自动单位文本、时间单位 | 是 | 中 | 可选（DeviceAdvancedDialogNew.xaml:149-152） |
| Control：PID | PID 类型下拉 + P/D/I 三个 24px 输入 | I 标签固定为 I（ILabel） | 是 | 高 | 必须（DeviceAdvancedDialogNew.xaml:160-169） |
| Control：Auto Tare | 启用开关 + 延迟（秒） | Toggle 无默认 IsChecked（默认关） | 是 | 中 | 可选（DeviceAdvancedDialogNew.xaml:179-182） |
| Totalizer | 累计器类型下拉 | — | 是 | 中 | 可选（DeviceAdvancedDialogNew.xaml:206） |
| Memory/EEPROM | Save Setpoint、Save Gas 两个开关 | 无默认 IsChecked（默认关） | 是 | 中 | 可选。写 EEPROM 有寿命与「设错难回滚」风险（DeviceAdvancedDialogNew.xaml:232,236） |
| Refresh / Remove / 未连接提示 | 右上刷新、删除设备、NotConnected 状态标签 | Remove 文案红色 #A51219 | 是 | 高 | 必须（DeviceAdvancedDialogNew.xaml:252,258,275-277） |
| 分区级 Apply/Cancel | 五个分区各有独立的 Apply/Cancel，无全局保存 | 共 5 组按钮，各自提交 | 是 | 高 | 必须但**建议改**：分区独立提交容易出现「一半已写设备、一半未写」的不一致（DeviceAdvancedDialogNew.xaml:60-61,112-113,187-188,211-212,242-243） |

### B.3 COMPOSERDialog：自定义混合气（21 引用）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 已存配比列表 | 每项显示 Gas.ID / Name / ConstituentsString + 删除按钮 | 空态显示「No mixtures added to device」 | 是 | 中 | 可选（COMPOSERDialog.xaml:47-69） |
| 新建配比 | 名称 + 编号 + 气体下拉 + 百分比 + Balance 一键配平 + Add + 组分明细列表 | 组分明细每条可删；百分比单位 % | 是 | 中 | 可选（COMPOSERDialog.xaml:84-109） |
| 非法配比反馈 | NewMixInvalidText 文本 + NormalizeMixButton（配比归一化） | 两者默认 Collapsed，校验失败才出现 | 是 | 中 | 可选（COMPOSERDialog.xaml:76-77） |
| 设备容量上限提示 | MaxGasesPanel：「Maximum mixtures added to device」 | 上限值由设备返回，XAML 内无常量 | 是 | 低 | 可选（COMPOSERDialog.xaml:116-118） |

### B.4 ControlOptimizationDialog：PID 自整定（52 KB XAML + 96.7 KB VM，13 引用）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 三页签 | Optimize / Check Response / Tips，SelectTab 带参数切换 | RelayCommand<string>，选中项高亮靠 DataTrigger | 是 | 中 | 可选（ControlOptimizationDialog.xaml:51,79,108；VM:1289） |
| Optimize For 五档 | Target Time Constant / Maximum Versatility / Versatility / Response Speed / Maximum Response Speed | **默认 Response Speed** | 是 | 中 | 可选（VM:1279,2252-2259） |
| Target (ms) | 仅当选择 TargetTimeConstant 才显示 | 可见性由 SpeedMode 决定 | 是 | 中 | 可选（ControlOptimizationDialog.xaml:157；VM:2078） |
| 高级设置 | Algorithm 三档（Automatic / Force PDF / Force PD2I）+ Max Flow Rate + 说明文案 | 默认收起 | 是 | 低 | 可选（ControlOptimizationDialog.xaml:165-167；VM:2260-2267） |
| Start / Pause / Resume / Abort | 优化运行控制，按钮随运行/暂停态切换 | 前置条件写死提示「Must be controlling on flow」 | 是 | 中 | 可选（ControlOptimizationDialog.xaml:169-177） |
| 结果表 | 目标/时间戳 + Duration、Variable、Algorithm、Valve ID/Dir/Drive% + Delay/Constant/Rise/Bandwidth/Overshoot/Noise + AF/AL 的 P/I/D | 按 Timestamp 降序 | 是 | 中 | 可选（ControlOptimizationDialog.xaml:230-282；VM:2271-2273） |
| 实时四曲线 | Setpoint / Process / Pressure / Valve Drive，各带颜色选择器与显隐按钮 | SciChart TimeSpanAxis，AutoRange=Once | 是 | 中 | **不集成（SciChart）**，曲线功能另实现（ControlOptimizationDialog.xaml:311-418） |
| Check Response | 起始/目标设定值 + 采集时间(秒) + Run + 结果含 Notes 与「结果可能不可靠」标记 | 起始设定值在 Analog 源时只读 | 是 | 中 | 可选（ControlOptimizationDialog.xaml:445-503） |
| 导出 CSV | 两个页签各一个「Export to CSV」 | 文件名 <device>_ControlResponseHistory.csv，导出到桌面 | 否 | 低 | 可选。注意「导出到桌面」是硬编码行为（VM:2243-2245） |
| 历史持久化 | 结果写回 device.OptimizationHistory / ResponseAnalysisHistory，按 ID 去重 | 打开对话框时加载历史 | 是 | 中 | 可选（VM:2278-2293） |
| 250 ms 计时器 | 运行中刷新耗时与曲线 | Observable.Interval(250ms) | 否 | 中 | 可选（VM:496） |

### B.5 AnalogIOConfigDialog + FourTwentyWiring（11 引用）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 模拟输入配置 | 动态生成每个模拟输入的配置行，Apply 返回 AnalogIOConfigResult(AnalogConfig, bool FourTwenty) | 加载中显示圆环进度；无输入显示「No Analog Inputs」 | 是 | 低 | 可选。只对带模拟 IO 的机型有意义（AnalogIOConfigDialog.xaml:3-18；AnalogIOConfigResult.cs:7-27） |
| 4-20 mA 接线图 | Basic / Advanced 两页大图（925×600） | 图片资源 /Alicat.WPF;component/FourTwentyBasic.png | 否 | 低 | 不集成（纯静态图，且是厂家资料）（FourTwentyWiring.xaml:3-14） |

### B.6 EditScriptDialogNew / ManageLogsDialog

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 脚本名 + 动作列表 | 名称输入 + 「Actions」区（VirtualizingStackPanel）+ Add | 列表可滚动 | 否 | 中（20 引用） | 可选（EditScriptDialogNew.xaml:28,34-42,49） |
| 脚本增删改与导入导出 | Apply / Cancel / Delete / Export / Import / Clone | 导入导出格式**未读**（应为序列化 JSON） | 否 | 中 | 可选（EditScriptDialogNew.xaml:54-63） |
| 日志管理（旧式） | 列表 + 名称输入 + Add + Edit/Delete | 列表高 300，面板 MinWidth 350/250 | 是 | 低（7 引用） | 不集成。功能与 Toolbox 内联新建/编辑重复，疑似历史入口【推测】（ManageLogsDialog.xaml:5-21） |

### B.7 Bootloader：固件升级（22 引用）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 目标选择 | COM 口 / Device ID / 波特率 三个下拉 | 波特率 8 档（含 2400~460800），Bootloader 专用档 7 档 | 是 | 低 | 可选。固件升级通常归厂家工具（Bootloader.xaml:128-137；VM:839-848） |
| 固件文件 | 固件下拉（扫描目录）+ Browse | 目录 = <state>/Firmware_Files | 是 | 低 | 可选（Bootloader.xaml:140-153；VM:423） |
| 高级选项 | Bootloader 波特率（可 Clear=沿用连接波特率）、「Allow the maximum baud rate (460800)」、开始编程时清空日志 | 三项都有明示风险文案 | 是 | 低 | 可选（Bootloader.xaml:83-108） |
| 会话日志 | 逐行 Message，IsError 变红；字号 10~22（步进 1）；Ctrl+C 复制、Ctrl+A 全选、右键「Copy full diagnostic log」（含列表里看不到的串口流量）、「Save Debug Log」 | LogFontSizeMin 10 / Max 22 / Step 1 | 是 | 低 | 可选，但**「复制完整诊断日志」+「保存调试日志」这两个动作值得抄到任何设备工具里**（Bootloader.xaml:35-42,170-211；VM:427-431） |
| 编程执行 | Program Device + 进度条(%) + Status（成功绿/失败红）+ OK 确认 + 折叠日志 | 状态文案：Starting / Firmware update successful / Failed | 是 | 低 | 可选（Bootloader.xaml:222,235-255；VM:169,242,256） |
| 编程前释放串口 | 先打日志「Releasing COM port from FlowVision devices...」再升级 | 顺序不可颠倒 | 是 | 低 | **必须（若做升级）**。否则端口被占用直接失败（VM:208） |

### B.8 EulaDialog：许可协议（16 引用）

| 功能 | 作用 | 默认值/限制 | 依赖硬件 | 频率判断 | 集成建议 |
|---|---|---|---|---|---|
| 首启接受流程 | 勾选「I have read and accept...」才解锁 Accept，否则只能 Decline | 阻塞式 ShowDialog，返回 bool；窗口强制 Topmost 抢焦点 | 否 | 一次性 | 可选，合规需要（EulaDialog.xaml.cs:59-104；App.xaml.cs:376-380） |
| 只读查看 / 第三方声明 | 同一对话框复用：只读文本 + 外部 THIRD-PARTY-NOTICES.txt（读失败弹 MessageBox） | 第三方声明用 Consolas 12 | 否 | 低 | 可选（EulaDialog.xaml.cs:106-132；Eula.cs:48） |
| 协议版本指纹 | 版本 = 规范化文本 SHA-256 前 8 位 hex；接受版本存 Settings.AcceptedEulaVersion | 默认空串（等于未接受） | 否 | 一次性 | 可选，机制很省事，推荐复用（Eula.cs:37-42；Settings.cs:207-217） |
| 协议正文来源 | 嵌入资源 FlowVision.EULA.txt（11.6 KB） | 资源名硬编码 | 否 | — | 可选（Eula.cs:11,18） |

### B.9 其余对话框（存在，本次未展开，避免结论空转）

| 对话框 | 已知 | 证据 |
|---|---|---|
| EditBASISDeviceDialog / EditCODADeviceDialog | 各 2.2 KB xaml，BASIS/CODA 设备的名称与连接编辑 | FlowVision2FlowVision.Views.DialogsEditBASISDeviceDialog.xaml；…EditCODADeviceDialog.xaml |
| EditChartDialogNew (15 KB) / EditChartSeriesDialogNew (5.3 KB) | 图表与序列配置（ChartView 齿轮入口） | ChartView.xaml:160-162 |
| EditLogDialogNew (18.7 KB) | 日志配置；由 Toolbox 双击日志打开 | Toolbox.xaml.cs:711 |
| EditCustomValueDialogNew (4.1 KB) | 自定义值/表达式编辑（Variables） | Toolbox.xaml.cs:618-624 对应类型 |
| BASIS/CODA DeviceAdvancedDialogNew | 与 DeviceAdvancedDialogNew 同构的分机型版本（21/28.6 KB xaml，165/257 KB cs） | FlowVision2FlowVision.Views.DialogsBASISDeviceAdvancedDialogNew.xaml.cs 等 |
| Alicat.WPF 旧对话框族 | ManageDevices / ManageIODevices / ManageScripts / ManageCustomValues / ManageUserEvents / EditDevice / EditCustomValue / EditScript / EditUserEvent / DeviceAdvanced(300 KB cs) | Alicat.WPFAlicat.WPF.Views.Dialogs*；是否仍被调用**未核实** |

## C. ViewModel 命令与属性（要点，不逐条列表）

- 基础设施缺口：只有同步 RelayCommand，没有 AsyncRelayCommand、没有 CanExecute 主动失效通知（RelayCommand.cs:12-44）。替代实现建议直接用 CommunityToolkit.Mvvm，别复刻这套。
- AddDeviceViewModel（165 KB）：TimeoutMS 默认 350 ms（AddDeviceViewModel.cs:2534）；LoadBaudRates 取 BaudRates.Standard，默认优先选 19200 否则取第一项（3843-3863）；RefreshPorts / SelectPorts(兼容旧名) / ConfirmSelection 三个命令（3146,3161,3866）；SelectedPorts 文本缓存 + HasPortRange（3202-3211,3874-3879）；最近串口写回 Settings（1470）。
- BootloaderViewModel（39.7 KB）：BaudRates 8 档、BootloaderBaudRates 7 档（BootloaderViewModel.cs:839-848）；LogFontSize 10~22 步进 1（427-431）；FirmwareFiles 集合来自 <state>/Firmware_Files（423,485）；ProgramFirmware 调用点（231）；AllowMaxBaud 开关（573-582）；Status/ProgressText 文案（676-703）。
- ControlOptimizationViewModel（96.7 KB）：10 个命令（VM:1289-1305）；输入以字符串属性承载再解析（TargetTimeConstantInputValue 等，1349-1401）；SpeedModes/Algorithms 生成（2252-2267）；两个历史集合 + CollectionView 降序（2268-2273）；CSV 导出（2243-2245）；250 ms 计时器（496）。
- WindowStateManager：抽屉开合，关闭时复位导航块并关掉 Toolbox 内对话框（WindowStateManager.cs:11-42）——这个「关抽屉顺手关对话框」的细节容易漏。
- 业务主体不在 ViewModel：AppManagerFV（241 KB）持有 Settings/DeviceManager/LogManager/ChartManager/MessageManager，各视图只做接线。集成时不要指望「从 ViewModel 读业务规则」。

## D. 样式与本地化资源（要点）

- **无本地化**：67 个 xaml、0 个 .resx，界面字符串全部硬编码英文（例：MainWindow.xaml:31 「Devices」、SettingsPanel.xaml:36-37「Run on Login」/说明文案、SettingsPanel.xaml:109「Restores FlowVision to default factory settings」）。中文替代实现必须自建字符串资源层（Resx 或 JSON），否则无法维护。
- 主题字典：Alicat.WPFstyles 下 darktheme.xaml 与 lighttheme.xaml 均为 7429 B（对称，说明明暗成对改）、fusionflowcolors.xaml 7329 B、alicatcolors.xaml 6546 B、styles.xaml 11727 B、converters.xaml、markdownstyles.xaml、alicatlogos.xaml 9590 B、materialdesignstyles.xaml 152030 B（MaterialDesignInXAML 全量打包，体积占比最大）。
- 停靠主题：FlowVision2stylesalicatdocktemplates.xaml 29276 B + alicatdocktheme.xaml 660 B，另有代码版主题 AlicatDockTheme.cs 8034 B（MainWindow.xaml:169 使用）。
- 颜色取用方式：全用 DynamicResource 语义键——Background-0..5、AlicatPrimary、AlicatText、AlicatTextD1/D2/D3、AlicatSuccess、AlicatError、AlicatWarning、AlicatGray/GrayD1/L2、Background-L1/L3、Triadic2（证据：MainWindow.xaml:2,17,35；TerminalView.xaml:2,12,56；ControlOptimizationDialog.xaml:58,169,176）。这套键名是跨两代 UI 的稳定契约，值得沿用而不是用具体色值。
- 转换器：Alicat.WPF.Util 提供 BoolToVisibility / OppositeBoolToVisibility / StringEmptyToCollapsed / ColorToSolidBrush / BrushToColor / DoubleToThickness / IntToFlowAverageMS 等；XAML 里另有内联实例（MainWindow.xaml:8 OppositeBoolToVisibilityConverter；AddDeviceNew.xaml:5-6 两个转换器）。
- 第三方 UI 依赖（4 个，全部影响可移植性）：MaterialDesignInXAML（mui: * 前缀，全项目）、AvalonDock / Dirkster99（ad:，MainWindow.xaml:2,167）、SciChart（s:，ChartView.xaml:2 与 ControlOptimizationDialog 曲线）、Microsoft.Xaml.Behaviors（b:Interaction，AddDeviceNew.xaml:73-77；AddDeviceWiredNew.xaml:107,193）。
- 字体：Proxima Nova OTF 随包（Alicat.WPFproximanova.otf / proximanovabold.otf，128 KB 级），等宽用系统 Consolas（TerminalView.xaml:64）。**商用字体随包分发需确认授权**。
- 缺口登记建议：0 resx + 商业字体 + SciChart 授权，这三条应进 procedures/GAPS.md 或项目风险清单（本次未写中心，仅在此提出）。

## E. 关键发现与集成优先级

1. **两代 UI 并存，旧添加设备流程是死代码**（AddDevice/AddDeviceWired 各约 95 KB code-behind，0 调用点）。活跃路径是 AddDeviceNew（Window+MVVM）内嵌 AddDeviceWiredNew/AddDeviceBluetooth。照旧类写会白做，照新类写才与出厂行为一致（AddDeviceNew.xaml.cs:15,27-30；AddDeviceWired.xaml.cs:35）。
2. **没有任何本地化基础**：0 个 .resx、全部英文硬编码。若替代实现要中文，字符串资源层必须从第一天就立，否则后期返工（MainWindow.xaml:31；SettingsPanel.xaml:36-37）。
3. **图表是最大外部依赖**：ChartView 121 KB code-behind + SciChart 商业库，默认 50 ms 采样、上限 500000 点/序列（Settings.cs:30-32,232；ChartView.xaml.cs:1552,1739,1743）。功能必须做，但代码不可直接移，替代实现要定自己的渲染与丢点策略。
4. **设备设置面极宽且是核心**：DeviceAdvancedDialogNew 五分区（Connection/Measurements/Control/Totalizer/Memory）+ 5 组独立 Apply/Cancel，全树 74 引用（DeviceAdvancedDialogNew.xaml:31-40,60-61,112-113,187-188,211-212,242-243）。建议不要照抄，改成「按设备能力动态生成 + 单一提交」，可同时消除分区半提交的不一致风险。
5. **工作流骨架值得整体沿用，危险动作要重做**：无边框自绘窗 + AvalonDock 多文档停靠 + 左抽屉复用 Toolbox/SettingsPanel 构成主工作流（MainWindow.xaml:14,154-171）；但 Master Reset 在按钮回调里直接调 Manager.MasterReset()（SettingsPanel.xaml.cs:414-417）、分区独立提交、以及 AddDeviceNew 关闭时的 BLE GATT 断连清理（AddDeviceNew.xaml.cs:32-55）三处必须按「显式确认 / 单一提交 / 必做清理」重新设计。

---
附：本次未完成项（供下一个 agent 接手，避免重复劳动）
- MainWindow.xaml.cs（114 KB）只抽查了导航接线与连接点，未逐段读；窗口布局持久化（AvalonDock layout 保存/恢复）、快捷键表、通知通道未核实。
- LogsView.xaml.cs（20.8 KB）的日志卡片生成逻辑未读，卡片字段与实时刷新机制未核实。
- EditLogDialogNew / EditChartDialogNew / EditChartSeriesDialogNew / EditCustomValueDialogNew 仅确认存在与入口，未展开字段。
- 样式字典（尤其 materialdesignstyles.xaml 152 KB）只做了资产盘点，未核树内 key 覆盖关系。
- DeviceAdvancedDialogNew.xaml.cs（329 KB）的校验规则与写设备顺序未读，「Save values to device」的实际语义未核实。
