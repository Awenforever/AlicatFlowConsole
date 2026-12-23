# 真机验收记录 · ustc-mw · 2026-12-23

> 读者：接手 Alicat Manifold Vision Rust 重写的 agent / 操作者。用途：记录用户在 2026-12-23 15:50 告知「ustc-mw 解锁、Alicat 设备已上电」后做的真机只读验收、部署、写操作授权测试、发现的两个真实缺陷（实例锁 PID 复用、品牌 logo 等比失真）与本轮修复；**尚待用户通知后再集中执行的前台 GUI 操作清单见 `8**。

## 1. 环境与授权

- 主机：`ustc-mw`（DESKTOP-MGCJK2F，100.69.4.101，登录用户 `wmw`）。本机 invictus 的 `~/.ssh/config.tailnet` 没有 `ustc-mw` 别名（`ssh ustc-mw` 报无法解析主机名），按 playbook 用显式入口：`ssh -i ~/.ssh/id_tailnet -o IdentitiesOnly=yes wmw@100.69.4.101`（免密可用；NAS 的 `ssh nas` 别名仍正常）。
- 15:53 只读侦察：console 会话 1（wmw）运行中、`LogonUI` 进程数 0 → 桌面已解锁；串口 `COM1` / `COM3` Prolific USB-to-Serial（`USB\VID_067B&PID_2303`）/ `COM4` FTDI USB Serial Port（`FDTIBUS\VID_0403+PID_6001+ABBCDSQPA`）状态 OK；无 Alicat 进程；安装目录 `C:\Program Files\Alicat Manifold Vision` 为 2026-12-21 的旧签名版；数据目录 `C:\ProgramData\AlicatFlowConsole`（`data-path.txt`），`config.json` 5976 字节 sha256[:16] `f1787d3a535c30d5`。
- 用户当窗授权（`ask_user_question` 回答）：① 允许构建并升级安装最新版到 ustc-mw（保留配置/数据）；② 允许 CLI 只读 + GUI 只读查看/截图；③ 授权写操作：零点校验 Unit B·CH4（COM4）、零点校验 Unit A·He（COM3）、真实串口链路自检（link-check-live / 诊断对话框链路自检）、气体/单位等配置写入（写后回读并恢复原值）。**未授权**通气类（设定值写入/应用工况）；未执行任何设定值写入、应用工况或通气；单位切换未执行，仅做了一次气体切换并恢复。
- 16:59 用户补充：发现标题栏 Alicat logo 畸变失真，要求注意视觉细节；随后告知 ustc-mw 正由操作者使用屏幕，**尽量不抢占视觉焦点、能后台做的后台做**，需要抢占桌面的操作攒到一起等通知再集中做。本轮随即停止了 ustc-mw 上的 GUI 测试实例并删除全部交互计划任务，之后只做后台工作（SSH / 静默安装 / 无窗口 daemon RPC / 本机构建与测试）。

## 2. 版本、构建与部署时间线

| 阶段 | 版本 / 内容 | 产物 sha256[:16]（大小 B） | ustc-mw 安装结果 |
|---|---|---|---|
| 基线 | 第四十六段签名版（2026-12-21 部署） | app `491c09fdf5d4487d`（38,563,360） | 2026-12-21 08:41:38；Valid（CN=Alicat Lab） |
| 构建 1 | HEAD `c8f1426`（第一百一十六段：异步调零、文字选择、滚动、tooltip 等） | app `3b303c9fdbc43196`（40,076,320）；uninstaller `0ff0eaba004aaa37`；setup `7080c32c834aa886`（32,059,424）；payload `8a08b80620c02211`（37,171,498） | `setup.exe --silent --scope machine` rc=0；16:17:15；app Valid；config 未变 |
| 构建 2 | 构建 1 + 实例锁修复（见 `4） | app `4b573defe5e3ef24`（40,077,856）；setup `36299653b8f2a376`；payload `038c545410f5bfe9` | rc=0；16:49:48；Valid；config 未变；GUI 成功在会话 1 启动 |
| 构建 3（**当前安装**） | 构建 2 + 品牌 logo 等比修复（见 `5） | app `ac01e1d7148c89fb`（40,077,856）；uninstaller `3de094b0f88ce5a7`；setup `a9b488d1ba634361`；payload `4f04a94c822d2ea1`（37,172,472） | rc=0；17:12:33；`Get-AuthenticodeSignature` Status=Valid；config 仍 `f1787d3a535c30d5` 5976 B；无 Alicat 进程 |

- 构建命令：本机 worktree `rust/packaging/build-release.ps1 -Profile release`（cargo release 构建 + `sign-build.ps1` DigiCert 时间戳签名 + `setup --pack-payload`）；三次构建 app/uninstaller/setup 均 Valid（uninstaller 离线签名无时间戳）。
- 部署方式：本机 `scp` 把 `setup.exe` 与同目录 `payload.zip` 传到 ustc-mw 临时目录（`C:\Users\wmw\AppData\Local\Temp\alicat-deploy-c8f1426`），校验 sha256 后 `Start-Process setup.exe -ArgumentList '--silent','--scope','machine' -Wait`；安装器返回 0。三次升级后 `config.json` 哈希/大小不变；旧 `C:\AlicatRig` 未触碰。
- 远端部署临时目录与 scratch 于本轮收尾删除；未改全局 git 配置或 ustc-mw 的配置数据（安装器按既有步骤写注册表卸载项/证书）。

## 3. 真机只读验收（后台 CLI；构建 1 `c8f1426` 安装后）

命令（ustc-mw，`Start-Process -Wait` 运行，输出写到临时目录再取回）：`AlicatFlowConsole.exe --port-report --port-report-json`、`--probe-hardware --samples 10 --interval-ms 250 --output …`、`--scan --output …`、`--link-check-live --output …`。原始输出存本目录：`probe-hardware.json`（5,316 B）、`scan.json`（1,019 B）、`link-check-live.json`（1,769 B）、`port-report.json`（915 B）。

- `--port-report`（rc=0）：present=[COM1, COM3, COM4]；COM3 Prolific `open_ok=true`（序列号 6，verdict 端口可打开）；COM4 FTDI `open_ok=true`（序列号 ABBCDSQPA，端口可打开）；likely_holders=[GameViewer.exe, GameViewerHealthd.exe, GameViewerServer.exe, GameViewerService.exe]。
- `--probe-hardware`（ok=true, `read_only=true`, online 2/2, 各 10/10 样本，耗时 8.25 s）：
  - `scan_a` = He A · COM3（unit A，串口组 bus1 / COM3）：gas He，单位 SLPM，压力 14.77 PSIA，温度 31.84 ℃，质量/体积流量 0.0 / 0.0，设定值 0.0，gauge_zero 14.77，无错误；平均延迟 42.8 ms。
  - `scan_b` = CH4 B · COM4（unit B，串口组 port2 / COM4）：gas CH4，单位 SCCM，压力 14.80 PSIA，温度 32.13 ℃，流量 0.0 / 0.0，设定值 0.0，total 0.0，无错误；平均延迟 36.9 ms。
- `--scan`（rc=0，24.4 s）：ports=[COM1, COM3, COM4]，port_errors={}，**found 3 台**：COM3 → unit A / He（`A +014.77 +031.84 +00.000 +00.000 00.000     He`）**与 unit E / Air**（`E +014.89 +028.21 +0000.0 +0000.0 0000.0     Air`）；COM4 → unit B / CH4（`B +014.80 +032.13 +000.00 +000.00 +000.00 +000000.0    CH4`）。**发现第三台应答设备 E（Air，挂在 COM3 同一串口）但现有 config 只启用 scan_a/scan_b 两台**；未擅自改配置。
- `--link-check-live`（rc=0，0.5 s，ok=true，units=[A,B]）：COM3 bus1（Prolific，configured COM3，opened=true，`reused=true`）A 轮询 48 字节 33.1 ms，hex `41 20 2B 30 31 34 2E 37 38 … 48 65 0D`（`A +014.78 +031.84 … He\r`），B not_on_this_port；verdict `复用当前连接 · 链路正常`。COM4 port2（FTDI，configured COM4，opened=true，reused=true）B 轮询 59 字节 36.6 ms，hex `42 20 2B 30 31 34 2E 38 30 … 43 48 34 0D`（`B +014.80 +032.13 … CH4\r`），A not_on_this_port；verdict 复用当前连接 · 链路正常。listen_bytes 均 0（无主动监听流量）。
- 旧版 `491c09fdf5d4487d` 在 15:55:54 也做过一次只读 `--probe-hardware`（10 样本）：ok=true, read_only=true, online 2/2, 5.51 s；`scan_a` 首条命令 `A` 曾等待响应超时 0.45 s，随后日志显示自动重试第 1 次并「通讯恢复」，最终 10/10 在线；A 压力 14.77 PSIA / 温度 31.77 ℃，B 压力 14.80 PSIA / 温度 32.00 ℃。（该次输出只在远端临时文件，未留原始文件。）
- 另：以 app 自带 `--screenshot <png>` 生成的图（`offscreen-screenshot-flag-disconnected.png`）显示未连接——核对源码该开关实际走离屏渲染（与 `--snapshot`/`--ui-smoke` 相同，不创建窗口、不自动连接），不是真实桌面截图；真实桌面窗口由会话 1 计划任务启动并用 `CopyFromScreen` 抓取应用窗口区域。

## 4. 发现与修复 ①：实例锁 PID 复用导致控制台永久无法启动

- 现象：构建 1 装好后在会话 1 启动 GUI，进程立即退出；重定向 stderr 得到 `已经有一个 Alicat 控制台在运行。同一时间只允许一个实例，请先关闭已打开的窗口。` 但 `Get-Process AlicatFlowConsole` 为空。
- 根因：`C:\ProgramData\AlicatFlowConsole\alicat-console.lock` 残留旧会话内容 `70396 1797813746 running`（2026-12-21 08:42 强杀/崩溃留下）；PID 70396 已被系统复用给 `msedge.exe` 渲染进程（启动时间 2026-12-23 05:03:57）。`alicat-core/src/startup.rs` 的 `process_alive` 只判断 `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` 成功与否，于是把 msedge 当成锁主人，`acquire_instance_lock` 永远拒绝启动（直到该 PID 退出）。
- 修复（`rust/crates/alicat-core/src/startup.rs`）：`process_alive(pid, lock_epoch)` 在 Windows 上用 `GetProcessTimes` 取进程创建时间（FILETIME → Unix 秒），与锁文件第二列的写入时间戳比较（允许 +5 s 时钟/写入容差）：`start_unix <= lock_epoch + 5` 才算原主人存活；PID 被复用（新进程启动晚于锁时间）即判陈旧并抢占；无时间戳的旧格式锁保守沿用 `OpenProcess` 结果。新增 2 个单测：`lock_with_a_recycled_pid_that_started_after_the_lock_is_stolen`（当前测试进程扮演复用的无关进程，锁时间提前 1 小时 → 必须可抢占）；`cfg(windows) lock_owned_by_a_live_process_that_started_before_the_lock_is_respected`（当前进程 + 刚写的时间戳 → 必须仍被拒绝且锁文件不动）。其余 3 个既有 startup 测试保持通过（`cargo test -p alicat-core --lib --offline startup` → 5 passed）。
- 验证：构建 2（`4b573defe5e3ef24`）部署后，同一份陈旧锁文件 `70396 1797813746 running` 仍留在磁盘上，GUI 在会话 1 成功启动（pid 82596，hwnd 41227766，responding=true，标题 AlicatFlowConsole；另起一个无窗口的子进程 75648 为 I/O 守护进程）。日志出现既有的 `WARN 检测到上次会话未正常关闭（session.running 残留）：请检查设备状态与上次实验数据。` 新进程取得锁后也以新 PID/时间戳重写了锁文件。

## 5. 发现与修复 ②：品牌 logo 等比失真（用户肉眼发现）

- 素材：`assets/alicat_mark.png` 为 **96×96 正方形**（实测宽高比 1.0），是红色方形底 + 白色弧线的 Alicat 品牌标。
- 失真位置（Rust 源码，三处都把正方形素材拉伸成横向扁宽矩形）：
  - 标题栏 `main_view.rs paint_titlebar`：`mark_w = 30.0; mark_h = 17.0` → 拉伸 1.76×。Python 参考 `titlebar.py` 146–147：`self.mark.setPixmap(alicat_mark_pixmap(18)); self.mark.setFixedSize(18, 18)`——应为 **18×18** 正方形（与标题间距 8 px 不变）。
  - 启动闪屏 `main_view.rs paint_splash`：`mark_h = 47.0`，绘制矩形 `vec2(84.0, mark_h)` → 84×47（拉伸 1.79×）。Python 参考 `startup_splash.py` 48：`alicat_mark_pixmap(84)` 为正方形 **84×84**。
  - 「关于」对话框 `dialogs.rs paint_about`：矩形 `vec2(96.0, 54.0)` → 拉伸 1.78×。改为 **56×56** 正方形居中（中心 y=rect.top()+98，与标题留出间距；注：Python「关于」标题行用 32×32 蓝色 about 图标，Rust 沿用中央品牌标+居中排版为既有差异，本轮只修正等比失真）。
- 修复后已肉眼核对离屏快照（`docs/rust-verify/ui` 同步更新）：`startup_splash.png` 与 `dialog_about.png` 中红色品牌标恢复为规则方形；从 `main_readonly.png` 裁切放大的标题栏（3×）可见 18×18 方形标 + 「Alicat Manifold Vision v0.4.0」居中。**构建 3（`ac01e1d7148c89fb`）已静默安装到 ustc-mw**（Valid，17:12:33），真实桌面窗口的肉眼复核因操作者正在使用屏幕而排入 `8 前台批次。
- 其它图像绘制审计：全应用 `p.image` 仅此三处；窗口/任务栏图标取 `assets/alicat.ico` 最大 PNG 帧的真实尺寸（`app_icon`/`ico_largest_png`），无拉伸。

