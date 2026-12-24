# 真机验收记录 · ustc-mw · 2026-12-23

> 读者：接手 Alicat Manifold Vision Rust 重写的 agent / 操作者。用途：记录用户在 2026-12-23 15:50 告知「ustc-mw 解锁、Alicat 设备已上电」后做的真机只读验收、部署、写操作授权测试、发现的两个真实缺陷（实例锁 PID 复用、品牌 logo 等比失真）与本轮修复；**尚待用户通知后再集中执行的前台 GUI 操作清单见 `8**。
>
> **更正（2026-12-23 18:20，只读取证 ustc-mw 上 GUI 会话的 ui.log / events.csv / logs/link-check.json 后）**：早先报告中「疑似点击穿透」「未在 GUI 点调零」「GUI 链路自检按钮未真机验证」三处判断有误或有重要补充，详见 **`6.1**。关键事实：① 真实 GUI 的「设备设置」对话框不是点击穿透，而是重连后问题页刷新、我们的点击落在第一行「打开设备设置」链接上的正常结果；② **Unit B（CH4 B · COM4 / scan_b）在 16:58:04 已由真实 GUI 完成一次调零（事件日志确认）**，随后约 17:07 我们又经 daemon RPC 对它调零一次 —— **Unit B 的 EEPROM 实写两次**；Unit A 仅 daemon RPC 一次；③ GUI 的「链路自检」按钮在 16:54:02 已真机触发过：因 alicatd 占用 COM3/COM4，它自己再打开端口被拒（logs/link-check.json ok=false，两串口「拒绝访问。」）——既有限制在真机复现。

## 1. 环境与授权

- 主机：`ustc-mw`（DESKTOP-MGCJK2F，100.69.4.101，登录用户 `wmw`）。invictus 的 `~/.ssh/config.tailnet` 没有 `ustc-mw` 别名（`ssh ustc-mw` 报无法解析主机名），按 playbook 用显式入口：`ssh -i ~/.ssh/id_tailnet -o IdentitiesOnly=yes wmw@100.69.4.101`（免密可用；NAS 的 `ssh nas` 别名仍正常）。
- 15:53 只读侦察：console 会话 1（wmw）运行中、`LogonUI` 进程数 0 → 桌面已解锁；串口 `COM1` / `COM3` Prolific USB-to-Serial（`USB\VID_067B&PID_2303`）/ `COM4` FTDI USB Serial Port（`FDTIBUS\VID_0403+PID_6001+ABBCDSQPA`）状态 OK；无 Alicat 进程；安装目录 `C:\Program Files\Alicat Manifold Vision` 为 2026-12-21 的旧签名版；数据目录 `C:\ProgramData\AlicatFlowConsole`（`data-path.txt`），`config.json` 5976 字节 sha256[:16] `f1787d3a535c30d5`。
- 用户当窗授权（`ask_user_question` 回答）：① 允许构建并升级安装最新版到 ustc-mw（保留配置/数据）；② 允许 CLI 只读 + GUI 只读查看/截图；③ 授权写操作：零点校验 Unit B·CH4（COM4）、零点校验 Unit A·He（COM3）、真实串口链路自检（link-check-live / 诊断链路自检）、气体/单位等配置写入（写后回读并恢复原值）。**未授权**通气类（设定值写入/应用工况）；未执行任何设定值写入、应用工况或通气；单位切换未执行，仅做了一次气体切换并恢复。
- 16:59 用户补充：发现标题栏 Alicat logo 畸变失真，要求注意视觉细节；随后告知 ustc-mw 正由操作者使用屏幕，**尽量不抢占视觉焦点、能后台做的后台做**，需要抢占桌面的操作攒到一起等通知再集中做。我们随即停止了 ustc-mw 上的 GUI 测试实例并删除全部交互计划任务，之后只做后台工作（SSH / 静默安装 / 无窗口 daemon RPC / 本机构建与测试）。
- **操作者在场**：16:53–16:58 我们自动化点击之间，真实窗口上出现了下文 `6.1 列出的、不是我们脚本发出的操作（连接、GUI 链路自检、点红「调零」），与用户 16:59 所说「ustc-mw 正在操作屏幕」一致；因此本轮真实桌面截图是「我们的自动化 + 操作者点击」交错状态下的画面。

## 2. 版本、构建与部署时间线

| 阶段 | 版本 / 内容 | 产物 sha256[:16]（大小 B） | ustc-mw 安装结果 |
|---|---|---|---|
| 基线 | 第四十六段签名版（2026-12-21 部署） | app `491c09fdf5d4487d`（38,563,360） | 2026-12-21 08:41:38；Valid（CN=Alicat Lab） |
| 构建 1 | HEAD `c8f1426`（第一百一十六段：异步调零、文字选择、滚动、tooltip 等） | app `3b303c9fdbc43196`（40,076,320）；uninstaller `0ff0eaba004aaa37`；setup `7080c32c834aa886`（32,059,424）；payload `8a08b80620c02211`（37,171,498） | `setup.exe --silent --scope machine` rc=0；16:17:15；app Valid；config 未变 |
| 构建 2 | 构建 1 + 实例锁修复（见 `4） | app `4b573defe5e3ef24`（40,077,856）；setup `36299653b8f2a376`；payload `038c545410f5bfe9` | rc=0；16:49:48；Valid；config 未变；GUI 成功在会话 1 启动 |
| 构建 3（**当前安装**） | 构建 2 + 品牌 logo 等比修复（见 `5） | app `ac01e1d7148c89fb`（40,077,856）；uninstaller `3de094b0f88ce5a7`；setup `a9b488d1ba634361`；payload `4f04a94c822d2ea1`（37,172,472） | rc=0；17:12:33；`Get-AuthenticodeSignature` Status=Valid；config 仍 `f1787d3a535c30d5` 5976 B；无 Alicat 进程 |

- 构建命令：invictus 上 worktree `rust/packaging/build-release.ps1 -Profile release`（cargo release 构建 + `sign-build.ps1` DigiCert 时间戳签名 + `setup --pack-payload`）；三次构建 app/uninstaller/setup 均 Valid（uninstaller 离线签名无时间戳）。
- 部署方式：`scp` 把 `setup.exe` 与同目录 `payload.zip` 传到 ustc-mw 临时目录（`C:\Users\wmw\AppData\Local\Temp\alicat-deploy-c8f1426`），校验 sha256 后 `Start-Process setup.exe -ArgumentList '--silent','--scope','machine' -Wait`；安装器返回 0。三次升级后 `config.json` 哈希/大小不变；旧 `C:\AlicatRig` 未触碰。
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

方法：在当前登录的操作者会话（console 会话 1，wmw，interactive=True，屏幕 1920×1080）用计划任务 `/ru wmw /it` 运行驱动脚本；启动安装版 `AlicatFlowConsole.exe --control-port 47321`；用 `GetWindowRect`/`ClientToScreen` 定位 1400×860 客户区，`SetForegroundWindow`+`BringWindowToTop` 聚焦后 `CopyFromScreen` 只抓应用窗口矩形（不保存含其它私人窗口的全屏图），鼠标点击经 `SetCursorPos`+`mouse_event`；状态用回环控制口 `{"cmd":"state"}` 核对。**注意**：16:53–16:58 操作者也在同一窗口上操作（见 `6.1），下列画面是双方操作交错的结果。

