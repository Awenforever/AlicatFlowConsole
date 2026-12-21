# ustc-mw 真机验收与 P6 切换记录（2026-12-20 / 2026-12-21）

> 授权：用户 2026-12-20 当窗消息「授权在USTC wmw上做真机验收，可以真实安装/卸载/升级/写入/执行，但禁止通气。」；2026-12-21 00:55 用户进一步消息「1、2、3都授权，并且ustc-wmw已解锁，1等到后面我去办公室了在做，目前不在。」（1=仪表级验收：等用户在办公室现场做；2=真桌面屏幕级目视与交互验收；3=旧 Python 部署的实际切换）。
> 范围：仅对 ustc-mw 上的新安装包与只读 CLI 探测；**未对仪表执行任何将开启阀门的写入**（无 setpoint、无 apply、无 shut/tare/gas 写）；未启动 GUI 进程。
> 证据文件：`docs/rust-verify/real-acceptance/`（从 ustc-mw `C:\AlicatRig\_rust-accept\out\` 原样取回）。

## 1. 目标机与访问

- `DESKTOP-MGCJK2F`（tailnet `100.69.4.101`，用户 `wmw`，profile `C:\Users\Administrator`），Windows NT 10.0.26300，PowerShell 5.1。
- invictus 的系统 OpenSSH 未解析别名 `ustc-mw`（`Could not resolve hostname`），改用显式 `ssh -i ~/.ssh/id_tailnet -o IdentitiesOnly=yes wmw@100.69.4.101` 成功（与中心 playbook/ssh.md「别名只在 Host 块里生效」一致）。
- 开始时无 Alicat 进程运行；串口：COM1（板载）、COM3（Prolific USB-to-Serial，VID:PID 067B:2303，序列号 6）、COM4（FTDI USB Serial Port，0403:6001，序列号 ABBCDSQPA）。
- 既有部署都在 `C:\AlicatRig\`（最新为 `AlicatFlowConsole-20261217-fix2`）与 `C:\AlicatRig\AlicatFlowConsole`；安装前 `C:\Program Files\Alicat Manifold Vision` 不存在、HKLM 无 Alicat 卸载项。既有 Python 部署未改动，只读取配置（副本 `config-prod-copy.json` 来自 `…-20261217-fix2\AlicatFlowConsole\AlicatFlowConsole-data\config.json`，sha256 前缀 72E2CCBB2A8442D1；`config-bench-copy.json` 来自 `C:\AlicatRig\config-ustc-wmw-20261216.json`，前缀 3BF3F709F6FF644F）。
- 构建物（本地 release，0.4.0，代码基线 152e67f + 下文自删除修复）：`AlicatFlowConsole.exe` 37,983,744 B sha256[0:16] `723f118aca1e8a20`；`setup.exe` 31,961,088 B `5172b636069aa085`；`payload.zip` 36,285,766 B `372e4b61fe75a64c`；`AlicatFlowConsole-uninstall.exe` 31,557,632 B `5d8427f23d60991e`。tar 管道传至 `C:\AlicatRig\_rust-accept\`，远端 Get-FileHash 与本地一致。

## 2. 真机只读验收（串口真实打开；仪表当前无应答）

| 动作 | 结果 |
|---|---|
| `--gas-catalogue --output …`（未安装也可运行） | rc=0；`count=127`，first `Air,Ar,CH4,CO,CO2,C2H6`，last `FG-6,P-10,D2`（与旧版真机 E11 记录一致） |
| `--port-report --port-report-json --config <prod 副本>` | rc=0；COM3/COM4 均 `present=true, open_ok=true, verdict=端口可打开`；COM3=Prolific USB-to-Serial（067B:2303，serial 6），COM4=USB Serial Port（0403:6001，serial ABBCDSQPA）；present=[COM1,COM3,COM4] |
| `--probe-hardware --read-only --config <prod 副本>` | rc=1；`connect_ok=true`，串口打开（COM3/COM4），但 Unit A（COM3）/Unit B（COM4）各 10 次采样全部“等待响应超时（0.45s）”，`online_devices=0/2`；`connect_message=串口已打开，但没有任何受控设备响应。请检查 Unit ID、波特率、供电和接线。`（该配置为 12-17 扫描生成的 scan_a/scan_b，full_scale=0） |
| `--probe-hardware --read-only --samples 3 --config <bench 副本>`（Unit E@COM3、Unit B@COM4，full_scale 250/500） | rc=1；air_e/ch4_b 各 3 次超时，`online_devices=0/2`；日志含两条自动重试 WARN 与同一 connect_message |
| `--scan --read-only --output …` | rc=2；ports=[COM1,COM3,COM4]，`found=[]`，port_errors={}，耗时约 26 s |
| **对照**：旧 Python 部署 `C:\AlicatRig\AlicatFlowConsole\AlicatFlowConsole.exe --probe-hardware --read-only --samples 3 --config <bench 副本>` | rc=1；air_e/ch4_b 各 3 次 0.45s 超时，0/2，同一 connect_message（stderr 两条重试 WARN） |

结论：此刻 COM3/COM4 打开正常但**仪表没有任何应答**（Rust 与旧 Python 均超时，Rust `--scan` A–Z 也无发现）；属于现场仪表状态（未上电/未接/不在这些口），不是 Rust 特有缺陷。**仪表级验收（固件/序列号/读数/寄存器）本轮无法完成，待仪表上电接线后重跑只读项。** 本轮未执行任何开启气路的操作。

## 3. 真实安装 / 升级 / 卸载（ustc-mw 实机）

1. **user 作用域安装**（`setup.exe --silent`，默认 scope=user）：rc=0，2.4 s；target `C:\Users\Administrator\AppData\Local\Programs\Alicat Manifold Vision`，data `C:\Users\Administrator\AppData\Local\AlicatFlowConsole-data`（writable true）；steps：payload、data-pointer、desktop-shortcut、start-menu-shortcut、registry；warnings：`certutil: `（空消息，无 certificate 步骤）。核对：桌面 `Alicat Manifold Vision.lnk`、开始菜单 `Alicat Manifold Vision\`（应用 + 卸载两个 lnk）、HKCU 卸载项 `Alicat Manifold Vision | 0.4.0 | …`；已安装 exe `--version` → `AlicatFlowConsole 0.4.0`；`--self-test`（仅 demo 模拟器）rc=0，`ok=true, online=4, apply_ok=true`，setpoints readback 100=target 100。
2. **升级**（再次 `setup.exe --silent` 覆盖同目录）：rc=0，2.1 s；install.json 的 steps 相同；payload 文件与快捷方式重写（16:04:38）；`EstimatedSize` 67911→67912。
3. **卸载（旧构建）**：已安装卸载器 `--silent` → rc=0，1.4 s，`problems=[]`，steps：shortcuts、certificates、registry、program-files；桌面/开始菜单/HKCU 项均删除，数据目录按设计保留（notes 记「已保留数据目录」）；**但 target 目录仍残留运行中的 `AlicatFlowConsole-uninstall.exe`**。
4. **机器级安装（旧构建）**：`setup.exe --silent --scope machine` → rc=0；target `C:\Program Files\Alicat Manifold Vision`，data `C:\ProgramData\AlicatFlowConsole`（data-path.txt），HKLM 卸载项 `Alicat Manifold Vision | 0.4.0 | C:\Program Files\Alicat Manifold Vision`，公共桌面 lnk、公共开始菜单 `Alicat Manifold Vision\`（应用 + 卸载 lnk）均存在，用户桌面无 lnk；已安装 exe `--version` rc=0 `AlicatFlowConsole 0.4.0`。

### 发现并修复的缺陷：卸载器自删除

- 现象：卸载 rc=0、其余项全清，安装目录仍留卸载器自身（运行中的 exe 无法删除自己）。
- 根因：`installer.rs::schedule_self_delete` 已实现但**没有任何调用点**；且脚本从调用方继承 CWD（若 CWD 在待删目录内，`rd /s /q` 也会失败）。
- 修复：`bin/uninstaller.rs` 与 `bin/setup.rs --uninstall` 在真实卸载后调用 `schedule_self_delete(&install_dir)`（`--dry-side-effects` 不调用）；脚本改为 `setlocal`/`%DIR%`、循环最多 40 次 `rd /s /q`、结束自删脚本，`cmd` 以 `current_dir(temp_dir)` 启动；新增回归测试 `rust/crates/alicat-setup/tests/self_delete.rs::schedule_self_delete_removes_a_tree_after_a_short_delay`（5.47 s 通过，带空格目录 + 嵌套 `_internal/assets`）。
- 复测（修复后构建）：在 staging 用新卸载器 `--dir "C:\Program Files\Alicat Manifold Vision" --silent` → rc=0，`problems=[]`，`notes=[已保留数据目录：C:\ProgramData\AlicatFlowConsole]`；7 s 后 target 已不存在，公共桌面 lnk、公共开始菜单目录、HKLM 卸载项均消失，数据目录保留。
- 清理：user 作用域测试在 `C:\Users\Administrator\AppData\Local\Programs\Alicat Manifold Vision` 的残留 exe 与测试数据目录 `…\AppData\Local\AlicatFlowConsole-data` 已删除（只删本轮自己创建的目录）。

## 4. 收尾状态与仍待完成

- **最终状态**：ustc-mw 以修复后的构建完成机器级安装并**保留安装**（`C:\Program Files\Alicat Manifold Vision`，数据 `C:\ProgramData\AlicatFlowConsole`），安装 rc=0、2.3 s；steps：payload、data-pointer、desktop-shortcut、start-menu-shortcut、**certificate**、registry；warnings=[]；已安装 exe `--version` → 0.4.0，`--gas-catalogue` → count 127，`--self-test` rc=0（ok=true、online=4、apply_ok=true）；数据目录存在且含 config.json。旧 Python 部署未改动。
- 临时目录 `C:\AlicatRig\_rust-accept`（安装包副本/配置副本/输出）在本轮记账后删除；证据已取回本仓库。
- **未完成**：① 仪表级真机只读/写入验收（当前仪表无应答，需现场上电接线；用户已明确“禁止通气”，任何会通气的写入不在本轮授权内）；② 真实桌面（GUI）在 ustc-mw 的目视验收（本轮未启动窗口）；③ 旧 Python 部署的替换/切换（未做，P6 实际切换仍待授权）。

## 5. 真实桌面（GUI）验收：部分完成（2026-12-20 16:47–16:49）

- **方法**：使用 `windows-real-desktop-control` 技能，把 payload 经 InteractiveToken 计划任务投递到 ustc-mw 的会话 1（`session1-run.ps1`；SSH shell 自报 `current shell: session=0 interactive=False`）。任务名 `dsh-session1-377d72a4`，完成后自动停止并注销（复核 `dsh-session1-*` 任务 0 个）。
- **第一次 payload（`--demo`）**：`payload session=1 interactive=True`；启动已安装 exe（pid 26696，args `--demo`）；13 s 后 `alive=True mainWindowTitle=[AlicatFlowConsole] responding=True wsMB=352 cpu=1.1`；`enum-windows` 在会话 1 列出该窗口（`Windows Class` / `AlicatFlowConsole`）；`drive-and-shot.ps1 -WindowTitle Alicat -WindowOnly` 报告窗口 `hwnd=29238672 title=AlicatFlowConsole x=182 y=182 w=1400 h=860`，同时 `locked=true`；整屏抓取得到的是 **Windows 锁屏画面**（时钟/天气卡片），不是应用画面 → **控制台会话当前锁屏，屏幕级目视与真实鼠标/键盘交互验收被阻塞**（技能明确不尝试解锁；需操作员本人解锁会话）。随后 `CloseMainWindow()` 优雅退出（`closed gracefully`）。
- **第二次 payload（`--demo --screenshot … --screenshot-delay 3000`）**：应用在会话 1 真实创建窗口，3 s 后由自身窗口抓帧写出 `app-shot-demo.png`（208,340 B，1400×860）并自行退出（`alive=False`）。
- **已查看应用自抓帧**（`docs/rust-verify/real-acceptance/ustc-mw-app-shot-demo.png`）：完整 Rust UI 正常渲染——标题栏 `Alicat Manifold Vision v0.4.0` 与 macOS 风格三圆点；工具栏（打开 Excel / 重新加载 / 扫描设备 / 全局设置 / 诊断 / 演示模式（激活态）/ 只读模式 / 帮助 / 关于）；左侧“实验工况表”空态（“尚未导入 Excel / 点击‘打开 Excel’选择文件”）；右侧“MFC 设备监控 4/4 在线”与 4 张 demo 卡片（CH4 Unit A · MC-L-500 · 500 SCCM；C2H4 Unit B；N2 Unit C；Air Unit D · MFC 2 SLPM），各卡有实测/设定流量、24.0 °C、101.3 kPa、图标与量程条；左下“运行日志”过滤 chips（全部 6 / 工况 0 / 信息 6 / 告警 0 / 错误 0）与 6 条日志（16:48:24 演示模式：模拟器已启动；A–D 设定值方言自动识别为 明文；已连接 4/4 台设备。）；底部状态条（尚未加载工况、实验时钟 00:00:00、当前工况 —、实验 0s · 平均 —、上次下发 —、首尾差 —、轮询 50 ms、内存 94 MB）。
- **证据文件**：`docs/rust-verify/real-acceptance/ustc-mw-app-shot-demo.png`（应用真实窗口自抓帧）、`gui-shot-demo.json`（drive-and-shot 报告：window rect、locked=true、屏幕 1920×1080 ×2）、`gui-payload.log`。锁屏抓屏不含应用画面，未纳入仓库。
- **待做**：桌面解锁后的**屏幕级**目视验收与真实鼠标/键盘交互（打开 Excel 文件对话框、切换网格/列表、悬停、切只读、关闭重开单实例等）；真实串口配置下的窗口显示（当前仪表无应答）。
- **清理**：ustc-mw 临时目录 `C:\AlicatRig\_rust-accept` 已删除（含 gui 脚本、抓屏、截图）；无残留计划任务；无 Alicat 进程；机器级安装保留。
## 6. 复测记录（只读）

- 2026-12-20 16:59：已安装 0.4.0 `--probe-hardware --read-only --config C:\AlicatRig\config-ustc-wmw-20261216.json --samples 2` → rc=1，`online 0/2`，air_e/ch4_b 各 2 次 0.45s 超时（仪表仍未上电/未接）。未写入、未通气。


## 7. 真桌面完整验收 + P6 切换执行（2026-12-21 01:07–02:37）

### 7.1 前提与最终构建

- 01:07、01:11 两次用会话 1 任务抓屏仍为 Windows 锁屏（drive-and-shot `locked=true`、`LogonUI` 在运行；截图为锁屏时钟）——用户此前解锁后桌面闲置自动再锁。01:18 用 `ask_user_question` 请用户重新解锁并保持唤醒，用户确认；01:19 复核 `locked=false`、`LogonUI=0`。
- 最终构建 = HEAD `11fc28d` + 本节 `7.4 的 3 项桌面验收修复（未打新 tag，版本仍 0.4.0）：`AlicatFlowConsole.exe` 38,013,440 B sha256[0:16] `7cafa1943223cae8`（PE subsystem=2 GUI）；`setup.exe` 31,961,088 B `119e9b6793cae744`；`payload.zip` 36,297,513 B `eb5c0a73b62d5e65`；`AlicatFlowConsole-uninstall.exe` 31,557,632 B `eb49159f20ff5ec5`。
- 方法：沿用 `windows-real-desktop-control` 技能：payload 经 `session1-run.ps1`（InteractiveToken 计划任务）投递到 ustc-mw 会话 1（payload 自报 `session=1 interactive=True user=wmw`，`logonui=0`）；窗口由 EnumWindows 按进程号定位、`SetForegroundWindow` 置前、`SetWindowPos` 移到屏幕 (100,50) 使 1400×860 整窗（含底部状态条）位于任务栏之上；每步用 `CopyFromScreen` 抓**真实屏幕像素**（窗口区域 1400×860）；点击用 `SetCursorPos` + `mouse_event`（真实输入），Esc 用 `keybd_event`。每次操作后记录前台窗口标题。