## 6. 真实桌面 GUI 验收（构建 2 `4b573defe5e3ef24`，会话 1；截图为应用窗口区域）

方法：在当前登录的操作者会话（console 会话 1，wmw，interactive=True，屏幕 1920×1080）用计划任务 `/ru wmw /it` 运行驱动脚本；启动安装版 `AlicatFlowConsole.exe --control-port 47321`；用 `GetWindowRect`/`ClientToScreen` 定位 1400×860 客户区，`SetForegroundWindow`+`BringWindowToTop` 聚焦后 `CopyFromScreen` 只抓应用窗口矩形（不保存含其它私人窗口的全屏图），鼠标点击经 `SetCursorPos`+`mouse_event`；状态用本机回环控制口 `{"cmd":"state"}` 核对。

1. `gui-01-app-start.png`：启动后主窗口（1400×860，客户区原点 115,114，前台句柄=应用句柄）——标题栏（旧 30×17 扁标）+ 工具栏（打开 Excel / 重新加载(禁用) / 扫描设备 / 全局设置 / 诊断 / 演示模式 / 只读模式 / 帮助 / 关于）+ 左「实验工况表」空态（尚未导入 Excel / 0 / 0）+ 右「MFC 设备监控」未连接，两张设备卡 He · Unit A · COM3、CH4 · Unit B · COM4 均「离线 / 等待数据」；运行日志两条：16:50:40 告警「检测到上次会话未正常关闭（session.running 残留）…」、信息「本机控制口已开启：127.0.0.1:47321（仅本机）」；状态栏「尚未加载工况」。控制口 state：connected=false，6 个配置设备均无快照（仅 scan_a/scan_b 启用）。
2. 点击工具栏「诊断」(client 526,52) → `gui-02-diagnostics.png`：诊断对话框居中（1180×720 卡片，遮罩+圆角）；header 红点「诊断」，摘要「更新于 16:53:15 · 未连接设备」，右上「一键修复」「链路自检」「零点校验(禁用)」；KPI「0/2 在线设备」「4 错误 · 2 警告」「— 平均延迟」「3 系统串口」；页签「问题(选中蓝下划线) / 设备 / 串口 / 通信原帧 / 配置」；问题列表（带右侧细滚动指示条）：错误 He A·COM3 离线（重试连接）、错误 CH4 B·COM4 离线（重试连接）、错误 He A·COM3 没有满量程（打开设备设置）、错误 CH4 B·COM4 没有满量程（打开设备设置）、警告 尚未连接设备（重新连接）、警告 2 台设备没有选择来源列（打开全局设置）、提示 还没有加载 Excel 工况表（部分被页脚遮住）；页脚「复制报告 / 导出报告… / 打开日志目录 / 关闭」。
3. 点击第一条「重试连接」(client 1203,287) → 走诊断修复 `reconnect`：`connect_real()` 启动 I/O 守护进程并连上两台真机（日志 16:53:42 窗口经 alicatd 访问串口（IO 守护进程）；16:53:47 设备连接：He A·COM3 · Unit A · 在线；16:53:47 设备连接：CH4 B·COM4 · Unit B · 在线）。**同时观察到一个疑似点击穿透现象**：同一击之后弹出的不只是主窗口，而是「设备设置」对话框（He·A，显示仪表面回读、身份、来源列等；`gui-03-clickthrough-device-settings.png`）——即关掉诊断对话框的那次鼠标释放又落到了其下方主窗口 He A 设备卡上；待在前台批次复现并确认后修复（egui 命中/关闭帧吞掉点击）。点设备设置「取消」后回到主窗口 `gui-03b-main-connected.png`：右上「2/2 在线」，He 卡 0.000 slpm / 0.000、32.0 ℃、14.8 kPa，CH4 卡 0.00 sccm / 0.000、32.4 ℃、14.8 kPa，状态栏轮询 200 ms / 内存 317 MB。控制口 state：connected=true，scan_a online=true gas=He unit=SLPM setpoint=0 mass=0 vol=0 pressure≈14.78–14.8 temperature≈32.0；scan_b online=true gas=CH4 unit=SCCM setpoint=0 mass=0 vol=0 pressure≈14.8–14.81 temperature≈32.3。
4. 再次点击工具栏「诊断」→ `gui-04-diagnostics-connected.png`：摘要「更新于 16:56:17 · 已连接 2 台设备」；KPI「2/2 在线设备」「2 错误 · 1 警告」「40 ms 平均延迟」「3 系统串口」；问题页剩余：错误×2「He A·COM3 / CH4 B·COM4 没有满量程」（因 scan_a/scan_b 配置 full_scale=0；真实配置缺口，非渲染错误）、警告「2 台设备没有选择来源列」、提示「还没有加载 Excel 工况表」；「一键修复」禁用、「链路自检」可用、「零点校验」禁用（未选行）。
5. 点击「设备」页签 (client 213,231) → `gui-05-devices-live.png`：设备表两行实时数据——「He A · COM3 | A | 在线(绿) | He | 设定 0.000 | 实际 0.000 | 偏差% 0.00 | 延迟 33 | —」「CH4 B · COM4 | B | 在线(绿) | CH4 | 设定 0.000 | 实际 0.000 | 偏差% 0.00 | 延迟 42 | —」；KPI 2/2 在线、2 错误·1 警告、37 ms、3 系统串口。
6. 点击 CH4 B 行 (368,333) 选中 → 点击 header「零点校验」(1238,132) → `gui-07-tare-B-confirm.png`：遮罩 + 560×344 白色圆角确认卡「零点校验」，正文「将对该设备执行一次调零（写 EEPROM）：CH4 B · COM4」「调零前请确认：1. 设定值已归零，设备没有在控制；2. 气源已关断，流量读数为零。」「调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，同一设备 10 分钟内只允许一次。」「继续吗？」；右下红色「调零」+ 白色描边「取消」。此时两机读数确为零流量/零设定（控制口 state 与设备表一致）。**尚未点「调零」——操作者此时开始使用 ustc-mw 屏幕并要求后台工作**，立即停止前台输入、关闭测试实例并删除计划任务（详见 `1）。GUI 端到端调零未在本轮真实桌面执行（改由 `7 无窗口 daemon RPC 完成真机调零）。

