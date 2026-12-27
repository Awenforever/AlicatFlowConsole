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

## 追加（R250，2026-12-27 01:23–01:26）：诊断/帮助/关于 对话框与全局设置其余标签页（Excel/安全/显示/运行）

方法同 R249：混合点击（SetCursorPos 真实光标 + PostMessage 鼠标事件），窗口 hwnd 59248114，rect 418,128–1818,1003，client 1400×875；构建 6 `--demo --control-port 47421`，会话 1 任务 dsh-alicat-vt51 启动、vt52 动作，fg=True。全程只点开对话框与切标签，未按保存/应用，config 未变。

| 文件 | 内容 |
|---|---|
| `08-diagnostics.png` | 点工具栏「诊断」(client 648,64) → 诊断对话框：顶部「诊断 · 更新于 01:24:02 · 已连接 4 台设备」+ 一键修复（灰）/ 链路自检 / 零点校验（灰）；概要卡「4/4 在线设备」「0 错误 · 1 警告 需要关注」「12 ms 平均延迟」「0 系统串口」；标签 问题(选中)/设备/串口/通信原帧/配置；问题列：警告「4 台设备没有选择来源列」——CH4 · MC-L-500 · 500 SCCM、C2H4 · 21-1-02-0-500-500 · #470593、N2 · 21-1-00-1-250-250 · #61953、Air · MFC 2 SLPM 还没有选择来源列，应用时会跳过它们。[打开全局设置]；提示「还没有加载 Excel 工况表」——没有工况表时只能手动设定单台设备。[打开全局设置]；底部 复制报告 / 导出报告… / 打开日志目录 / 关闭。ESC 后关闭，日志出现「诊断完成」。 |
| `09-help.png` | 点「帮助」(1084,64) → 帮助对话框：标题 帮助与常见问题；搜索框「搜索问题…」；左侧分类 开始使用(选中)/读数与物理量/写入与 EEPROM 磨损/实验工况表/诊断与故障/数据与文件；右侧 Q&A 卡片「怎么连接设备？」「只读模式是什么意思？」「界面上的数字多久刷新一次？」及各自答案；底部 关闭。ESC 关闭。 |
| `10-about.png` | 点「关于」(1190,64) → 关于对话框：logo、Alicat Manifold Vision、版本 v0.4.0 · Rust 纯原生重写（egui / eframe）、「纯 Rust 重写：界面 + 引擎 / 总线 / 守护进程 + CLI + 安装器」「配置（schema v1）与 Excel 工况表格式与原版一致」「原 Python 版本 0.4.0 · 2026-12」、关闭。ESC 关闭。 |
| `11-settings-excel.png` | 全局设置 → Excel 标签（225,394）：设备与数据源表同上；「数据文件」卡：尚未打开 Excel 文件 + 要换文件，请用主窗口工具栏的「打开 Excel」；「列映射」表（设备/来源列/表头文字/倍率/偏移/空值策略），行 CH4 · MC-L-500 · 5…（来源列 尚未加载 Excel、表头文字 —、倍率 1、偏移 0、空值策略 error）、C2H4 …；提示「列值与设备单位不同时用倍率换算，例如 SCCM→SLPM 填 0.001。」；取消/应用/保存。 |
| `12-settings-safety.png` | 安全标签（306,394）：「保护策略」卡：写入失败时 下拉「全部关断（安全）」；窗口崩溃/失联时 下拉「保证实际流量归零（关闸并归零）」；轮询间隔 200 ms；设定值渐变时间 0.0 s；回读容差 自动；说明文字。 |
| `13-settings-display.png` | 显示标签（381,394）：「视图」卡：实际/设定容差 2.0 %；趋势时间窗口 60 s；界面缩放 下拉「自动（按桌面宽度）」；缩放倍数 1.00 ×（灰）；两行说明（界面缩放改完需重启软件生效；自动值按桌面逻辑宽度取 0.25 的倍数…；超出容差视为未到位。）。 |
| `14-settings-run.png` | 运行标签（456,394）：「运行」卡：IO 守护进程 开启（窗口经 alicatd 访问串口）；守护主机 127.0.0.1；守护端口 8767；崩溃策略 zero · 全部归零并关闭；配置文件 C:\ProgramData\AlicatFlowConsole\config.json；运行模式 演示（模拟器）；「运行状态」：当前内存 296 MB / 本次峰值 296 MB、工作集 326 MB、轮询周期 200 ms、曲线点数 444、日志条数 17、内存状态 正常；重置缓冲 按钮；取消/应用/保存。 |

