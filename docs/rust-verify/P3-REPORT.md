# Rust 重写 · P3 报告（守护进程 daemon / daemon_boot / daemon_client）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `588368b`（P2 收口）→ 本次提交见 git log
> 说明：RPC 帧格式由 Python pickle 改为「4 字节大端长度 + UTF-8 JSON」，daemon 与客户端同为 Rust 版本，不混跑（按方案 `4.2）。

## 交付

| 模块 | 行数 | 对应 Python | 内容 |
|---|---|---|---|
| alicat-core/src/daemon.rs | ~620 | daemon.py (481 行) | IoDaemon：控制端口（JSON 行协议 hello/ping/state/zero_all/hold_all/set/stop）、RPC 端口（长度前缀 JSON，ALLOWED 19 个方法：connect/disconnect/reconnect/poll_all/snapshot_list/snapshots/connected/read_only/apply_condition/manual_setpoint/shut_all/change_gas/change_units/tare_device/scan/set_read_only/last_write_note/stream/tail + shutdown 生命周期）、poll loop（可配间隔，缓存 last_state 与 StreamBuffer）、client 监视（连接集合 rpc_conns + 控制连接，client_timeout_s 静默或断开触发 safe_stop）、safe_stop（read_only 跳过 / keep 不动设备 / zero 逐台 shut+hold）、resume、重复 hello/ping、poll 与 RPC 互斥（rpc_busy）、main_loop（--daemon 入口，--demo 用 SimulatorBus） |
| alicat-core/src/daemon_boot.rs | ~200 | daemon_boot.py (178 行) | daemon_reachable、daemon_reachable_cached（后台刷新缓存）、daemon_command（当前 exe --daemon --daemon-port port-1 [--config]）、rpc_call（JSON 帧）、ensure_daemon（DETACHED_PROCESS\|CREATE_NEW_PROCESS_GROUP\|CREATE_NO_WINDOW 子进程 + 轮询就绪）、stop_daemon（shutdown RPC + 等退出）、config_fingerprint（ports+devices 的 sha256）、restart_daemon |
| alicat-core/src/daemon_client.rs | ~250 | daemon_client.py (146 行) | DaemonEngine：持久连接（每调用设超时）、call 错误转为 CoreError::Transport、connect（240 s 长超时）、disconnect、reconnect、poll_all/snapshot_list（缓存）、apply_condition、manual_setpoint、shut_all、change_gas、change_units、tare_device、scan、set_read_only、tail（StreamBuffer 样本）、stream_info、ping（短超时）、close |
| alicat-app/src/main.rs | — | app.py | `--daemon` 由占位改为真实 daemon::main_loop（--demo/--read-only/--config/--daemon-port 传递） |

配套：FlowBus trait 加 Send 约束；Engine::LogCallback 加 Send；ScanRow/Sample 加 Serialize。

## 验证

- `cargo test --workspace` → **rc=0，100 passed**：新增 **daemon_tests 11**（达 100）；cli_tests 11（原 daemon 桩测试替换为真实进程测试）
- daemon_tests 11 覆盖：
  1. hello_and_state_come_back（控制端口 hello{port,devices}、state 4 设备、safe_stopped=false）
  2. silent_client_triggers_the_safe_stop（client_timeout 0.3：所有模拟设备 setpoint=0 + hold_closed=true，events 含 safe stop）
  3. zero_all_command_and_set_while_safe_stopped（zero_all→ack+safe_stopped；set 被拒 "safe stop active; resume first"；ping 恢复后 set ack）
  4. keep_policy_leaves_the_devices_untouched（设备 setpoint 保持 10.0、未 hold、未置 safe_stopped、events 含 policy keep）
  5. zero_policy_shuts_and_holds（setpoint 5.0 → 全归零 + 全部 hold）
  6. read_only_daemon_never_writes（events 含 "safe stop skipped in read-only mode"，无设备被 hold）
  7. rpc_client_connect_set_shut_and_disconnect_policy（DaemonEngine connect=已连接 4/4、poll_all 4 台在线、manual_setpoint 12.34567→12.3457 回读、tail 样本含 setpoint、stream_info devices、set_read_only(true) 手动写被拒、shut_all 成功、断开后 client disconnected safe_stop）
  8. liveness_probe_does_not_look_like_a_lost_client（RPC 端口 TCP connect+close 后继续 poll 0.6 s：不误触发 safe_stop；真断开后才触发）
  9. shutdown_rpc_stops_the_daemon（daemon_boot::stop_daemon 经 shutdown RPC：日志“安全归零并退出”，events 含 shutdown by client）
  10. daemon_boot_helpers（fingerprint 64 hex 且改 gas 变化；daemon_command 参数 ["--daemon","--daemon-port","8766","--config","…"]；daemon_reachable 监听端口 true；ensure_daemon 对可达守护不启动子进程）
  11. slow_poll_does_not_stall_rpc（connect 后 ping(0.6) true）
- cli_tests 新增 daemon_cli_starts_answers_rpc_and_shuts_down：以 `--daemon --demo --daemon-port <free> --config config.example.json` 启动真实进程 → 读首行 "alicatd listening on 127.0.0.1:<port> (rpc <rpc>)" → rpc_call connect 返回 connected=true/“已连接 4/4 台设备。” → shutdown 后子进程退出码 0

## 与 Python 的已知差异

1. RPC 帧体是 JSON（Python 为 pickle）；客户端/服务端均为 Rust 版，不混跑。返回值结构与 Python 尽量一致（snapshot 用 JSON 数组；snapshots 为 id→DeviceSnapshot 映射；manual_setpoint/change_gas/change_units/tare_device 返回 [bool,msg] 二元组；scan 返回 ScanRow 数组）。
2. `stream` RPC 返回 `{window_s,max_per_device,devices}` 摘要（Python 的 pickle 无法序列化 StreamBuffer 对象）；取样本用 `tail`（Python 客户端同样走 tail）。
3. `last_write_note` 方法保留返回空串（Python Engine 无该属性，实际走 AttributeError；Rust 版本不对应失败以免破坏白名单契约）。
4. read_only 的 daemon 同时给 bus 设置只读锁（比 Python 更严格：JSON `set` 在只读守护下也会被 bus 拒绝，不会写入设备）。
5. DaemonEngine.ping 在前端未 connect 前返回 false（与 Python 相同——daemon 的 engine.connected 初始 false）。
6. `--daemon-port` 在 daemon 入口表示主端口（与 Python daemon main 的 `--port` 语义一致，由 daemon_boot 传 port-1）；`app.py` 侧同名参数的转译由 Rust 入口直接处理。
7. 线程模型：Rust 用 nonblocking accept 的 20 ms 轮询 + 条件/标志位退出（Python 用阻塞 accept + daemon 线程）；客户端集合改用 `BTreeMap<u64, TcpStream>` 加连接 id，健康探测同样不覆盖真实客户端的连接计数。
8. 窗口侧 `_prepare_daemon_for_connect`（配置指纹变化→先落盘→restart_daemon→失败回退直连）依赖 UI 状态，在 P4 接入；core 的 `config_fingerprint`/`restart_daemon` 已就绪。

## 下一步（P4）

UI 复刻（egui/eframe）：主题/字体/图标 → 无边框标题栏与主窗口骨架 → 卡片/趋势/工况表/日志/状态栏 → 全部对话框 → 并排截图比对；在窗口层接线 daemon 指纹重启与直连回退、SessionLogger/ExperimentStats、Excel 加载等。
