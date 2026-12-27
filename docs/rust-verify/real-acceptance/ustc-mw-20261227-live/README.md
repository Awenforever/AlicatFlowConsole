# ustc-mw 真实设备在线：构建 11 真机验收证据（2026-12-27 15:27–15:42）

- 用户 15:26 解锁并通电后：`--probe-hardware --samples 2` 15:27:34 返回 **ok=True online=2**（Unit A/He、Unit B/CH4）。旧 Python 参考 3138d28 未改；未执行任何真实 tare/归零。
- 受测程序：构建 11（exe 40,602,560 B sha256 `9d61587defea7950171771107017aefc6239f7f00d8d79972668e198953f7bba`），真实配置（非 demo）`--control-port 47531`；会话 1 任务 `dsh-alicat-u11cap` 启动：pid 94804，hwnd 13904666，初始 rect 270,66–1390,766；随后窗口 rect 39,32–1159,732、14,20–1134,720（均 1120×700，100% DPI）；fg=True、cursor_ok=True。
- 实时状态（控制口 `state` 15:37:15）：connected=true read_only=false；`scan_a` He COM3 online gas=He mass_flow=0.0 pressure=14.78–14.79 PSIA temperature=26.03→26.5 ℃ setpoint=0.0；`scan_b` CH4 COM4 online mass_flow=0.0 pressure=14.8 PSIA temperature=26.26→26.6 ℃ setpoint=0.0。**界面压力 101.9 / 102.0 kPa = 实时 PSIA × 6.894757**（14.78→101.90；14.80→102.04；早先 102.7/102.9 对应更早的 14.89/14.93 PSIA，随室温/传感器变化）。

| 文件 | 内容 |
|---|---|
| `01-build11-live-grid-1120x700.png` | 启动后首拍（15:29:5x）：2/2 在线；He Unit A 0.000 slpm、CH4 Unit B 0.000 sccm；压力 102.0/102.0 kPa；日志含 15:29:54 设备连接 He/CH4 在线、15:29:55 上次未正常退出重新接管告警、15:29:56 CH4 管径未配置提示与流量偏差错误；桌面猫遮住 CH4 压力一小块。 |
| `02-build11-live-grid-clean-1120x700.png` | 移开鼠标后拍：无遮挡网格——He 火焰? 水滴（diluent）蓝轨/蓝弧、0.000 slpm、25.7 ℃/101.9 kPa；CH4 水滴? 绿色火焰（fuel）绿轨、0.000 sccm、25.9 ℃/102.0 kPa；迷你表指针在低位。 |
| `03-build11-live-list-1120x700.png` + `06-build11-live-list-cards-crop.png` | 混合点击视图翻转 (1074,118) → **实时列表视图**：He 行 实际 0.000 slpm / 设定 0.000 slpm，红温度计 25.7 ℃、紫压力 101.9 kPa、蓝风线 —、平趋势 0.00；CH4 行 **告警**（红轨、红胶囊、设定 0.00 红色）实际 **−0.02 sccm**、红告警条全文「流量偏差 2000000000.0%（超出 ±2%）」、绿趋势 ±0.03 振荡、温度 25.9 ℃、压力 102.0 kPa。 |
| `04-build11-live-grid-alarm-1120x700.png` | 再点 (1074,118) 回网格 → **实时网格告警态**：CH4 红轨+告警胶囊+红色读数 0.020 sccm（红弧）、告警行截断「流量偏差 200…」、压力 102.0 kPa、温度 26.2 ℃；He 正常 0.000 slpm/102.0 kPa/26.0 ℃；日志 全部 37·告警 1·错误 27。 |
| `05-build11-live-grid-aftergas-restored-1120x700.png` | 气体改回 CH4 后拍摄（15:40:xx）：He 0.000 slpm 26.5 ℃/102.0 kPa；CH4 标题恢复 CH4/Unit B/设定 0.00 sccm/0.000 sccm 26.6 ℃/102.0 kPa；日志区显示告警解除/错误交替；合计 61 条（信息33/告警1/错误27 当时）。 |