未判定：右栏视图切换按钮 (client 1378,152) 在 4/4 在线（演示模式、1400×875）时点击两次（间隔 1100 ms）截屏仍为 2×2 卡片网格（图标有高亮变化），未观察到列表视图——是否该窗口尺寸下自动规则保持网格或按钮位置/行为不同待查（见 `s1-list`、`s2-gridback` 原图未入库；REPORT §13.14 记录）。

## 追加（R251，2026-12-27 01:30–01:34）：运行标签「重置缓冲」实际执行 + 视图切换（列表视图首次真机确认）

构建 6 `--demo --control-port 47421`，会话 1 任务 dsh-alicat-vt61 启动、vt62/vt63 动作，混合点击（SetCursorPos+PostMessage），LogonUI=0。

| 文件 | 内容 |
|---|---|
| `15-run-after-reset-buffers.png` | 全局设置 → 运行标签 → 点「重置缓冲」(client 1204,723) 后：「运行状态」变化——曲线点数 **444→24**、日志条数 **17→1**、当前内存 292 MB / 本次峰值 292 MB、工作集 332 MB、轮询周期 200 ms、内存状态 正常（重置前见 `14-settings-run.png`：444 / 17 / 296 MB） |
| `16-main-log-after-reset.png` | ESC 关闭设置后主窗口：运行日志「全部 1 · 工况 0 · 信息 1 · 告警 0 · 错误 0」，唯一一条 `01:30:37 信息 已重置曲线与日志缓冲。`；右栏 4/4 在线 4 张演示卡（CH4/C2H4/N2/Air，0.000 sccm，24.0 ℃，101.3 kPa，量程 500/500/250/2000 sccm）；底部 轮询 200 ms · 332 MB |
| `17-list-view.png` | 点右栏标题行最右的视图切换图标（**client 1342,147**——此前 R250 点的 1378,152 落在图标右侧空白，故未切换）→ **列表视图**：标题行 4/4 在线 + 筛选行 全部设备 / 全部状态 / **按设备类型** / 搜索设备（名称、Unit、…）；四行设备：CH4 Unit A · MC-L-500 · 500 SCCM；C2H4 Unit B · 21-1-02-0-500-500 · #470593；N2 Unit C · 21-1-00-1-250-250 · #61953；Air Unit D · MFC 2 SLPM。每行左侧色条 + 气体图标 + 名称，右侧 24.0 ℃、101.3 kPa、视图/齿轮/拖拽把手图标；行内 实际流量 0.000 sccm、设定流量 0.000 sccm 与迷你趋势图（刻度 0.02 / 0.00 / -0.02，彩色水平线）；底部动作条保持 |
| `18-grid-view-back.png` | 再点同一图标 (1342,147) → 切回 2×2 卡片网格视图 |

注：视图切换按钮位置为 1400×875 窗口下右栏标题行「4/4 在线」右侧的列表图标中心约 (1342,147)；R250 记录「视图切换未判定」由坐标偏右导致，R251 已确认真实切换生效。

## 追加（R252，2026-12-27 01:42–01:43）：全局设置「安全」标签编辑 轮询间隔 200→300 → 保存；再改回 200 → 保存（真实桌面写盘）

构建 6 `--demo --control-port 47421`，会话 1 任务 dsh-alicat-vt71 启动、vt72 动作，混合点击（SetCursorPos+PostMessage）；窗口 hwnd 18550542，rect 418,128–1818,1003，client 1400×875，fg=True。