1. `gui-01-app-start.png`：启动后主窗口（1400×860，客户区原点 115,114，前台句柄=应用句柄）——标题栏（旧 30×17 扁标）+ 工具栏（打开 Excel / 重新加载(禁用) / 扫描设备 / 全局设置 / 诊断 / 演示模式 / 只读模式 / 帮助 / 关于）+ 左「实验工况表」空态（尚未导入 Excel / 0 / 0）+ 右「MFC 设备监控」未连接，两张设备卡 He · Unit A · COM3、CH4 · Unit B · COM4 均「离线 / 等待数据」；运行日志两条：16:50:40 告警「检测到上次会话未正常关闭（session.running 残留）…」、信息「本机控制口已开启：127.0.0.1:47321（仅本机）」；状态栏「尚未加载工况」。控制口 state：connected=false，6 个配置设备均无快照（仅 scan_a/scan_b 启用）。
2. 16:53:13 我们的自动化点击工具栏「诊断」(client 526,52) → `gui-02-diagnostics.png`（16:53:15 抓取）：诊断对话框居中（1180×720 卡片，遮罩+圆角）；header 红点「诊断」，摘要「更新于 16:53:15 · 未连接设备」，右上「一键修复」「链路自检」「零点校验(禁用)」；KPI「0/2 在线设备」「4 错误 · 2 警告」「— 平均延迟」「3 系统串口」；页签「问题(选中蓝下划线) / 设备 / 串口 / 通信原帧 / 配置」；问题列表（带右侧细滚动指示条）：错误 He A·COM3 离线（重试连接）、错误 CH4 B·COM4 离线（重试连接）、错误 He A·COM3 没有满量程（打开设备设置）、错误 CH4 B·COM4 没有满量程（打开设备设置）、警告 尚未连接设备（重新连接）、警告 2 台设备没有选择来源列（打开全局设置）、提示 还没有加载 Excel 工况表（部分被页脚遮住）；页脚「复制报告 / 导出报告… / 打开日志目录 / 关闭」。ui.log 16:53:13.208「诊断完成：已生成诊断结果」。
3. 16:53:42–47 真实 GUI 经 alicatd 连接成功（ui.log/events.csv：16:53:42.438「窗口经 alicatd 访问串口（IO 守护进程）」；16:53:47.456「设备连接：He A · COM3 · Unit A · 在线」「设备连接：CH4 B · COM4 · Unit B · 在线」）。**这次连接不是我们的脚本点击「重试连接」产生的**：我们的下一次点击在 16:54:02 才发出，且 ui.log 没有「诊断修复：已重试连接」这条日志（`DiagnosticFix("reconnect")` 路径必记）；日志形态与「一键修复」（`DiagnosticAutoRepair`：调用 `connect_real()` 后刷新诊断、不写「诊断修复」日志）一致 → 几乎可以确定是操作者在诊断对话框点了「一键修复」。连接后问题页刷新为已连接状态（2 错误「没有满量程」×2、1 警告「2 台设备没有选择来源列」、1 提示「还没有加载 Excel 工况表」）。
4. **16:54:02 GUI「链路自检」按钮真机触发（不是我们点的；见 `6.1）**：`C:\ProgramData\AlicatFlowConsole\logs\link-check.json`（837 B，mtime 16:54:02）内容 `"ok": false`，ports：COM3 Prolific `opened:false`、COM4 FTDI `opened:false`、`reused:false`、`"error": "拒绝访问。"`、verdict「串口打不开」，units [A, B]。原因：GUI 已在经 alicatd 占用 COM3/COM4（数据轮询），诊断「链路自检」线程再自行打开串口（`live=None`）被 Windows 拒绝 → 第一百一十/一百二十六段记录的既有限制在真机复现。副本：`gui-link-check-access-denied.json`。
5. 16:54:02–10 我们的自动化点击 (client 1203,287) → 弹出的确实是「设备设置」对话框（He·A；`gui-03-clickthrough-device-settings.png`）。**但它不是点击穿透**：这时诊断问题页已经因连接刷新为已连接列表，第一行是「He A · COM3 没有满量程」、右侧链接是「打开设备设置」；我们在 `gui-04-diagnostics-connected.png` 上测得该行链接像素区 x≈1179–1248、y≈283–292（按钮中心约 1213,287）——(1203,287) 正落在其内 → `DiagnosticFix("open_device", {"device_id":"scan_a"})` 合法地打开了 `Dialog::Device(0)`（He·A 页签高亮）。**撤回「疑似点击穿透」的怀疑**；同时用离线 wgpu harness 测试 `tmp_repro_diag_reconnect_click_through`（1400×860，demo 状态置离线快照，点击实测 (1226,286) 的「重试连接」）→ 单击后 `dialog=None、connected=true、日志「诊断修复：已重试连接」`，无穿透，佐证结论。截图内容：设备设置对话框（页签 He·A / CH4·B / CH4·A / C2H4·B / N2·C / Air·D；仪表面板回读：气体 He、单位 SLPM、设定 0.000、实际 0.000、固件 —、控制变量 —、状态 —、错误 —；身份：显示名称 He A · COM3、Unit ID A、串口组 bus1、实验角色 稀释剂；数据来源：来源列 未加载 Excel × 1.000000 + 0.000000、空值策略 报错并阻止应用；测量：期望气体 He、单位 SLPM、满量程 0.000（红框空白错误提示）、最大设定 0.000、管径 0.00（占位 用于估算流速；0 表示不…）；应用前校验仪表回读 勾选；底部 取消/应用/保存）。背景可见主窗口已连接：右上「2/2 在线」，卡片有数据（He 32.0 ℃ 14.8 kPa；CH4 32.3 ℃ 14.8 kPa），日志共 6 条（见 `6.1）。我们的自动化随后点击「取消」(client 889,712) 回到主窗口 `gui-03b-main-connected.png`：2/2 在线，He 卡 0.000 slpm / 窗口设定 0.000、32.0 ℃、14.8 kPa，CH4 卡 0.00 sccm / 0.000、32.4 ℃、14.8 kPa，状态栏轮询 200 ms / 内存 317 MB。控制口 state（16:54 后查询）：connected=true，scan_a online=true gas=He unit=SLPM setpoint=0 mass=0 vol=0 pressure≈14.78–14.8 temperature≈32.0；scan_b online=true gas=CH4 unit=SCCM setpoint=0 mass=0 vol=0 pressure≈14.8–14.81 temperature≈32.3。
6. 16:56:14 我们再次点击工具栏「诊断」→ `gui-04-diagnostics-connected.png`（更新于 16:56:17）：摘要「已连接 2 台设备」；KPI「2/2 在线设备」「2 错误 · 1 警告」「40 ms 平均延迟」「3 系统串口」；问题页剩余：错误×2「He A·COM3 / CH4 B·COM4 没有满量程」（因 scan_a/scan_b 配置 full_scale=0；真实配置缺口，非渲染错误）、警告「2 台设备没有选择来源列」、提示「还没有加载 Excel 工况表」；「一键修复」禁用、「链路自检」可用、「零点校验」禁用（未选行）。
7. 点击「设备」页签 (client 213,231) → `gui-05-devices-live.png`：设备表两行实时数据——「He A · COM3 | A | 在线(绿) | He | 设定 0.000 | 实际 0.000 | 偏差% 0.00 | 延迟 33 | —」「CH4 B · COM4 | B | 在线(绿) | CH4 | 设定 0.000 | 实际 0.000 | 偏差% 0.00 | 延迟 42 | —」；KPI 2/2 在线、2 错误·1 警告、37 ms、3 系统串口。
8. 点击 CH4 B 行 (368,333) 选中（`gui-06-rowB-selected.png`）→ 点击 header「零点校验」(1238,132) → `gui-07-tare-B-confirm.png`：遮罩 + 560×344 白色圆角确认卡「零点校验」，正文「将对该设备执行一次调零（写 EEPROM）：CH4 B · COM4」「调零前请确认：1. 设定值已归零，设备没有在控制；2. 气源已关断，流量读数为零。」「调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，同一设备 10 分钟内只允许一次。」「继续吗？」；右下红色「调零」+ 白色描边「取消」。此时两机读数确为零流量/零设定（控制口 state 与设备表一致）。**我们脚本只点到确认卡为止，从未发出确认按钮 (794,566) 的点击**；但 16:58:04 GUI 实际执行了这次调零（见 `6.1 与 `7.0）——应为操作者在真实窗口点了红色「调零」。

### 6.1 只读取证更正：GUI 会话日志重建的真实时间线（2026-12-23 18:20 补记）

18:20 只读拉取 ustc-mw 上 GUI 进程（pid 82596）写的会话文件 `C:\ProgramData\AlicatFlowConsole\logs\20261223-165040-82596-1\{ui.log,events.csv}` 与 `logs\link-check.json`（副本：`gui-session-82596-ui.log`、`gui-session-82596-events.csv`、`gui-link-check-access-denied.json`）。events.csv（UTF-8 BOM，17 行含表头，9 条事件）全文：

| 时间 | 级别 | device | 消息 |
|---|---|---|---|
| 16:50:40.036 | WARN | | 检测到上次会话未正常关闭（session.running 残留）：请检查设备状态与上次实验数据。 |
| 16:50:40.411 | INFO | | 本机控制口已开启：127.0.0.1:47321（仅本机） |
| 16:53:13.208 | INFO | | 诊断完成：已生成诊断结果 |
| 16:53:42.438 | INFO | | 窗口经 alicatd 访问串口（IO 守护进程） |
| 16:53:47.456 | INFO | | 设备连接：He A · COM3 · Unit A · 在线 |
| 16:53:47.456 | INFO | | 设备连接：CH4 B · COM4 · Unit B · 在线 |
| 16:56:14.785 | INFO | | 诊断完成：已生成诊断结果 |
| **16:58:04.294** | **INFO** | | **CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。** |
| **16:58:04.295** | **INFO** | **scan_b** | **零点校验：CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。** |

ui.log 与 events.csv 一致（9 条），没有「诊断修复：已重试连接」「设置已保存」等我们原本以为会出现的日志。

据此更正与确立的事实：