### 7.2 真桌面交互验收（最终构建；证据 docs/rust-verify/real-acceptance/desktop/）

**Pass d3 —— `--demo --config <config.example.json 副本> --excel <旧部署 data/实验工况表.xlsx 副本>`**（30 次截图，日志 `gui-accept-d3-demo.log`）

| 真实操作 | 结果（屏幕像素证据） |
|---|---|
| 启动、激活 | 窗口 `AlicatFlowConsole` 1400×860 `responding=True`；前台=AlicatFlowConsole；**无黑色控制台窗口**；演示模式 4/4 在线、表格 1/318 工况与 13 行可见、日志 6 条、状态条 “101.325kPa / 稀释剂 N2 3:1 (富甲烷) … 轮询: 200 ms” 全部正常。截图 `demo-initial.png` |
| 悬停设备卡 (1000,250) | 指针分 12 步移到卡片上并停留 0.9 s（真实光标移动）；该步截帧与 initial 的像素差异仅出现在日志区滚动条/过滤计数与状态条内存数字等时间驱动区域（4 483 px），卡片本身未见悬停变色——与已知差距“悬停态未移植/未验证”一致，不宣称悬停视觉通过。截图 `demo-hover-card.png` |
| 点击 只读模式 (676,57) | 按钮变为激活高亮（与“演示模式”同款蓝底），日志新增条目；再点一次恢复非高亮。截图 `demo-readonly-on.png` / `demo-readonly-off.png` |
| 点击 网格/列表切换 (1352,116) | 右侧换成 4 张表盘卡片（CH4 500 SCCM、C2H4 500、N2 250、CH4 2000 SCCM co-flow，各带 0.000 读数与 24.0°C/101.3kPa），右上图标换为列表图标；再点一次回列表。截图 `demo-grid.png` / `demo-list.png` |
| 点击 全局设置 (398,57) → Esc | 打开“全局设置”对话框（设备与数据源 4 台、串口/Excel/安全/显示/运行 标签、bus1、系统检测串口 COM1/COM3 Prolific/COM4 FTDI）；Esc 关闭回到主界面。截图 `demo-settings-open.png` |
| 点击 帮助 (805,57) → Esc | 帮助对话框打开、Esc 关闭。截图 `demo-help-open.png` |
| 点击 关于 (867,57) → Esc | 关于对话框（Alicat Manifold Vision 版本 v0.4.0 · Rust 纯原生重写（egui/eframe）…）打开、Esc 关闭。截图 `demo-about-open.png` |
| 点击 诊断 (474,57) → Esc | 诊断对话框：“诊断结果 · 共 0 项 / 未发现需要处理的问题”，错误 0 / 警告 0 / 提示 0 —— **不再误报“还没有加载 Excel 工况表”**（`7.4-2）；Esc 关闭。截图 `demo-diagnostics-open.png` |
| 点击 扫描设备 (310,57) → Esc | 扫描对话框：“扫描完成：1 个串口，发现 4 台 Alicat”，表列 A/CH4、B/C2H4、C/N2、D/CH4（DEMO 演示设备，演示模式标签），按钮 重新扫描/应用连接；Esc 关闭。截图 `demo-scan-open.png` |
| 点击窗口红点 (24,17) | 进程优雅退出 `closed gracefully=True`；退出后残留进程 0；计划任务已注销 |

**Pass d4 —— 同 demo，补充操作**（日志 `gui-accept-d4-demo.log`）

| 真实操作 | 结果 |
|---|---|
| 点击 下一工况 (955,790) | 选中行由第 1 行移到第 2 行（表格高亮行与右侧卡片对应变化，像素差异可见）。截图 `demo-next-condition.png` |
| 点击 重新加载 (181,57) | 重新加载工作簿（日志新增“已加载 318 条工况，6 个 sheet。”，条目 13 条 → 14 条）。截图 `demo-reload.png` |
| 点击 打开 Excel (76,57) | 打开 **rfd 原生 Windows 文件选择对话框**，标题“选择 Excel 工况表”（与 app 同进程 pid 80732，前台窗口=该对话框），文件类型过滤 “Excel 工况表 (*.xlsx;*.xlsm;…)”，默认目录 staging；按 **Esc** 后对话框关闭，前台窗口回到 AlicatFlowConsole，主界面恢复。截图仅记录日志（原生对话框画面含操作员个人目录信息，不入库） |
| 点击红点关闭 | 优雅退出；进程 0 |

**Pass n2 —— 正常模式（已安装 exe 无参数，生产配置）**（日志 `gui-accept-n2-normal.log`）

- 启动后读取 `C:\ProgramData\AlicatFlowConsole\config.json`（已导入的旧 Python fix2 生产配置）；应用自动拉起守护进程：`AlicatFlowConsole.exe --daemon --daemon-port 8766 --config C:\ProgramData\AlicatFlowConsole\config.json`（pid 49216；应用 pid 82204）。
- 窗口 1400×860 `responding=True`、无控制台窗口；界面：“MFC 设备监控 未连接” + 过滤行 + **两张来自生产配置的离线卡片**：`He · Unit A · A · COM3`（离线 / 等待数据 / slpm）与 `CH4 · Unit B · B · COM4`（离线 / 等待数据 / sccm）；左侧“尚未导入 Excel”空态；日志 0 条（上次会话已优雅关闭，无 session.running 残留告警）；状态条“尚未加载工况 … 轮询: 200 ms”。截图 `normal-initial-offline.png`。
- 单实例：再启动一个同名实例（pid 66676）→ 约 1 s 内自行退出，**退出码 2**；标题 `AlicatFlowConsole` 的可见窗口仍为 1 个。
- 点击红点关闭 → 优雅退出 `closed gracefully=True`；守护进程按设计继续运行（剩余 1 个进程）；验收完成后手工 `Stop-Process` 停掉该守护进程（pid 49216），进程 0。
- 未点击“扫描设备/应用连接”，未打开串口：仪表仍无应答（2026-12-20 16:0x 只读探测 0/2），串口级/仪表级验收留待用户在办公室现场上电后补做；全程未通气、未对仪表写入。

### 7.3 P6 切换执行（ustc-mw，2026-12-21 01:09 / 01:36 / 02:35 三次升级中的最终状态）

1. **升级到最终构建**：`setup.exe --silent --scope machine` rc=0（steps payload, data-pointer, desktop-shortcut, start-menu-shortcut, certificate, registry；warnings=[]）→ `C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe` sha `7cafa1943223cae8`（mtime 2026-12-21 02:35:15），`AlicatFlowConsole-uninstall.exe` sha `eb49159f20ff5ec5`。
2. **备份（长期保留）**：`C:\AlicatRig\_rust-backup-20261221\`：`programdata-config-before-switch.json`（切换前 Rust 默认配置，sha 前缀 f2b424bc007c1a68）、`install-before-switch.json`（切换前安装记录）、`python-config-fix2.json`（旧 Python fix2 配置副本，sha 72e2ccbb2a8442d1）。
3. **生产配置沿用**：把旧 Python 部署 `C:\AlicatRig\AlicatFlowConsole-20261217-fix2\AlicatFlowConsole\AlicatFlowConsole-data\config.json` 原样复制为 `C:\ProgramData\AlicatFlowConsole\config.json`（sha 72e2ccbb2a8442d1 一致，6222 B；schema 1；ports bus1→COM3 19200 ascii、port2→COM4 19200 ascii；启用 scan_a（A，He，SLPM）、scan_b（B，CH4，SCCM），full_scale=0；其余 4 台占位设备 disabled；io_daemon=true）。用已安装 exe 不带 `--config` 运行 `--port-report --port-report-json` rc=0：COM3/COM4 present、open_ok=true、verdict 端口可打开 → 确认默认数据目录读到生产配置。
4. **入口**：
   - 主入口：公共桌面 `Alicat Manifold Vision.lnk` → `C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe`（安装器创建）；开始菜单 → Alicat Manifold Vision → Alicat Manifold Vision（同 target；同目录另有“卸载 Alicat Manifold Vision”）。
   - 新增 `C:\AlicatRig\启动 Alicat Manifold Vision.lnk` → Rust exe（WorkingDirectory=安装目录）。
   - 回滚入口：`C:\AlicatRig\回滚 启动 Python 20261217-fix2.lnk` → `C:\AlicatRig\AlicatFlowConsole-20261217-fix2\AlicatFlowConsole\AlicatFlowConsole.exe`（旧 exe sha 前缀 6516020F5E2EF171，文件未动）。
   - 操作员说明：`C:\AlicatRig\SWITCH-RUST-20261221.md`（入口、配置、备份、回滚步骤、已知状态）。
   - 旧 Python 部署目录（fix2 及更早的 `AlicatFlowConsole\` 等）与旧数据目录**未修改**；此前旧部署没有桌面/开始菜单快捷方式（直接运行 exe），本次未删除任何旧文件。`C:\Users\...\AlicatRig\*.lnk` 两个新快捷方式文件名在首轮因 stdin 编码出现乱码，已用 base64 UTF-8 重建并核对目标路径。
5. **回滚**：关闭 Rust 窗口；任务管理器结束 `AlicatFlowConsole.exe` 进程（含 `--daemon`）；双击 `回滚 启动 Python 20261217-fix2.lnk`（旧配置/数据未动，无需恢复）。卸载 Rust：开始菜单“卸载 Alicat Manifold Vision”（默认保留数据目录 `C:\ProgramData\AlicatFlowConsole`）。备份在 `C:\AlicatRig\_rust-backup-20261221\`。
6. 临时 staging `C:\AlicatRig\_rust-accept`（安装包副本、gui 脚本、截图、日志、配置副本）在记账后删除；证据已取回本仓库。

### 7.4 真桌面验收中发现并修复的缺陷（均含回归测试，commit 见下）

1. **GUI 启动伴随黑色控制台窗口**：release 构建未设 windows subsystem → 以 `Start-Process` 启动时除主窗口外另有标题为 exe 路径的黑色控制台窗（993×519，抢占前台），首次验收时真实鼠标点击全部落在该控制台窗口上（`Find-AppWindow` 找到的第一个窗口）。修复：`alicat-app/src/main.rs`、`alicat-setup/src/bin/setup.rs`、`uninstaller.rs` 加 `#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]`（debug 保留控制台便于 `cargo run`/测试；GUI 子系统进程在 stdout 被重定向时仍能输出，CLI 模式/脚本捕获不受影响）。关联修复 `rust/packaging/build-release.ps1`：GUI 子系统 `setup.exe --pack-payload` 用 `&` 调用不等待且 `$LASTEXITCODE` 为空 → 改用 `ProcessStartInfo`（UseShellExecute=false）+ WaitForExit + ExitCode（同时避开 Windows PowerShell 5.1 在环境含 NO_PROXY/no_proxy 重复键时 Start-Process 的 “Item has already been added” 报错）。PE 头复核：dist 中三轮二进制 subsystem 均为 2（GUI）；真桌面复测无控制台窗口（`7.2）。
2. **加载工作簿后诊断仍报“还没有加载 Excel 工况表”**：Rust `UiState::load_workbook` 只写 `workbook_path`，未像 Python `_apply_workbook` 那样更新 `cfg.excel.path` 与 `cfg.excel.header_signature`；诊断规则 `diagnostics::analyze`（`cfg.excel.path.trim().is_empty()`）与设置页“工作簿路径”读的是后者。修复：load_workbook 成功时写入两者（失败不改原值）。回归测试 `load_workbook_updates_cfg_excel_path_like_python_and_clears_the_diagnostics_hint`；真桌面 d3-13 诊断对话框显示“共 0 项”。
3. **未连接时只显示“尚未扫描设备”占位符（不列出已配置设备）**：非 demo 启动、配置含启用设备但尚未连接时，`scanned = demo || connected` 为假 → 右侧显示虚线占位“尚未扫描设备”，与 Python 立即列出已配置设备离线卡片（离线 / 等待数据 + 过滤行）不一致。修复：`scanned = !state.snapshots.is_empty()`（`UiState::new` 已为启用设备生成 offline_snapshot，与 Python `_enabled_devices()` 一致）；并新增 `UiState::device_summary_label()`（移植 `_update_connection_pill`：未连接或总数为 0 → “未连接”，否则 “{online}/{total} 在线”）用于面板右上摘要。回归测试 `snapshot_main_disconnected_shows_configured_devices`（断言“未连接”、4 个离线 snapshot）与新快照 `docs/rust-verify/ui/main_disconnected.png`；真桌面 n2-01 显示 He/CH4 两张离线卡片。
4. **非缺陷说明**：以生产配置（含 4 台停用的重复 Unit ID 占位设备）运行 `--demo` 时模拟器报“模拟器启动失败：模拟设备的 Unit ID 必须唯一”并 0/2 在线——与 Python `SimulatorBus(cfg.devices)` 行为一致（本地用参考 venv 实测：追加一个停用的重复 Unit 设备 → `ValueError 模拟设备的 Unit ID 必须唯一`）。demo 应使用 `config.example.json`（4 个唯一 Unit）。