## 控制口实测（127.0.0.1:47531）
- `state` → ok=true connected=true read_only=false（上方实时值）。
- 授权的 Unit B 气体往返：`{"cmd":"gas","device":"scan_b","gas":"N2"}` → `{"ok":true,"note":"queued; watch the log for the read-back result"}`；4 s 后 state `scan_b gas=N2`；`{"cmd":"gas","device":"scan_b","gas":"CH4"}` → ok=true；4 s 后 state `scan_b gas=CH4`（恢复原气体）。配置哈希：gas 前 c0477e88… == gas 后 c0477e88…（字节不变）。
- 拒绝/WARN 路径（均未写硬件）：`set scan_b 50` → `{"error":"50.0 above limit 0.0","ok":false}`；`set scan_b -1` → `value must be >= 0`；`zero no_such_device` → `unknown device 'no_such_device'`；`set ch4_main 100` → `100.0 is more than 10% of full scale; this port only does small steps`；`set ch4_main 10` 被端口校验接受排队（ok=true value=10 auto_zero_in_s=30）但引擎对未启用设备拒绝（`manual_setpoint`:「设备 ch4_main 未启用。」），无硬件写入（仅 scan_a/scan_b 在线且有快照）。

## 观察（与 Python 基线公式一致，非 Rust 缺陷）
- CH4 告警交替：`view_state.deviation_pct`（Python 3138d28 52–57 行）在 setpoint≈0 时用 `|mass_flow| / max(device.full_scale, 1e-9) * 100`；wmw 配置里扫描创建的 `scan_a/scan_b` 尚未确认满量程（full_scale=0、max_setpoint=0），零点附近正常噪声（±0.02–0.03 sccm，趋势可见）便得到 2e9% 偏差 → 频繁告警/解除交替（日志 27 条错误）。Rust 同公式。消除办法是给两台在设备设置里确认满量程/单位（会改写配置，本轮未动）。
- 表盘弧：FlowGauge 用观测窗口（observation_window）把读数映射到 0..1；当 setpoint/actual 均 0 且满量程未确认时窗口以 0 为中心，读数落在窗中心 → 弧显示约半格（Rust 与 Python FlowGauge 同一窗口语义），迷你表仍按满量程在低位。

## 清理与配置
- 停止 pid 94804；删除任务 `dsh-alicat-u11cap/u11tog/u11back/u11shot`；删 `C:\Users\wmw\AppData\Local\Temp\alicat-gui-now`（14 项）；复查无进程、无 `dsh-alicat*` 任务、目录不存在；`tare-history.json` **不存在**（未做任何 tare）；`session.running` 存在（强制结束遗留，启动前就存在）。
- 配置：应用在视图切换时由自身 save_config 写盘（ui_view_mode_manual true + 运行窗口几何），使 config 从 5976 B `f1787d3a…` 变为 5975 B `c0477e88…`（mtime 15:36:53）；气体往返后字节仍 c0477e88…。停止后已把 `ui_view_mode_manual` 恢复 false 并恢复 mtime：当前 **5976 B / mtime 2026-12-21 02:05:53 / sha256 c56542a4c768e1e5d1d086b1d3b4995c293a6c4587c4a303f55aa8dbc87802eb**。与原始 `f1787d3a…` 不完全同字节（差在应用保存的窗口几何等 UI 偏好字段；设备/气体/安全/Excel 映射等用户数据未丢，scan_b gas 已恢复 CH4）。未能找回原始字节备份。


## 追加：实时诊断对话框与 GUI「链路自检」点击（15:52–15:54，同一构建 11 第二次启动 pid 80192）

- 再启构建 11 真实配置（pid 80192，hwnd 22816802，rect 270,66–1390,766，1120×700）→ 混合点击顶栏「诊断」client(522,58) 打开诊断对话框（`07-build11-live-diagnostics-dialog-1120x700.png`）：标题「更新于 15:52:58 · 已连接 2 台设备」；右上「一键修复」(灰) / **「链路自检」** / 「零点校验」(灰)；指标卡 **2/2 在线设备 · 2 错误·1 警告（需要关注）· 34 ms 平均延迟 · 3 系统串口**；问题页：错误「He A · COM3 没有满量程」「CH4 B · COM4 没有满量程」（满量程是百分比和安全上限的依据，请先在设备设置里填写。各带[打开设备设置]）、警告「2 台设备没有选择来源列」（He A·COM3、CH4 B·COM4 还没有选择来源列，应用时会跳过它们。[打开全局设置]）、提示「还没有加载 Excel 工况表」；底部 复制报告/导出报告…/打开日志目录/关闭。与 §13.37 观察一致：诊断明确指出两台扫描设备缺满量程。
- 混合点击「链路自检」client(971,73)，等待 6 s 后截图（`08-build11-live-diagnostics-linkcheck-1120x700.png`，更新于 15:53:56，平均延迟 40 ms）——**自检结果面板实时出现**：
  - `bus1 (COM3)`：适配器 Prolific USB-to-Serial Comm Port (COM3) · VID_067B PID_2303 · 6；**结论：复用当前连接 · 链路正常**；被动监听 0 字节；Unit A: 48 字节, 32.3 ms，帧 `41 20 2B 30 31 34 2E 37 38 20 2B 30 32 37 2E 30 37 20 46 30 20 30 30 20 2B 30 30 2E 30 30 20 2B 30 30 20 2B 30 30.30 20 2B 30 30 2E 30 30 20 2B 30 30 20 2B 30 30 20 45 48 0…`（A + 01.78 +027.07 F0 00 +00.00 +00 +30.30 +00.00 +00 +00 EH0…）；Unit B: 0 字节，无应答（Unit B 在 COM4，COM3 上自然无应答）。
  - `port2 (COM4)`：适配器 USB Serial Port (COM4) · VID_0403 PID_6001 · ABBCDSQPA；**结论：复用当前连接 · 链路正常**。
  - → 设备在线窗口的 **GUI 链路自检点击**项 PASS（真实点击、真实串口监听/复用结论、真实 Unit A 帧）。