- 操作：打开全局设置(522,64) → 安全标签(306,394) → 点「轮询间隔」输入框(900,527) → Ctrl+A → 逐字符键入 `300` → 点「保存」(1244,814)。随后重开：全局设置 → 安全 → 轮询间隔框 → Ctrl+A → 键入 `200` → 保存。
- `19-main-after-save-poll-300ms.png`：第一次保存后对话框关闭回主窗口——底部状态栏 **轮询: 300 ms**（原 200 ms），日志新增 `01:42:31 信息 设置已保存；本次改动不影响连接，保持在线。`（全部 17·信息 16·告警 1），右栏 4/4 在线；`config.json` 被重写（safety.poll_interval_ms=300，mtime 01:42:31）。
- `20-main-after-save-poll-200ms-restored.png`：第二次保存（改回 200）后——底部 **轮询: 200 ms**，日志再增 `01:42:39 信息 设置已保存；本次改动不影响连接，保持在线。`（全部 18·信息 17·告警 1），4/4 在线；`config.json` 最终 **safety.poll_interval_ms=200**、sha **`a5fa99ca883c4130…`**、mtime 01:42:39。
- 说明：保存设置会把当前内存中的 cfg（演示模式已套用 demo 名称）写盘——`ch4_main.label` 从 R247 的 `vt-save-` 回到 `CH4 · MC-L-500 · 500 SCCM`（`ch4_coflow.label = Air · MFC 2 SLPM` 等 demo 名）；即保存设置持久化了演示配置的名称（演示模式正常行为，测试机配置现状：sha a5fa99ca…，poll 200）。
- 清理：停应用、删任务 dsh-alicat-vt71/72、删 alicat-vt（15 项）；无进程；LogonUI=0。

## 追加（R253，2026-12-27 01:48）：全局设置「应用 / 取消 / 保存」语义真实桌面验证（安全 轮询间隔）

构建 6 `--demo --control-port 47421`，会话 1 任务 dsh-alicat-vt81 启动、vt82 动作，混合点击（SetCursorPos+PostMessage）；窗口 hwnd 51970292，rect 418,128–1818,1003，client 1400×875，fg=True。

- (a) 修改 轮询间隔 200→300 → 点「应用」(1165,814)：`21-after-apply-dialog-stays-open.png` 对话框**保持打开**、轮询间隔框显示 `300 ms`、「应用」按钮蓝色描边；后台日志出现 `01:48:11 信息 设置已保存；本次改动不影响连接，保持在线。`。再点「取消」(1085,814) → 回主窗口：`22-main-poll-300-after-apply-then-cancel.png` 底部 **轮询: 300 ms**、日志 全部 17·信息 16·告警 1（含 01:48:11 已保存行）→ **应用已写盘并生效，取消只关闭对话框不撤销已应用的值**。
- (b) 重开 → 安全 → 轮询间隔 改 300→200 → 点「取消」：`23-main-still-300-after-cancel-discards-200.png` 底部仍 **轮询: 300 ms**、日志仍 全部 17（无新的「设置已保存」行）→ **取消丢弃了未应用的 200 编辑**。
- (c) 重开 → 安全 → 轮询间隔 改 300→200 → 点「保存」(1244,814)：`24-main-poll-200-restored.png` 回主窗口，底部 **轮询: 200 ms**、日志 全部 18·信息 17（新增 `01:48:29 信息 设置已保存；本次改动不影响连接，保持在线。`）。`config.json` 最终 **poll_interval_ms=200**、sha `a5fa99ca883c4130…`、mtime 01:48:29。
- 清理：停应用、删任务 dsh-alicat-vt81/82、删 alicat-vt（15 项）；无进程；LogonUI=0。

## 追加（R254，2026-12-27 01:56–01:59）：全局设置「显示」标签 界面缩放 手动 1.25 → 保存 → 「需要重启」模态；稍后；恢复 自动 → 保存 → 再次「需要重启」；稍后

构建 6 `--demo --control-port 47421`，会话 1 任务 dsh-alicat-vt91 启动、vt92–vt96 动作，混合点击（SetCursorPos+PostMessage），窗口 hwnd 50073174，rect 418,128–1818,1003，client 1400×875，fg=True。