### 7.5 验证

- `cargo test --workspace` → **rc=0，214 passed**（app bin 42 = 原 40 + 2 个新回归测试；cli tests 14、core lib 75、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2）。
- 环境说明：本轮新会话中 `tools.pwsh` 启动的原生子进程对工作区外（`%TEMP%`、`~/.dsh`）写入报 `PermissionDenied (os error 5)`（PowerShell/cmd 自身可写；用最小 Rust 探针复现；工作区内可写），6 个既有测试因使用 `std::env::temp_dir()` 建临时目录而失败。将 `TEMP`/`TMP` 指向工作区内 `rust\.scratch\tmp` 后全量通过（214/214）。属会话沙箱环境限制，非代码缺陷（同一代码前一轮 212/212）。测试后 `rust\.scratch` 已清理。
- 真桌面证据：`docs/rust-verify/real-acceptance/desktop/` 15 张真实屏幕抓取 PNG（1400×860 窗口区域）+ 3 份 payload 日志（`gui-accept-d3-demo.log`、`gui-accept-d4-demo.log`、`gui-accept-n2-normal.log`）。全屏桌面截图（含其他个人窗口）与原生文件对话框截图未入库（隐私）。

### 7.6 仍未完成

- **仪表级只读/写入验收**：用户明确“1 等到后面我去办公室了在做，目前不在”——待办公室现场给仪表上电、接在 COM3/COM4 后重跑 `--probe-hardware --read-only`、`--scan` 等；任何通气类写入仍禁止。
- 其余 UI 细节（FlowGauge 观察窗口放大/粒子流/渐变弧、悬停/告警态多尺寸矩阵、`_headline_tone`/`_daemon_status` 位图、任务栏图标等）；Authenticode 代码签名与 ico PE 资源嵌入。