1. **连接发生在 16:53:42–47，早于我们 16:54:02 的点击**；路径符合操作者点「一键修复」（`DiagnosticAutoRepair` 不写「诊断修复」日志），不是我们点「重试连接」。
2. **GUI「链路自检」在 16:54:02 真机触发并失败**：`logs/link-check.json` 837 B，`"ok": false`、两串口 `opened:false / reused:false / error:"拒绝访问。" / verdict:"串口打不开"`。我们脚本从未点击 header「链路自检」按钮（(1119–1205, 117–147)），应为操作者点击 → 既有限制（GUI 自己再开已被 alicatd 占用的串口）真机复现，**但恢复方案未真机验证**（修复方向：GUI 链路自检复用引擎活动传输/让 alicatd 执行）。
3. **「设备设置」对话框 = 正常的「打开设备设置」点击**，不是点击穿透（依据见 `6 第 5 条：gui-04 的 accent 像素带 + 离线 harness 复现「重试连接」无穿透）。撤回项：`8 第 6 项（点击穿透）关闭为「不成立」。
4. **Unit B（CH4 B · COM4 / scan_b）的 GUI 真机调零已在 16:58:04 完成**（引擎质量迁移消息 + 零点校验事件、device=scan_b），但触发者不是我们的脚本（只点开确认卡）；应为操作者在窗口点击红色「调零」。这同时说明 GUI 的异步调零真实路径在真机上跑通了一次（后台线程 + 守卫 + 回读；ui.log/events.csv 有结果）。
5. **重复写入风险（重要）**：我们在 17:00 之后停止 GUI、随后约 17:07–17:09 又用 daemon RPC 对 `scan_b` 调零一次（当时误以为 GUI 没有执行过调零）→ **Unit B 在约 10 分钟内被真实调零两次（EEPROM 两次写入）**；Unit A（scan_a / He A · COM3）仅 daemon RPC 一次。两次操作本身均成功且之后的读回正常（B：流量 0.0、压力 14.81 PSIA；A：流量 0.0、压力 14.78 PSIA；后续气体测试与最终 snapshot 也显示两台在线、读数正常）。**后续不要再对 Unit B 调零**，除非用户明确同意；GUI 与 daemon 不共享 600 s 守卫/EEPROM 预算计数（各自进程内状态），跨进程连续调零不会被拦截——这是本轮暴露的真实设计风险。
6. 其它：16:54:10 的 `gui-03b-main-connected.png` 与 `gui-03-clickthrough-device-settings.png` 都属真实桌面截图；16:53:15 gui-02 的「4 错误 · 2 警告」是连接前状态。

## 7. 授权写操作的真机结果（后台 daemon RPC；GUI 已于 17:00 停止）

通过 `AlicatFlowConsole.exe --daemon --daemon-port 47310 --config C:\ProgramData\AlicatFlowConsole\config.json` 起无窗口 I/O 守护进程（RPC 127.0.0.1:47311，4 字节大端长度 + JSON 帧），用 SSH 运行的 PowerShell 脚本调用；结束后 `disconnect` 并停止进程（`Get-Process AlicatFlowConsole` = 0）。原始报告：`daemon-tare-report.txt`（8.5 KB）、`daemon-gas-report.txt`（0.9 KB）。**执行时间在 GUI 已停止之后（约 17:07–17:10）。**

### 7.0 GUI 真实调零（Unit B·CH4 B·COM4 / scan_b；16:58:04，非脚本触发）

- 会话目录 `logs/20261223-165040-82596-1`：`ui.log` 16:58:04 INFO「CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。」；`events.csv` 16:58:04.294 INFO 同上、16:58:04.295 INFO device `scan_b`「零点校验：CH4 B · COM4: 调零完成，…」。文件 mtime 16:58:04。这是真实 GUI 调零的端到端证据（确认卡由我们打开，红色「调零」点击不是我们的脚本发出，应为操作者）。

### 7.1 daemon RPC 调零（真实 EEPROM 写入）

| 步骤 | RPC | 结果 |
|---|---|---|
| 连接 | `connect []` | ok=true, connected=true, message 已连接 2/2 台设备（两台快照 online、流量 0、设定 0、压力 14.78/14.81） |
| Unit B（CH4，COM4 / scan_b） | `tare_device ["scan_b", true, 600.0]` | **ok=true → [true, "CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。"]** —— 这是 Unit B 当天的**第二次**真机调零（第一次是 16:58:04 GUI） |
| Unit A（He，COM3 / scan_a） | `tare_device ["scan_a", true, 600.0]` | **ok=true → [true, "He A · COM3: 调零完成，调零后流量 Some(0.0)，压力 Some(14.78) PSIA。"]**（Unit A 当天唯一一次） |
| 同设备 10 分钟守卫复验 | 同会话内 `tare_device ["scan_b", true, 600.0]` 再调 | ok=true → [false, "CH4 B · COM4: 距上次调零不足 600 秒，请等待 596 秒（保护 EEPROM）。"]（未写设备） |
| 断开 | `disconnect` | ok=true, result=null；守护进程停止；`config.json` 哈希未变 `f1787d3a535c30d5` |

daemon 引擎的两次真机调零均走 `Engine::tare_device` 守卫（在线、设定值/流量零、确认零流量、EEPROM 预算计数、同设备 600 s 间隔）→ `AlicatBus::tare_device` 发送设备调零命令并回读；返回消息为「调零完成，调零后流量 Some(0.0)…」即设备已应答并回读成功。**注意**：该 600 s 守卫只在 daemon 进程内存里，看不到 16:58:04 GUI 进程写过的 `tare_at`，因此未能阻止 Unit B 的第二次写入（见 `6.1 第 5 条）。

### 7.2 气体写入 → 回读确认 → 恢复原值（Unit B·CH4 COM4；新开一次 daemon 会话以避开每会话 EEPROM 预算 2 次）

| 步骤 | 读回状态（`snapshots`） |
|---|---|
| BEFORE | scan_a: online=True gas=He unit=SLPM setpoint=0.0 mass=0.0 vol=0.0 pressure=14.79；scan_b: online=True **gas=CH4** unit=SCCM setpoint=0.0 mass=0.0 vol=0.0 pressure=14.81 |
| `change_gas ["scan_b", "N2"]` | ok=true → [true, "CH4 B · COM4: 气体已写入设备并回读确认 → N2"]；**AFTER_WRITE：scan_b gas=N2**、unit=SCCM、流量 0、压力 14.81；scan_a 仍 He / SLPM / 14.78（未受影响） |
| `change_gas ["scan_b", "CH4"]`（恢复） | ok=true → [true, "CH4 B · COM4: 气体已写入设备并回读确认 → CH4"]；**AFTER_RESTORE：scan_b gas=CH4**、unit=SCCM、流量 0、压力 14.81；scan_a 仍 He / 14.79 |
| `disconnect` | ok=true；守护进程停止；`config.json` 未改（控制路径不修改配置文件） |

- 未执行单位切换（仅验证气体写入/回读/恢复）；未写入任何非零设定值、未应用工况、未通气。

## 8. 待用户通知后集中执行的「占前台」批次

用户 16:59 指示：把需要抢占 ustc-mw 桌面前台的操作攒在一起，等通知时集中做。下面全部**暂缓**（本轮只后台；**19:11 用户解锁并授权后已执行部分项目，见 §11**）：

1. **构建 3（logo 修复版 ac01e1d7148c89fb）真实桌面复查**：在会话 1 启动安装版，截应用窗口图确认标题栏 18×18 方形标的实际像素、启动闪屏 84×84（需在启动瞬间抓图或利用 splash 时长）、关于对话框方形标；顺带对照 Python 参考把其它视觉细节逐项检查（图标/按钮/字体/符号/间距/颜色/边框/圆角/底色）。
2. **GUI 真机调零的剩余项**：Unit B 的 GUI 异步调零已在 16:58:04 真机完成（`7.0）；**Unit A 的 GUI 调零尚未做**，且 Unit B **不可再次调零**（已写两次 EEPROM：16:58:04 GUI + ~17:07 daemon）；操作者须知悉该重复写入。剩余可做：a) 确认卡→取消等不写设备的界面验证；b) 若用户同意 Unit A 真机再写一次（它已写过一次 daemon），才点调零；c) 或仅 demo/桩验证异步等待 UI（按钮禁用、日志/事件、恢复）。另：修「跨进程 600 s 守卫不共享」风险（持久化 tare 时间戳/启动时从 events/log 读取），待设计确认。
3. **修复 GUI 诊断「链路自检」在已连接状态失败**：真机已确认失败——`gui-link-check-access-denied.json`（ok=false，COM3/COM4 均「拒绝访问。」，opened=false，reused=false）。原因 `dialogs.rs` 1319 起的线程以 `live=None` 另开串口；修复方向：复用引擎活动串口传输（如 CLI `--link-check-live` 的 reused=true 路径）或经 alicatd 执行；修后需真机回归（GUI 占口时 ok=true）。
4. **GUI 控制口气体写入/恢复（真实界面反馈 + toast + 设备表「CH4 → N2」不一致提示）**：`{"cmd":"gas",…}` 通过控制口会走 `drain_bridge` 的 engine.change_gas（不更新 cfg/不落盘），可观察 UI 日志/卡片单位与 toast；本轮只做了 daemon RPC 直测。
5. **真实指针交互验收**：问题/设备页滚轮滚动、行悬停 tooltip（500 ms 延时）、文本选择拖拽/Ctrl+C/Ctrl+A/右键菜单在真实窗口的表现、设备表键盘 ↑/↓/Home/End 自动滚入视口、port_options 下拉选择等（此前只有离屏 wgpu/kittest 证据）。
6. ~~复现并定位疑似点击穿透~~ —— **撤回/关闭**：不是点击穿透，是重连后问题页刷新为已连接状态，点击 (1203,287) 落在第一行「打开设备设置」链接（`6 第 5 条、`6.1 第 3 条；离线 harness 单测也证明点「重试连接」无穿透）。
7. **真机配置缺口（可选，需用户授权改配置）**：scan_a/scan_b 的 `full_scale=0` 导致诊断两条错误「没有满量程」；COM3 上还应答 unit E（Air）未配置；是否补满量程/纳入第三台设备由用户拍板（本轮未改 config）。

## 9. 本轮修复的自动化验证