## 7. 授权写操作的真机结果（全部后台、无桌面焦点）

通过 `AlicatFlowConsole.exe --daemon --daemon-port 47310 --config C:\ProgramData\AlicatFlowConsole\config.json` 起无窗口 I/O 守护进程（RPC 127.0.0.1:47311，4 字节大端长度 + JSON 帧），用 SSH 运行的 PowerShell 脚本调用；结束后 `disconnect` 并停止进程（`Get-Process AlicatFlowConsole` = 0）。原始报告：`daemon-tare-report.txt`（8.5 KB）、`daemon-gas-report.txt`（0.9 KB）。

### 7.1 零点校验（真实 EEPROM 写入；每个设备一次）

| 步骤 | RPC | 结果 |
|---|---|---|
| 连接 | `connect []` | ok=true, connected=true, message 已连接 2/2 台设备（两台快照 online、流量 0、设定 0、压力 14.78/14.81） |
| Unit B（CH4，COM4） | `tare_device ["scan_b", true, 600.0]` | **ok=true → [true, "CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。"]** |
| Unit A（He，COM3） | `tare_device ["scan_a", true, 600.0]` | **ok=true → [true, "He A · COM3: 调零完成，调零后流量 Some(0.0)，压力 Some(14.78) PSIA。"]** |
| 同设备 10 分钟守卫复验 | `tare_device ["scan_b", true, 600.0]` 再调 | ok=true → [false, "CH4 B · COM4: 距上次调零不足 600 秒，请等待 596 秒（保护 EEPROM）。"]（未写设备） |
| 断开 | `disconnect` | ok=true, result=null；守护进程停止；`config.json` 哈希未变 `f1787d3a535c30d5` |

