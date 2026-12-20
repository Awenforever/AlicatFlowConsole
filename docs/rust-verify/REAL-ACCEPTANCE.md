# ustc-mw 真机验收记录（2026-12-20）

> 授权：用户 2026-12-20 当窗消息「授权在USTC wmw上做真机验收，可以真实安装/卸载/升级/写入/执行，但禁止通气。」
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