- 全量：`cargo test --workspace --offline -- --test-threads=1` → **rc=0，356 passed，0 failed，BAD=0**（app bin 154、core lib 101 = 99 + 2 个新 startup 测试、其余 crate 同前；app bin 711.30 s、整个 cargo 命令 1003.1 s；无 d3d10warp.dll 崩溃）。
- `docs/rust-verify/ui` 快照重同步：136 张因全量重渲染字节变化更新（含 `startup_splash.png`、`dialog_about.png` 方形 logo；主窗口类快照标题栏标改为 18×18）；无新增无删除。
- 说明：本轮代码改动只涉及 `startup.rs`（实例锁）、`main_view.rs`/`dialogs.rs`（logo 尺寸）；CLI/daemon 真实写操作结果来自构建 1/2 的同一引擎代码路径（构建 3 仅改 UI 绘制与已修复的锁已随构建 2 验证）；构建 3 已安装但尚未重新跑真机写操作。
- 18:20 补记用的离线 harness 复现测试 `tmp_repro_diag_reconnect_click_through`（临时测试，非提交内容）：1400×860 wgpu，demo 状态把已启用设备快照改为离线，点击实测重试链接 (1226,286) → `dialog=None、connected=true`、日志「诊断修复：已重试连接」「已连接 4/4 台设备。」，无穿透。

## 10. 证据文件索引（本目录）

| 文件 | 内容 |
|---|---|
| `probe-hardware.json` | 构建 1 CLI 只读探测原始 JSON（2/2 在线、10 样本、只读） |
| `scan.json` | CLI 扫描原始 JSON（found 3 台：A、E、B） |
| `link-check-live.json` | CLI 真机链路自检原始 JSON（ok=true、reused=true、逐端口 polls/verdict） |
| `port-report.json` | CLI 端口报告 JSON |
| `gui-01-app-start.png` … `gui-07-tare-B-confirm.png`、`gui-03b-main-connected.png`、`gui-03-clickthrough-device-settings.png` | 真实桌面（会话 1）应用窗口截图（构建 2；1400×860；未包含其它私人窗口；文件名 gui-03-clickthrough-device-settings 是早期误判名，实为正常打开的「设备设置」） |
| `offscreen-screenshot-flag-disconnected.png` | app `--screenshot` 离屏渲染（未连接状态；证明该开关非真实窗口） |
| `daemon-tare-report.txt` | daemon RPC 真机调零两台的原始报告（UTF-8；执行于 GUI 停止后约 17:07–17:10） |
| `daemon-gas-report.txt` | daemon RPC 真机气体写入/回读/恢复原始报告（UTF-8） |
| `gui-session-82596-ui.log` | **18:20 只读取证**：GUI 会话 `ui.log` 原文（607 B；含 16:53:42 连接、16:56:14 诊断、16:58:04 CH4 B 调零完成） |
| `gui-session-82596-events.csv` | **18:20 只读取证**：同会话 `events.csv` 原文（918 B；含 device=scan_b 的「零点校验：CH4 B · COM4: 调零完成…」） |
| `gui-link-check-access-denied.json` | **18:20 只读取证**：`logs/link-check.json` 原文（837 B；GUI 链路自检 ok=false，COM3/COM4「拒绝访问。」opened=false reused=false） |


## 11. 前台批次（2026-12-23 19:11–19:37，用户解锁并授权操作桌面后执行）

- 19:11 用户告知「这会儿可以操作桌面了，是安全的」。在会话 1 试抓窗口区域时连续两次得到 Windows 锁屏（山峰壁纸 + 19:12/19:13，LogonUI=1）→ 通过 ask_user_question 请用户解锁；用户确认「已解锁，继续前台批次」后重抓成功（gui-r134-03-unlocked.png，LogonUI=0，前台=应用 hwnd 12784618）。操作方式同 §6：计划任务 /ru wmw /it 运行驱动脚本，CopyFromScreen 只抓应用窗口矩形（1400×860）；19:37 已停止 GUI、删除任务并清理 scratch（桌面已归还，LogonUI=0）。
- **构建 3（ac01e1d7148c89fb，logo 修复版）真实桌面复查**：
  - 启动主窗口（build3-01-main-unconnected.png；标题栏 3× 放大 build3-titlebar-zoom3x.png）：**标题栏红色品牌标已是 18×18 方形**（此前 30×17 扁宽），与「Alicat Manifold Vision v0.4.0」水平居中；工具栏图标（打开 Excel 绿色表格 / 重新加载(禁用)灰 / 扫描设备 蓝天线 / 全局设置 蓝滑杆 / 诊断 青脉冲 / 演示模式 蓝三角 / 只读模式 灰锁 / 帮助 灰问号 / 关于 灰信息）排布与之前一致；两张设备卡 He·Unit A·COM3、CH4·Unit B·COM4 离线占位（— slpm / — sccm），日志两条：19:17:29 WARN session.running 残留（19:16 强杀旧实例遗留）、19:17:30 INFO 控制口开启 47321。
  - **关于对话框**（build3-02-about.png，点击工具栏 关于；Esc 关闭）：遮罩 + 白色圆角对话框，头部红点「关于」，中央 **56×56 方形品牌标**（宽高比正常、白弧线清晰）、标题「Alicat Manifold Vision」、版本行「版本 v0.4.0 · Rust 纯原生重写（egui / eframe）」、分隔线、三行说明（纯 Rust 重写…／配置（schema v1）与 Excel 工况表格式与原版一致／原 Python 版本 0.4.0 · 2026-12）、右下蓝色圆角「关闭」按钮。
  - **启动闪屏真实抓帧**（build3-03-splash-1582ms.png、build3-04-splash-2066ms.png；重启进程后 ~1.58 s/2.07 s 抓取）：浅灰底 + 大圆角白卡 + **84×84 方形品牌标** + 标题 + 蓝填充进度条 + 状态「正在准备…」→「正在检查配置与设备…」+ 右下 v0.4.0；品牌标形状正常无拉伸。
  - 诊断：点工具栏 诊断 → 问题页 0/2 在线、4 错误·2 警告、3 系统串口（build3-06-diagnostics-unconnected.png，与 16:53 一致）；点「一键修复」(client 1051,132) → 经 alicatd 连接成功，**控制口 state：connected=true，scan_a online=true（He、SLPM、设定 0、流量 0、压力 14.78 PSIA、温度 32.51 ℃），scan_b online=true（CH4、SCCM、设定 0、流量 0、压力 14.83 PSIA、温度 32.67 ℃）**；问题页刷新为 2 错误·1 警告（He/CH4 没有满量程、2 台未选来源列、未加载 Excel；build3-07-diagnostics-connected.png，一键修复禁用、链路自检可用）。
- **构建 4（链路自检修复版）构建/部署/真机回归**：
  - 构建 4（本日源码 HEAD + 第一百一十八段）：app sha256[:16] **0930e976c87b0863**（40,078,880 B）；uninstaller b8539116ef9cbce0；setup **1ddb8d79c58dfb42**（32,059,424 B）；payload faad5303a4abffed（37,179,105 B）；构建签名均 Valid。静默安装 `setup.exe --silent --scope machine` rc=0，**19:33:12 安装 Valid**；config 仍 f1787d3a535c30d5 / 5976 B。
  - 19:33:36 会话 1 启动安装版（pid 27692，hwnd 1315602，--control-port 47321）；诊断 → 一键修复 连接 2/2（控制口 state connected=true，两表 online、压力 14.80/14.83 PSIA、温度 32.49/32.63 ℃、设定/流量 0）；**19:34:28.7 点击「链路自检」(client 1145,132)**（此前 16:54:02 构建 2 同按钮 ok=false/「拒绝访问。」）。
  - 结果：`C:\ProgramData\AlicatFlowConsole\logs\link-check.json` mtime **19:34:29**、1,781 B：**"ok": true**；bus1/COM3（Prolific USB-to-Serial Comm Port (COM3) · VID_067B&PID_2303 · 6）：opened=true、**reused=true**、error=""、listen_bytes=0、verdict **「复用当前连接 · 链路正常」**，poll A **48 字节 / 32.8 ms**，hex `41 20 2B 30 31 34 2E 37 39 … 48 65 0D`（`A +014.79 +032.50 +00.000 +00.000 00.000     He\r`），B not_on_this_port=true；port2/COM4（USB Serial Port (COM4) · VID_0403&PID_6001 · ABBCDSQPA）：opened=true、**reused=true**、error=""、verdict 同，poll B **63 字节 / 40.5 ms**，hex `42 20 2B 30 31 34 2E 38 33 … 43 48 34 20 48 4C 44 0D`（`B +014.83 +032.63 +0.000 +0.000 +0.000 +000000.0    CH4 HLD\r`），A not_on_this_port=true；units [A,B]。完整 JSON 副本 `build4-link-check-ok-reused.json`。
  - 截图 build4-02-linkcheck-reused-ok.png：对话框下部 link_panel 显示「bus1 (COM3) / 适配器: Prolific USB-to-Serial Comm Port (COM3) · VID_067B&PID_2303 · 6 / 结论: 复用当前连接 · 链路正常 / 被动监听: 0 字节 / Unit A: 48 字节, 32.8 ms [hex] / Unit B: 0 字节, 无应答」「port2 (COM4) / 适配器: USB Serial Port (COM4) · VID_0403&PID_6001 · ABBCDSQPA / 结论: 复用当前连接 · 链路正常 / 被动监听: 0 字节 / Unit A: 0 字节, 无应答 / Unit B: 63 字节, 40.5 ms [hex]」；查询控制口 state 仍 connected=true 两台在线读数正常（未被自检干扰）。→ **真机回归通过：GUI 链路自检在 alicatd 占用串口时复用活动传输，不再 Access Denied。**
  - 未改动设备状态：本轮无调零（Unit B 保持不再调零；Unit A 未再写 EEPROM）、无设定值/通气写入；仅连接轮询与只读链路自检。