## 追加：实时诊断其余四个页签（16:09–16:12，第三次启动 pid 101152 + 自动拉起的 alicatd pid 101984）

- 再启构建 11（pid 101152，hwnd 24717242，rect 270,66–1390,766，1120×700；因 config `io_daemon=true` 按设计后台启动 `--daemon --daemon-port 8766`（RPC 端口 = io_daemon_port 8767 − 1））。打开诊断后依次混合点击页签并截图：
- `09-build11-live-diag-tab-devices-1120x700.png`（设备页，16:09:30）：表格列 设备/Unit/在线/气体/设定/实际/偏差 %/延迟/状态·错误；**He A · COM3 | A | 在线 | He | 0.000 | 0.000 | 0.00 | 33 | —**；**CH4 B · COM4 | B | 在线 | CH4 | 0.000 | 0.020 | 200000…（列宽截断 2e9）| 50 | —**；顶部 2 错误·1 警告、41 ms 平均延迟、3 系统串口。
- `10-build11-live-diag-tab-ports-1120x700.png`（串口页，16:09:32）：COM1 未使用；**COM3 Prolific USB-to-Serial Comm Port (COM3) 067B:2303 序列号 6 用途 bus1**；**COM4 USB Serial Port (COM4) 0403:6001 序列号 ABBCDSQPA 用途 port2**；「共 3 个系统串口。」平均延迟 36 ms。
- `11-build11-live-diag-tab-rawframes-1120x700.png`（通信原帧页，16:09:33）：显示本次会话 `raw_serial.log` 路径与「尚未产生通信原帧。」。**经核对与 Python 基线在 io_daemon 模式行为一致**：Python 3138d28 `worker.py:136-144` 虽然先构造带 `raw_logger=self.session.raw` 的 bus，但 `io_daemon` 为真时改用 `DaemonEngine`，该 bus 被丢弃，raw logger 永不收到帧；Rust 中 raw logger 仅绑定直连引擎（`state.rs connect_real` 的 direct 分支），守护进程模式下同样为空。直连模式 raw_serial.log 由 `bus.rs`/`transport.rs` sink → `raw_queue` → UI `drain_raw_frames` 落盘（快照测试覆盖）。非缺陷。
- `12-build11-live-diag-tab-config-1120x700.png`（配置页，16:09:36）：只读 JSON 文本，首部 `schema_version: 1`、`profile_name: default`、`ports[0] bus1 COM3 baud 19200 timeout_ms 450 retries 2 protocol ascii` 等；与 config.json 一致。
- 附：运行中通过 `Get-ChildItem` 读打开中的 CSV 大小因 Windows 目录元数据缓存显示 0；改用 `FileStream` 直接读长度得 events.csv 3357 B、measurements.csv 172215 B、ui.log 2704 B、apply_log.csv 156 B、condition_summary.csv 116 B、**raw_serial.log 0 B**——即会话日志（测量/事件/UI/应用/摘要）在 daemon 模式下均正常实时写入，仅 raw_serial.log 为空（上述同 Python）。
- 于 16:16 停止 GUI 与 alicatd、删任务 dsh-alicat-u13tabs、删临时目录 alicat-gui-now（含 4 张 tab 图 + 脚本/日志）；config 仍 c56542a4… 5976 B mtime 2026-12-21 02:05:53；tare-history 不存在。