- 显示标签（381,394）；界面缩放下拉框 (490,582) → 弹出菜单两项：`自动（按桌面宽度）`（y≈626）、`手动`（y≈661）——点「手动」(480,661) → 下拉值变为 手动，缩放倍数输入框启用；点缩放倍数 (995,582) → Ctrl+A → 键入 `1.25` → 点「保存」(1244,814)。
- `25-scale-manual-1.25-restart-prompt.png`：保存后弹出 **「需要重启」模态**——「界面缩放已修改，需要重启软件后生效。现在重启，还是稍后手动重启？」按钮 **重启**（蓝，client 788,511）/ **稍后**（client 897,511）；背景 显示页：界面缩放 手动、缩放倍数 1.25 ×。此时 config.json 已写盘（sha f41ca3a1…→`4965ed99d3ca7091…`，mtime 01:57:44）。
- `26-main-after-save-manual.png`：点「稍后」(897,511) → 模态与设置对话框关闭，回到主窗口（**未重启**，窗口仍 1400×875）；日志新增 `01:57:44 信息 设置已保存；本次改动不影响连接，保持在线。`（全部 17·信息 16·告警 1）；底部 轮询: 200 ms·313 MB。
- 恢复：再开全局设置 → 显示 → 界面缩放下拉 → 选 `自动（按桌面宽度）` → 保存 → `27-scale-auto-restart-prompt.png`：界面缩放显示 自动（按桌面宽度）（缩放倍数框灰显 1.25 ×），再次弹出「需要重启」同文模态；config.json 写盘为 `ui_scale_mode=auto`、`ui_scale=1.25`（sha `107e135e7b7842a2…`，mtime 01:58:55）。
- `28-main-after-later.png`：再点「稍后」→ 回主窗口（未重启，窗口未变）；日志 全部 18·信息 17，新增 `01:58:55 信息 设置已保存；本次改动不影响连接，保持在线。`；底部 轮询: 200 ms·220 MB。
- 最终 valentines config：sha `107e135e7b7842a2…`、mtime 01:58:55、`ui_scale_mode=auto`、`ui_scale=1.25`（自动模式下灰显沿用值）、`safety.poll_interval_ms=200`。清理：停应用、删任务 dsh-alicat-vt91..96、删 alicat-vt（14 项）；无进程；LogonUI=0。

## 追加（R256/R257，2026-12-27 05:31–05:33）：构建 8 真机待机验收（valentines 已解锁，125% DPI）

构建 8 = 含 R255 网格 CardMetrics 修复 + R255b 列表轨/图标修复（exe `b3e52956…f8776d`，部署 valentines 03:50）。启动 `--demo --control-port 47421`（pid 40352，session 1，hwnd 19861102，rect 418,128–1818,1003，client 1400×874 物理像素 = 逻辑 1120×700，AppliedDPI=120→125%），任务 `dsh-alicat-b8a/b8s/b8u`。

| 文件 | 内容 |
|---|---|
| `29-build8-grid-125dpi.png` | 构建 8 网格视图（无 Excel 的 demo，全部 16 条日志为模拟零点行 698.4 kPa；日志无错误）。右侧 MFC 设备监控 4/4 在线：2×2 新卡片——标题 CH4▾ + Unit A（14px 级）、身份轨贴左框（left+1.4..4.6）、`设定 0.000 sccm`（mono 13px）、半圆仪表盘 + 0.000 sccm、迷你表满量程 **500/250/2000 sccm 全部完整显示**、底部红色温度计 24.0 ℃ + 紫色压力表 698.4 kPa + 蓝色风线 —；每个卡 ~307×232 物理（≈246×186 逻辑，scale 0.85 档）与 Python card_board 公式一致；对比旧构建 6 的同一窗口截图（16-main-log-after-reset.png）可见字号/位置/图标/轨全部按基线修正。 |
| `30-build8-list-125dpi.png` | 混合点击右栏视图翻转图标（client 1341,147）→ **列表视图**（右侧面板按 list 目标加宽）：4 条列表卡，身份轨贴左框、标题 CH4▾+`Unit A · MC-L-500 · 500 SCCM`、右侧红温度计 24.0 ℃ / 紫压力表 698.4 kPa / 蓝风线 — / 齿轮 / **3 竖条来源图标** / 拖拽点；实际流量 0.000 sccm（蓝）+ 设定流量 0.000 sccm + 右侧趋势图（刻度 0.02/0.00/-0.02）。 |
| `31-build8-grid-return-125dpi.png` | 再点同一图标 → 切回 2×2 网格视图（确认 toggle 双向生效）。 |