- 已核对（19:53，读 Python 参考）：摘要行「链路自检：全部正常」在下一 tick 被「更新于 HH:MM:SS · 已连接 N 台设备」覆盖与 Python 一致，不是差异——`compact_diagnostics.py` 的 `refresh()`（239–256 行）每秒无条件 `self.summary.setText("更新于 " + …)`，`_on_link_report`（544–545 行）设置的「链路自检：全部正常」同样只显示到下一次刷新；link_panel 报告保留。另：本次是手动点「一键修复」连接（结果与 16:53 那次形态一致），再次印证该路径不写「诊断修复」日志。
- 收尾（19:37，已执行）：停止 GUI/守护进程（procs=0）、删除计划任务 AlicatR134Gui / AlicatR134Tools、删除 `alicat-r134` 与 `alicat-deploy-r134`（temp alicat leftovers=0）；ustc-mw config 仍 f1787d3a535c30d5 / 5976 B；安装 app 仍 0930e976c87b0863（Valid，19:33:12）；LogonUI=0。桌面已归还用户。


## 12. 构建 5（本地签名构建，未部署）与已获授权的次日验证清单（2026-12-23 22:20–22:35）

- 用户当窗答复（ask_user_question，22:13 左右）：
  - 「允许：构建并静默部署构建 5 + 只读验证（推荐）」。
  - 真机控制口写入测试多选授权了两项：①「授权 gas 真机测试（Unit B：gas→N2 观察日志/toast/卡片 再发回 CH4 恢复）」；②「授权控制口 set/zero 真机测试（在当前 full_scale=0 配置下仅验证拒绝/WARN 路径，不写实际设定值）」。
  - 但用户补充：「都授权。因为我已经下班了，所以机器已经关闭了。你可以等我明天通知的时候，再继续做你需要做的alicat 连接」。
- 因此本轮（R138）**只在本机完成构建 5 的签名构建**；按用户指示**没有**做 ustc-mw 部署、SSH 操作、桌面操作或任何 Alicat 真机连接/写入。22:14 一次单次连通性探测（ping 与 TCP 22 端口）有应答，但未据此登录或操作；以用户「机器已关闭、等明天通知」为准（次日请先确认 ustc-mw 是否在线、桌面是否解锁）。
- 构建 5 内容：源码 = HEAD `121d189a92a3c064ace63ee4ec14d87d8e36e343`（rust-rewrite/2026-12，含 R135 跨进程调零账本 `39dbc8c`、R136 控制口 gas 对齐 `13d0e20`、R137 控制口 set/zero 对齐 `121d189`）；构建命令 `rust/packaging/build-release.ps1 -Profile release`（CARGO_NET_OFFLINE=true）；rc=0，耗时 857.6 s；产物保留在 gitignored `rust/dist`（未提交二进制）：
  - `rust/dist/AlicatFlowConsole/AlicatFlowConsole.exe`：40,084,416 B，sha256 `b807a2dc96dc9b03c8446ee39ec6daf88de423643041201bf8292778417f0ca6`（[:16] b807a2dc96dc9b03），Authenticode Valid，CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN（指纹 ACA01F1160A258B90AC878F2863919796AA3C390），FileVersion 0.4.0，mtime 2026-12-23 22:34:26。
  - `rust/dist/AlicatFlowConsole/AlicatFlowConsole-uninstall.exe`：31,649,216 B，sha256 `acce1ed3f079fb70ae4b906d08b1a64d74e4332693b4dc39b7eca934a5b0e601`（acce1ed3f079fb70），Valid。
  - `rust/dist/installer/setup.exe`：32,053,696 B，sha256 `e71370497dfb8642bced7ea7a6d1f64b41b554e5331e09c39eadfac90cee27a6`（e71370497dfb8642），Valid，mtime 22:34:45。
  - `rust/dist/payload.zip`：37,174,775 B，sha256 `701258d719fc402c903e223a73c8cf3ee03815e4c5e1fa379cca9b0314ccbf88`（701258d719fc402c），mtime 22:34:44。
  - 三个 exe 签名均 Valid 但 `timestamps=none`（本次构建环境离线未取时间戳，与前四次构建不同；签名证书指纹同前）。