### 7.7 后续升级（2026-12-21 03:34）

- P6 双跑对照（见 [DUAL-RUN.md](DUAL-RUN.md)）发现并修复 `portinfo::running_apps()` 把自身进程列为 `likely_holders` 的问题后，含该修复的构建（commit `5720e0a`；app sha256[0:16] `34c7286072411d61`、payload `81ea23f4ebd44cc8`、setup/uninstaller 不变）再次以 `setup.exe --silent --scope machine` 升级到 ustc-mw（rc=0，steps 含 certificate，warnings=[]）：`C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe` 38,014,464 B，mtime 2026-12-21 03:34:20。已安装 exe 跑 `--port-report --port-report-json`（默认生产配置）：rc=0，`likely_holders=[GameViewer.exe, GameViewerHealthd.exe, GameViewerServer.exe, GameViewerService.exe]`（不再自列；GameViewer 命中 "viewer" 规则与 Python 一致），COM3/COM4 open_ok=true；ProgramData 配置 sha 前缀 F1787D3A535C30D5（与导入后的语义副本一致）；staging 目录已删，运行中 Alicat 进程 0。

### 7.8 后续升级（2026-12-21 05:15，P5c 第三十八段：任务栏图标 / PE 资源）

- 含窗口图标（with_icon 256px 帧）、`build.rs` 嵌入的图标资源与 VERSIONINFO、AppUserModelID 的构建（app sha256[0:16] `8507a7e1ddddc1ec`，38,184,448 B；payload `61a03002ee9211e4`；setup/uninstaller 不变）经 `setup.exe --silent --scope machine` 升级到 ustc-mw，rc=0（steps 含 certificate，warnings=[]），安装 exe mtime 2026-12-21 05:15:51。安装 exe 的 VersionInfo：FileDescription/ProductName Alicat Manifold Vision、FileVersion 0.4.0、OriginalFilename AlicatFlowConsole.exe、CompanyName Alicat Scientific；`ExtractAssociatedIcon` 提取 32×32 图标（品牌红像素 196，PNG sha 前缀 cd4e62c5e6fe4e9b，存 `ui/exe_icon_extracted.png`）；`--port-report --port-report-json` rc=0，likely_holders=GameViewer*（不含自身），COM3/COM4 open_ok=true，ProgramData 配置 sha 前缀 F1787D3A535C30D5 未变；staging 已删，运行中 Alicat 进程 0。**未做**：真桌面任务栏/Alt+Tab 截图（窗口级视觉复核留待桌面解锁当窗时）。