注：该次点击任务的 `GetForegroundWindow` 为 False（AttachThreadInput 抢焦点未成功）但 `SetCursorPos`+`PostMessage` 点击仍生效；此前两次失败是因为旧会话的窗口在闲置 1 小时后已被隐藏/最小化（EnumWindows 取不到窗口，截图仅 154–6471 B）；杀掉重启后窗口恢复正常（hwnd 19861102）。清理：停 pid 40352；删任务 b8a/b8s/b8t/b8u；删 alicat-vt（14 项）复查不存在；无进程；config 4563 B/107e135e…/mtime 01:58:55 未变；无 tare-history；LogonUI=0。

## 追加（R265，2026-12-27 11:53–11:54）：构建 9 真机 125% DPI 复拍成功（列表排版 R260）

构建 9 = `1738196ce55918d139fa8c441bd7b579e9186a81484b42fdf448b11fa7040e48`（40,592,416 B；含 R260 列表排版，**尚未含** R263 列起点对齐）。用户 11:5x 解锁 valentines；注意锁屏判据修正：**`LockApp.exe` pid 28948 自 2026-12-26 22:58:46 起常驻，即使用户解锁后仍在**，不能只看 `LockApp` 计数就判定锁屏；`LogonUI` 也只在密码提示时出现。可靠办法是运行交互探测（会话 1 任务 `GetCursorPos` 返回 ok=True 且 `CopyFromScreen` 成功/小图非黑）。本次实测 cursor_ok=True、CopyFromScreen 200×200 成功，随后同一任务（`dsh-alicat-b9cap`）启动 `--demo --control-port 47421` 并一次完成三张截图：pid 42304、session 1、hwnd 919430、rect 418,128–1818,1003（client 1400×874 物理 = 逻辑 1120×700，125% DPI），fg=True，`ax=0`（ScreenSaveActive=0）。

| 文件 | 内容 |
|---|---|
| `32-build9-grid-125dpi.png` | 构建 9 网格（4/4 在线 2×2 新卡片，与 R257 证据一致；底部有强制结束遗留 session.running 导致的崩溃恢复 toast，右下角桌面猫装饰遮住状态栏一角，不影响证据）；日志 全部 16·信息 15·告警 1·错误 0，零点行 698.4 kPa。 |
| `33-build9-list-125dpi.png` | **构建 9 真机列表视图（R260 新排版）**：`SetCursorPos`+`PostMessage` 点击视图翻转图标 client(1341,147) → 右侧面板加宽为列表目标，4 条列表卡（第 4 条 Air 底部被操作栏遮住一半可滚动）：CH4▾ + `Unit A · MC-L-500 · 500 SCCM`（名称 17px semibold、glyph 23×25）、列标题「实际流量/设定流量」10.4px #667085、实际读数 **0.000** 蓝色 mono 22px（双描 semibold）+ sccm（11.2px #667085）、设定 **0.000** 黑 mono 15.5px + sccm（9.5px #98A2B3）、顶行 红温度计 24.0 ℃ / 紫压力表 698.4 kPa / 蓝风线 —（12px #667085）、来源 3 竖条 + 齿轮 + 拖拽点、右侧趋势刻度 0.02/0.00/-0.02 与水平曲线；四卡设备色 蓝/绿/橙/紫。与 Python 参考 `main_demo_connected.png` 的字体大小/等宽字形/颜色/图标对照一致（列起点仍为旧 +23，R263 对齐未含在构建 9 中，待 build 10）。 |
| `34-build9-grid-return-125dpi.png` | 再点同一图标 → 切回 2×2 网格（无 toast 遮挡的网格画面，含桌面猫在右下边缘）。 |

清理：停 pid 42304；删任务 `dsh-alicat-b9cap`、`dsh-alicat-diag3`（rc=0）；删 `alicat-vt`（10 项）复查不存在；无进程；exe 仍构建 9 `1738196c…`；config 4563 B/`107e135e…`/mtime 01:58:55 未变；无 tare-history；LogonUI=0；ScreenSave=0/0/0。


## 构建 11 真机补拍（2026-12-27 16:52–16:55，125% DPI，逻辑 1120×700 / 物理 1400×874）

