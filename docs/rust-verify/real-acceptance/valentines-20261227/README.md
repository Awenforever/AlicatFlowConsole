# valentines 真实桌面：设备设置「保存」路径验收证据（2026-12-27，构建 6，--demo）

结论与步骤见 `../ustc-mw-20261223/REPORT.md` §13.12。关键突破：用 `PostMessage`（WM_MOUSEMOVE/WM_LBUTTONDOWN/WM_LBUTTONUP，客户端坐标 lParam）向窗口投递鼠标事件替代 `SetCursorPos/mouse_event`，绕过了 valentines 桌面第三方挂件对硬件点击的截获（R224/R225/R230 失败原因）。

- 窗口：hwnd 987378（class `Window Class`，title `AlicatFlowConsole`，rect 418,128–1818,1003，client 1400×875，原点 418,129），`fg=True`。
- 启动：会话 1 计划任务运行构建 6（`8b11c796…`）`AlicatFlowConsole.exe --demo --control-port 47421`；「保存」点击后日志新增『设备设置已保存』行，`C:\ProgramData\AlicatFlowConsole\config.json` 被重写（sha `f2b424bc…`→`a5fa99ca…`→`f41ca3a1…`，mtime 00:48:57→00:50:15）；设备 `ch4_main` 的 `label` 变为 `vt-save-`（最后一位 `1` 未及送达即点保存，属键入时序）。

| 文件（1400×875 客户端截屏） | 内容 |
|---|---|
| `01-device-dialog-open.png` | PostMessage 点击 CH4 卡齿轮（client 983,263）→ 设备设置对话框已打开（此图为随后点击 (600,146) 切到 Air·D 标签的状态，显示名称 `Air · MFC 2 SLPM`、满量程 2,000.000、最大设定 2,000.000、管径 0.00 mm 等） |
| `02-ch4-name-typed.png` | CH4·A 标签页：点击「显示名称」框（client 600,392）→ Ctrl+A → SendKeys 逐字符键入 `vt-save-1` → 框中显示 `vt-save-`（尾字符 1 未及显示即保存）；其它字段 满量程 500.000、最大设定 500.000、管径 0.00 mm、换算比例 1.000000、换算偏移 0.000000 |
| `03-after-save-main.png` | 点击「保存」（client 1105,790）→ 对话框关闭回主窗口；运行日志 全部 18·信息 17·告警 1，新增 00:50:15 信息「CH4 · MC-L-500 · 500 SCCM: 设备设置已保存；气体 CH4，单位 SCCM，未关联来源列。」；主窗口 4/4 在线（卡片仍显示 CH4/C2H4/N2/Air） |
| `04-invalid-empty-name.png` | 再次打开设备设置 → 清空「显示名称」（Ctrl+A、Backspace）→ 点「保存」→ 对话框**保持打开**，底部红字「显示名称不能为空。」；`config.json` sha 仍 `f41ca3a1…`、mtime 00:50:15 未变（拒绝写入） |

清理：停应用；删任务 `dsh-alicat-vt21..24`；删 `C:\Users\king_\AppData\Local\Temp\alicat-vt`；无进程；LogonUI=0。valentines 的 demo 配置已被这两次保存按真实保存路径重写（现 sha `f41ca3a13d1724b9…`，ch4_main label `vt-save-`，ch4_coflow label `Air · MFC 2 SLPM`；未恢复为 R223 初装状态——系测试机正常测试结果）。


## 追加（R249，2026-12-27 01:11–01:13）：混合点击（SetCursorPos + PostMessage）真实桌面巡检

- 方法：先 `SetCursorPos` 把真实光标移到目标（屏幕坐标 = rect.Left + client x, rect.Top+1 + client y），再 `PostMessage` WM_MOUSEMOVE/WM_LBUTTONDOWN/WM_LBUTTONUP（lParam=客户端坐标）。纯 PostMessage（不移动真实光标）在 R248 的巡检中未生效；加入 SetCursorPos 后本轮全部点击生效（窗口 fg=True）。
- `05-global-settings-dialog.png`：点工具栏「全局设置」(client 522,64) → 全局设置对话框打开：设备与数据源表（设备 CH4/C2H4/N2/Air、Unit A/B/C/D、串口 bus1、表压 0.0 kPa、温度 24.0 ℃、体积/质量流量 0.000 SCCM、工作点 0%、气体、状态 在线、延迟 12–13 ms、每行「设置」按钮；右上 添加设备/删除设备）；标签页 串口(选中下划线)/Excel/安全/显示/运行；已配置串口表（ID bus1、COM 口空、波特率 19200、协议下拉 ASCII）与 添加串口组/删除选中；系统检测到的串口（空表）；底部 取消/应用/保存。SendKeys ESC 后对话框关闭。
- `06-readonly-on.png`：点工具栏「只读模式」(client 938,64) → 按钮蓝色高亮 + 锁图标，底部状态栏出现「只读」徽标；日志 01:11:43「已退出演示模式：演示设备与连接已清理。」「只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。」；右栏「未连接」+「尚未扫描设备」。
- `07-readonly-off.png`：再点「只读模式」→ 高亮消失、底部「只读」徽标消失；日志 01:11:45「只读安全模式已关闭。」（日志 全部 19·信息 18·告警 1）。
- 另：日志中可见零点计算行「n2_250 / ch4_coflow: 表压零点取设备连接后 8.2 s 内 31 次读数的平均 101.300 PSIA（698.4 kPa，极差 0.000 PSI），后续表压相对它计算。」——引擎侧同样使用 ×6.894757 换算，与 R245 卡片压力换算一致。
- 视图切换按钮 (1378,152) 在已退出演示、无设备时点击后界面仍「未连接 / 尚未扫描设备」，无可见变化，未判定；待有设备（或重新进入演示）时再测。清理：停应用、删任务 dsh-alicat-vt41/42、删 alicat-vt（10 项）、无进程、config 仍 f41ca3a1…（mtime 00:50:15）未变、LogonUI=0。
