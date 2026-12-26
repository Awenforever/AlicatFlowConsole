# valentines 真实桌面纯 UI 验收证据（2026-12-26，构建 6）

读者：接手 Alicat Manifold Vision Rust 重写的 agent / 操作者。结论与步骤见 `../ustc-mw-20261223/REPORT.md` §13.8。

- 用户当窗答复（约 16:39）：「已经解锁valentines（你可以临时禁用锁屏），允许自由测试」。
- 机器：valentines（VALENTINES，100.72.133.88，king_，管理员）；控制台 session 1（king_），LogonUI=0。
- 构建 6：setup.exe sha256 `5039bc49c8b6a4b2208257dff08794c07b2d04d96fb6c3167e3091b318de20d7`、payload.zip `94a733eb4ed67f4615374f576f3e20e6fc6e762791e630fec87a0098250b26d3`；`setup.exe --silent --scope machine -Wait` rc=0；安装 exe sha256 `8b11c796befbcdeb4dcf553c6556d29ab4da511c52aacde9c8e42e490d657153`（40,587,808 B，Valid + 时间戳）。
- 方式：InteractiveToken 计划任务（dsh-alicat-vt1..9，RunLevel HighestAvailable）在会话 1 运行 PowerShell 载荷：启动 `AlicatFlowConsole.exe --demo --control-port 47421`（pid 36164）；EnumWindows 找主窗口 hwnd 5508598（class `Window Class`，title `AlicatFlowConsole`，rect 418,128–1818,1003，client 1400×875，原点 418,129）；SetForegroundWindow + SetCursorPos/mouse_event 真实鼠标点击；SendKeys.SendWait 逐字符键入（每字符约 140 ms）；CopyFromScreen 抓屏（虚拟屏 2560×1440）。

| 文件（1400×875，客户端区域） | 内容 |
|---|---|
| `01-main-window-demo.png` | 主窗口（--demo）：标题栏 Alicat Manifold Vision v0.4.0；工具栏 打开 Excel / 重新加载(灰) / 扫描设备 / 全局设置 / 诊断 / 演示模式(高亮) / 只读模式 / 帮助 / 关于；左 实验工况表 0/0 + 运行日志（全部 15 · 信息 15，4 条 16:44:54 日志）；右 MFC 设备监控 4/4 在线 + 4 张演示卡（CH4·A 500 sccm、C2H4·B 500、N2·C 250、Air·D 2000）；底部动作条与状态行 |
| `02-device-dialog-before.png` | 点击 CH4 卡右上齿轮（client 983,263）打开的 设备设置·CH4·A：显示名称 `CH4 · MC-L-500 · 500 SCCM`、满量程 500.000、最大设定 500.000、管径 0.00 mm、换算比例 1.000000、换算偏移 0.000000、取消/应用/保存 |
| `03-fullscale-1234.5-after-blur.png` | 满量程框：点击、Ctrl+A、逐字符键入 `1234.5`、点空白失焦 → **1,234.500**（千分位 + 3 位小数，真实桌面确认 R199/R215 失焦格式化与 R190 分组） |
| `04-applied-then-chip-switch-back.png` | 管径键入 `12.5` 失焦 → 12.50（后缀 mm）；换算比例键入 `-1.5` 失焦 → **-1.500000**（负数，真实桌面确认 R216）；点「应用」后切到 C2H4·B 再切回 CH4·A → 满量程 **1,234.500**、最大设定 500.000、管径 12.50、换算比例 **-1.500000**、换算偏移 0.000000（真实桌面确认 R219 暂存草稿重载格式化 + R218 应用入草稿保留） |
| `05-after-cancel-back-to-main.png` | 点「取消」→ 关闭对话框回主窗口（草稿丢弃；demo 配置未被保存） |

说明：截图中出现的彩色小仙女是 valentines 桌面上的第三方挂件（非应用绘制，位置随时间变化，会遮住部分窗口/标题「设备设置」）；鼠标/键盘为合成输入，非人手。测后已停应用、删 9 个计划任务与临时目录；valentines 保留构建 6 安装（未卸载），未改 ustc-mw。