- **重要更正**：用户指出 valentines 并未锁屏。会话 1 诊断确认 `whoami=VALENTINES\king_`、`ps_sess=1`、`interactive=True`，桌面有 msedge（ScienceDirect 三页火焰论文）、Qoder CN、iWANLink、PowerToys 等真实窗口、explorer/dwm 运行；`CopyFromScreen` 在此前失败/全黑是因为**显示器休眠/关闭**（或桌面被息屏），不是锁屏。此前 README/报告中把 valentines 12:25 后的黑图/参数无效写成“仍锁屏/熄屏”应理解为“屏幕处于息屏/不可截屏状态”，不能作为锁屏证据。
- 唤醒+截屏：会话 1 任务内先 `SetThreadExecutionState([uint32]2147483651)`（DISPLAY+SYSTEM required）→ `mouse_event` 小幅往返 + F15 键 → 启动/聚焦应用后 `CopyFromScreen` 成功且非黑。
- 启动：exe 构建 11（40,602,560 B sha256 `9d61587defea7950171771107017aefc6239f7f00d8d79972668e198953f7bba`）`--demo --control-port 47421`；会话 1 任务 `dsh-alicat-v11cap`，pid 28064，hwnd 28643742，rect 418,128–1818,1003（1400×874 物理 = 1120×700 逻辑 @125%），fg=True，cursor_ok；屏幕采样非黑 **3080/3080**。

| 文件 | 内容 |
|---|---|
| `35-build11-grid-125dpi.png` | 构建 11 启动后 2×2 网格实拍（214,166 B）：4/4 在线（CH4/C2H4/N2/Air）；**角色图标为 R269 精确移植**——CH4 蓝火焰、C2H4 绿火焰、N2 橙水滴、Air 紫三条波；读数 0.000 sccm、24.0 ℃/698.4 kPa（演示模拟数据）；日志 全部16·信息15·告警1·错误0（含恢复接管 toast「上次运行未正常退出，已重新接管设备；设定值请确认后再继续。」——此前强制结束进程的预期行为）。 |
| `36-build11-list-125dpi.png` | 混合点击视图翻转 client(1341,147) → **列表视图实拍**（196,953 B，非黑 3071/3080）：**R263 列对齐生效**——实际流量/设定流量值列从卡片左边距 +11 起、动态设定列；4 张卡片（CH4 Unit A·MC-L-500·500 SCCM、C2H4 Unit B·21-1-02-0-500-500·#470593、N2 Unit C·21-1-00-1-250-250·#61953、Air Unit D·MFC 2 SLPM）；蓝火焰/绿火焰/橙水滴/紫波（R269）；每卡右侧红温度计 24.0 ℃、紫压力 698.4 kPa、蓝风线 —、齿轮/栏/拖动点；趋势迷你曲线平 0.00±0.02；第 4 张 Air 卡片在列表视口底部部分可见（可滚动）；桌面猫位于屏幕右上角。 |
| `38-build11-grid-settled-125dpi.png` | 切列表前网格稳定画面（217,896 B，非黑 3066/3080）。 |
| `37-build11-grid-return-125dpi.png` | 再点同一图标 → 切回网格（216,799 B，非黑 3070/3080，fg=True）：4/4 卡片正常，恢复 toast 已消失，猫在右上角；确认翻转往返。 |

- 清理：停 pid 28064；删任务 `dsh-alicat-v11cap`、`dsh-alicat-v11tog`；删 `alicat-v11cap`（9 项）与 `alicat-vt`（5 项），目录不存在；无进程/无 dsh-alicat 任务；`tare-history.json` 不存在；**config 仍 4563 B / mtime 2026-12-27 01:58:55 / sha256 `107e135e7b7842a294617224073b7f27747282bac36d4cc1e2c4d40e1c8b6bed` 未变**（demo 模式不写真实配置）；exe 仍构建 11。


## 构建 11 真机 125% 悬停态与气体菜单（2026-12-27 17:04–17:06，demo 模式，会话 1 任务 `dsh-alicat-h11`）

