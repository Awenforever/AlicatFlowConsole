# Python vs Rust CLI 双跑对照（2026-12-21）

> 读者：项目维护者 / 验收人。用途：P6 切换步骤 2（同配置、同模式的双跑对照）。对象：Python 参考版 @ `3138d28`（`python -m alicat_console`，refactor/compact-card-2026-12-01）与 Rust 版 @ 本轮修复（`rust/target/release/AlicatFlowConsole.exe`，分支 rust-rewrite/2026-12）。全部为只读/无硬件模式，未打开串口设备、未碰仪表。
> 证据：`docs/rust-verify/dual-run/`（6 个 JSON 原样保存；Python 的 port-report 输出原为 UTF-16LE（PowerShell 重定向），已转 UTF-8 保存，内容未改）。

## 方法

- 两版都用 `config.example.json`（Python 用参考仓库内的，Rust 用 worktree 内的，内容相同）与相同的工作目录/环境（`TEMP` 指向工作区内以避开本会话沙箱限制）。
- 命令：`--gas-catalogue --output <json>`；`--port-report --port-report-json --config config.example.json`；`--self-test --output <json>`。
- 以结构化 JSON 逐字段比对（忽略对象键顺序）；数字类型 int/float 视为相等若数值相等。

## 结果

| 模式 | 结论 | 差异 |
|---|---|---|
| `--gas-catalogue` | **逐字段一致**（8 个键：app / mode / source / count=127 / first[6] / last[3]） | 无（仅输出文件键顺序不同：Python 为插入序，Rust 为按字母序） |
| `--port-report --port-report-json` | **逐字段一致**（ports[0] 11 个字段含 error/verdict、present=[COM1,COM3,COM4]、likely_holders=[]） | 无（修复后，见下） |
| `--self-test` | 除 3 个环境性字段外**逐字段一致**（app、connect=“已连接 4/4 台设备。”、online=4、apply_ok=true、apply_message=“已应用 selftest · self-test · #1”、4 台 setpoints target/readback=100/100、shut_ok=true、shut_message=“全部归零完成。”、ok=true；excel 空、excel_conditions=0、excel_note 相同） | `config`（各自传入的配置路径）、`time`（运行时刻）、`apply_skew_ms`：Python 0.0 / Rust 0.0297 ms（模拟器逐台写入耗时的实测首尾差，亚毫秒级） |

## 双跑发现并修复的差异：`likely_holders` 把自己的进程列成端口占用者

- 现象：Rust `--port-report --port-report-json` 在 invictus 上输出 `likely_holders: ["AlicatFlowConsole.exe"]`，而 Python（同一时刻、同一命令）输出 `[]`；`docs/rust-ref/cli/port-report.json` 基线也是 `[]`。在 ustc-mw 上 Rust 同样把自己（gui 或 daemon）列入。
- 根因：`portinfo::running_apps()` 解析 `tasklist /FO CSV /NH` 第一列并按 `KNOWN_HOLDERS` 子串匹配（其中含 "AlicatFlowConsole"）。Python 从源码运行时进程名为 `python.exe`，不会命中；Rust 二进制本身就叫 `AlicatFlowConsole.exe`，必然命中自己。
- 修复（`alicat-core/src/portinfo.rs`）：新增 `parse_tasklist_csv_excluding(output, exclude_pid)`，读取第二列 PID 并跳过本进程 `std::process::id()`；`running_apps()` 改为排除自身。另一个 `AlicatFlowConsole.exe` 进程（如 I/O 守护进程、另一实例）仍会列出——它才是真正的潜在占用者。`engine.rs` 的连接告警“可能占用的程序”同源受益。
- 回归测试（`portinfo.rs` `tasklist_tests`，2 个）：`known_holders_are_listed_like_python`（与 Python 相同的 CSV 解析/子串规则，python.exe/notepad.exe 不入选）；`own_process_is_not_reported_as_a_port_holder`（自身 PID 跳过、其它 AlicatFlowConsole PID 保留、畸形行不 panic）。
- 修复后重跑：`likely_holders: []`，与 Python 输出逐字段一致。

## 未涉及

- 带真实硬件/串口的输出（仪表当前无应答，待办公室现场上电后再做真机只读对照）；任何写入/通气类对照。
- 冻结 Python exe（PyInstaller，进程名同为 AlicatFlowConsole.exe）下的 `likely_holders` 会包含自身，属 Python 侧行为；Rust 明确排除自身，与 `docs/rust-ref/cli` 基线一致。

## 部署复核（ustc-mw，2026-12-21 03:34）

- 把含本修复的构建（app sha256[0:16] `34c7286072411d61`，payload `81ea23f4ebd44cc8`）以 `setup.exe --silent --scope machine` 升级到 ustc-mw `C:\Program Files\Alicat Manifold Vision`（rc=0，steps 含 certificate，warnings=[]）。已安装 exe 单独跑 `--port-report --port-report-json`（默认 ProgramData 生产配置）：rc=0，`likely_holders=[GameViewer.exe, GameViewerHealthd.exe, GameViewerServer.exe, GameViewerService.exe]`（不再含 AlicatFlowConsole.exe；GameViewer 命中 KNOWN_HOLDERS 的 "viewer"，与 Python 同一规则），`ports=COM3:True,COM4:True`、`present=COM1,COM3,COM4`。staging 目录已删除，运行中 Alicat 进程 0。
