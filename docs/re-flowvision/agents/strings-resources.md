# FlowVision 2.2.1 功能文案目录（资源字符串 / 本地化）

> 读者：alisat-flow-console（FlowVision 替代实现）的开发者与 agent。
> 用途：把新版本（2.2.1）程序集中**全部可读资源文案**登记成"功能文案目录"，用于复刻界面措辞、判断功能点在 UI 上如何自述、确认产品是否具备本地化能力。
> 唯一事实来源：runtime/flowvision/re/decompiled/new（只读）。文中所有 文件:行号 均相对该目录；程序集内嵌资源清单来自对 runtime/flowvision/re/new/*.dll 的只读反射枚举（无行号，已标注来源）。
> 中文列是 agent 按术语词表给出的**参考译名**——产品本身没有中文资源（见 §1）。

## 1. 结论速览

| # | 结论 | 证据（decompiled/new 相对路径） |
|---|---|---|
| 1 | **无应用级本地化资源**：三个自制程序集（FlowVision2 / Alicat.WPF / Alicat.Core）无 .resources 字符串表；全树 grep ResourceManager / Properties.Resources / .resx = 0 命中 | FlowVision2/FlowVision.Model/Eula.cs:18 与清单枚举结果 |
| 2 | 17 个语言目录（zh-Hans, zh-Hant, de, fr, ja …）**只含第三方 AvalonDock.resources.dll**，没有 Alicat/FlowVision 资源 → 界面文案是**纯英文硬编码**；旧版同样 0 个 CJK 字符 | re/new/zh-Hans/AvalonDock.resources.dll (6144 B) |
| 3 | 文案载体 = 67 个 XAML（BAML 解包）+ 972 个 .cs 字面量；XAML 逻辑名在 csproj 被改写为小写路径，即资源名分组依据 | FlowVision2/FlowVision2.csproj、Alicat.WPF/Alicat.WPF.csproj |
| 4 | 真正的"资源表"在代码里：统计项 83、单位 108（22 类）、气体 127、设备错误码 44 | Alicat.Core/Alicat.Core.Data/FeatureProperties.cs:183-265, 765-1196；Alicat.Core/Alicat.Core.Data/MolboxErrors.cs:12-55；FlowVision2/FlowVision.Model.gas_densities.json:1-1272 |
| 5 | 共提取 3943 条可读候选（唯一 2267 条），过滤技术串 2022 条；XAML 文案唯一 338 条 | 见 §4 统计与 strings/*.txt |

## 2. 方法与复现

1. 程序集清单资源：PowerShell 5.1 只读反射，不执行目标代码——
   $a=[Reflection.Assembly]::ReflectionOnlyLoadFrom("re/new/FlowVision2.dll"); $a.GetManifestResourceNames()
   结果：FlowVision2.g.resources、FlowVision.Model.gas_densities.json、FlowVision.Model.gas_densities_nonstandard.json、FlowVision.EULA.txt。
2. XAML 文案：逐行解析 Text/Content/Header/Title/ToolTip/Caption/Watermark/PlaceholderText/Label 属性与文本节点，跳过 {Binding} 等标记扩展。
3. C# 文案：提取字符串字面量并按上下文分类（赋给 Text/Content/… = 界面；MessageBox.Show/ShowYesNo/Notification/MessageManager = 对话；throw new = 异常；(n, "…") = 错误码表），过滤 DLL 名、资源键、SQL、路径、正则、字体名。
4. 结构化词表：解析 new Statistic(Category.X, id, "长名", "短名") 与 new UnitOfMeasure(Category.X, id, "符号", kind, "全名")；气体 JSON 按 ID/NameShort/NameLong 解析。
5. 中间脚本与数据未写入仓库（只读任务）；完整清单见 runtime/flowvision/re/strings/*.txt。

## 3. 资源清单

### 3.1 程序集内嵌资源（清单枚举，无行号）

| 程序集 | 资源名 | 类型 | decompiled 中的可读对应物 |
|---|---|---|---|
| FlowVision2.dll (2.2.1.0) | FlowVision2.g.resources | WPF BAML 容器（全部页面 + 图片/字体） | 67 个 *.xaml |
| FlowVision2.dll | FlowVision.Model.gas_densities.json | 127 条标准气体密度表 | FlowVision2/FlowVision.Model.gas_densities.json:1 |
| FlowVision2.dll | FlowVision.Model.gas_densities_nonstandard.json | 非标混合气表（同上格式） | FlowVision2/FlowVision.Model.gas_densities_nonstandard.json:1 |
| FlowVision2.dll | FlowVision.EULA.txt | 许可协议全文（11,649 B） | FlowVision2/FlowVision.EULA.txt:1 |
| Alicat.WPF.dll | （无文本资源） | BAML + 位图/字体 | Alicat.WPF/images/logolarge.png:1、Alicat.WPF/proximanova.otf |
| Alicat.Core.dll | （无） | 纯代码 | — |

### 3.2 卫星（本地化）程序集

| 语言目录（17 个） | 内容 | 结论 |
|---|---|---|
| ca-ES, cs-CZ, de, es, fr, hu, it, ja, ko, nl-BE, pl, pt, ro, ru, sv, zh-Hans, zh-Hant | 每个目录仅 AvalonDock.resources.dll（6,144–6,656 B） | 第三方停靠库自带的界面翻译，**与本产品文案无关**；Alicat/FlowVision 无语言卫星程序集 |

### 3.3 非文本资源资产

| 资源 | 说明 | 证据 |
|---|---|---|
| banner.png / splash.png / app.ico / images/logolarge*.png | 品牌与启动图 | 文件存在 |
| fourtwentybasic.png / fourtwentyadvanced.png | 4–20 mA 接线示意（FourTwentyWiring 对话框） | Alicat.WPF/Alicat.WPF.Views.Dialogs/FourTwentyWiring.xaml:1 |
| proximanova.otf / proximanovabold.otf | 品牌字体，XAML 以 {StaticResource Proxima} 引用 | FlowVision2/FlowVision.Views/SettingsPanel.xaml:14 |

## 4. 覆盖统计（按命名空间）

| 命名空间 | 记录数 | 唯一文案 |
|---|---|---|
| FlowVision.Views.Dialogs | 806 | 400 |
| Alicat.Core.Data | 743 | 687 |
| FlowVision.Views | 515 | 259 |
| Alicat.WPF.Views.Dialogs | 314 | 195 |
| FlowVision.ViewModels | 234 | 186 |
| FlowVision.Views.Nodes | 223 | 159 |
| Alicat.WPF.Views.Nodes | 176 | 135 |
| Alicat.Core.Commands | 160 | 131 |
| Alicat.Core.Commands.CODA | 99 | 56 |
| Alicat.Core.Util | 85 | 73 |
| FlowVision.Model | 79 | 52 |
| Alicat.Core.Commands.BASIS | 65 | 53 |
| Alicat.Core.Devices | 63 | 49 |
| Alicat.Core.Commands.GasMixing | 51 | 47 |
| Alicat.Core.Actions.GasMixing | 37 | 29 |
| Alicat.Core.Services | 36 | 34 |
| Alicat.Core.Database | 27 | 19 |
| Alicat.WPF.Views | 26 | 19 |
| Alicat.WPF.Util | 22 | 22 |
| Alicat.Core.Actions.Devices | 17 | 16 |
| Alicat.Core.Data.GasMixing | 17 | 15 |
| Alicat.Core.References | 17 | 17 |
| Alicat.Core.Serialization | 13 | 13 |
| Alicat.Core.Actions | 11 | 10 |
| Alicat.Core.Data.ControlOptimization | 11 | 10 |
| Alicat.Core.Messaging | 10 | 3 |
| Alicat.Core.Actions.CODA | 9 | 8 |
| Alicat.Core.Values | 9 | 9 |
| Alicat.Core.Data.Calibration | 8 | 7 |
| Alicat.Core.Values.GaxMixing | 8 | 8 |
| FlowVision | 8 | 8 |
| Alicat.Core.Values.Devices | 6 | 4 |
| Properties | 6 | 2 |
| FlowVision.Styles | 6 | 6 |
| Alicat.Core.Actions.BASIS | 5 | 5 |
| Alicat.Core.Logs | 5 | 3 |
| Alicat.Core.Values.CODA | 3 | 3 |
| Alicat.Core.IO | 2 | 2 |
| Alicat.Core.Timing | 2 | 2 |
| FlowVision.Controls | 2 | 2 |
| Alicat.Core.Annotations | 1 | 1 |
| Alicat.Core.Charts | 1 | 1 |
| Alicat.Core.CustomValues | 1 | 1 |
| Alicat.Core.UserEvents | 1 | 1 |
| Alicat.WPF.Controls | 1 | 1 |
| Alicat.WPF.Converters | 1 | 1 |
| FlowVision.Annotations | 1 | 1 |
| **合计** | **3943** | **2267** |

## 5. 功能文案目录

### 5.1 界面文案（按 XAML 资源分组；同文件内重复文案只列首次出现）

表列：行 = decompiled/new 内行号；控件/属性 = 承载文案的 XAML 属性；英文原文 = 产品实际显示文本；中文参考 = agent 译名（非产品自带）。

#### Alicat.WPF/Alicat.WPF.Controls/StyledWindow.xaml（1 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | StyledWindow | — |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/AnalogIOConfigDialog.xaml（5 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Analog I/O Config | — |
| 5 | Content | Cancel | 取消 |
| 6 | Content | Apply | 应用 |
| 13 | Content | Analog Inputs: | — |
| 18 | Content | No Analog Inputs | — |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/CustomMessageBox.xaml（4 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Message | — |
| 23 | Text | Title | — |
| 39 | Text | Yes | 是 |
| 43 | Content | Don't show again for this session | — |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml（21 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Advanced Device Settings | 高级设备设置 |
| 5 | Header | Measurement | 测量 |
| 8 | Header | Units | 单位 |
| 17 | Content | Cancel | 取消 |
| 18 | Content | Apply | 应用 |
| 24 | Header | Averaging | 平均 |
| 34 | Header | Totalizer | 累加器 |
| 45 | Header | STP | — |
| 55 | Header | NTP | — |
| 70 | Header | Control | — |
| 83 | Header | Valve Offset | 阀门偏移 |
| 94 | Header | PID | — |
| 108 | Header | Auto Tare | 自动去皮 |
| 111 | Content | Enable | — |
| 123 | Content | Tare | 去皮 |
| 127 | Header | Setup | — |
| 130 | Header | EEPROM | — |
| 133 | Content | Save Setpoint | 保存设定值 |
| 137 | Content | Save Gas | 保存气体 |
| 151 | Content | Device | 设备 |
| 152 | ToolTip | Refresh | 刷新 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/EditCustomValueDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit User Expression/Variable | 编辑用户表达式/变量 |
| 6 | Content | Cancel | 取消 |
| 7 | Content | Apply | 应用 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Device | 编辑设备 |
| 5 | Content | Cancel | 取消 |
| 7 | Content | Apply | 应用 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/EditScriptDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Script | 编辑脚本 |
| 6 | Content | Cancel | 取消 |
| 8 | Content | Apply | 应用 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/EditUserEventDialog.xaml（8 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Event | 编辑事件 |
| 7 | Content | Rate | 速率 |
| 10 | Content | Enabled | 启用 |
| 13 | Content | Cancel | 取消 |
| 15 | Content | Apply | 应用 |
| 19 | Content | Condition: | — |
| 23 | Content | When True: | — |
| 30 | Content | When False: | — |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/FourTwentyWiring.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | 4 to 20 mA Wiring Diagrams | — |
| 4 | Header | Basic | — |
| 9 | Header | Advanced | 高级 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageCustomValuesDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Manage User Expressions/Variables | Manage用户表达式/变量 |
| 6 | Content | Edit | 编辑 |
| 11 | Content | Add | 添加 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml（9 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Manage Devices | 管理设备 |
| 8 | Content | Edit | 编辑 |
| 19 | Header | Add | 添加 |
| 37 | Header | Search | 搜索 |
| 43 | Content | Device ID | — |
| 51 | Content | Baud Rate | — |
| 59 | Content | Connections | — |
| 110 | Content | Status: | — |
| 115 | Content | Cancel | 取消 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageIODevicesDialog.xaml（4 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Manage I/O Devices | — |
| 6 | Content | Add | 添加 |
| 7 | Content | Cancel | 取消 |
| 15 | Content | Analog Config... | — |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageScriptsDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Manage Scripts | 管理脚本 |
| 8 | Content | Edit | 编辑 |
| 20 | Content | Add | 添加 |

#### Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageUserEventsDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Manage Events | — |
| 6 | Content | Edit | 编辑 |
| 10 | Content | Add | 添加 |

#### Alicat.WPF/Alicat.WPF.Views/DateSelector.xaml（2 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 23 | Content | Cancel | 取消 |
| 24 | Content | Apply | 应用 |

#### Alicat.WPF/Alicat.WPF.Views/DateTimeSelector.xaml（2 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 18 | Content | Cancel | 取消 |
| 19 | Content | Apply | 应用 |

#### Alicat.WPF/Alicat.WPF.Views/ErrorView.xaml（7 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Error | 错误 |
| 6 | Content | Continue | — |
| 8 | Content | Save error log... | — |
| 11 | Text | Suggestion not working or not sure what to do? | — |
| 13 | Text | Send us the error log: | — |
| 30 | Content | Message | — |
| 32 | Content | Suggestion | — |

#### Alicat.WPF/Alicat.WPF.Views/NotificationWindow.xaml（1 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Notifications | — |

#### Alicat.WPF/Alicat.WPF.Views/NotificationWindowNew.xaml（1 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Notifications | — |

#### Alicat.WPF/Alicat.WPF.Views/NumPad.xaml（1 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 36 | Content | Enter | — |

#### FlowVision2/FlowVision.Views.Dialogs/AddDevice.xaml（12 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Add Device | 添加设备 |
| 32 | Text | No device found. | — |
| 66 | Text | Manual | 手动 |
| 85 | Text | Automatic | 自动 |
| 112 | Text | Connections | — |
| 170 | Text | Device ID | — |
| 183 | Text | Baud Rate | — |
| 193 | Text | Status: | — |
| 202 | Text | Cancel Search | 取消搜索 |
| 205 | Text | Search | 搜索 |
| 208 | Text | Cancel | 取消 |
| 211 | Text | Add | 添加 |

#### FlowVision2/FlowVision.Views.Dialogs/AddDeviceBluetooth.xaml（4 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 76 | Content | Searching for devices... | — |
| 80 | Content | STOP | — |
| 92 | Content | Scan Again | — |
| 104 | Text | Add | 添加 |

#### FlowVision2/FlowVision.Views.Dialogs/AddDeviceNew.xaml（5 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Add Device | 添加设备 |
| 36 | Content | Wired | — |
| 42 | Content | Bluetooth | — |
| 121 | Text | Cancel | 取消 |
| 128 | Text | Back | 返回 |

#### FlowVision2/FlowVision.Views.Dialogs/AddDeviceWired.xaml（11 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 24 | Text | No device found. | — |
| 51 | Text | Manual | 手动 |
| 70 | Text | Automatic | 自动 |
| 97 | Text | Connections | — |
| 155 | Text | Device ID | — |
| 168 | Text | Baud Rate | — |
| 178 | Text | Status: | — |
| 187 | Text | Cancel Search | 取消搜索 |
| 190 | Text | Search | 搜索 |
| 193 | Text | Cancel | 取消 |
| 196 | Text | Add | 添加 |

#### FlowVision2/FlowVision.Views.Dialogs/AddDeviceWiredNew.xaml（8 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 20 | Text | Device ID | — |
| 67 | Text | Baud Rate | — |
| 104 | Text | Ports | — |
| 129 | Text | Name | 名称 |
| 162 | Text | Timeout | — |
| 187 | Text | Advanced | 高级 |
| 221 | Text | Available Ports | — |
| 266 | Text | Confirm | 确认 |

#### FlowVision2/FlowVision.Views.Dialogs/BASISDeviceAdvancedDialogNew.xaml（26 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Advanced Device Settings | 高级设备设置 |
| 35 | Text | Connection | — |
| 41 | Text | Connection Settings | 连接设置 |
| 56 | Text | Save values to device | — |
| 57 | ToolTip | MaterialDesignSwitchToggleButton | — |
| 61 | Content | Cancel | 取消 |
| 62 | Content | Apply | 应用 |
| 71 | Text | Measurements | — |
| 79 | Text | Units of Measure | — |
| 87 | Text | Averaging | 平均 |
| 90 | Text | 5 ms | — |
| 94 | Text | milliseconds (0-2500) | — |
| 109 | Text | Controller | — |
| 116 | Text | Control | — |
| 124 | Text | Valve Offset | 阀门偏移 |
| 127 | Text | Offset Percentage | — |
| 133 | Text | Setpoint Ramp Rate | 设定值Ramp速率 |
| 144 | Text | PID | — |
| 168 | Text | Totalizer | 累加器 |
| 192 | Text | Memory | — |
| 199 | Text | EEPROM | — |
| 202 | Content | Save Setpoint | 保存设定值 |
| 206 | Content | Save Control Gains | — |
| 223 | ToolTip | Refresh | 刷新 |
| 232 | Text | Remove | 移除 |
| 245 | Text | Device | 设备 |

#### FlowVision2/FlowVision.Views.Dialogs/Bootloader.xaml（26 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Bootloader | 引导程序 |
| 73 | ToolTip | Advanced options | — |
| 83 | Text | Advanced Options | — |
| 84 | Text | Bootloader Baud Rate | 引导程序Baud速率 |
| 91 | Content | Clear | 清除 |
| 93 | Text | Leave this unset to program at the connection baud rate, which avoids the temporary baud rate change entirely. | — |
| 97 | Text | Warning | 警告 |
| 100 | Text | Higher baud rates are not always reliable with every PC/hardware configuration. If the bootloading process fails for an unknown reason, you may need to lower this rate. | — |
| 104 | Text | Allow the maximum baud rate (460800) | — |
| 108 | Text | Clear the session log when programming starts | — |
| 112 | Content | Done | — |
| 128 | Text | COM Port | — |
| 132 | Text | Device ID | — |
| 136 | Text | Baud Rate | — |
| 140 | Text | Firmware File | — |
| 153 | Content | Browse | 浏览 |
| 168 | Text | Session log | — |
| 170 | ToolTip | Smaller text | — |
| 172 | ToolTip | Larger text | — |
| 182 | Header | Copy | 复制 |
| 185 | Header | Copy full diagnostic log | — |
| 185 | ToolTip | Includes the serial traffic the list does not show | — |
| 210 | Text | Having trouble? Send us the log. | — |
| 211 | Content | Save Debug Log | 保存Debug日志 |
| 222 | Content | Program Device | — |
| 252 | ToolTip | Toggle log | — |

#### FlowVision2/FlowVision.Views.Dialogs/CODADeviceAdvancedDialogNew.xaml（34 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Advanced Device Settings | 高级设备设置 |
| 35 | Text | Connection | — |
| 41 | Text | Connection Settings | 连接设置 |
| 56 | Text | Save values to device | — |
| 57 | ToolTip | MaterialDesignSwitchToggleButton | — |
| 61 | Content | Cancel | 取消 |
| 62 | Content | Apply | 应用 |
| 71 | Text | Measurements | — |
| 79 | Text | Units of Measure | — |
| 88 | Text | Averaging | 平均 |
| 94 | Text | The time (in milliseconds) for the reported value to reach 63.2% of the final value when there is a step change in the reading. | — |
| 99 | Text | Fluid Density (Auto) | 流体密度 (自动 |
| 110 | Text | Fluid Density (Manual) | 流体密度 (手动 |
| 133 | Text | Controller | — |
| 140 | Text | Control | — |
| 149 | Text | Valve Offset | 阀门偏移 |
| 152 | Text | Offset Percentage | — |
| 158 | Text | PID | — |
| 177 | Content | Prevent Overrange Setpoints | — |
| 194 | Text | Totalizer | 累加器 |
| 221 | Text | Memory | — |
| 228 | Text | EEPROM | — |
| 231 | Content | Save Setpoint | 保存设定值 |
| 235 | Content | Save Control Gains | — |
| 252 | Text | Advanced | 高级 |
| 259 | Text | Experimental Options | — |
| 262 | Content | Consider Controller | — |
| 270 | Text | Analog Scale Factor | — |
| 274 | Text | Caution: Do not modify this value unless you have read the user manual and you understand how the output analog flow value will be affected. | — |
| 278 | Text | Device is only guaranteed to be accurate within the calibrated range. | — |
| 282 | Content | Reset | 重置 |
| 298 | ToolTip | Refresh | 刷新 |
| 307 | Text | Remove | 移除 |
| 320 | Text | Device | 设备 |

#### FlowVision2/FlowVision.Views.Dialogs/COMPOSERDialog.xaml（9 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | COMPOSER | — |
| 39 | Content | Custom Gas Mixtures | 自定义气体Mixtures |
| 40 | Content | Add New | 添加新建 |
| 69 | Text | No mixtures added to device | — |
| 77 | Content | Normalize Percentages | — |
| 86 | Content | Add Mixture | — |
| 92 | ToolTip | Set to Balance | — |
| 93 | Content | Add | 添加 |
| 118 | Text | Maximum mixtures added to device | — |

#### FlowVision2/FlowVision.Views.Dialogs/ControlOptimizationDialog.xaml（51 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Control Optimization | — |
| 53 | Content | Optimize | — |
| 81 | Content | Check Response | — |
| 122 | Content | Tips | — |
| 161 | Content | Advanced Settings | 高级设置 |
| 169 | Content | Start | 开始 |
| 172 | Text | Must be controlling on flow for optimization to run | — |
| 175 | Content | Pause | 暂停 |
| 176 | Content | Resume | 恢复 |
| 177 | Content | Abort | — |
| 230 | Content | Duration | 时长 |
| 231 | Content | Variable | 变量 |
| 232 | Content | Algorithm | — |
| 233 | Content | Valve ID | — |
| 234 | Content | Valve Dir | — |
| 235 | Content | Valve Drive | 阀门驱动 |
| 248 | Content | Delay | 延时 |
| 249 | Content | Constant | — |
| 250 | Content | Rise | — |
| 251 | Content | Bandwidth | — |
| 252 | Content | Overshoot | — |
| 253 | Content | Noise | 噪声 |
| 269 | ToolTip | As-Found P Gain | — |
| 269 | Content | AF P | — |
| 270 | ToolTip | As-Found I Gain | — |
| 270 | Content | AF I | — |
| 271 | ToolTip | As-Found D Gain | — |
| 271 | Content | AF D | — |
| 272 | ToolTip | As-Left P Gain | — |
| 272 | Content | AL P | — |
| 273 | ToolTip | As-Left I Gain | — |
| 273 | Content | AL I | — |
| 274 | ToolTip | As-Left D Gain | — |
| 274 | Content | AL D | — |
| 294 | Content | Export to CSV | — |
| 320 | Content | Elapsed time: | — |
| 344 | Content | Setpoint | 设定值 |
| 346 | ToolTip | Toggle Series Visibility | — |
| 388 | Content | Pressure | 压力 |
| 448 | Content | Run | 执行 |
| 451 | Text | Starting setpoint is read-only when setpoint source is Analog. | — |
| 455 | Text | Results may be unreliable if valve is closed while starting trial | — |
| 484 | Content | Time | 时间 |
| 501 | Content | Notes | — |
| 503 | Text | * Results may be unreliable | — |
| 546 | TextBlock | Response Analysis | — |
| 547 | TextBlock | The device will change the setpoint from the current value to the value provided and then collect data on the process value for the given amount of time. This data is analyzed and a variety of control related statistics are calculated and returned. | — |
| 548 | TextBlock | • When controlling pressure, the time constant, rise time, and bandwidth values calculated by this function have little meaning in most typical experiments. This is because the response to a significant setpoint change is usually governed by the size of the valve(s) involved, not any closed loop control configuration. For the aforementioned timing values to be meaningful, the change from the normal setpoint to the gotoSetpoint must be small enough that no valve opens to the maximum allowed extent. The needed collection time depends on the fill or bleed time for the requested setpoint change and should be about three times longer than the expected fill / bleed time. Choosing the gotoSetpoint closer to the normal setpoint will reduce the fill / bleed time. | — |
| 549 | TextBlock | Optimization | 优化 |
| 550 | TextBlock | The device will open the valve to varying degrees to estimate system behavior and determine control loop gains to match. This process will take a significant amount of time; small valve devices with at least 100 SCCM full scale are expected to take 10 – 40 seconds, while 0.5 SCCM devices may take up to 15 minutes. Devices with Rolamite valves are expected to usually take 30 seconds – 2 minutes. | — |
| 551 | TextBlock | • Optimization estimates how much deadband hysteresis the valve exhibits, as this can have a large effect on the gains. So a valve exhibiting a significant deadband (e.g., a somewhat oversized Rolamite) will take longer to optimize, and optimization generally will allow more setpoint error to be present (because the valve will usually jump between the flow being higher than the setpoint and the flow being lower than the setpoint). | — |

#### FlowVision2/FlowVision.Views.Dialogs/DeviceAdvancedDialogNew.xaml（29 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Advanced Device Settings | 高级设备设置 |
| 35 | Text | Connection | — |
| 41 | Text | Connection Settings | 连接设置 |
| 55 | Text | Save values to device | — |
| 56 | ToolTip | MaterialDesignSwitchToggleButton | — |
| 60 | Content | Cancel | 取消 |
| 61 | Content | Apply | 应用 |
| 70 | Text | Measurements | — |
| 78 | Text | Units of Measure | — |
| 91 | Text | Averaging | 平均 |
| 98 | Text | STP | — |
| 105 | Text | NTP | — |
| 122 | Text | Controller | — |
| 129 | Text | Control | — |
| 138 | Text | Valve Offset | 阀门偏移 |
| 141 | Text | Offset Percentage | — |
| 147 | Text | Setpoint Ramp Rate | 设定值Ramp速率 |
| 158 | Text | PID | — |
| 176 | Text | Auto Tare | 自动去皮 |
| 179 | Content | Enable | — |
| 197 | Text | Totalizer | 累加器 |
| 221 | Text | Memory | — |
| 228 | Text | EEPROM | — |
| 231 | Content | Save Setpoint | 保存设定值 |
| 235 | Content | Save Gas | 保存气体 |
| 252 | ToolTip | Refresh | 刷新 |
| 261 | Text | Remove | 移除 |
| 274 | Text | Device | 设备 |
| 277 | Text | Not connected | — |

#### FlowVision2/FlowVision.Views.Dialogs/EditBASISDeviceDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit BASIS Device | 编辑BASIS设备 |
| 5 | Content | Cancel | 取消 |
| 7 | Content | Apply | 应用 |

#### FlowVision2/FlowVision.Views.Dialogs/EditCODADeviceDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit CODA Device | 编辑CODA设备 |
| 5 | Content | Cancel | 取消 |
| 7 | Content | Apply | 应用 |

#### FlowVision2/FlowVision.Views.Dialogs/EditChartDialogNew.xaml（11 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Chart | 编辑图表 |
| 49 | Text | Series | 系列 |
| 53 | Text | Add | 添加 |
| 87 | Text | Import From... | — |
| 93 | Text | Device | 设备 |
| 101 | Text | Log | 日志 |
| 113 | Text | Available Logs | — |
| 149 | Text | Available Devices | — |
| 194 | Content | Cancel | 取消 |
| 195 | Content | Apply | 应用 |
| 196 | Content | Import | 导入 |

#### FlowVision2/FlowVision.Views.Dialogs/EditChartSeriesDialogNew.xaml（4 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Chart Series | 编辑Chart系列 |
| 49 | Content | Value: | — |
| 62 | Content | Cancel | 取消 |
| 63 | Content | Apply | 应用 |

#### FlowVision2/FlowVision.Views.Dialogs/EditCustomValueDialogNew.xaml（4 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Variable | 编辑变量 |
| 37 | Content | Value: | — |
| 51 | Content | Cancel | 取消 |
| 52 | Content | Apply | 应用 |

#### FlowVision2/FlowVision.Views.Dialogs/EditLogDialogNew.xaml（18 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Log | 编辑记录 |
| 21 | Text | Import From... | — |
| 27 | Text | Device | 设备 |
| 35 | Text | Chart | — |
| 57 | Content | Logging Rate: | — |
| 71 | Content | No Split | — |
| 73 | Content | Split Every | — |
| 79 | Content | Timestamps | — |
| 82 | Content | Custom Format | — |
| 87 | Content | Append Elapsed Time | — |
| 89 | Content | Skip CSV Validation | — |
| 107 | Text | Entries | — |
| 111 | Text | Add | 添加 |
| 148 | Text | Available Charts | — |
| 184 | Text | Available Devices | — |
| 218 | Content | Cancel | 取消 |
| 219 | Content | Import | 导入 |
| 220 | Content | Apply | 应用 |

#### FlowVision2/FlowVision.Views.Dialogs/EditLogEntryDialogNew.xaml（4 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Log Entry | 编辑日志条目 |
| 36 | Content | Value: | — |
| 49 | Content | Cancel | 取消 |
| 50 | Content | Apply | 应用 |

#### FlowVision2/FlowVision.Views.Dialogs/EditScriptDialogNew.xaml（8 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Edit Script | 编辑脚本 |
| 34 | Text | Actions | — |
| 38 | Text | Add | 添加 |
| 55 | Content | Cancel | 取消 |
| 56 | Content | Apply | 应用 |
| 60 | Content | Export | 导出 |
| 61 | Content | Import | 导入 |
| 62 | Content | Clone | — |

#### FlowVision2/FlowVision.Views.Dialogs/EulaDialog.xaml（7 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | License Agreement | 许可协议 |
| 28 | Text | Please read the following license agreement. You must accept its terms to use FlowVision. | — |
| 31 | Content | I have read and accept the terms of the License Agreement | — |
| 32 | Content | Third-Party Notices | — |
| 34 | Content | Decline | — |
| 35 | Content | Accept | — |
| 36 | Content | Close | 关闭 |

#### FlowVision2/FlowVision.Views.Dialogs/ManageLogsDialog.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | Manage Logs | 管理记录 |
| 8 | Content | Edit | 编辑 |
| 20 | Content | Add | 添加 |

#### FlowVision2/FlowVision.Views/BASISDeviceView.xaml（27 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 44 | TextBlock | Model | — |
| 49 | TextBlock | Serial | 串口 |
| 54 | TextBlock | Version | 版本 |
| 59 | TextBlock | Full Scale | — |
| 65 | ToolTip | Settings | 设置 |
| 73 | ToolTip | Valve Control | — |
| 77 | Text | Valve | 阀门 |
| 82 | Header | Open | 打开 |
| 84 | Header | Close | 关闭 |
| 86 | Header | Hold | — |
| 88 | Header | Cancel/Clear | 取消/清除 |
| 92 | ToolTip | Tare | 去皮 |
| 98 | ToolTip | Refresh | 刷新 |
| 104 | ToolTip | Duplicate | — |
| 120 | Text | Selected Gas | — |
| 128 | Text | Setpoint | 设定值 |
| 132 | Text | g/h | — |
| 140 | Text | Valve Drive | 阀门驱动 |
| 149 | Content | Apply | 应用 |
| 150 | Content | Clear | 清除 |
| 155 | Text | Ramping: | — |
| 164 | Text | Zero | — |
| 175 | TextBlock | Mass Flow | 质量流量 |
| 182 | TextBlock | Temperature | 温度 |
| 200 | TextBlock | Total Volume | 累计体积 |
| 204 | Content | Reset | 重置 |
| 210 | Text | Totalizer Batch | 累加器批次 |

#### FlowVision2/FlowVision.Views/CODADeviceView.xaml（38 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 45 | TextBlock | Type | 类型 |
| 50 | TextBlock | Serial | 串口 |
| 55 | TextBlock | Version | 版本 |
| 60 | TextBlock | Full Scale | — |
| 66 | ToolTip | Settings | 设置 |
| 74 | ToolTip | Tare | 去皮 |
| 83 | ToolTip | Totalizer | 累加器 |
| 92 | Header | Pause | 暂停 |
| 94 | Header | Resume | 恢复 |
| 96 | Header | Reset | 重置 |
| 103 | ToolTip | Valve Control | — |
| 107 | Text | Valve | 阀门 |
| 112 | Header | Open | 打开 |
| 114 | Header | Close | 关闭 |
| 116 | Header | Hold | — |
| 118 | Header | Cancel/Clear | 取消/清除 |
| 122 | ToolTip | Clear valve override and resume closed-loop control | — |
| 125 | Text | Resume Control | — |
| 130 | ToolTip | Refresh | 刷新 |
| 136 | ToolTip | Duplicate | — |
| 151 | Text | Valve Drive | 阀门驱动 |
| 160 | Content | Apply | 应用 |
| 168 | Text | Setpoint | 设定值 |
| 172 | Text | g/h | — |
| 180 | Text | Zero | — |
| 187 | Text | Batch Size | 批次大小 |
| 203 | Content | Save as Power-up Setpoint | — |
| 210 | TextBlock | Fluid | 流体 |
| 234 | TextBlock | Std Volumetric Flow | Std体积流量 |
| 237 | TextBlock | Sm³/h | — |
| 241 | TextBlock | STP Temp | — |
| 253 | TextBlock | Volumetric Flow | 体积流量 |
| 256 | TextBlock | m³/h | — |
| 260 | TextBlock | Density | 密度 |
| 263 | TextBlock | kg/m³ | — |
| 271 | TextBlock | Mass Flow | 质量流量 |
| 278 | TextBlock | Temperature | 温度 |
| 297 | TextBlock | Totalizer Time | 累加器时间 |

#### FlowVision2/FlowVision.Views/ChangelogView.xaml（3 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 22 | Text | Changelog | 更新日志 |
| 26 | Text | Current | — |
| 30 | Text | Latest | — |

#### FlowVision2/FlowVision.Views/ChartView.xaml（19 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 92 | Text | Showing time on | — |
| 94 | Text | (daily Timeframe) | — |
| 160 | ToolTip | Settings | 设置 |
| 173 | Text | Rate | 速率 |
| 178 | ToolTip | Auto Track X | — |
| 179 | ToolTip | Auto Scale Y | 自动量程Y |
| 180 | ToolTip | Show Labels | — |
| 181 | ToolTip | Show Legend | — |
| 182 | ToolTip | Drag To Pan | — |
| 183 | ToolTip | Show Range Selectors | — |
| 184 | ToolTip | Zoom on X Axis | — |
| 185 | ToolTip | Zoom on Y Axis | — |
| 189 | ToolTip | Reset Zoom | — |
| 190 | ToolTip | Zoom To Selection | — |
| 191 | ToolTip | Zoom Out | — |
| 192 | ToolTip | Zoom In | — |
| 193 | ToolTip | Save Image | — |
| 194 | ToolTip | Refresh | 刷新 |
| 195 | ToolTip | Duplicate | — |

#### FlowVision2/FlowVision.Views/DeviceView.xaml（26 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 44 | TextBlock | Model | — |
| 49 | TextBlock | Serial | 串口 |
| 54 | TextBlock | Version | 版本 |
| 59 | TextBlock | Full Scale | — |
| 65 | ToolTip | Settings | 设置 |
| 73 | ToolTip | Toggle Polling | — |
| 76 | Text | Pause Polling | 暂停轮询 |
| 79 | ToolTip | Totalizer | 累加器 |
| 82 | Text | Reset Totalizer | 重置累加器 |
| 85 | ToolTip | Lock Screen | — |
| 87 | ToolTip | Lock Device Screen | 锁定设备画面 |
| 93 | ToolTip | Tare | 去皮 |
| 99 | ToolTip | Refresh | 刷新 |
| 105 | ToolTip | Duplicate | — |
| 111 | ToolTip | Optimize Control | — |
| 114 | Text | Optimize | — |
| 117 | ToolTip | Manage COMPOSER Mixes | — |
| 120 | Text | COMPOSER | — |
| 131 | Text | Selected Gas | — |
| 139 | Text | Setpoint | 设定值 |
| 150 | Text | Zero | — |
| 153 | Text | Apply | 应用 |
| 157 | Text | Ramping: | — |
| 166 | Text | Totalizer Batch | 累加器批次 |
| 268 | TextBlock | Module | — |
| 284 | TextBlock | Modbus Function | — |

#### FlowVision2/FlowVision.Views/LogsView.xaml（2 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 16 | Text | Logs | 日志 |
| 18 | ToolTip | Settings | 设置 |

#### FlowVision2/FlowVision.Views/MainWindow.xaml（10 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 2 | Title | FlowVision | — |
| 31 | Text | Devices | 设备 |
| 42 | Text | Logs | 日志 |
| 53 | Text | Charts | 图表 |
| 64 | Text | Scripts | 脚本 |
| 75 | Text | Variables | 变量 |
| 86 | Text | Terminals | — |
| 98 | Text | Settings | 设置 |
| 131 | TextBlock | version of FlowVision as soon as it's available. | — |
| 143 | Text | No notifications | — |

#### FlowVision2/FlowVision.Views/ScriptView.xaml（14 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 19 | ToolTip | Settings | 设置 |
| 30 | Text | Stop Script | 停止脚本 |
| 38 | Text | Run Script | 执行脚本 |
| 43 | Text | Elapsed: | — |
| 50 | ToolTip | Device Timing | — |
| 55 | Text | Optionally delay or stop polling of all devices when this script runs. This setting is not saved on exit. | — |
| 57 | Text | Delay: | — |
| 62 | Text | Stop: | — |
| 68 | ToolTip | Toggle Timestamps | — |
| 69 | ToolTip | Clear (Shift + Backspace) | — |
| 70 | ToolTip | Toggle Console/Modern Font | — |
| 71 | ToolTip | Decrease Font Size | 减小字号 |
| 72 | ToolTip | Increase Font Size | 增大字号 |
| 73 | ToolTip | Duplicate | — |

#### FlowVision2/FlowVision.Views/SettingsPanel.xaml（32 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 14 | Text | FlowVision | — |
| 17 | Text | Changelog | 更新日志 |
| 24 | Text | Feedback | 反馈 |
| 36 | Text | Run on Login | 登录时启动 |
| 37 | Text | Automatically start FlowVision when you log into this computer | — |
| 44 | Text | Check For Updates | 检查更新 |
| 45 | Text | Check online for available software updates | — |
| 52 | Text | Auto-Resume Logs | 自动恢复记录 |
| 53 | Text | Resume any logs that were running on last shutdown | — |
| 60 | Text | Log Serial Data | 记录串口数据 |
| 61 | Text | Output raw serial port read/write data to a CSV log | — |
| 68 | Text | Dark Mode | 深色模式 |
| 69 | Text | Toggle between light/dark themed windows and controls | — |
| 76 | Text | Compact Menu | 紧凑菜单 |
| 77 | Text | Toggle between a full/compact main navigation menu | — |
| 84 | Text | Polling Control | 轮询控制 |
| 85 | Text | Toggle the visibility of the polling control button | — |
| 92 | Text | Extended Device IDs | 扩展设备 ID |
| 93 | Text | Allows devices to use special characters as their ID | — |
| 100 | Text | Bootloader | 引导程序 |
| 101 | Text | Opens the bootloader used to upgrade device firmware | — |
| 103 | Content | Open | 打开 |
| 108 | Text | Master Reset | 恢复出厂设置 |
| 109 | Text | Restores FlowVision to default factory settings | — |
| 111 | Content | Run | 执行 |
| 116 | Text | License Agreement | 许可协议 |
| 117 | Text | The terms under which FlowVision is licensed to you | — |
| 119 | Content | View | 查看 |
| 124 | Text | Third-Party Notices | — |
| 125 | Text | Licenses for the open-source and third-party components in FlowVision | — |
| 138 | Text | Restart | — |
| 146 | Text | New Instance | — |

#### FlowVision2/FlowVision.Views/TerminalView.xaml（13 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 16 | Text | Port | — |
| 18 | Text | Baud Rate | — |
| 25 | Text | Connect | 连接 |
| 36 | Text | Timeout (Milliseconds) | — |
| 40 | ToolTip | Override Serial Timeout | — |
| 45 | ToolTip | Auto Clear Input | 自动清除Input |
| 50 | ToolTip | Show Live Communications | — |
| 56 | ToolTip | Clear Terminal (Shift + Backspace) | — |
| 57 | ToolTip | Toggle Console/Modern Font | — |
| 58 | ToolTip | Decrease Font Size | 减小字号 |
| 59 | ToolTip | Increase Font Size | 增大字号 |
| 60 | ToolTip | Duplicate | — |
| 96 | ToolTip | Send (Enter) | — |

#### FlowVision2/FlowVision.Views/Toolbox.xaml（4 条）

| 行 | 控件/属性 | 英文原文 | 中文参考 |
|---|---|---|---|
| 7 | Text | Name this item. | — |
| 11 | Content | CANCEL | — |
| 16 | Content | ADD | — |
| 36 | Text | Devices | 设备 |

### 5.2 设备错误码表（44 条，错误码 1-55 有缺号），Alicat.Core/Alicat.Core.Data/MolboxErrors.cs）

| 行 | 错误码 | 英文原文 | 中文参考 |
|---|---|---|---|
| 11 | 0 | OK | — |
| 12 | 1 | molbloc flow is too great | molbloc 流量过大 |
| 13 | 2 | Text argument is too long | 文本参数过长 |
| 14 | 3 | User defined coefficient cannot be 0 | 用户自定义系数不能为 0 |
| 15 | 4 | External device not detected | 未检测到外部设备 |
| 16 | 5 | External device improperly configured | 外部设备配置不当 |
| 17 | 6 | Numeric argument missing or out of range | 数值参数缺失或越界 |
| 18 | 7 | Missing or improper command argument(s) | 命令参数缺失或格式错误 |
| 19 | 8 | External device timeout error | 外部设备超时 |
| 20 | 9 | Unknown command | 未知命令 |
| 21 | 11 | Command missing argument | 命令缺少参数 |
| 22 | 12 | System overpressured | 系统超压 |
| 23 | 13 | Text detected in numeric field | 数值字段中出现文本 |
| 24 | 14 | User unit not defined | 用户单位未定义 |
| 25 | 15 | Averaging cycle not started | 平均周期未启动 |
| 26 | 17 | Selected gas not available | 所选气体不可用 |
| 27 | 18 | Command not yet available | 命令尚不可用 |
| 28 | 19 | Not supported | 不支持 |
| 29 | 20 | Not supported | 不支持 |
| 30 | 21 | User device not defined | 用户设备未定义 |
| 31 | 22 | Pressure is not stable | 压力未稳定 |
| 32 | 23 | Option not available or installed | 选项不可用或未安装 |
| 33 | 24 | molbloc not detected | 未检测到 molbloc |
| 34 | 25 | Transducer out of calibration | 传感器失准 |
| 35 | 26 | COM port failed to initialize | COM 口初始化失败 |
| 36 | 27 | Internal device #1, 2 or 3 timeout error | 内部设备 1/2/3 超时 |
| 37 | 29 | Busy averaging | 正在平均，忙 |
| 38 | 30 | Fatal mass flow calculation error | 质量流量计算致命错误 |
| 39 | 31 | molbloc EEPROM is full | molbloc EEPROM 已满 |
| 40 | 32 | molbloc gas not found | molbloc 气体表中无此气体 |
| 41 | 34 | molbloc is write protected | molbloc 处于写保护 |
| 42 | 35 | molbloc write error | molbloc 写入错误 |
| 43 | 37 | Gas table is full | 气体表已满 |
| 44 | 38 | Selected range not available | 所选量程不可用 |
| 45 | 39 | molbloc verify error | molbloc 校验错误 |
| 46 | 40 | molbloc read error | molbloc 读取错误 |
| 47 | 41 | molbloc invalid | molbloc 无效 |
| 48 | 42 | PRT measurement error | PRT 测量错误 |
| 49 | 44 | Entry already exists | 条目已存在 |
| 50 | 45 | Argument not allowed | 参数不被允许 |
| 51 | 46 | The leak is too large | 泄漏过大 |
| 52 | 47 | Temperature change was too great | 温度变化过大 |
| 53 | 48 | Offset was excessive. Check tare | 偏移过大，请检查去皮 |
| 54 | 49 | Possible upstream leak | 可能存在上游泄漏 |
| 55 | 50 | Possible downstream leak | 可能存在下游泄漏 |
| 60 | - | Unknown Molbox Error with code ({code}). | — |

### 5.3 统计项词表（83 条，FeatureProperties.cs 的 Statistic 表）

长名用于表格/图表列名，短名用于紧凑显示（列头、图例）。行号为 FeatureProperties.cs 内行号。

| 行 | 类别 | ID | 长名（EN） | 短名（EN） | 中文参考 |
|---|---|---|---|---|---|
| 183 | Pressure | 2 | Absolute Pressure | Abs Press | 绝对压力 |
| 184 | Temperature | 3 | Temperature | Temp | 温度 |
| 185 | VolumetricFlow | 4 | Volumetric Flow | Vol Flow | 体积流量 |
| 186 | MassFlow | 5 | Mass Flow | — | 质量流量 |
| 187 | Pressure | 6 | Gauge Pressure | Gauge Press | 表压压力 |
| 188 | Pressure | 7 | Differential Pressure | Diff Press | 差压压力 |
| 189 | Volume | 8 | Total Volume | Tot Vol | 累计体积 |
| 190 | Mass | 9 | Total Mass | Tot Mass | 累计质量 |
| 191 | TimeInterval | 10 | Total Time | Tot Time | 累计时间 |
| 192 | Volume | 11 | Batch Volume Remaining | Vol Remain | 批次体积剩余 |
| 193 | Mass | 12 | Batch Mass Remaining | Mass Remain | 批次质量剩余 |
| 194 | ValveDrive | 13 | Valve Drive | Valve Drive | 阀门驱动 |
| 195 | TimeInterval | 14 | Measurement Time Remaining | Meas Time Remain | 测量时间剩余 |
| 196 | Pressure | 15 | Barometric Pressure | Baro Press | 大气压力 |
| 197 | Temperature | 16 | External Temperature | Ext Temp | 外部温度 |
| 198 | VolumetricFlow | 17 | External Volumetric Flow | Ext Vol Flow | 外部体积流量 |
| 199 | Volume | 18 | External Total Volume | Ext Tot Vol | 外部累计体积 |
| 200 | Volume | 19 | External Batch Volume Remaining | Ext Vol Remain | 外部批次体积剩余 |
| 201 | Temperature | 20 | External Volumetric Flow Reference Temperature | Ext Ref Temp | 外部体积流量参考温度 |
| 202 | TemperatureSource | 21 | External Volumetric Flow Reference Temperature Source | Ext Ref Temp Source | 外部体积流量参考温度来源 |
| 203 | Fraction | 22 | Flow Fraction | Flow Frac | 流量分率 |
| 204 | Fraction | 23 | Total Fraction | Tot Frac | 累计分率 |
| 205 | Fraction | 24 | Sensor Fraction | Sens Frac | 传感器分率 |
| 206 | Fraction | 25 | Relative Humidity | Rel Humidity | 相对湿度 |
| 207 | String | 26 | Status | — | 状态 |
| 208 | Double | 32 | Setpoint | — | 设定值 |
| 209 | Pressure | 34 | Absolute Pressure Setpoint | Abs Press Setpoint | 绝对压力设定值 |
| 210 | VolumetricFlow | 36 | Volumetric Flow Setpoint | Vol Flow Setpoint | 体积流量设定值 |
| 211 | MassFlow | 37 | Mass Flow Setpoint | — | 质量流量设定值 |
| 212 | Pressure | 38 | Gauge Pressure Setpoint | Gauge Press Setpoint | 表压压力设定值 |
| 213 | Pressure | 39 | Differential Pressure Setpoint | Diff Press Setpoint | 差压压力设定值 |
| 214 | ValveDrive | 45 | Valve Drive Setpoint | Valve Drive Setpoint | 阀门驱动设定值 |
| 215 | VolumetricFlow | 49 | External Volumetric Flow Setpoint | Ext Vol Flow Setpoint | 外部体积流量设定值 |
| 216 | Pressure | 66 | Average Absolute Pressure | Avg Abs Press | 平均绝对压力 |
| 217 | VolumetricFlow | 68 | Average Volumetric Flow | Avg Vol Flow | 平均体积流量 |
| 218 | MassFlow | 69 | Average Mass Flow | Avg Mass Flow | 平均质量流量 |
| 219 | Pressure | 70 | Average Gauge Pressure | Avg Gauge Press | 平均表压压力 |
| 220 | Pressure | 79 | Average Barometric Pressure | Avg Baro Press | 平均大气压力 |
| 221 | VolumetricFlow | 81 | Average External Volumetric Flow | Avg Ext Vol Flow | 平均外部体积流量 |
| 222 | Temperature | 84 | Average External Volumetric Flow Reference Temperature | Avg Ext Ref Temp | 平均外部体积流量参考温度 |
| 223 | TemperatureSource | 85 | Average External Volumetric Flow Reference Temperature Source | Avg Ext Ref Temp Source | 平均外部体积流量参考温度来源 |
| 224 | Fraction | 89 | Average Relative Humidity | Avg Rel Humidity | 平均相对湿度 |
| 225 | Pressure | 98 | Peak Absolute Pressure | Peak Abs Press | 峰值绝对压力 |
| 226 | VolumetricFlow | 100 | Peak Volumetric Flow | Peak Vol Flow | 峰值体积流量 |
| 227 | MassFlow | 101 | Peak Mass Flow | — | 峰值质量流量 |
| 228 | Pressure | 102 | Peak Gauge Pressure | Peak Gauge Press | 峰值表压压力 |
| 229 | Pressure | 111 | Peak Barometric Pressure | Peak Baro Press | 峰值大气压力 |
| 230 | VolumetricFlow | 113 | Peak External Volumetric Flow | Peak Ext Vol Flow | 峰值外部体积流量 |
| 231 | Temperature | 116 | Peak External Volumetric Flow Reference Temperature | Peak Ext Ref Temp | 峰值外部体积流量参考温度 |
| 232 | Fraction | 121 | Peak Relative Humidity | Peak Rel Humidity | 峰值相对湿度 |
| 233 | Pressure | 182 | Minimum Gauge Pressure | Min Ga Press | 最小表压压力 |
| 234 | Pressure | 183 | Maximum Gauge Pressure | Max Ga Press | 最大表压压力 |
| 235 | Pressure | 344 | Absolute Pressure 2 | Abs Press 2 | 绝对压力2 |
| 236 | Pressure | 345 | Absolute Pressure Setpoint 2 | Abs Press Setpoint 2 | 绝对压力设定值2 |
| 237 | Pressure | 352 | Gauge Pressure 2 | Gauge Press 2 | 表压压力2 |
| 238 | Pressure | 353 | Gauge Pressure Setpoint 2 | Gauge Press Setpoint 2 | 表压压力设定值2 |
| 239 | Pressure | 360 | Differential Pressure 2 | Diff Press 2 | 差压压力2 |
| 240 | Pressure | 361 | Differential Pressure Setpoint 2 | Diff Press Setpoint 2 | 差压压力设定值2 |
| 241 | UserTime | 392 | User Time | Time | 用户时间 |
| 242 | UserDate | 400 | User Date | Date | 用户日期 |
| 243 | Fraction | 488 | Percent Water Vapor | Pct Water Vapor | 百分比水蒸气 |
| 244 | Temperature | 496 | Dew Point | Dew Pt | 露点 |
| 245 | String | 700 | Unit ID | — | — |
| 246 | String | 701 | Device Error | — | 设备错误 |
| 247 | String | 702 | Device Status | — | 设备状态 |
| 248 | String | 703 | Gas/Fluid | — | 气体/流体 |
| 249 | Int | 801 | Measurement ID | Meas ID | — |
| 250 | MeasurementStatus | 802 | Measurement Status | Meas Status | 测量状态 |
| 251 | OPMTrueMassFlow | 990 | Mass Flow | Mass Flow | 质量流量 |
| 252 | OPMVolumetricFlow | 991 | Volumetric Flow | Vol Flow | 体积流量 |
| 253 | OPMTotalMassFlow | 992 | Total Mass Flow | Tot Mass Flow | 累计质量流量 |
| 254 | OPMTotalVolumetricFlow | 993 | Total Volumetric Flow | Tot Vol Flow | 累计体积流量 |
| 255 | OPMDensity | 994 | Density | Density | 密度 |
| 256 | OPMTrueMassFlow | 995 | Mass Flow Setpoint | — | 质量流量设定值 |
| 257 | OPMVolumetricFlow | 996 | Volumetric Flow Setpoint | Vol Flow Setpoint | 体积流量设定值 |
| 258 | OPMStdVolumetricFlow | 997 | Standard Volumetric Flow | Std Vol Flow | 标准体积流量 |
| 259 | OPMStdVolumetricFlow | 998 | Standard Volumetric Flow Setpoint | Std Vol Flow Setpoint | 标准体积流量设定值 |
| 260 | Temperature | 999 | Temperature | Temp | 温度 |
| 261 | TimeInterval | 1000 | Total Time | Tot Time | 累计时间 |
| 262 | OPMTotalMassFlow | 1001 | Batch Mass Remaining | Mass Remain | 批次质量剩余 |
| 263 | OPMTotalVolumetricFlow | 1002 | Batch Volume Remaining | Vol Remain | 批次体积剩余 |
| 264 | ValveDrive | 1003 | Valve Drive | Valve Drive | 阀门驱动 |
| 265 | String | 1004 | Device Status | — | 设备状态 |

### 5.4 单位词表（108 条 / 22 类，UnitOfMeasure 表）

单位符号直接显示在数值后（如 5.00 SLPM）；全名用于单位下拉与设置页。

| 行 | 类别 | ID | 符号 | 全名（EN） | 中文参考 |
|---|---|---|---|---|---|
| 767 | OPMTotalMassFlow | 0 | g | Gram | 克 |
| 768 | OPMTotalMassFlow | 1 | ct(met) | Carat (Metric) | 克拉 (公制 |
| 769 | OPMTotalMassFlow | 2 | ct | Carat (US/UK) | — |
| 770 | OPMTotalMassFlow | 3 | dag | Decagram | 十克 |
| 771 | OPMTotalMassFlow | 4 | dr | Dram | 打兰 |
| 772 | OPMTotalMassFlow | 5 | dr ap | Dram (Apothecaries) | 打兰 (药衡 |
| 773 | OPMTotalMassFlow | 6 | gr | Grain | 格令 |
| 774 | OPMTotalMassFlow | 7 | gr ap | Grain (Apothecaries) | 格令 (药衡 |
| 775 | OPMTotalMassFlow | 8 | cwt uk | Hundredweight Long (UK) | — |
| 776 | OPMTotalMassFlow | 9 | cwt us | Hundredweight Short (US) | — |
| 777 | OPMTotalMassFlow | 10 | kg | Kilogram | 千克 |
| 778 | OPMTotalMassFlow | 11 | mg | Milligram | 毫克 |
| 779 | OPMTotalMassFlow | 12 | oz | Ounce | 盎司 |
| 780 | OPMTotalMassFlow | 13 | oz ap | Ounce (Apothecaries) | 盎司 (药衡 |
| 781 | OPMTotalMassFlow | 14 | oz troy | Ounce (Troy) | 盎司 (金衡 |
| 782 | OPMTotalMassFlow | 15 | dwt | Pennyweight | 本尼威特 |
| 783 | OPMTotalMassFlow | 16 | lb | Pound | 磅 |
| 784 | OPMTotalMassFlow | 17 | lb ap | Pound (Apothecaries) | 磅 (药衡 |
| 785 | OPMTotalMassFlow | 18 | lb troy | Pound (Troy) | 磅 (金衡 |
| 786 | OPMTotalMassFlow | 19 | 1/4s uk | Quarters (UK) | — |
| 787 | OPMTotalMassFlow | 20 | 1/4s us | Quarters (US) | — |
| 788 | OPMTotalMassFlow | 21 | q | Quintal | 公担 |
| 789 | OPMTotalMassFlow | 22 | s | Scruple | 斯克鲁普 |
| 790 | OPMTotalMassFlow | 23 | sl | Slug | 斯勒格 |
| 791 | OPMTotalMassFlow | 24 | st | Stone | 英石 |
| 792 | OPMTotalMassFlow | 25 | t UK | Ton Long (UK) | — |
| 793 | OPMTotalMassFlow | 26 | t | Ton Metric | 吨公制 |
| 794 | OPMTotalMassFlow | 27 | t US | Ton Short (US) | — |
| 1011 | OPMStdVolumetricFlow | 0 | SL/h | Standard Liter/hour | 标准升/小时 |
| 1012 | OPMStdVolumetricFlow | 1 | Sbbl/d | Standard Barrel liquid/day | 标准桶liquid/天 |
| 1013 | OPMStdVolumetricFlow | 2 | Sbbl/h | Standard Barrel liquid/hour | 标准桶liquid/小时 |
| 1014 | OPMStdVolumetricFlow | 3 | Sbbl/m | Standard Barrel liquid/min | 标准桶liquid/分 |
| 1015 | OPMStdVolumetricFlow | 4 | Sbo/d | Standard BStandard arrel oil/day | — |
| 1016 | OPMStdVolumetricFlow | 5 | Sbo/h | Standard Barrel oil/hour | 标准桶oil/小时 |
| 1017 | OPMStdVolumetricFlow | 6 | Sbo/m | Standard Barrel oil/min | 标准桶oil/分 |
| 1018 | OPMStdVolumetricFlow | 9 | SCCS | Standard Cubic centimeter/sec | 标准立方centimeter/秒 |
| 1019 | OPMStdVolumetricFlow | 8 | SCCM | Standard Cubic centimeter/min | 标准立方centimeter/分 |
| 1020 | OPMStdVolumetricFlow | 7 | Scm³/h | Standard Cubic centimeter/hour | 标准立方centimeter/小时 |
| 1021 | OPMStdVolumetricFlow | 10 | SCFM | Standard Cubic feet/min | 标准立方feet/分 |
| 1022 | OPMStdVolumetricFlow | 11 | Sft³/s | Standard Cubic feet/sec | 标准立方feet/秒 |
| 1023 | OPMStdVolumetricFlow | 12 | Sin³/m | Standard Cubic inch/min | 标准立方inch/分 |
| 1024 | OPMStdVolumetricFlow | 13 | Sin³/s | Standard Cubic inch/sec | 标准立方inch/秒 |
| 1025 | OPMStdVolumetricFlow | 16 | Sm³/m | Standard Cubic meter/min | 标准立方meter/分 |
| 1026 | OPMStdVolumetricFlow | 15 | Sm³/h | Standard Cubic meter/hour | 标准立方meter/小时 |
| 1027 | OPMStdVolumetricFlow | 14 | Sm³/d | Standard Cubic meter/day | 标准立方meter/天 |
| 1028 | OPMStdVolumetricFlow | 17 | Sm³/mon | Standard Cubic meter/month (30d) | — |
| 1029 | OPMStdVolumetricFlow | 18 | Sm³/s | Standard Cubic meter/sec | 标准立方meter/秒 |
| 1030 | OPMStdVolumetricFlow | 19 | Smm³/s | Standard Cubic millimeter/sec | 标准立方millimeter/秒 |
| 1031 | OPMStdVolumetricFlow | 22 | Syd³/s | Standard Cubic yard/sec | 标准立方yard/秒 |
| 1032 | OPMStdVolumetricFlow | 21 | Syd³/m | Standard Cubic yard/min | 标准立方yard/分 |
| 1033 | OPMStdVolumetricFlow | 20 | Syd³/h | Standard Cubic yard/hour | 标准立方yard/小时 |
| 1034 | OPMStdVolumetricFlow | 23 | US SGPD | Standard US Gallon/day | 标准US加仑/天 |
| 1035 | OPMStdVolumetricFlow | 24 | US SGPH | Standard US Gallon/hour | 标准US加仑/小时 |
| 1036 | OPMStdVolumetricFlow | 25 | US SGPM | Standard US Gallon/min | 标准US加仑/分 |
| 1037 | OPMStdVolumetricFlow | 28 | SL/s | Standard Liter/sec | 标准升/秒 |
| 1038 | OPMStdVolumetricFlow | 26 | SL/d | Standard Liter/day | 标准升/天 |
| 1039 | OPMStdVolumetricFlow | 27 | SLPM | Standard Liter/min | 标准升/分 |
| 1040 | OPMStdVolumetricFlow | 29 | SmL/s | Standard Milliliter/sec | 标准毫升/秒 |
| 1041 | OPMStdVolumetricFlow | 30 | Spt/s | Standard Pint/sec | 标准品脱/秒 |
| 1042 | OPMStdVolumetricFlow | 31 | Sqt/s | Standard Quart/sec | 标准夸脱/秒 |
| 1149 | OPMTrueMassFlow | 5 | g/s | Gram/sec | 克/秒 |
| 1150 | OPMTrueMassFlow | 2 | g/m | Gram/min | 克/分 |
| 1151 | OPMTrueMassFlow | 0 | g/h | Gram/hour | 克/小时 |
| 1152 | OPMTrueMassFlow | 1 | g/d | Gram/day | 克/天 |
| 1153 | OPMTrueMassFlow | 3 | g/30d | Gram/month (30d) | — |
| 1154 | OPMTrueMassFlow | 4 | g/mon | Gram/month (31d) | — |
| 1155 | OPMTrueMassFlow | 11 | kg/s | Kilogram/sec | 千克/秒 |
| 1156 | OPMTrueMassFlow | 8 | kg/m | Kilogram/min | 千克/分 |
| 1157 | OPMTrueMassFlow | 7 | kg/h | Kilogram/hour | 千克/小时 |
| 1158 | OPMTrueMassFlow | 6 | kg/d | Kilogram/day | 千克/天 |
| 1159 | OPMTrueMassFlow | 9 | kg/30d | Kilogram/month (30d) | — |
| 1160 | OPMTrueMassFlow | 10 | kg/mon | Kilogram/month (31d) | — |
| 1161 | OPMTrueMassFlow | 17 | mg/s | Milligram/sec | 毫克/秒 |
| 1162 | OPMTrueMassFlow | 14 | mg/m | Milligram/min | 毫克/分 |
| 1163 | OPMTrueMassFlow | 13 | mg/h | Milligram/hour | 毫克/小时 |
| 1164 | OPMTrueMassFlow | 12 | mg/d | Milligram/day | 毫克/天 |
| 1165 | OPMTrueMassFlow | 15 | mg/30d | Milligram/month (30d) | — |
| 1166 | OPMTrueMassFlow | 16 | mg/mon | Milligram/month (31d) | — |
| 1167 | OPMTrueMassFlow | 23 | oz/s | Ounce/sec | 盎司/秒 |
| 1168 | OPMTrueMassFlow | 20 | oz/m | Ounce/min | 盎司/分 |
| 1169 | OPMTrueMassFlow | 19 | oz/h | Ounce/hour | 盎司/小时 |
| 1170 | OPMTrueMassFlow | 18 | oz/d | Ounce/day | 盎司/天 |
| 1171 | OPMTrueMassFlow | 21 | oz/30d | Ounce/month (30d) | — |
| 1172 | OPMTrueMassFlow | 22 | oz/mon | Ounce/month (31d) | — |
| 1173 | OPMTrueMassFlow | 29 | lb/s | Pound/sec | 磅/秒 |
| 1174 | OPMTrueMassFlow | 26 | lb/m | Pound/min | 磅/分 |
| 1175 | OPMTrueMassFlow | 25 | lb/h | Pound/hour | 磅/小时 |
| 1176 | OPMTrueMassFlow | 24 | lb/d | Pound/day | 磅/天 |
| 1177 | OPMTrueMassFlow | 27 | lb/30d | Pound/month (30d) | — |
| 1178 | OPMTrueMassFlow | 28 | lb/mon | Pound/month (31d) | — |
| 1179 | OPMTrueMassFlow | 35 | Mg/s | Tonne/sec | 公吨/秒 |
| 1180 | OPMTrueMassFlow | 32 | Mg/m | Tonne/min | 公吨/分 |
| 1181 | OPMTrueMassFlow | 31 | Mg/h | Tonne/hour | 公吨/小时 |
| 1182 | OPMTrueMassFlow | 30 | Mg/d | Tonne/day | 公吨/天 |
| 1183 | OPMTrueMassFlow | 33 | Mg/30d | Tonne/month (30d) | — |
| 1184 | OPMTrueMassFlow | 34 | Mg/mon | Tonne/month (31d) | — |
| 1185 | OPMTrueMassFlow | 41 | t/s (UK) | Ton (UK)/sec | — |
| 1186 | OPMTrueMassFlow | 38 | t/m (UK) | Ton (UK)/min | — |
| 1187 | OPMTrueMassFlow | 37 | t/h (UK) | Ton (UK)/hour | — |
| 1188 | OPMTrueMassFlow | 36 | t/d (UK) | Ton (UK)/day | — |
| 1189 | OPMTrueMassFlow | 39 | t/30d (UK) | Ton (UK)/month (30d) | — |
| 1190 | OPMTrueMassFlow | 40 | t/mon (UK) | Ton (UK)/month (31d) | — |
| 1191 | OPMTrueMassFlow | 47 | t/s (US) | Ton (US)/sec | — |
| 1192 | OPMTrueMassFlow | 44 | t/m (US) | Ton (US)/min | — |
| 1193 | OPMTrueMassFlow | 43 | t/h (US) | Ton (US)/hour | — |
| 1194 | OPMTrueMassFlow | 42 | t/d (US) | Ton (US)/day | — |
| 1195 | OPMTrueMassFlow | 45 | t/30d (US) | Ton (US)/month (30d) | — |
| 1196 | OPMTrueMassFlow | 46 | t/mon (US) | Ton (US)/month (31d) | — |

### 5.5 气体/流体名称表（127 条，gas_densities.json）

短名用于界面气体选择与状态栏，长名（NameLong）用于下拉与记录；JSON 中下划线连接处已还原为空格。

| 行 | ID | 短名 | 长名（JSON 原文） | 中文参考 |
|---|---|---|---|---|
| 3 | 0 | Air | _ | — |
| 13 | 1 | Ar | Argon | 氩气 |
| 23 | 2 | CH4 | Methane | 甲烷 |
| 33 | 3 | CO | Carbon_Monoxide | 一氧化碳 |
| 43 | 4 | CO2 | Carbon_Dioxide | 二氧化碳 |
| 53 | 5 | C2H6 | Ethane | 乙烷 |
| 63 | 6 | H2 | Hydrogen | 氢气 |
| 73 | 7 | He | Helium | 氦气 |
| 83 | 8 | N2 | Nitrogen | 氮气 |
| 93 | 9 | N2O | Nitrous_Oxide | 一氧化二氮 |
| 103 | 10 | Ne | Neon | 氖气 |
| 113 | 11 | O2 | Oxygen | 氧气 |
| 123 | 12 | C3H8 | Propane | 丙烷 |
| 133 | 13 | nC4H10 | norm-Butane | 正丁烷 |
| 143 | 15 | C2H4 | Ethylene | 乙烯 |
| 153 | 16 | iC4H10 | iso-Butane | 异丁烷 |
| 163 | 17 | Kr | Krypton | 氪气 |
| 173 | 18 | Xe | Xenon | 氙气 |
| 183 | 19 | SF6 | Sulfur_HexF | 六氟化硫 |
| 193 | 20 | C-25 | 75Ar/25CO2 | 75%氩/25%二氧化碳 |
| 203 | 21 | C-10 | 90Ar/10CO2 | 90%氩/10%二氧化碳 |
| 213 | 22 | C-8 | 92Ar/8CO2 | 92%氩/8%二氧化碳 |
| 223 | 23 | C-2 | 98Ar/2CO2 | 98%氩/2%二氧化碳 |
| 233 | 24 | C-75 | 75CO2/25Ar | 75%二氧化碳/25%氩 |
| 243 | 25 | He-25 | 75Ar/25He | 75%氩/25%氦 |
| 253 | 26 | He-75 | 75He/25Ar | 75%氦/25%氩 |
| 263 | 27 | A1025 | He_A-1025 | 氦气 A-1025 |
| 273 | 28 | Star29 | Stargon_CS | Stargon CS 保护气 |
| 283 | 29 | P-5 | 95Ar/5CH4 | 95%氩/5%甲烷 |
| 293 | 31 | NF3 | Nitrogen Trifluoride | 三氟化氮 |
| 303 | 32 | NH3 | Ammonia | 氨气 |
| 313 | 33 | Cl2 | Chlorine | 氯气 |
| 323 | 34 | H2S | Hydrogen_Sulfide | 硫化氢 |
| 333 | 35 | SO2 | Sulfur_Dioxide | 二氧化硫 |
| 343 | 36 | C3H6 | Propylene | 丙烯 |
| 353 | 80 | 1Buten | 1-Butene | 1-丁烯 |
| 363 | 81 | cButen | cis-Butene | 顺-2-丁烯 |
| 373 | 82 | iButen | iso-Butene | 异丁烯 |
| 383 | 83 | tButen | trans-Butene | 反-2-丁烯 |
| 393 | 84 | COS | Carbonyl_Sulfide | 羰基硫 |
| 403 | 85 | DME | Dimethylether | 二甲醚 |
| 413 | 100 | R-11 | CCl3F | 三氯氟甲烷（R-11） |
| 423 | 101 | R-115 | C2ClF5 | R-115 |
| 433 | 102 | R-116 | C2F6 | 六氟乙烷（R-116） |
| 443 | 103 | R-124 | C2HClF4 | R-124 |
| 453 | 104 | R-125 | CF3CHF2 | R-125 |
| 463 | 105 | R-134A | CH2FCF3 | R-134a |
| 473 | 106 | R-14 | CF4 | 四氟化碳（R-14） |
| 483 | 107 | R-142b | CH3CClF2 | R-142b |
| 493 | 108 | R-143a | C2H3F3 | R-143a |
| 503 | 109 | R-152a | C2H4F2 | R-152a |
| 513 | 110 | R-22 | CHClF2 | R-22 |
| 523 | 111 | R-23 | CHF3 | R-23 |
| 533 | 112 | R-32 | CH2F2 | R-32 |
| 543 | 113 | RC-318 | C4F8 | RC-318 |
| 553 | 114 | R-404A | _ | — |
| 563 | 115 | R-407C | _ | — |
| 573 | 116 | R-410A | _ | — |
| 583 | 117 | R-507A | _ | — |
| 593 | 140 | C-15 | 85Ar/15CO2 | 85%氩/15%二氧化碳 |
| 603 | 141 | C-20 | 80Ar/20CO2 | 80%氩/20%二氧化碳 |
| 613 | 142 | C-50 | 50Ar/50CO2 | 50%氩/50%二氧化碳 |
| 623 | 143 | He-50 | 50He/50Ar | 50%氦/50%氩 |
| 633 | 144 | He-90 | 90He/10Ar | 90%氦/10%氩 |
| 643 | 145 | Bio5M | 95CO2/5CH4 | 95%二氧化碳/5%甲烷 |
| 653 | 146 | Bio10M | 90CO2/10CH4 | 90%二氧化碳/10%甲烷 |
| 663 | 147 | Bio15M | 85CO2/15CH4 | 85%二氧化碳/15%甲烷 |
| 673 | 148 | Bio20M | 80CO2/20CH4 | 80%二氧化碳/20%甲烷 |
| 683 | 149 | Bio25M | 75CO2/25CH4 | 75%二氧化碳/25%甲烷 |
| 693 | 150 | Bio30M | 70CO2/30CH4 | 70%二氧化碳/30%甲烷 |
| 703 | 151 | Bio35M | 65CO2/35CH4 | 65%二氧化碳/35%甲烷 |
| 713 | 152 | Bio40M | 60CO2/30CH4 | 60%二氧化碳/30%甲烷 |
| 723 | 153 | Bio45M | 55CO2/45CH4 | 55%二氧化碳/45%甲烷 |
| 733 | 154 | Bio50M | 50CO2/50CH4 | 50%二氧化碳/50%甲烷 |
| 743 | 155 | Bio55M | 55CH4/45CO2 | 55%甲烷/45%二氧化碳 |
| 753 | 156 | Bio60M | 60CH4/40CO2 | 60%甲烷/40%二氧化碳 |
| 763 | 157 | Bio65M | 65CH4/35CO2 | 65%甲烷/35%二氧化碳 |
| 773 | 158 | Bio70M | 70CH4/30CO2 | 70%甲烷/30%二氧化碳 |
| 783 | 159 | Bio75M | 75CH4/25CO2 | 75%甲烷/25%二氧化碳 |
| 793 | 160 | Bio80M | 80CH4/20CO2 | 80%甲烷/20%二氧化碳 |
| 803 | 161 | Bio85M | 85CH4/15CO2 | 85%甲烷/15%二氧化碳 |
| 813 | 162 | Bio90M | 90CH4/10CO2 | 90%甲烷/10%二氧化碳 |
| 823 | 163 | Bio95M | 95CH4/5CO2 | 95%甲烷/5%二氧化碳 |
| 833 | 164 | EAN-32 | 68N2/32O2 | 68%氮/32%氧（EAN-32） |
| 843 | 165 | EAN-36 | 64N2/36O2 | 64%氮/36%氧（EAN-36） |
| 853 | 166 | EAN-40 | 60N2/40O2 | 60%氮/40%氧（EAN-40） |
| 863 | 167 | HeOx20 | 80He/20O2 | 80%氦/20%氧 |
| 873 | 168 | HeOx21 | 79He/21O2 | 79%氦/21%氧 |
| 883 | 169 | HeOx30 | 70He/30O2 | 70%氦/30%氧 |
| 893 | 170 | HeOx40 | 60He/40O2 | 60%氦/40%氧 |
| 903 | 171 | HeOx50 | 50He/50O2 | 50%氦/50%氧 |
| 913 | 172 | HeOx60 | 60O2/40He | 60%氧/40%氦 |
| 923 | 173 | HeOx80 | 80O2/20He | 80%氧/20%氦 |
| 933 | 174 | HeOx99 | 99O2/1He | 99%氧/1%氦 |
| 943 | 175 | EA-40 | Enri_Air_40-O2 | 富氧空气 40% |
| 953 | 176 | EA-60 | Enri_Air_60-O2 | 富氧空气 60% |
| 963 | 177 | EA-80 | Enri_Air_80-O2 | 富氧空气 80% |
| 973 | 178 | Metab | Metabolic_Exh | 代谢呼气 |
| 983 | 179 | LG-4.5 | Laser_4.5CO2 | 激光气 4.5%CO2 |
| 993 | 180 | LG-6 | Laser_6CO2 | 激光气 6%CO2 |
| 1003 | 181 | LG-7 | Laser_7CO2 | 激光气 7%CO2 |
| 1013 | 182 | LG-9 | Laser_9CO2 | 激光气 9%CO2 |
| 1023 | 183 | HeNe-9 | 91He/9Ne | 91%氦/9%氖 |
| 1033 | 184 | LG-9.4 | Laser_9.4CO2 | 激光气 9.4%CO2 |
| 1043 | 185 | SynG-1 | Synth_Gas_1 | 合成气 1 |
| 1053 | 186 | SynG-2 | Synth_Gas_2 | 合成气 2 |
| 1063 | 187 | SynG-3 | Synth_Gas_3 | 合成气 3 |
| 1073 | 188 | SynG-4 | Synth_Gas_4 | 合成气 4 |
| 1083 | 189 | NatG-1 | Natural_Gas_1 | 天然气 1 |
| 1093 | 190 | NatG-2 | Natural_Gas_2 | 天然气 2 |
| 1103 | 191 | NatG-3 | Natural_Gas_3 | 天然气 3 |
| 1113 | 192 | CoalG | Coal_Gas | 煤气 |
| 1123 | 193 | Endo | 75H2/25N2 | 75%氢/25%氮 |
| 1133 | 194 | HHO | 66.67H2/33.33O2 | 66.67%氢/33.33%氧 |
| 1143 | 195 | HD-5 | HD-5_LPG | HD-5 液化石油气 |
| 1153 | 196 | HD-10 | HD-10_LPG | HD-10 液化石油气 |
| 1163 | 197 | OCG-89 | 89O2/7N2/4Ar | 89%氧/7%氮/4%氩 |
| 1173 | 198 | OCG-93 | 93O2/3N2/4Ar | 93%氧/3%氮/4%氩 |
| 1183 | 199 | OCG-95 | 95O2/1N2/4Ar | 95%氧/1%氮/4%氩 |
| 1193 | 200 | FG-1 | Flue_Gas_2.5O2 | 烟气 2.5%O2 |
| 1203 | 201 | FG-2 | Flue_Gas_2.9O2 | 烟气 2.9%O2 |
| 1213 | 202 | FG-3 | Flue_Gas_3.7O2 | 烟气 3.7%O2 |
| 1223 | 203 | FG-4 | Flue_Gas_7O2 | 烟气 7%O2 |
| 1233 | 204 | FG-5 | Flue_Gas_10O2 | 烟气 10%O2 |
| 1243 | 205 | FG-6 | Flue_Gas_13O2 | 烟气 13%O2 |
| 1253 | 206 | P-10 | 90Ar/10CH4 | 90%氩/10%甲烷 |
| 1263 | 210 | D2 | Deuterium | 氘气 |

### 5.6 对话框/校验消息（cs.dialog 抽样：按出现次数排序前 45 条）

完整 227 条唯一消息见 runtime/flowvision/re/strings/cs-ui-messages.txt。

| 次数 | 英文原文 | 首次位置 |
|---|---|---|
| 31 | Confirm | Alicat.WPF/Alicat.Core.Services/AppManagerWPF.cs:57 |
| 19 | Name cannot be empty. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditCustomValueDialog.xaml.cs:108 |
| 14 | Failed to apply changes. | Alicat.WPF/Alicat.WPF.Views.Dialogs/AnalogIOConfigDialog.xaml.cs:152 |
| 12 | Failed to save changes. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditCustomValueDialog.xaml.cs:120 |
| 7 | Deleting a Device will remove any windows displaying it and cause any existing Logs, Scripts, or Events that use this Device to produce errors. Continue? | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:60 |
| 7 | Failed to delete Device. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:80 |
| 6 | Recursion has been detected in the specified expression. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditCustomValueDialog.xaml.cs:427 |
| 6 | Polling rate must be a valid positive integer. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:159 |
| 6 | Must select COM port. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:174 |
| 6 | Must select baud rate. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:178 |
| 6 | Device with same configuration ( | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:197 |
| 6 | ) already exists. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:197 |
| 6 | Must select Baud Rate. | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:193 |
| 5 | Must select Device ID. | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:211 |
| 5 | Item must be valid to copy. | Alicat.WPF/Alicat.WPF.Views.Nodes/GroupConditionNode.cs:555 |
| 4 | Failed to write Control settings. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1131 |
| 4 | Failed to read PID settings. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1232 |
| 4 | P value must be a valid integer. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1309 |
| 4 | D value must be a valid integer. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1318 |
| 4 | Failed to write PID settings. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1406 |
| 4 | Failed to apply units. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:2667 |
| 4 | Temperature must be a valid number. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:2809 |
| 4 | Pressure must be a valid number. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:2825 |
| 4 | Failed to read PID. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:3361 |
| 4 | Must select device ID. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:155 |
| 4 | Must select COM Port. | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:189 |
| 4 | Failed to save the following application state: | FlowVision2/FlowVision.Views/MainWindow.xaml.cs:295 |
| 4 | Device with that ID already exists. | FlowVision2/FlowVision.Views.Dialogs/AddDevice.xaml.cs:236 |
| 4 | Must select non-empty Name. | FlowVision2/FlowVision.Views.Dialogs/EditChartDialogNew.xaml.cs:788 |
| 3 | Flow average ms must be a valid integer. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1547 |
| 3 | Pressure average ms must be a valid integer. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1563 |
| 3 | Failed to write averaging values. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1612 |
| 3 | Failed to read valve drive offset. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1680 |
| 3 | Failed to write valve drive offset. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1784 |
| 3 | Failed to read units. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:1920 |
| 3 | Failed to read Totalizer settings. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:3101 |
| 3 | Failed to write Totalizer settings. | Alicat.WPF/Alicat.WPF.Views.Dialogs/DeviceAdvancedDialog.xaml.cs:3203 |
| 3 | Must select connection type. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditDeviceDialog.xaml.cs:163 |
| 3 | Deleting a Script will stop and remove any windows displaying it. Continue? | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditScriptDialog.xaml.cs:143 |
| 3 | Failed to delete Script. | Alicat.WPF/Alicat.WPF.Views.Dialogs/EditScriptDialog.xaml.cs:163 |
| 3 | Device with that name already exists. | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:175 |
| 3 | No device detected. Add anyway? | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:237 |
| 3 | Failed to add Device. | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:271 |
| 3 | Must select Start Baud Rate. | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:385 |
| 3 | Must select End Baud Rate. | Alicat.WPF/Alicat.WPF.Views.Dialogs/ManageDevicesDialog.xaml.cs:389 |

### 5.7 其它可读串（进度/枚举/标签表）

共 1749 条，集中在下列文件（完整见 cs-other-strings.txt）：

| 文件 | 条数 | 典型内容 |
|---|---|---|
| Alicat.Core/Alicat.Core.Data/FeatureProperties.cs | 128 | 单位全名与类别名（Gram, Ounce/hour, Ton Metric） |
| FlowVision2/FlowVision.ViewModels/ControlOptimizationViewModel.cs | 99 | — |
| FlowVision2/FlowVision.ViewModels/AddDeviceViewModel.cs | 77 | — |
| FlowVision2/FlowVision.Model/AppManagerFV.cs | 60 | 操作进度与状态文本 |
| FlowVision2/FlowVision.Views.Nodes/NodeManagerFV.cs | 45 | 节点菜单项（Copy/Paste/Before/After） |
| FlowVision2/FlowVision.Views/MainWindow.xaml.cs | 44 | — |
| FlowVision2/FlowVision.ViewModels/BootloaderViewModel.cs | 43 | — |
| FlowVision2/FlowVision.Views/DeviceView.xaml.cs | 39 | — |
| Alicat.Core/Alicat.Core.Util/FileUtil.cs | 37 | CSV 列头（Timestamp/Result/Mode/Duration） |
| FlowVision2/FlowVision.Views/CODADeviceView.xaml.cs | 32 | — |
| FlowVision2/FlowVision.Views.Dialogs/CODADeviceAdvancedDialogNew.xaml.cs | 30 | — |
| Alicat.Core/Alicat.Core.Commands/Calibration.cs | 27 | 校准流程提示 |

## 6. 5 条最能说明功能的文案

| # | 原文（位置） | 说明 |
|---|---|---|
| 1 | "No CODA device detected. Add anyway?"（FlowVision2/FlowVision.Views.Dialogs/AddDeviceWired.xaml.cs:1024） | 添加设备时先自动扫描（串口/蓝牙/USB），扫不到仍允许人工兜底建项——设备接入是"发现+手工"双通道，不是单一枚举。 |
| 2 | "Setpoint ramp rate must specify a time unit"（FlowVision2/FlowVision.Views.Dialogs/DeviceAdvancedDialogNew.xaml.cs:3801） | 高级设备对话框里设定值支持**斜坡/渐变速率**并要求时间单位——产品不只设目标值，还建模过渡过程，这对流量控制的稳定性是关键。 |
| 3 | "Resume any logs that were running on last shutdown"（FlowVision2/FlowVision.Views/SettingsPanel.xaml:53） | 日志可在异常关闭后自动续记——长周期流量记录是核心用例，崩溃恢复是产品级承诺。 |
| 4 | "molbloc flow is too great" / "System overpressured"（Alicat.Core/Alicat.Core.Data/MolboxErrors.cs:12、22） | 错误体系直接引用 Alicat 自家的 molbloc/molbox 校准器作外接参考标准——设备控制与计量校准在同一工具内闭环。 |
| 5 | "A new version of this software is available"（FlowVision2/FlowVision.Views/MainWindow.xaml.cs:904） | 内置更新提示，配合设置页的 Check For Updates（SettingsPanel.xaml:44）——桌面端自更新链路完整，替代实现必须考虑升级与版本兼容语义。 |

## 7. 附录、覆盖范围与局限

### 7.1 附加大表（runtime/flowvision/re/strings/，UTF-8，file:line + 原文）

| 文件 | 内容 | 行数 |
|---|---|---|
| xaml-ui-copy.txt | XAML 可见文案（按属性） | 671 |
| cs-ui-messages.txt | C# 界面文案 + 对话框消息 | 632 |
| cs-errors-validation.txt | C# 错误/校验/异常文案 | 391 |
| cs-other-strings.txt | 其它可读字符串（进度/枚举/标签表） | 1751 |
| all-strings-by-file.txt | 全量（按文件与行排序） | 3945 |
| excluded-technical-strings.txt | 被剔除的技术字符串（备查） | 2024 |

### 7.2 覆盖

- XAML：67 个文件全覆盖。styles/*.xaml 基本无产品文案（materialdesignstyles.xaml 中的 TextBlock 属控件模板占位）。
- C#：972 个 .cs 全扫；含"可读文案"级字符串的文件 316 个。
- 资源：3 个自制程序集清单资源全部枚举；17 个卫星目录全部检查。
- 结构化表：FeatureProperties（统计/单位/类别）、MolboxErrors、gas_densities（标准 + 非标）、EULA。

### 7.3 局限（读表前必看）

1. **产品没有中文**：中文列是 agent 依据术语词表合成的参考译名，用于理解功能含义，不是官方本地化文案；正式复刻请以英文原文为准。
2. **BAML 到 XAML 的还原可能有损耗**：极少数内联富文本（Run 段）或触发器 Setter.Value 里的文案可能未落在 Text 类属性上而未被采集；控件模板里的占位文案不是产品文案。
3. **字符串不等于最终显示文本**：Binding/StringFormat 动态拼接的文案（如 "X of Y"、"0.00 SLPM"）在源码里只是片段，本目录记录片段；数值格式化与单位后缀由 Value 层完成。
4. **协议/日志技术串未逐条纳入正文**：以免与设备协议文档重复（例如 CODA/BASIS 串口命令串），它们保留在 all-strings-by-file.txt 中，可按文件前缀检索。
5. 行号针对 decompiled/new 快照（FlowVision2 2.2.1）有效；换版本需重跑扫描。

### 7.4 与既有文档的关系

- docs/re-flowvision/agents/ui-features.md 的 §D「样式与本地化资源」可直接用本文 §1/§3 补齐结论：无 resx、无语言卫星程序集、纯英文硬编码。
- docs/re-flowvision/inventory/manifest-new.txt 给出文件清单；本文给出文案内容。