- 唤醒显示（`SetThreadExecutionState([uint32]2147483651)` + `mouse_event(1,±8,0,0,0)` + F15）后启动 exe 构建 11（40,602,560 B，`9d61587d…`）`--demo --control-port 47421`：pid 41160，hwnd 15207814，rect 418,128–1818,1003（1400×874 物理 = 1120×700 逻辑 @125%），fg=True。鼠标坐标经 `SetCursorPos`（物理像素）+ `PostMessage WM_MOUSEMOVE(0x0200)/WM_LBUTTONDOWN(0x0201)/WM_LBUTTONUP(0x0202)` 混合注入；`GetCursorPos` 回读移动后为 (1323,469)。**未选择任何气体项**、demo 模式，无真实配置/设备写入。
- 注：截图中跟随鼠标的黑色猫/毛线球是用户桌面上的第三方桌面宠物 `JadeCursorCompanion`（窗口标题 `JadeCursorCompanionBall`），不是应用内容；它只部分覆盖画面，悬停蓝框、气体按钮变蓝与菜单均已清晰可见。

| 文件 | 内容 |
|---|---|
| `39-build11-grid-hover-card-125dpi.png`（217,130 B，非黑 3064/3080） | 鼠标移至 CH4 网格卡 client(905,340) → **CH4 卡四边出现蓝色悬停描边（hover ring）**，其余卡片无描边；与 kittest 快照 `hover_card_ring_grid.png` 一致。 |
| `40-build11-grid-hover-gasbutton-125dpi.png`（219,595 B，非黑 3071/3080） | 鼠标移至 CH4 标题区气体按钮 client(808,250) → **「CH4 ▾」文字变蓝（#316CF4）**，对应 Python `QToolButton#gasButton:hover { color:#316CF4; }`；与 `gas_button_hover_list.png` 同规则。 |
| `41-build11-grid-gas-menu-open-125dpi.png`（209,216 B，非黑 3067/3080）及 `41b-…-gas-menu-crop.png` | 点击气体按钮 → **气体下拉菜单打开**：纵向列表 **Air、Ar、CH4（当前项浅蓝底 #EFF6FF + 蓝色 ✓）、CO、CO2、C2H6、H2、He、N2、N2O、Ne**（右侧滚动条，O2 等在下方可滚）；菜单浮于卡片之上、CH4 卡保持悬停蓝框；背景表盘/迷你表 500 sccm 正常。 |
| `42-build11-grid-after-menu-close-125dpi.png`（219,323 B，非黑 3067/3080） | 混合点击空白 client(60,840) → 菜单关闭；菜单区域与基线 `h-base.png` 像素平均绝对差 **0.0**（菜单确实消失且未选新气体，CH4 保持）；全屏平均差 1.4 仅因日志滚动/时间戳。 |
| `43-build11-list-hover-card-125dpi.png`（204,956 B，非黑 3062/3080） | 点视图翻转 client(1341,147) 切列表后鼠标移至首张列表卡 client(900,300) → **CH4 列表卡出现蓝色悬停描边**，其余卡片无描边；与 kittest `hover_card_ring_list.png` 一致。 |

- 同轮 `h-list.png`（194,582 B，3080/3080）与 `h-back.png`（222,936 B，3070/3080，fg=True）再次确认列表/回网格翻转正常。
- 清理：停 pid 41160；删任务 `dsh-alicat-h11`；删 `C:\Users\king_\AppData\Local\Temp\alicat-hover11`（11 项），目录不存在；无进程/无 dsh-alicat 任务；`tare-history.json` 不存在；**config 仍 4563 B / `107e135e7b7842a294617224073b7f27747282bac36d4cc1e2c4d40e1c8b6bed` / mtime 2026-12-27 01:58:55 未变**；exe 仍构建 11。


## 构建 12（R278 用户视觉反馈修复）真机 125% 复拍（2026-12-27 18:57–18:58，demo 模式，任务 `dsh-alicat-v12cap`）

- 部署：build 12（exe 40,605,632 B，sha256 `9f22fbc64ecc4c02bbc06c572402010708960c3ab30ba5d370d4e65a98368bde`，mtime 18:53:41，Valid；HEAD 449e7a3）18:54:39 静默装到 valentines、18:55:40 装到 ustc-mw，setup rc=0，config 未变（4563 B `107e135e7b7842a2…` / 5976 B `c56542a4c768e1e5…`）。
- 采集：会话 1 唤醒显示（`SetThreadExecutionState 0x80000003` + 鼠标微动 + F15）→ 启动 exe 构建 12 `--demo --control-port 47421`：pid 31068，hwnd 80743116，rect 418,128–1818,1003（1400×874 = 1120×700 @125%），fg=True；非黑采样 grid 3068/3080、list 3067/3080、back 3069/3080。