### 7.9 后续升级（2026-12-21 06:13，HEAD `b255359`：保温窗口/自动步进、session.json + raw_serial.log、图标/版本资源）

- 把切换后新增的全部修复/功能（P5c 第三十四–四十段：只读药丸、degraded 闪烁、FlowGauge/MiniGauge 观察窗表盘、任务栏图标 + PE 资源、保温窗口 → 稳态摘要 + 自动步进、session.json + raw logger）合入的 release 构建升级到 ustc-mw：app sha256[0:16] `936702bc55f14c97`、38,258,688 B（payload `bc7f7a786c761f83`，setup `119e9b6793cae744` / uninstaller `eb49159f20ff5ec5` 不变）。`setup.exe --silent --scope machine` rc=0，steps=payload,data-pointer,desktop-shortcut,start-menu-shortcut,certificate,registry，warnings=[]；`C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe` mtime 06:13:42，VersionInfo：FileDescription `Alicat Manifold Vision`、FileVersion `0.4.0`、OriginalFilename `AlicatFlowConsole.exe`。
- 安装 exe 只读 CLI 复核：`--port-report --port-report-json`（默认 ProgramData 配置）rc=0，`likely_holders=[GameViewer.exe,GameViewerHealthd.exe,GameViewerServer.exe,GameViewerService.exe]`、`present=COM1,COM3,COM4`、`ports=COM3:True,COM4:True`；`--gas-catalogue --output` rc=0，`app=AlicatFlowConsole mode=gas-catalogue count=127`。ProgramData 配置 sha 前缀 `F1787D3A535C30D5` 未变；logs 目录未被 CLI 检查新建/改动（最新仍是 02:36 的会话）；公共桌面快捷方式仍指向安装 exe；运行中 Alicat 进程 0；staging 已删。
- `--self-test` 用生产配置运行 rc=1、`ok=false`、`error` 为“模拟设备的 Unit ID 必须唯一”（连接/在线字段缺省）：原因是生产配置含 4 台**停用**占位设备，其中 `ch4_main`（Unit A）与启用的 `scan_a`（Unit A）、`c2h4_500`（Unit B）与启用的 `scan_b`（Unit B）Unit ID 重复，而 `SimulatorBus` 对整份设备表做唯一性校验。**Python 参考在同一配置上结果相同**（dual-run：Python 参考 `python -m alicat_console --self-test --config <生产配置副本>` rc=1 `ValueError: 模拟设备的 Unit ID 必须唯一`；Rust release rc=1 同文案，仅少异常类前缀）→ 非回归，属生产配置本身特征；不影响真机模式（模拟器只在 demo/self-test 用）。未用 demo 配置在 ustc-mw 上另测 self-test（无需、且本段未启动 GUI）。
- **未做**：本轮未启动 ustc-mw 上的 GUI 窗口（未当窗解锁做屏幕级复核）；session.json 的 GUI 启动写入由单测覆盖（invictus），未在 ustc-mw 真实启动后检查 logs 目录里的 session.json。