- 次日用户通知后待执行（均已获上述授权，但按用户要求等通知；执行前先确认机器在线/桌面可用）：
  1. 核对 ustc-mw 当前安装（应仍为构建 4 `0930e976c87b0863`）与 `config.json`（`f1787d3a535c30d5` / 5976 B）；用 scp 传 build 5 的 setup.exe + payload.zip 并核对 sha256；`setup.exe --silent --scope machine` 静默升级；装后验证 exe sha=b807a2dc96dc9b03 Valid、config 未变。
  2. 不写 EEPROM 的账本验证（构建 5 新功能）：确认 §C:\ProgramData\AlicatFlowConsole\logs/tare-history.json§ 路径由真实 AlicatBus 使用——可先在不断开设备的前提下（daemon RPC）放一个「unit B 最近刚调零」的临时账本（如 `{"version":1,"tare_at_unix":{"B":<当前 Unix 秒>}}`）→ 调 `tare_device ["scan_b",true,600.0]§ 期望返回 `[false,"…距上次调零不足 600 秒，请等待 … 秒（保护 EEPROM）。"]`（守卫在写设备前拒绝，不会触达仪表）→ 删除临时账本文件并确认；**不要**在无账本情况下调用真实 tare（会写 EEPROM；Unit B 已写两次）。「不写 EEPROM」这一条要严格执行：只验证拒绝路径。
  3. 控制口 gas 真机测试（已授权）：构建 5 GUI 正常启动（`--control-port <port>`，会话 1 GUI / 若桌面不可用则先问用户），连接 2/2 后发 `{"cmd":"gas","device":"scan_b","gas":"N2"}` → 观察回复 ok/note、UI 日志 INFO「…气体已写入设备并回读确认 → N2」、info toast、卡片气体显示更新；再发 `{"cmd":"gas","device":"scan_b","gas":"CH4"}` 恢复 → 回读 snapshots/控制口 `state` 显示 gas=CH4、日志与 toast；确认 `config.json` 是否因保存被改（控制口路径会 save_config，可能改变文件哈希，需要记录前后值；恢复原气体 CH4 后配置内容应与原来等价，但哈希可能不同，结束时应核对配置语义或保留备份并说明）。注意该路径会写气体到设备 EEPROM 两次（N2、CH4），与之前 daemon 直测同类。
  4. 控制口 set/zero 真机测试（已授权，仅拒绝/WARN 路径）：当前 scan_a/scan_b 配置 full_scale=0、max_setpoint=0 → 正数 `set` 预期被端口校验拒绝 `"<v> above limit 0"`（不写设备）；`zero` 预期端口接受（0.0）→ 走手动设定门槛记 INFO「控制口：… → 0.0000 …（30 秒后自动归零）」+ WARN「…: 满量程/最大设定未确认，禁止手动写入。」、status_detail「手动设定失败 · 满量程未确认」，不发设备写帧。记录控制口回复与 ui.log/events.csv 证据。**不要**为测试改 full_scale/max_setpoint（需另行授权）。
  5. 验证后停止 GUI/daemon、删除远端临时目录与任务、确认 config 语义正确、桌面归还用户，并把结果写入 REPORT.md / P5-REPORT / 中心。
- 本轮未改代码、未改 ustc-mw、未写仪表；工作树在 doc 提交后应 clean；构建产物与日志位于 gitignored `rust/dist` / scratch（scratch 于收尾清理）。

> 后续补充（2026-12-24 02:20，R139–R142；02:40 补 R143）：第 123–157 段（控制口 state 契约 ab957f2、控制口所见配置实时同步 38c11fb、worker 自动重连退避 6840da7、启动自动连接 7b7114d、首次真实连接成功即确认并持久化 ui_scan_confirmed 本段之后的新提交）均晚于构建 5（b807a2dc96dc9b03，源码 121d189），**构建 5 不含它们**。构建 6 将包含第 119–157 段：除上述账本/gas/set-zero 真机验证外，(a) 启动自动连接：若 ustc-mw 的 config.json 里 ui_scan_confirmed=true 且有设备，构建 6 GUI 启动约 250 ms 后应自行连接（无需点「一键修复」）；若该字段为 false 则与 Python 一样保持断开直到显式扫描/操作——以实际配置为准，不臆测；(b) 断开后若 daemon/串口失败恢复，应按 2/4/8/16/30 s 退避自动重试并记 WARN「自动连接失败（第 N 次）：…；Ns 后重试。」，恢复时 INFO「自动连接恢复成功（此前失败 N 次）。」；(c) 真机 state 回复应含 unit_text/enabled/status，且设置修改后控制口立即可见；(d) 第 127 段：首次真实连接成功时若 config.json 的 ui_scan_confirmed 尚为 false，会置 true 并立即保存配置（同 Python on_connected；文件哈希会变，先备份并核对语义）；(e) 第 128–129 段：诊断对话框「问题」/「设备」/「串口」页的滚动条可拖拽，且「串口」表行数多时可用滚轮与滚动条（自绘 4 px 细条，命中最右 10 px；按下滑块/轨道抓取，拖动按行程映射；真桌面拖拽可在授权窗口用鼠标复验；「串口」表行可点击选中并 ↑/↓/Home/End 移动/自动滚动，选中仅视觉无动作）；(f) 第 131 段：主窗口 _identity_known 界面态——show = identity_known or connected 决定设备面板显示卡片/过滤栏/操作栏还是「尚未扫描设备」占位、以及标题行视图切换按钮是否可用；初始 cfg.ui_scan_confirmed or demo，连接成功/应用扫描后置真，退出 demo 重算。**首启前先读 ustc-mw config 的 ui_scan_confirmed**：若为 false，构建 6 启动后先显示占位且不满足 250 ms 自动连接（与 Python 一致），没有单独的「连接」工具栏按钮（Python 同）——用工具栏「扫描设备」→ 勾选并应用（应用扫描结果会置 identity_known 与 ui_scan_confirmed=true 并重连）或诊断页「一键修复」的 restart/reconnect 成功连接一次即写入 true（R143，先备份核对）后出现离线卡片并下次自动连接；若为 true 则直接列出 2 台离线卡片并约 250 ms 自动连接；(g) 第 132 段：退出演示模式还原真实配置（_pre_demo_cfg 备份 + _restore_real_profile：标签/映射/identity/快照恢复，工作簿条件按真实映射 retarget，清会话态）且进入演示前先停旧引擎；演示中载入的工作簿退出演示后 cfg.excel.path 回到备份值（Python 探针同：按钮禁用），真机演示只用演示模式默认配置即可；(h) 第 133 段：工具栏「重新加载」启用条件对齐 Python（按 cfg.excel.path 非空，而非 workbook 已载入）、「全局设置」启用条件对齐（identity_known 或 connected）——未确认未连接且无工作簿时这两项为禁用态（与 Python 一致），其余 7 个工具栏按钮不受影响；(i) 第 134 段：「上一工况 / 下一工况」对齐 Python 参考（3720–3739，docs/使用说明.md §3）——非只读时切换后会把新工况应用到设备（下一工况在尚未应用时先应用当前行、之后前进一行并应用；上一工况后退一行并应用；第一行时禁用）；只读模式下只切换预览行不写入；动作条启用条件（上一/下一/应用/全部归零）对齐 _update_actions。真机验证时可只读模式下先点上一/下一切换预览核对不写入）；(j) 第 135 段：主窗口全局快捷键对齐 Python _shortcuts（W/↑ 上一工况、S/↓ 下一工况、Enter 应用、F12 全部归零；只匹配无修饰键）；模态对话框或弹出菜单打开时无效；卡片内联设定编辑（manual_edit）或文本焦点时 W/S/↑/↓/Enter 归编辑器（F12 仍可归零——真机上在设定框里按 F12 会走 shut_all 校验）；表格单元格编辑时 Enter 不触发应用；只读模式下 W/S/↑/↓ 仅预览、Enter/F12 走只读 WARN 守卫）。(k) 第 136 段：设备卡片告警镜像进运行日志（对齐 Python _log_device_alarms）：告警按 kind（数字归一）每次变化写一行 `{设备标签}（{气体}） {告警文本}`（tone error→ERROR，否则 WARN）；供气监视器已负责「疑似供气异常」行（及供气告警期间的「流量偏差」行），日志不再重复镜像；告警清空后保持 4 s 才写 INFO「… 告警解除」，保持窗内抖动不重复；真机上若看到某设备 ERROR/WARN 行或「告警解除」属预期镜像。(l) 第 137 段：视图切换（列表⇄网格）会把 `cfg.ui_view_mode` 与 `ui_view_mode_manual=true` 写入配置（非演示模式立即保存；演示模式只改内存不写盘），重启后按保存的视图启动；真机验收时切一次网格→关闭→重开可看到视图保持（也会写 config.json，属预期）。(m) 第 138 段：启动时按气体补全未知/空 的设备角色并写回配置（对齐 Python _infer_missing_roles：unknown/空 的 role 用 infer_role(gas) 推断，手动角色不覆盖；非演示启动有变化会写 config.json，属预期；演示启动只改内存）。(n) 第 139 段：实验计时·60 s 空闲收尾定时器与退出结算（对齐 Python _experiment_idle_timer/settle_idle/close）：apply 成功开始计时并取消挂起收尾；「全部归零」成功后若 60 s 内不再应用，实验计时在最后活动时刻结算（experiment_stats.json 的 active/idle_pending 变 false）；重新应用/重新载入 Excel 取消挂起收尾；退出时结算活动会话；只读拒绝的归零不布置定时器。(o) 第 140 段：正常退出时安全停止 I/O 守护进程（对齐 Python closeEvent → _shutdown_daemon / daemon_boot.stop_daemon）：真实档且 io_daemon=true（非 demo）在确认退出（或自动归零并退出成功/看门狗退出）时向守护进程发 shutdown RPC（先归零/保持再退出，最长等 6 s），成功时运行日志写 INFO「守护进程已安全归零并退出。」；无守护进程在听时静默；demo/io_daemon=false 跳过；失败不阻止关闭。真机验收关闭 GUI 后 alicatd 应随之退出（不再残留后台守护进程）。(p) 第 141 段：上次运行未正常退出的接管提示对齐 Python _announce_recovery——启动时若发现残留 session.running 标记（上次异常退出），主窗口首帧可见后约 1.2 s 写一条 WARN「上次运行未正常退出，已重新接管设备；设定值请确认后再继续。」并弹 8 s warn toast（仅一次）；不再在启动瞬间写旧的自有文案行。正常退出会删除标记，故正常关闭再开不出现该提示。(q) 第 142 段：管径未配置的提示（对齐 Python on_snapshots 3571–3585）：启用设备在线、实际出流（超过满量程 0.5% 噪声门）且管径未填时，运行日志每会话写一次 INFO「{设备标签}: 管径未配置，流速/雷诺数暂不可用；在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。」（随后此设备不再重复；不断开重连重置；不写配置）。真机若看到该行属预期提示。(r) 第 143 段：扫描设备对话框「应用连接」在一台都未勾选时＝断开全部设备并释放串口（对齐 Python DeviceScanDialog.disconnect_all → _disconnect_everything）：会停掉引擎（daemon disconnect RPC 或直连传输关闭）、丢弃快照（卡片回落离线态）、日志 INFO「扫描窗口未勾选任何设备：已断开全部设备并释放串口。」并弹 3.2 s 信息提示（有连接→「已断开全部设备，串口已释放」；本来没连接→「当前没有连接，串口本来就空闲」）；设备配置不改。真机验收若要释放串口可把扫描窗口的勾选全部去掉后点「应用连接」，注意会断开当前连接（随后可用「重新扫描」/诊断「一键修复」重连）。(s) 第 144 段：卡片单位声明日志（对齐 Python _make_card 1540–1555）：配置里来源列映射带声明单位（mapping.unit）时，每次建卡片（启动、载入工作簿、进入/退出演示、应用扫描结果、气体写入成功、保存设备/全局设置）运行日志会出现 INFO「{设备标签}: 表头声明 {声明单位}，设备单位 {设备单位}；显示与写入按 {系数} 换算。」或「{设备标签}: 表头单位 {声明单位} 与设备一致，无需换算。」；只读提示性质，不改换算逻辑、不写配置。当前 ustc-mw 配置若映射未填 unit 则不会出现。(t) 第 145 段：只读切换日志对齐 Python——切只读时若会话引擎（worker）还在，运行日志先写主行「只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。」（关闭时为「只读安全模式已关闭。」，不再带旧的「：写入控制已恢复」后缀），随后再写 worker 行「已切换到只读模式（链路保持不变）。」/「已退出只读模式（链路保持不变）。」；没有引擎（未连接/已断开全部/退出演示后）时只有主行。演示退出时现在会一并清掉模拟器引擎句柄。(u) 第 146 段：卡片趋势历史的**数据层**对齐 Python _trend_history/_append_trends/_trend_capacity（每台启用设备每次轮询回调追加一个 TrendPoint：在线记 mass_flow/setpoint/temperature，离线记缺口点；容量 = min(2400, max(600, 1800 s/轮询周期))，默认 200 ms 时 2400 点；内存看门狗 shed 时停采并裁剪到最新 600 点；重置缓冲/载入工作簿/退出演示/应用扫描结果清空历史）。**趋势图绘制（卡片上的曲线/坐标轴/虚设设定值线）尚未移植**，本段只落数据层：运行面可见变化仅「设置 → 运行」页及内存诊断里的 曲线点数 改按真实历史环统计（一次 poll_now 后为 每台启用设备 1 点）。(v) 第 147 段：卡片趋势图绘制（移植 Python FlowTrendChart 到列表卡右下角）——已连接并有多笔历史时列表卡右下显示真实流量趋势：左侧三档范围刻度（#AEB8C6）、底部基线、设备色实线实际流量+淡蓝渐变面积+最新点圆点、淡蓝虚线阶梯设定值；单笔在线样本显示「采集中…」、无历史「等待数据」、仅离线缺口「已断开」；悬停图表区域工具提示「实际流量实线 · 设定流量虚线 · 最近 60 秒」。原 Rust 列表卡右侧自造的「0.02/0.00/-0.02」静态刻度与水平线已移除。网格卡不显示趋势图（与 Python 一致）。真机验收可观察列表卡右下是否出现真实趋势曲线（数据随轮询累积，刚连接时先显示「采集中…」）。(w) 第 148 段：全局设置「安全」标签页改为可编辑——打开「全局设置 → 安全」现可修改并保存：写入失败时（全部关断（安全）↔保持当前设定，点击循环）、窗口崩溃/失联时（保证实际流量归零（关阀并归零）↔保持实际流量不变（不关阀、不设零），点击循环）、轮询间隔（整数 100–10000 ms）、设定值渐变时间（0–60 s）、回读容差（0–100；0 表示按量程 0.1% 自动），保存/应用后写回 config.json 并记 INFO「设置已保存；本次改动不影响连接，保持在线。」（不重连）；非法输入（如轮询间隔 50）点保存时对话框保持打开、页脚红字提示 + WARN「安全设置无效：…」，不写盘；Excel/显示/运行仍只读展示（点保存仍提示只读）。真机验收可打开安全页核对当前值、改一个非关键值再改回并观察日志与保存；注意保存会写 config.json（先记录哈希）。(x) 第 149 段：卡片/告警/筛选/读数颜色改用配置里的「量程容差」ui_gauge_tolerance_pct（默认 2.0，可 0.1–50）——此前 Rust 只有网格大表盘用该配置，列表/网格的流量偏差告警、tone/侧条/徽标、告警日志镜像、整定收敛、标题健康色、「需关注」筛选、列表读数颜色（完美=设备色/有偏差=淡设备色/告警=红）都按硬编码 2%。现在 config.json 里把 ui_gauge_tolerance_pct 改为例如 10 后，6–7% 的偏差显示为容差内「完美」蓝色、不产生「流量偏差」告警/WARN、「需关注」不收录；保持 2 时则显示淡色「有偏差」、settle 失败后日志 WARN「{设备}（气体） 流量偏差 x.x%（超出 ±2%）」、标题与卡片警示色。真机验收可只读观察当前 config 的 ui_gauge_tolerance_pct（默认 2）下卡片读数颜色与日志是否与设定的 ±2% 一致；若要试改容差，目前须改 config.json（「显示」页仍只读）并重启/重新载入，先记录 config 哈希与备份；改动会在 cfg 生效后立即影响卡片渲染。(y) 第 150 段：全局设置「显示」标签页改为可编辑，且保存的缩放配置接入启动——「全局设置 → 显示」现为「视图」卡片：实际/设定容差（0.1–50.0 %）、趋势时间窗口（整数 20–300 s）、界面缩放（自动（按桌面宽度）↔手动，点击循环）、缩放倍数（0.9–2.0；自动时灰色禁用不可编辑，切到手动后可输入）；保存/应用后写回 config.json 的 ui_gauge_tolerance_pct / ui_trend_window_s / ui_scale_mode / ui_scale 并记 INFO「设置已保存；本次改动不影响连接，保持在线。」（不重连）；容差与趋势窗口立即按新值生效（列表/网格读数颜色、告警、趋势窗口长度等）；若界面缩放模式或缩放倍数改变，保存后弹出模态「需要重启」框（标题「需要重启」、正文「界面缩放已修改，需要重启软件后生效。」、询问「现在重启，还是稍后手动重启？」、按钮「重启」左侧蓝色主按钮／「稍后」右侧普通按钮；Esc＝稍后；第 151 段起以模态框取代第 150 段的 INFO 行），当前窗口倍率不变；选「稍后」关闭提示框与设置页，下次手动启动时按配置解析（手动→保存倍率，自动→逻辑桌面宽度/1920 取最近 0.9/1.0/1.25/1.5/1.6）并应用；非法输入（如容差 0、趋势窗口 19、缩放 2.5）点保存时对话框保持打开、页脚红字提示 + WARN「显示设置无效：…」，不写盘。目前仅 Excel 与运行页仍只读展示。真机验收可打开显示页核对当前值；若要改缩放，保存后需手动关闭并重新启动程序观察新倍率（先记录 config 哈希与备份；第 151 段起 Rust 版也会弹「需要重启」框：点「重启」后程序正常退出并以同一命令行自动重新拉起、新进程按新倍率启动；点「稍后」或按 Esc 则继续以旧倍率运行）；建议先只改容差或趋势窗口核对即时生效，再试缩放改动并按需恢复原值。
(z) 第 151 段：补上「需要重启」模态询问框与自动重启（relaunch）——在「全局设置 → 显示」修改界面缩放模式或缩放倍数并点保存/应用后，弹出的不再是日志行，而是覆盖在仍打开的设置页上的模态框：标题「需要重启」，说明「界面缩放已修改，需要重启软件后生效。」「现在重启，还是稍后手动重启？」，按钮「重启」（蓝色主按钮）与「稍后」（普通按钮）；按 Esc 等同「稍后」；提示框打开时底层设置页不可点击。选「重启」：程序按正常退出流程关闭（结算统计、停守护进程、关窗），随后以同一可执行文件与同一命令行参数自动重新启动，新进程按刚保存的倍率显示（自动模式按桌面逻辑宽度取 0.9/1.0/1.25/1.5/1.6 中最接近者；手动按保存值）；选「稍后」：提示框与设置页关闭，当前会话保持旧倍率不变，下次手动重启后生效。真机验收可先记录 config 哈希并备份，在显示页把界面缩放切到手动、缩放倍数改为例如 1.25 后保存：应看到「需要重启」模态框（而非仅日志行）；先点「稍后」确认窗口倍率不变、可继续操作；再改一次并点「重启」，观察进程自动重新启动且窗口整体放大（若新进程未能启动，旧进程已退出，请手动重新打开程序——Rust 版目前仅在控制台打印重启失败原因）。注意：自动化测试只验证了提示框绘制、点击/键盘状态机、命令行参数保留与重启请求标志，真实的进程重新拉起与重启后新倍率的实际显示需在真桌面确认。
(aa) 第 152 段：全局设置「Excel」页可编辑——切到「Excel」标签后不再是只读键值列表，而是「数据文件」卡片（已打开时显示工作簿路径，否则「尚未打开 Excel 文件」，并提示要换文件请用主窗口工具栏的「打开 Excel」）与「列映射」表（每台配置了映射的设备一行：设备名着色只读、来源列下拉、表头文字只读居中、倍率、偏移、空值策略六个可核对/编辑的格子；表下提示「列值与设备单位不同时用倍率换算，例如 SCCM→SLPM 填 0.001。」）。可在表里核对或修改：点「来源列」在当前可用列间循环（未关联（不喂数据）↔ 工作簿各列 ↔ 已配置映射列），表头文字随之同步；倍率/偏移填数字（负偏移可输入），空值策略填 error/zero/hold。点保存/应用后写回 config.json 的 excel.mappings（不改端口/设备/安全设置，不重连），运行日志先重写卡片单位声明行（如「…: 表头单位 SCCM 与设备一致，无需换算。」）再写「设置已保存；本次改动不影响连接，保持在线。」；填了非法倍率/偏移或非法空值策略时对话框保持打开、页脚红字 + WARN「Excel 映射无效：…」不写盘。真机验收建议：先记录 config 哈希并备份；打开全局设置 → Excel 核对四台设备映射当前值（应见四台设备的列 H/I/J/K 与表头/倍率）；如只是核对，可直接点取消不作任何写入；若要试保存：把某台设备的倍率或空值策略改成一个安全值再点保存，观察日志出现单位声明行与保存行、config.json 的 mappings 对应字段变更、连接未受影响（状态保持原状）；随后改回原值保存。注意：未打开工作簿时保存会把表头文字写成「—」（与 Python 参考一致；真机通常已打开工作簿）；Rust 版保存时保留每行原有 unit（表头声明单位）与 enabled，不会像 Python 那样重置；「关联」复选框列未显示（Python 也隐藏且不参与保存）；来源列是点击循环而非弹出列表（多工作表时选项较多需多点几次）；行很多时超出可见区域的行暂不显示（当前 4 行可见）；表格数字格为左对齐纯文本；仅剩「运行」页仍为只读展示。
(bb) 第 153 段：瞬态尖峰闩锁（状态层，无需真机肉眼验收）——参考 Python 3138d28 的 device_card._transient_spike：某次轮询的流量读数相对「此前 6 个样本的中位数」跳变 ≥ max(6 %, 容差×2) 时闩锁 1.4 s（仅在线；离线缺口不计；负值回到非负为恢复、清零）。核查确认该布尔在 Python 中只写到一个没有任何样式/绘制消费者的 QLabel 动态属性上，所以 Rust 版与 Python 版一样不会因此出现读数变色或徽标；若真机 Python 版曾见「读数变红」，其来源是状态色调（error 红 / warn 琥珀）或负值红。真机验收无需为这一段专门操作；只需确认构建 6 启动/连接/既有显示无回归。
(cc) 第 154 段：窗口布局规则与首启窗口尺寸（真机首次启动请留意）——Python 的窗口几何由 Qt 自己保存为 base64 blob（cfg.ui_window_geometry / ui_splitter_state）；Rust 版不解析也不写入该 Qt 二进制，因此：①若 config.json 的 ui_window_geometry 为空（全新配置）：首次启动按参考规则开最小尺寸 1120×700（若屏幕可用区更小则按屏幕钳制），并在非「手动」选择的情况下把视图默认切到网格（只改内存不写盘；手动保存的列表视图保留）；②若 ui_window_geometry 非空（ustc-mw 上旧 Python 保存过几何，通常如此）：Rust 把它当作「有保存几何」，不触发默认切网格，以按主屏可用工作区钳制后的 1380×900 居中开窗——但不会真正恢复旧窗口位置/尺寸/分割比例，也不会在退出时写回这两个字段（所以每次启动都是同样居中尺寸）。分割条在第 156 段起可拖拽（见 (ee)）；从未拖过且不是从 `rust:<px>` 记录恢复时，右栏仍沿用 Rust 旧比例（网格 0.353／列表 0.449），此时切视图也不按 650/480 px 调整（拖过/恢复过显式宽度之后才调整，见 (ee)）；按面板宽/高度自动切视图（510/610 px 与两行网格高度、28 px 迟滞）只移植了规则函数与单元测试，运行时尚不触发。真机验收：首次启动构建 6 时核对窗口是否出现在屏幕中央、尺寸约 1380×900（若 config 无几何则约 1120×700）、是否未超出可用工作区、标题栏/最小化/关闭/任务栏是否正常；若旧配置模式为列表且非手动且无几何，应看到默认网格视图；先记录 config 哈希，退出后确认 ui_window_geometry / ui_splitter_state 未被改写（Rust 本段不写）。这是与前几个构建相比可见的启动外观变化（此前固定 1400×860 且不居中）。
(dd) 第 155 段：窗口几何持久化（Rust 自有编码 rust:WxH@X,Y）——退出时 rust 把最近一帧的窗口矩形（内框逻辑宽高 + 外框左上角，四舍五入整数）编码为 `rust:<w>x<h>@<x>,<y>` 写入 config.json 的 `ui_window_geometry`（仅真实档写盘；演示档只改内存、不写配置；`--ui-smoke`/dialog_only 快照不写）。保存发生在退出确认分支的 `close_stats_on_exit()` 之后、`shutdown_daemon_on_exit()` 之前（顺序同 Python `closeEvent` 6263–6271：先保存布局再停守护进程），失败静默不阻止关闭；`ui_splitter_state` 在第 155 段时未写；构建 6 还包含第 156 段，见 (ee)：真实档退出时该字段一并写入 `rust:<右栏像素宽>`（旧 Qt blob 被覆盖）。下次启动：`ui_window_geometry` 是 `rust:…` 记录 → 恢复该尺寸与位置并钳制进主屏可用工作区、不低于最小尺寸 1120×700（屏幕更小则按屏钳制）；若仍是旧 Python 的 base64 blob（或为空）→ 与 (cc) 相同（有 blob：视为有保存几何、不切默认 grid、以钳制后 1380×900 居中；为空：首启 1120×700 + 非手动列表默认切网格只改内存）。真机验收建议：①首次启动构建 6 记录窗口位置/尺寸与 config.json 哈希（尤其 `ui_window_geometry`、`ui_splitter_state`）；②关闭程序（正常退出）→ 再次读取 config.json：真实档的 `ui_window_geometry` 应变为 `rust:WxH@X,Y`（若原本就是该值则不变），`ui_splitter_state` 变为 `rust:<右栏像素宽>`（见 (ee)）；演示档退出后 config.json 不应变化；③再次启动：窗口应回到上次关闭时的位置和大小（±1 像素取整、如曾移出可用区/超出屏幕则被拉回/缩小）；④**只读档同样会写 `ui_window_geometry`**（Python `_persist_config` 只看 demo，不看 read_only）——若真机以只读档验收，退出后 config.json 的该字段变化属预期，先记哈希；⑤`rust:…` 与 Python 的 Qt base64 几何不互通：切回 Python 版会忽略它并按 Python 自己的逻辑开窗，不会被破坏；⑥与 (cc) 的变化：首次退出后再次启动不再是固定的 1380×900 居中，而是回到上次关闭时的矩形；若需恢复初始布局，删去 config.json 的 `ui_window_geometry` 值（置空）即可回到首启规则。局限：没有保存/恢复自绘标题栏的「最大化」状态，也没有 Qt 的 `_fit_to_work_area` 铺满可用区行为（仅钳制）；分割条状态见 (ee)（第 156 段起保存右栏像素宽，但右栏默认比例仍是旧 Rust 比例、未移植 52/48 自动平衡）。
(ee) 第 156 段：主窗口分割条可拖拽 + 右栏宽持久化——①鼠标移到主窗口两栏之间（左侧工况/日志栏与右侧设备栏之间 12 px 间隔的中央 6 px 手柄）时应看到淡蓝 `#DBEAFE` 高亮（同 Python QSS `QSplitter::handle:hover`），移开即恢复透明；②按住手柄左右拖动，右栏宽度跟随移动（右栏最小 480 px；总量足够时左栏保留至少 460 px；网格视图右栏最多 1180 px；列表视图除左栏下限外无 1180 上限）；松手后宽度保持（手设比例压过自动平衡）；③有显式右栏宽（拖过或从 `rust:<px>` 恢复）后点视图切换（列表↔网格）时右栏改为该视图的目标宽：列表 650 px、网格 480 px（受同样钳制）；若从未拖过也不是从 `rust:<px>` 恢复的，切换后右栏维持原来的固定比例（未接自动调整）——与 Python 不同（Python 一启动即由 `_balance_splitter` 置约 48%，且每次切换把右栏设为 650/480）；④退出（真实档）后 config.json 的 `ui_splitter_state` 变为 `rust:<右栏像素宽>`（即使没拖过，也保存最后一帧实际绘制的右栏宽；演示档只改内存不写盘；只读档同 Python 仍写）；⑤再次启动：`ui_splitter_state` 是 `rust:<px>` → 右栏按该像素宽恢复（每帧按 480/460/1180 规则钳制；若窗口尺寸变了会相应钳制）；若是旧 Python 的 base64 blob 或空 → 维持 Rust 旧比例默认（网格 0.353／列表 0.449，不会自动变成 52/48）；⑥把 `ui_splitter_state` 置空或写成非 `rust:<数字>` 可回到旧比例默认；⑦已知局限：没有 Python 的拖动中实时网格重排/表格冻结、没有 120 ms/140 ms 定时器、没有 QSplitter 的 52/48 `_balance_splitter`、没有基于面板宽/高度的自动切视图（510/610 px 与网格高度迟滞仍未接线）、没有光标形状变化；`rust:<px>` 与 Python 的 Qt splitter blob 不互通（各自忽略，互不破坏）。真机验收建议：先记录 config.json 哈希；在只读档（或 `--demo` 演示档，不写盘）把鼠标移到两栏之间看淡蓝高亮，按住手柄左右拖动看右栏跟手与 480/460/1180 限制，切一次视图（有显式宽后右栏应变为 650 或 480），再正常退出比较 `ui_splitter_state` 字段，重启看右栏宽是否恢复；最后可用「置空 ui_splitter_state」回到旧比例默认。
(ff) 第 157 段：全局设置「运行」页的保存/应用——运行页是只读的「运行状态」（内存/峰值/工作集/轮询周期/曲线点数/日志条数/内存状态/进度条/重置缓冲按钮），没有可编辑字段；但在该页点「保存」或「应用」现在与 Python 一样会保存全部页面：收集串口表、Excel 映射、安全、显示各页的当前编辑值（未打开过的页保持配置原值）→ 校验 → 写回 config.json（整份配置），校验失败时对话框保持打开、页脚红字（仅错误正文）+ 运行日志 WARN「设置校验失败：…」且不写盘；成功后清空各页草稿并关闭对话框（若界面缩放模式或倍数有变则先弹「需要重启」框，同 (bb)）；若串口/设备连接字段有变：已连接、已确认扫描或演示档 → 日志「设置已保存；串口/设备连接换过，正在按新配置自动重连。」并按新配置重连；否则「设置已保存；连接未改动，保持在线。」；其它情况「设置已保存；本次改动不影响连接，保持在线。」；已加载工作簿时保存会同步重载工作簿（同 Excel 页保存），卡片单位声明行会重写。真机验收：在只读档打开「全局设置 → 运行」核对页面仍是内存统计只读展示（无输入框）；先记 config.json 哈希；在「显示」页把容差改为某新值（如 5.0）但不点该页保存，切到「运行」页直接点「保存」→ 对话框关闭、config.json 的 ui_gauge_tolerance_pct 变为 5.0、运行日志有「设置已保存；…」INFO 行；再次打开设置→在「安全」页把轮询间隔改成 50 → 切回「运行」点「保存」→ 对话框保持打开、页脚红字、日志 WARN「设置校验失败：轮询间隔必须在 100–10000 ms 之间」、config.json 未变；注：「应用」在 Rust 与「保存」同样成功后关闭对话框（Python 的「已应用」短暂提示/保持打开未移植）；演示档保存也会写 config.json（同其它页保存现状，先备份）；只从「运行」页保存（没改任何页）仍会写盘一次并记通用保存行。