两台的调零均走 `Engine::tare_device` 守卫（在线、设定值/流量零、确认零流量、EEPROM 预算计数、同设备 600 s 间隔）→ `AlicatBus::tare_device` 发送设备调零命令并回读；返回消息为「调零完成，调零后流量 Some(0.0)…」即设备已应答并回读成功。

### 7.2 气体写入 → 回读确认 → 恢复原值（Unit B·CH4 COM4；新开一次 daemon 会话以避开每会话 EEPROM 预算 2 次）

| 步骤 | 读回状态（`snapshots`） |
|---|---|
| BEFORE | scan_a: online=True gas=He unit=SLPM setpoint=0.0 mass=0.0 vol=0.0 pressure=14.79；scan_b: online=True **gas=CH4** unit=SCCM setpoint=0.0 mass=0.0 vol=0.0 pressure=14.81 |
| `change_gas ["scan_b", "N2"]` | ok=true → [true, "CH4 B · COM4: 气体已写入设备并回读确认 → N2"]；**AFTER_WRITE：scan_b gas=N2**、unit=SCCM、流量 0、压力 14.81；scan_a 仍 He / SLPM / 14.78（未受影响） |
| `change_gas ["scan_b", "CH4"]`（恢复） | ok=true → [true, "CH4 B · COM4: 气体已写入设备并回读确认 → CH4"]；**AFTER_RESTORE：scan_b gas=CH4**、unit=SCCM、流量 0、压力 14.81；scan_a 仍 He / 14.79 |
| `disconnect` | ok=true；守护进程停止；`config.json` 未改（控制路径不修改配置文件） |