### 7.10 再次升级（2026-12-21 07:10，HEAD `e813ba1`：每表可见列子集、ExcelImportDialog 导入预览与选择列、显示列重开、重新加载走对话框、定位当前工况）

- release 构建（代码 HEAD `e813ba1`）：`AlicatFlowConsole.exe` 38,548,480 B、sha256[0:16] **`a74e733cb791d1d7`**（VersionInfo：FileDescription/ProductName `Alicat Manifold Vision`、FileVersion `0.4.0`、OriginalFilename `AlicatFlowConsole.exe`）；payload **`d8139c9ea3b382ec`**（setup `119e9b6793cae744` / uninstaller `eb49159f20ff5ec5` 不变）；`build-release.ps1 -Profile release -SkipBuild` rc=0，tar 管道 28.2 s 推至 staging。
- `setup.exe --silent --scope machine` rc=0（steps=payload,data-pointer,desktop-shortcut,start-menu-shortcut,certificate,registry，warnings=[]）：升级前安装 `936702bc55f14c97`（mtime 06:13:42）→ 升级后 `a74e733cb791d1d7`（mtime 07:10:35，38,548,480 B）；VersionInfo 核对通过。
- 安装 exe 只读 CLI 复核（默认 ProgramData 生产配置）：`--port-report --port-report-json` rc=0、`likely_holders=[GameViewer.exe,GameViewerHealthd.exe,GameViewerServer.exe,GameViewerService.exe]`（不含自身）、`present=COM1,COM3,COM4`、`ports=COM3:True,COM4:True`；`--gas-catalogue` rc=0、`app=AlicatFlowConsole mode=gas-catalogue count=127`；ProgramData 配置 sha 前缀 `F1787D3A535C30D5` 未变；logs 目录未被 CLI 检查新建/改动（最新仍 02:36 会话）；公共桌面快捷方式仍指向安装 exe；运行中 Alicat 进程 0；staging 已删（校验路径后 Remove-Item）；`LogonUI` 进程 0、脚本时间 07:11:09。
- 限制/未做：本轮未在 ustc-mw 启动 GUI（未当窗做屏幕级复核；新功能——每表可见列、导入预览对话框、显示列、定位——的交互与渲染由 invictus 单测 + 离屏快照覆盖）；未做仪表级验收（仪表无应答，用户到办公室现场后）；未通气、未写仪表。

### 7.11 任务栏按钮图标调查（2026-12-21 07:15–08:17；负结果：仍为通用图标）

