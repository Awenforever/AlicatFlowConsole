# ustc-mw build 6 无窗口真机验证证据（2026-12-26）

读者：接手 Alicat Manifold Vision Rust 重写的 agent / 操作者。本文只列文件；结论与命令见 `../ustc-mw-20261223/REPORT.md` §13。

构建 6：源码 HEAD `ea1455e`（rust-rewrite/2026-12，R219 后），app exe sha256 `8b11c796befbcdeb4dcf553c6556d29ab4da511c52aacde9c8e42e490d657153`（40,587,808 B，Authenticode Valid，DigiCert 时间戳），2026-12-26 15:28:43 静默安装到 ustc-mw（config.json 未变 `f1787d3a535c30d5…`，5976 B）。

| 文件 | 来源（build 6，ustc-mw，SSH，无窗口无桌面焦点） |
|---|---|
| `probe-warm.json` | 16:14:47 温机复测（见 REPORT §13.6）：`--probe-hardware --samples 10` rc=0，ok=true，online 2/2，无 warnings；scan_a unit_label=SLPM（keys 9）、scan_b unit_label=SCCM（keys 10） |
| `probe-hardware.json` | `AlicatFlowConsole.exe --probe-hardware --samples 10 --interval-ms 250 --output …`（15:41:06，rc=0，ok=true，online 2/2，read_only=true，5.52 s） |
| `link-check-live.json` | `AlicatFlowConsole.exe --link-check-live --output …`（rc=0，ok=true，units A/B） |
| `scan.json` | `AlicatFlowConsole.exe --scan --output …`（rc=0，found 3：COM3 A/He、COM3 E/Air、COM4 B/CH4） |
| `port-report.json` | `AlicatFlowConsole.exe --port-report --port-report-json`（rc=0；COM1/COM3/COM4 present；COM3 Prolific serial 6、COM4 FTDI ABBCDSQPA 均 open_ok=true） |
| `daemon-rpc-result.txt` | 无窗口守护进程 `AlicatFlowConsole.exe --daemon --daemon-port 47310 --config C:\ProgramData\AlicatFlowConsole\config.json`（Start-Process -WindowStyle Hidden，MainWindowHandle=False）的 RPC（127.0.0.1:47311，4 字节大端长度 + JSON）结果：connect → 2/2；snapshots（scan_a He/SLPM、scan_b CH4/SCCM）；link_check 复用活动串口 reused=true 且 ok=true；临时账本 tare-history.json 存在时 `tare_device ["scan_b",true,600.0]` 返回 `[false,"CH4 B · COM4: 距上次调零不足 600 秒，请等待 600 秒（保护 EEPROM）。"]`；账本 SHA 前后不变；临时账本已删；config SHA 未变；shutdown 后无进程 |
| `daemon-stdout.txt` / `daemon-stderr.txt` | 守护进程标准输出（`alicatd listening on 127.0.0.1:47310 (rpc 47311)`）/ 标准错误（空） |

说明：2026-12-26 15:29–15:33 设备尚未真正上电时的首次探测（端口可打开但 A/B 均超时、scan found=[]）不留作验收证据，只记入 REPORT §13 的时间线；用户 15:40 确认仪表刚刚通电后重跑全部通过。