| 文件 | 内容 |
|---|---|
| `44-build12-grid-r278-125dpi.png`（227,506 B） | 构建 12 125% 网格实拍：**① 实际流量读数「0.000」明显放大**（物理墨迹约 107×29 px，原 84×22）填满主表盘下半碗形空间；**② 红温度计 24.0 ℃ / 紫压力 698.4 kPa / 蓝风线 — 作为整体在卡片内容宽度内居中**（不再偏左）；**③ 主表盘弧带加粗**（125% 实机 ≈12.5 物理 px，原 ~10.8）；**④ 顶栏「扫描设备」图标**为与 Python 相同的双弧+点 wifi 形，和文字垂直居中对齐不再下沉。4/4 在线（CH4/C2H4/N2/Air），角色图标 R269 蓝火焰/绿火焰/橙水滴/紫波；桌面猫部分遮挡左下日志（用户桌面宠物，非应用）。 |
| `45-build12-list-r278-125dpi.png`（200,058 B） | 点击视图翻转后列表视图实拍：R263 列对齐/R269 图标不变；顶栏扫描图标同样对齐；第 4 张 Air 卡在视口底部部分可见（可滚动）。 |
| `46-build12-grid-back-r278-125dpi.png`（229,475 B） | 再点翻转回网格，fg=True，布局与 44 一致。 |

- 清理：停 pid 31068；删任务 `dsh-alicat-v12cap`；删 `C:\Users\king_\AppData\Local\Temp\alicat-v12cap`（6 项）；无进程/无 dsh-alicat 任务、目录不存在；`tare-history.json` 不存在；**config 仍 4563 B / `107e135e7b7842a294617224073b7f27747282bac36d4cc1e2c4d40e1c8b6bed` / mtime 2026-12-27 01:58:55 未变**；exe 仍构建 12 `9f22fbc6…`。


## 构建 13 真机 125% 冒烟与最终画面（2026-12-27 20:55–20:58，demo 模式，任务 `dsh-alicat-v13smoke`）

- 部署后冒烟：exe 构建 13（40,610,848 B，sha256 `f4091c9650449144879371cd8a3df376b9a201b8c469bfe264ac651cbd32a3d0`）`--demo --control-port 47421`，会话 1 唤醒后启动：pid 23468，hwnd 145230660，rect 418,128–1818,1003（1400×874 物理 = 1120×700 逻辑 @125%），fg=True；屏幕非黑采样 **3068/3080**。
- `47-build13-grid-125dpi.png`（214,021 B）：构建 13 最终网格实拍——**R278 四项一次看全**：①四张卡读数「0.000」放大（蓝/绿/橙/紫，充满主表盘下半）；②主表盘弧带加粗（已过半的彩色渐变半弧与灰色空槽同宽，约 12.5 物理 px）；③⏐ 红温度计 24.0 ℃ / 紫压力 698.4 kPa / 蓝风线 — ⏐ 在每张卡片内容宽度内整体居中；④顶栏「扫描设备」双弧+点图标与文字垂直居中。R269 角色图标（蓝火焰 CH4 / 绿火焰 C2H4 / 橙水滴 N2 / 紫三条波 Air）、R263/R260 卡片其它元素不变；4/4 在线；日志 全部12·信息11·告警1·错误0（告警 1 = 强制结束遗留的恢复接管提示，底部 toast 同步显示「上次运行未正常退出，已重新接管设备；设定值请确认后再继续。」——预期）；左下角黑猫仍为用户第三方桌面宠物。
- 清理：停 pid 23468；删任务 `dsh-alicat-v13smoke`；删 `C:\Users\king_\AppData\Local\Temp\alicat-v13smoke`（4 项）；无进程/无 dsh-alicat 任务/目录不存在；`tare-history.json` 不存在；**config 仍 4563 B / `107e135e7b7842a2…` / mtime 2026-12-27 01:58:55 未变**；exe 仍构建 13 `f4091c96…`。