- 未执行单位切换（仅验证气体写入/回读/恢复）；未写入任何非零设定值、未应用工况、未通气。

## 8. 待用户通知后集中执行的「占前台」批次

用户 16:59 指示：把需要抢占 ustc-mw 桌面前台的操作攒在一起，等通知时集中做。下面全部**暂缓**（本轮只后台）：

1. **构建 3（logo 修复版 ac01e1d7148c89fb）真实桌面复查**：在会话 1 启动安装版，截应用窗口图确认标题栏 18×18 方形标的实际像素、启动闪屏 84×84（需在启动瞬间抓图或利用 splash 时长）、关于对话框方形标；顺带对照 Python 参考把其它视觉细节逐项检查（图标/按钮/字体/符号/间距/颜色/边框/圆角/底色）。
2. **GUI 端到端零点校验**（授权仍有效：Unit B & Unit A 各一次）：打开诊断→设备页→选行→零点校验→确认卡→点红色「调零」→观察异步后台执行（调零期间按钮禁用、界面继续响应、完成后日志出现「调零完成，调零后流量 …」并写 events.csv、按钮恢复）→截图留证。注意：Unit A/B 刚在 `7.1 做过真机调零（设备 EEPROM 已写）；GUI 调零属于同一设备的再次写入，若在 10 分钟内做，应等间隔或改由操作者确认（daemon 会话已结束，新 GUI 引擎内守卫计数为 0，会真实再次写设备）；建议先向用户确认是否仍需 GUI 再次真机调零，或改为只测确认卡→取消 / demo 桩验证。
3. **GUI 诊断对话框「链路自检」按钮真机测试**（授权）：预期当前实现传 `live=None` 会在 GUI 自己占用 COM3/COM4 时再次打开端口失败（已知第一百一十/一百二十六段限制），需真机确认；若复现，修复方向为复用引擎的活动串口传输再回归。
4. **GUI 控制口气体写入/恢复（真实界面反馈 + toast + 设备表「CH4 → N2」不一致提示）**：`{"cmd":"gas",…}` 通过控制口会走 `drain_bridge` 的 engine.change_gas（不更新 cfg/不落盘），可观察 UI 日志/卡片单位与 toast；本轮只做了 daemon RPC 直测。
5. **真实指针交互验收**：问题/设备页滚轮滚动、行悬停 tooltip（500 ms 延时）、文本选择拖拽/Ctrl+C/Ctrl+A/右键菜单在真实窗口的表现、设备表键盘 ↑/↓/Home/End 自动滚入视口、port_options 下拉选择等（此前只有离屏 wgpu/kittest 证据）。
6. **复现并定位疑似点击穿透**（`6 第 3 步）：诊断对话框点「重试连接」关闭后同一击落到主窗口设备卡打开「设备设置」。确认后在 egui 层吃掉关闭帧/下一帧的点击或延迟到下一帧处理；补回归测试。
7. **真机配置缺口（可选，需用户授权改配置）**：scan_a/scan_b 的 `full_scale=0` 导致诊断两条错误「没有满量程」；COM3 上还应答 unit E（Air）未配置；是否补满量程/纳入第三台设备由用户拍板（本轮未改 config）。

