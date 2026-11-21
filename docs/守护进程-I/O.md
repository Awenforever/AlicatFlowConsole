# 守护进程（alicatd）：为什么拆、怎么用

> 读者：开发者 / 需要判断"为什么界面崩了设备还能安全"的操作员。

## 为什么

GUI 无法保证自己不卡：一次阻塞对话框、一次 Excel 解析、一次系统卡顿，都会让轮询停住。
轮询一停，设定值就停在原地——这是实验事故。串口必须由独立进程持有。

## 已完成（P1 / P2 / P3 的非界面部分）

| 能力 | 状态 |
|---|---|
| 独立进程持有串口、200 ms 轮询 | ✅ `alicat_console/daemon.py` |
| 界面侧代理（同名接口，零改动接入） | ✅ `daemon_client.DaemonEngine`，由 `cfg.io_daemon` 切换 |
| 界面静默 ≥3 s → 安全停机 | ✅ 归零 + 关阀（`crash_policy=zero`）；`hold` 只关阀不归零 |
| 安全停机期间拒绝写命令 | ✅ |
| 界面重连 → 接管 | ✅ hello 即 resume |
| 只读 daemon | ✅ 永不写 |
| 崩溃取证 | ✅ `crash.log`（faulthandler + excepthook） |
| 冻结/死亡自动重启 | ✅ `tools/supervisor`，计划任务每分钟 |
| 方言自动识别（不按 Unit ID 硬编码） | ✅ 只读探针：应答 `VE` → 明文；拒绝/静默 → 刻度 |
| EEPROM 写预算 | ✅ 每台每会话 2 次，超出拒绝并记录 |
| 设备能力档案 | ✅ `device_profile.build_profile`（来自 `??D*` / `??M*`） |
| 写命令分级 | ✅ safe / config / danger（`device_profile.WRITE_TIERS`） |
| 高速采样缓冲 | ✅ `stream_buffer.StreamBuffer`，daemon 提供 `tail(device, seconds)` |
| 轮询间隔可调 | ✅ `--poll-ms`（硬件上限约 5–8 Hz，更高需 streaming） |

## 协议

RPC 通道（端口+1）：长度前缀 + pickle，允许的方法白名单在 `IoDaemon.ALLOWED`。
简单通道（`--port`）：一行一个 JSON，用于状态与安全命令。

## 尚未做（需要界面改动，等确认）

1. 状态栏/卡片显示 daemon 状态（已接管 / 安全停机 / 已恢复）；
2. 崩溃策略选择器（zero / hold）的设置项；
3. 实时曲线（用 `tail` 的数据）；
4. 默认开启 `io_daemon`（需要启动器同时拉起 daemon）。

## 资源占用

一个 socket 线程 + 一个轮询线程 + 每设备一个受时限的 deque（默认 60 s、上限 2 万点）；
无 GUI 依赖，可单独后台运行。