> **后续：见 `7.12 —— 已在 08:26 修复（P5c 第四十五段）并部署到 ustc-mw（安装 0f11d02fbd63f224）；本节保留为调查记录。**

- **现象**：在 ustc-mw 真桌面（会话 1，交互，`logonui=0`）启动已安装构建（`a74e733cb791d1d7`，07:15）或暂存的候选构建时，Windows 11 任务栏按钮显示**通用窗口图标**（一个带蓝色标题条的小窗口图形），而应用自绘标题栏的红色品牌标记、exe 内嵌图标资源（`ExtractAssociatedIcon` 提取到品牌红标）都正常。证据条：`docs/rust-verify/real-acceptance/desktop/win11-taskbar-generic.png`（07:15 已安装构建运行时截屏的任务栏右段，5 个按钮：…、微信、**通用窗口**）。
- **外部探针**：对一个正在运行的窗口（`stage61`/`stage68` 暂存构建，pid 与标题 `AlicatFlowConsole` 核对一致）从另一个进程（PowerShell，经 `session1-run.ps1` 投递到会话 1）执行：`LoadLibraryExW(exe路径, 0, LOAD_LIBRARY_AS_DATAFILE=2)` → `LoadImageW(hinst, 1, IMAGE_ICON, 32, 32, 0)` 与 `(16,16)` → `SendMessageW(hwnd, WM_SETICON(0x80), ICON_BIG=1, big)` 与 `ICON_SMALL=0, small` → `WM_GETICON` 返回新 HICON。**任务栏按钮随即变为品牌红标**（证据条 `win11-taskbar-external-probe-brand.png`，同一位置第 5 个按钮为红色品牌图标；`diag2-on-stage68` 记录 `before big=1629103213 small=682105445` → `after big=853676251 small=883696167`）。→ 说明任务栏可以显示该窗口的品牌图标，exe 图标资源（`build.rs` 的 `1 ICON assets/alicat.ico`）本身没问题。
- **应用内尝试（均未改变任务栏按钮，最终代码已全部回退，HEAD 仍为 `19df023`）**：
  1. `MainView::ui` 首帧用 `LoadImageW(GetModuleHandleW(NULL), 1, IMAGE_ICON, 32/16, LR_SHARED)` 后 `WM_SETICON(ICON_BIG)`（构建 `06927a0659d8c7a9`）→ 通用图标。
  2. 同法 `ICON_SMALL`+`ICON_BIG`（`149fc52ce92a252c`，先小后大）→ 通用图标；`WM_GETICON` 在 t+2/4/6 s 返回的句柄与自身设置的不同（被 eframe 覆盖）。
  3. 查 eframe 0.38.1 源码：`native/app_icon.rs::AppTitleIconSetter` 在每帧 `pre_update()` 调用 `set_app_icon_windows`（`GetActiveWindow()` 非空时用 RGBA 位图经 `CreateIconFromResourceEx` 重建 `ICON_BIG/ICON_SMALL`，成功后停止）；`native/epi_integration.rs:252` 把 `viewport.icon`（缺省 `load_default_egui_icon()`）传给该 setter。→ `main.rs` 改为 `viewport.with_icon(egui::IconData::default())`（setter `icon_data=None` 不再动作，winit 创建时也不设图标），并把 `ICON_BIG/ICON_SMALL` 改由 `set_window_icons` 发送。
  4. 关掉 setter 后：`debug` 日志确认图标已加载（`big=0x423e0eb7 small=0x1831092b`）且发送后 `WM_GETICON` 与之一致、持续不变（t+2/4/6 s 同值）→ 但任务栏仍通用（`a314921d7af3755f`、`c646e620f3fbad6b` 等）。
  5. 依次试过：发送顺序大→小；载入方式改为 `LoadLibraryExW(current_exe, 0, 2)` 数据文件映射（与外部探针相同，`LoadImageW` 标志 0）；首帧后每帧重发直到 2.5 s（`2cf202248cdca539`）；窗口 `with_visible(false)` 隐藏创建→首帧设图标→`ViewportCommand::Visible(true)` 再显示（模仿 Qt 创建期设图标，`44487fda3babe4f5`）；首帧一次 + 2.5 s 后再刷一次（`c646e620f3fbad6b`）。**全部仍显示通用图标**（每轮 `gui-taskbar-check.ps1` 的 1920×1080 截屏经像素裁剪确认；窗口本体、标题 `AlicatFlowConsole`、1400×860、`responding=true` 均正常）。
  6. 也试过去掉 `SetCurrentProcessExplicitAppUserModelID("Alicat.ManifoldVision")`（AUMID 未在开始菜单注册）→ 仍通用（`22e7fae188b4e8cc`、`1810cd9f4a34a7c3`）；随后已恢复该调用。
- **观察**：外部探针成功时窗口已可见约 1 分钟且探针随后 `SetForegroundWindow` 成功；应用内发送发生在首帧～2.5 s 内（调试日志显示首帧后约 0.27 s 时 `GetForegroundWindow()==hwnd`）。推测 Explorer 任务栏按钮在窗口初次显示时取样后不再因应用内 `WM_SETICON` 刷新（或有启动期去抖），但尚未找到可靠的应用内触发方式。
- **结论/现状**：任务栏按钮图标在 ustc-mw（Windows 11，1920×1080）上**仍是通用窗口图标**，为已知未解决差距（不是图标资源缺失，也非安装/快捷方式问题：公共桌面快捷方式与 exe 的关联图标均为品牌红标）。本轮所有试验性代码已回退，未改变安装构建（仍 `a74e733cb791d1d7`）。下一步可试：在 `resumed`/窗口 onCreate 钩子（如需 winit 层）于显示前设图标、或在用户点击任务栏/窗口重新激活后自检 `WM_GETICON` 再刷新、或注册带 AUMID 的开始菜单快捷方式并设 `PKEY_AppUserModel_ID`。
- **附带事实**：本轮在 ustc-mw 上仅运行了 GUI（暂存候选 exe 与已安装 exe），未点任何业务按钮、未开串口、未写仪表、未通气；ProgramData 配置 sha `F1787D3A535C30D5` 未变；运行产生的会话目录在 `C:\ProgramData\AlicatFlowConsole\logs\`；`C:\AlicatRig\_rust-accept` 已清理、残留进程已停止。

### 7.12 任务栏按钮图标修复（P5c 第四十五段，2026-12-21 08:26–08:32；已部署 0f11d02fbd63f224）

- **根因**：Python 参考在同机上也有此问题并已有专门修复模块 `alicat_console/taskbar_icon.py`（`force_taskbar_icon`）：它不只发 `WM_SETICON`，还用 `shell32!ExtractIconExW(exe, 0, &big, &small, 1)` 从 exe 取大/小图标句柄，并把每个句柄**同时设为窗口图标与窗口类图标**（`SendMessageW(hwnd, WM_SETICON, ICON_BIG/ICON_SMALL, h)` + `SetClassLongPtrW(hwnd, GCLP_HICON=-14 / GCLP_HICONSM=-34, h)`），并写诊断日志 `<app_data>/logs/taskbar-icon.log`；另有 `win_anim.py`（`disable_transitions`：`DwmSetWindowAttribute(DWMWA_TRANSITIONS_FORCEDISABLED=1)`）。第四十四段（§7.11）只试了 `WM_SETICON`——缺的正是**窗口类图标** `GCLP_HICON/GCLP_HICONSM`。
- **代码**（Rust）：新增 `rust/crates/alicat-app/src/ui/taskbar_icon.rs`（`force_taskbar_icon(hwnd, log_path)`、`disable_transitions(hwnd)`，逐项对应 Python；非 Windows/非 64 位为空操作；诊断行格式同 Python 并附 `index` 与返回值，2 个单测）；`ui/main_view.rs` `eframe::App::ui` 首行调 `apply_platform_chrome(frame)`：首帧有窗口时执行一次（`force_taskbar_icon` + `disable_transitions`），800 ms 后第二次（只 `force_taskbar_icon`，对应 Python wrap 时调用 + showEvent 再调用）；`main.rs` 视口图标改传 `egui::IconData::default()` 使 eframe `AppTitleIconSetter` 惰性（不再每帧用 RGBA 覆盖窗口图标）；`alicat-app/Cargo.toml` 加 `raw-window-handle = "0.6"`；`ui/mod.rs` 注册模块。
- **验证（真桌面，ustc-mw 会话 1，`logonui=0`，脚本 `gui-taskbar-check.ps1`：启动→`SetForegroundWindow`→4 s 后整屏截屏）**：
  - 暂存候选（stage80，8:26:34）：任务栏第 5 个按钮显示**红色品牌图标**（证据条 `docs/rust-verify/real-acceptance/desktop/win11-taskbar-fixed-staging.png`）；`taskbar-icon.log`：`hwnd=4201102 exe=…stage80\AlicatFlowConsole.exe` / `extracted=2 big=208147803 small=1177423227` / `size=32 which=1 index=-14 load=… seticon_old=0 class_old=0` / `size=16 which=0 index=-34 load=…` / `big_now=… small_now=…`；第二次（800 ms 后）`seticon_old`/`class_old` 为上一次句柄、`big_now/small_now` 为新句柄。
  - 安装构建（08:30:53 升级到 `0f11d02fbd63f224`）：8:31:14 运行 `C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe`，标题 `AlicatFlowConsole`、`responding=true`、前台=该窗口；**任务栏按钮为红色品牌图标**（证据条 `win11-taskbar-fixed-installed.png`）；`C:\ProgramData\AlicatFlowConsole\logs\taskbar-icon.log`：`hwnd=38408048 exe=C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe`、`extracted=2`、`seticon_old=0 class_old=0` → 第二次 `seticon_old/class_old=上一次句柄`、`big_now=774839627 small_now=1493246209`。
  - 本次运行同时产生新会话目录 `C:\ProgramData\AlicatFlowConsole\logs\20261221-083115-47376-1`（7 文件）：`session.json` = `app=AlicatFlowConsole version=0.4.0 started=2026-12-21T08:31:15 runtime=rust 0.4.0 (windows x86_64) read_only=False demo=False devices=6 ports=2 poll=200`——第四十段 `write_session_meta` 首次在真机安装构建启动时得到核实。
- **升级/部署**：release 构建（P5c 第四十五段代码）`AlicatFlowConsole.exe` 38,555,648 B、sha256[0:16] **`0f11d02fbd63f224`**（VersionInfo：FileDescription/ProductName `Alicat Manifold Vision`、FileVersion `0.4.0`、OriginalFilename `AlicatFlowConsole.exe`）；payload **`addb888e8ab2b10f`**（setup `119e9b6793cae744` / uninstaller `eb49159f20ff5ec5` 不变）；`setup.exe --silent --scope machine` rc=0（steps=payload,data-pointer,desktop-shortcut,start-menu-shortcut,certificate,registry，warnings=[]）：升级前 `a74e733cb791d1d7`（mtime 07:10:35）→ `0f11d02fbd63f224`（mtime 08:30:53）。
- **升级后只读 CLI 复核**：`--port-report --port-report-json` rc=0、`likely_holders=[GameViewer.exe,GameViewerHealthd.exe,GameViewerServer.exe,GameViewerService.exe]`、`present=COM1,COM3,COM4`、`COM3:True,COM4:True`；`--gas-catalogue` rc=0、`app=AlicatFlowConsole mode=gas-catalogue count=127`；ProgramData 配置 sha `F1787D3A535C30D5` 未变；公共桌面快捷方式仍指向安装 exe；收尾后进程 0、staging `C:\AlicatRig\_rust-accept` 已删、无 dsh-session1-* 计划任务残留。
- **未做/限制**：升级后的 GUI 运行只用于观察任务栏图标与 `session.json`（未点击任何业务按钮、未开串口、未写仪表、未通气）；未在"用户双击桌面快捷方式"路径下复测（本机以 `session1-run.ps1` 的交互式计划任务启动会话 1 进程，与之前各轮真桌面验收同法）；未测高 DPI/多显示器任务栏；Tasks/Alt+Tab 图标未单独截图（同一 `WM_SETICON`/类图标数据源）。
- **提交**：见 P5-REPORT 第四十五段与 `STATUS.md`（`feat(rust): P5c part 45 — …`）。

### 7.13 Authenticode 签名构建升级（P5c 第四十六段，2026-12-21 08:39–08:43；安装 `491c09fdf5d4487d`）

- **程序**：新增 `rust/packaging/sign-build.ps1`（移植 `tools/sign_build.ps1`）：从 `signing\alicat-codesign.pfx`（+ `signing\pfx-password.txt`；`signing/` 在 `.gitignore`，不随 git 提交）以 `EphemeralKeySet` 打开证书 `CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN`（签发者 `CN=Alicat Lab Root CA`，指纹 `ACA01F1160A258B90AC878F2863919796AA3C390`，有效期 2026-12-03..2031-12-04，公钥半部即 `assets\alicat-codesign.cer`），对目标 exe 用 `Set-AuthenticodeSignature -Certificate … -HashAlgorithm SHA256` 签名（先试 DigiCert 时间戳，失败则离线签名；签后重新 `Get-AuthenticodeSignature` 读最终状态；缺签名材料时打印提示并 `exit 0`，退出码 2 = 有文件未验证通过）；`rust/packaging/build-release.ps1` 在复制 app + uninstaller 后、`--pack-payload` **之前**调用它（payload 里即签名后的 exe），复制 `setup.exe` 到 `installer\` 后再签 `setup.exe`。
- **本地暂存结果（08:39–08:40，`build-release.ps1 -Profile release -SkipBuild` rc=0）**：`dist\AlicatFlowConsole\AlicatFlowConsole.exe` 38,563,360 B sha `491c09fdf5d4487d` **Valid**（DigiCert SHA256 RSA4096 Timestamp Responder 2026 1 时间戳）；`AlicatFlowConsole-uninstall.exe` 31,559,616 B sha `8dae7a43422bd909` **Valid**（时间戳尝试失败→离线签名，无时间戳）；`installer\setup.exe` 31,968,800 B sha `e288667c7daae06d` **Valid**（带 DigiCert 时间戳）；`installer\payload.zip` 36,576,116 B sha `3d994c3f39f7ea7e`。三份均 Signer=`CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN`。
- **部署 ustc-mw（08:41）**：`setup.exe --silent --scope machine`（已签名的 setup）rc=0（steps=payload,data-pointer,desktop-shortcut,start-menu-shortcut,certificate,registry，warnings=[]）。升级前安装 `0f11d02fbd63f224`（sig=NotSigned，mtime 08:30:53）→ 升级后 **`491c09fdf5d4487d`**（38,563,360 B，mtime 08:41:38）；VersionInfo 仍为 FileDescription/ProductName `Alicat Manifold Vision`、FileVersion `0.4.0`、OriginalFilename `AlicatFlowConsole.exe`。
- **目标机签名验证**：`Get-AuthenticodeSignature 'C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe'` → **Status=Valid**（“签名已通过验证。”），Signer `CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN` 指纹 `ACA01F1160A258B90AC878F2863919796AA3C390`（2026-12-03..2031-12-04），Timestamper `CN=DigiCert SHA256 RSA4096 Timestamp Responder 2026 1, O="DigiCert, Inc.", C=US`，SignatureType=Authenticode；`AlicatFlowConsole-uninstall.exe` → Valid（sha `8dae7a43422bd909`）。`Cert:\LocalMachine\Root` 与 `Cert:\CurrentUser\Root` 均有 `CN=Alicat Lab Root CA, O=Alicat, OU=Manifold Vision, C=CN`（指纹 1C2ADD83…，安装器 certificate 步骤导入）。
- **升级后复核**：`--port-report --port-report-json` rc=0、likely_holders=GameViewer*、present=COM1,COM3,COM4、COM3:True COM4:True；`--gas-catalogue` rc=0、count=127；ProgramData 配置 sha `F1787D3A535C30D5` 未变；桌面快捷方式指向安装 exe；签名后的安装构建 08:42:26 在会话 1 运行：标题 `AlicatFlowConsole`、responding=true、**任务栏按钮仍为红色品牌图标**（证据条 `docs/rust-verify/real-acceptance/desktop/win11-taskbar-signed-installed.png`；`taskbar-icon.log` 追加新 hwnd=48831634、extracted=2、big=1969166651 small=1111169319）；新会话目录 `20261221-084227-70396-1`（7 文件）。收尾：进程 0、staging 已删、无 dsh-session1-* 任务残留。
- **说明/限制**：签名为本机测试 CA（`CN=Alicat Lab Root CA`）签发的自签代码签名证书，仅在导入该根证书的机器上 `Valid`（ustc-mw 由安装器导入；其它机器仍会显示未知发布者，除非管理员导入 `assets\alicat-root.cer`）；不含公共时间戳的签名（uninstaller）在证书过期后验证会受影响（当前有效期至 2031-12-04）；`setup.exe` 每次重签若带时间戳其哈希会变（app/setup 带时间戳、uninstaller 离线时哈希固定）；源码未改为 `signtool.exe` 流程（与 Python 同用 PowerShell `Set-AuthenticodeSignature`）；未在 ustc-mw 上重新运行 `--uninstall`/重装（沿用既有卸载器逻辑，仅验证签名 Valid）。