## 9. 本轮修复的自动化验证

- 全量：`cargo test --workspace --offline -- --test-threads=1` → **rc=0，356 passed，0 failed，BAD=0**（app bin 154、core lib 101 = 99 + 2 个新 startup 测试、其余 crate 同前；app bin 711.30 s、整个 cargo 命令 1003.1 s；无 d3d10warp.dll 崩溃）。
- `docs/rust-verify/ui` 快照重同步：136 张因全量重渲染字节变化更新（含 `startup_splash.png`、`dialog_about.png` 方形 logo；主窗口类快照标题栏标改为 18×18）；无新增无删除。
- 说明：本轮代码改动只涉及 `startup.rs`（实例锁）、`main_view.rs`/`dialogs.rs`（logo 尺寸）；CLI/daemon 真实写操作结果来自构建 1/2 的同一引擎代码路径（构建 3 仅改 UI 绘制与已修复的锁已随构建 2 验证）；构建 3 已安装但尚未重新跑真机写操作。

## 10. 证据文件索引（本目录）

| 文件 | 内容 |
|---|---|
| `probe-hardware.json` | 构建 1 CLI 只读探测原始 JSON（2/2 在线、10 样本、只读） |
| `scan.json` | CLI 扫描原始 JSON（found 3 台：A、E、B） |
| `link-check-live.json` | CLI 真机链路自检原始 JSON（ok、reused、逐端口 polls/verdict） |
| `port-report.json` | CLI 端口报告 JSON |
| `gui-01-app-start.png` … `gui-07-tare-B-confirm.png`、`gui-03b-main-connected.png`、`gui-03-clickthrough-device-settings.png` | 真实桌面（会话 1）应用窗口截图（构建 2；1400×860；未包含其它私人窗口） |
| `offscreen-screenshot-flag-disconnected.png` | app `--screenshot` 离屏渲染（未连接状态；证明该开关非真实窗口） |
| `daemon-tare-report.txt` | daemon RPC 真机调零两台的原始报告（UTF-8） |
| `daemon-gas-report.txt` | daemon RPC 真机气体写入/回读/恢复原始报告（UTF-8） |
