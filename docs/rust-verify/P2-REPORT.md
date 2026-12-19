# Rust 重写 · P2 报告（第一部分：引擎 / 模拟器 / 小模块 / 只读探测 CLI）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `8d80071`（P1）→ 本次提交见 git log
> 说明：本报告含 P2a（引擎/模拟器/小模块）与 P2b（Excel/Session/LinkWatchdog/ExperimentStats）；P2 仍剩 linkcheck/stream-probe/bench CLI 模式，见文末“剩余”。

## 本次交付

`rust/crates/alicat-core/src/` 新增：

| 模块 | 行数 | 对应 Python | 说明 |
|---|---|---|---|
| engine.rs | ~900 | engine.py (1,093 行) | Engine 全量移植：connect/disconnect、read_info（VE/LV/LS + ??D*/??M* 身份与表压单位回退）、poll_one（噪声帧重试/离线快照/安全补 0）、表压零点 8s/60 点窗口、重试退避（0.5→5s）、自动方言、preflight 全规则、apply_condition（取消 HOLD/精度舍入/可选斜坡/写后回读校验/失败 fail-safe/安全锁）、shut_all（S0+HC 兜底/部分成功）、manual_setpoint、change_gas（零设定值门 + EEPROM 预算）、change_units（只读换算，设备不写）、tare_device（离线/间隔 600s/未归零/流量未停/确认门/EEPROM 预算）、scan、summary |
| simulator.rs | ~420 | simulator.py (281 行) | FakeDevice（指数响应 0.30s、测量噪声、异常注入持续/尖峰、S/&$ 命令集、HLD、LS/LV/VE/??D*/??M*、FPS）+ SimulatorBus（实现 FlowBus；只读拒绝；read_data_table/read_manufacturer） |
| bus.rs（追加） | +50 | — | FlowBus trait（引擎面向的总线接口）与 AlicatBus 的 trait 实现；as_any_mut 下转型 |
| stream_buffer.rs | ~110 | stream_buffer.py | Sample/StreamBuffer：时间窗裁剪、maxlen、tail(seconds)、devices、clear；4 个单测 |
| dwell.rs | ~230 | dwell.py | find_dwell_column、parse_dwell_seconds（数字/“30s”/“30 秒”/“1:30”/“1:01:01”）、DeviceWindow/SummaryRecorder（均值/极差/标准差/偏差%/样本数）；4 个单测 |
| supply.rs | ~150 | supply.py | SupplyMonitor（沉降 4s、持续 3s、0.82/0.68/0.15 阈值、0.35 critical、压力峰值归因、恢复清除）；3 个单测 |

`rust/crates/alicat-app/src/main.rs` 新增：
- `--self-test`：SimulatorBus + Engine 端到端（connect → 合成工况 apply → shut_all），输出 JSON 并写 `--output`（默认 app_data_dir/logs/selftest.json）；无 Excel 时 `excel_conditions=0` + 原说明文字。
- `--probe-hardware`：只读 Engine + AlicatBus（`read_only=true`）；采样 rounds、延迟 min/avg/max/p95、distinct_frames、last、读表摘要（data_table_keys/mass_unit/pressure_unit/table_rows_head）、log 回放；写 `--output`（默认 app_data_dir/logs/hardware-probe.json）。额外支持 `--demo` 走模拟器以便无硬件自测（Python 原版无此参数，属新增加持）。
- `--excel` 在 self-test 中仅记录路径；Excel 加载器在 P2b 接入。

## 验证

- `cargo test --workspace` → **rc=0，70 passed**：
  - cli_tests 7（新增 self_test_runs_the_simulator_end_to_end、probe_hardware_demo_is_read_only_and_reports_all_devices）
  - alicat-core lib 12（版本 1 + stream_buffer 4 + dwell 4 + supply 3）
  - config_tests 9、discovery_tests 11、protocol_tests 17、engine_tests 14（新增）
  - engine_tests 14 覆盖：apply+shut、越界单点整批拒写（无写入、设定不变）、空/禁用目标不报成功、离线阻止+重试退避恢复、失败触发 shut_all+safe_latch、超量程/气体不符阻止、只读阻止 apply/shut 且模拟器设定不动、manual_setpoint 舍入/负值/超限/安全锁、change_gas（非零设定阻止/模拟器拒写/EEPROM 预算）、change_units 不写设备/只读拒绝、tare 守卫、preflight 单位不一致、reconnect 保安全锁+summary、SupplyMonitor 迁移序列（Python 原序列）
- **真命令核对**：`AlicatFlowConsole.exe --self-test --config config.example.json --output …` rc=0；与 Python 参考版（同一 config）逐字段对比：
  - 键集合完全一致（15 键：app/apply_message/apply_ok/apply_skew_ms/config/connect/excel/excel_conditions/excel_note/ok/online/setpoints/shut_message/shut_ok/time）
  - connect `"已连接 4/4 台设备。"`、online 4、apply_message `"已应用 selftest · self-test · #1"`、shut_message `"全部归零完成。"`、ok true 全部相同；setpoints 顺序与值相同（ch4_main, c2h4_500, n2_250, ch4_coflow，target=readback=100.0）
- `--probe-hardware --demo --samples 2` 在单测中验证 ok=true、4 台全在线、mass_unit=SCCM、log 含“已连接 4/4”；**未在真机/串口运行**（只读探测也遵守当窗授权；P1/P0 约定）

## 与 Python 的已知差异

1. Engine 是 `Box<dyn FlowBus>` + 具体类型，不依赖 Python 动态属性；测试通过 `simulator_mut()` 下转型调整模拟器状态（对应 Python 直接改 `bus.devices[id].online`）。
2. `Engine::tare_device` 里 Python 抛出的 RuntimeError（EEPROM 预算）在本实现为 `CoreError::Transport` 文本同一中文消息。
3. `change_gas` 的 EEPROM 计数在 Rust 与 Python 相同：每次尝试先计数再调用 bus；SimulatorBus 拒写气体仍会消耗计数。
4. `summary()` 返回 JSON 结构而非 Python dict，字段名相同。
5. `--probe-hardware` 的 `--demo` 为 Rust 新增参数（便于无硬件自测），默认行为（不传 --demo）与 Python 一致。
6. probe-hardware 的 latency 四舍五入用 Rust round（Python round 银行家舍入可能偶有 0.1ms 差，未做逐数字断言）。

## 剩余 P2（下一步，P2b）

- excel_loader（`实验工况表.xlsx` / flat 布局 / `_parse_number` / dwell 列挂接）→ calamine/umya-spreadsheet 选型 spike
- session.rs（events/measurements/raw/ui/apply_log/session.json/condition_summary CSV，轮转）与 experiment_stats/memory 摘要
- linkcheck/linkwatch/stream_probe 与 `--setpoint-check`/`--residual-check`/`--stream-probe`/`--link-watch`/`--link-check`
- `--self-test --excel …` 的 excel_conditions/excel_errors 接入

---

## 第二部分（P2b）：Excel 读取、会话日志、链路看门狗、实验计时

### 新增模块

| 模块 | 行数 | 对应 Python | 说明 |
|---|---|---|---|
| excel.rs | ~640 | excel_loader.py (502 行) | calamine 0.40 读单元格 + 自解析 xlsx zip 的 mergeCell 区域实现合并单元格填充；列字母互转、`_parse_number` 校验（千分位/无效值区分）、detect_header_row、generic auto 读取（每表头行探测）、flat 参数、_declared_to_device、负值/上限校验、dwell 列挂接、retarget_conditions、_signature(sha2)；load_workbook_data 错误路径 |
| session.rs | ~350 | session.py (226 行) | SessionLogger：events.csv/measurements.csv/apply_log.csv/condition_summary.csv（UTF-8 BOM + CRLF CSV）、raw_serial.log、ui.log、session.json；按字节阈值轮转（measurements 100MB / raw 50MB / events 20MB，保留最近 3 代）；2 个单测 |
| linkwatch.rs | ~120 | linkwatch.py | LinkWatchdog：静默阈值告警一次 + 恢复一次（含中断秒数）；可注入时钟；1 个单测 |
| experiment_stats.rs | ~230 | experiment_stats.py (153 行) | format_duration、ExperimentStats（open 切换 workbook 重置 / 同 workbook 恢复累计、record_apply/record_shut/settle_idle/close/current_total/average/summary、崩溃后按最后活动结算）；3 个单测 |

依赖新增：calamine 0.40、zip 9（deflate only，仅用于读 xlsx 内 XML）、sha2 0.11。均锁定于 Cargo.lock。

### 验证

- cargo test --workspace → **rc=0，81 passed**（原 70 + excel_tests 5 + lib 新增 6[session 2 + linkwatch 1 + stats 3]）
- excel_tests（5）：列字母、_parse_number 边界（NaN/inf/千分位/#VALUE!/bool）、generic 工作簿（**318 条件、6 表、display_columns 66、首行 ch4_main 目标 196.6998284302 与 Python 参考一致、0 行错误、每行有目标、合并单元格 C2:C14 值已填充到第 3 行 source_values**）、flat 布局（318 条件、condition_id 101.325kPa|B1|1、c2h4_500 目标 65.566609 一致）、参考 config 加载 + retarget_conditions + 三种错误路径
- **--self-test --excel 实验工况表.xlsx 与 Python 参考对比**：键集合一致；excel_conditions=318、excel_sheets=6、excel_errors=0、ok=true、online=4、connect/apply_ok/shut_ok 全部相同
- 真实文件读取耗时：0.14–0.19 s（测试内），calamine+zip 解析两份样例工作簿均无错误

### 已知差异/限制

1. 合并单元格通过解析 xlsx zip 中的 xl/workbook.xml、rels 与各 sheet XML 的 mergeCell ref 实现（calamine 0.40 不暴露 xlsx 合并范围）；对非 xlsx / 加密 / 特殊结构文件仅按 calamine 值处理。日期单元格按 Excel 序列号保存，未做日期格式化（样例工作簿不含日期单元格）。
2. _signature 用 sha2 计算后取前 16 个十六进制字符，与 Python hexdigest()[:16] 一致（layout/token/sheets/headers/mappings 同序拼接）。
3. SessionLogger CSV 的浮点/布尔字符串格式用 Rust 格式化（True/False 与 Python 一致；浮点为最短往返表示，列名与语义一致）。
4. memory.rs（进程内存采样与 watchdog 阶梯）未移植：需 Win32 K32GetProcessMemoryInfo/句柄计数，计划随 P4 页脚内存显示一并实现（或 P2c）。
5. experiment_stats.json 位置同 Python：config_path() 的父目录（数据目录）。

### 剩余 P2（P2c，下一步）

- linkcheck.rs（PortReport / adapter_label / check_link / link_check）与 --link-watch、--link-check、--link-check-live
- stream_probe.rs 与 --stream-probe；bench_check 的 --setpoint-check / --residual-check（真机写入类：只实现、默认不执行）
- memory.rs（可选随 P4）


---

## 第三部分（P2c）：链路体检、链路监视、流探针、setpoint/residual 检查 —— P2 收口

### 新增

| 位置 | 内容 |
|---|---|
| alicat-core/src/linkcheck.rs（~230 行） | `hex_bytes`、`PortReport`（answered/responded/verdict/verdict_text）、`adapter_label`、`check_link`（直接打开串口：DTR/RTS、被动监听、唤醒、逐 Unit 两次尝试轮询；或复用已有 live transport 并标记 not_on_this_port）、`link_check(cfg, live)` 输出 JSON 载荷 |
| alicat-core/src/linkwatch.rs（追加） | `link_verdict(events)`：只有「先在线→离线→再次在线」的设备才算 recovered（同 Python 修复语义） |
| alicat-core/src/stream_probe.rs（~170 行） | `probe_unit`（基线轮询 → `<id>@=@` → 读流 1.2s → 检查是否仍答自己地址 → `@@=<id>` 恢复并验证；异常路径必尝试恢复，恢复失败重试一次 10 次轮询）、`run_stream_probe(config, only)`（输出 stream-probe.json，全恢复返回 0 否则 3） |
| alicat-app/src/main.rs（追加 ~290 行） | `link_check_mode`、`link_check_live_mode`（复用 live transport）、`link_watch_mode`（每边沿原子持久化 + verdict + 重新打开最多 3 次）、`setpoint_check_mode`（逐台写回当前 setpoint + 重连 3 轮）、`residual_check_mode`（dialect/归零 tare/气体写回恢复，H2-only 跳过 tare）、`stream_probe_mode`；对应 6 个参数开关从“计划阶段”改为真实实现 |

### 验证

- `cargo test --workspace` → **rc=0，88 passed**：
  - cli_tests 10（新增 3）：`--link-check`（config.example.json 空端口 → 退出码 1，JSON 字段 app/mode/units=[A,B,C,D]/ports[0].opened=false/verdict=串口打不开/error 含端口定位失败/config）；`--link-watch --watch-seconds 0`（退出码 2，finished=true，ok=false，recovered=[]，ended 存在）；`--stream-probe` 无端口配置（退出码 3，4 行 JSON，note="no port configured"，写出 stream-probe.json）
  - lib 22（新增 4）：`hex_bytes` 格式与省略号、`PortReport` 四级 verdict（含 reused 前缀）、未知端口 adapter 为空、`link_verdict` 在线→离线→在线判定（初始离线不算 recovered）
- 真机相关模式（`--setpoint-check`/`--residual-check`/`--stream-probe` 实机/`--link-watch` 实机/`--link-check-live` 实机）**未运行**：其中 setpoint-check/residual-check/stream-probe 属写入/危险层，按约定需用户当窗授权；本轮仅编译与无硬件路径测试。

### 已知差异/限制

1. `--link-check` 在串口打开失败时 `error` 文本来自 serialport crate（不含 Python 异常类名 `SerialException:` 前缀）；字段结构一致。
2. `check_link` 直接打开串口的 `attempts` 字段按 Python 现有实现恒为 0（Python 也从未自增），保持一致；`ms` 语义同（仅在收到字节时记录）。
3. `link_watch_mode` 与 Python 一样每次边沿把完整结果 JSON 重新打印到 stdout（`_write` 行为），文件采用 tmp+rename 原子替换。
4. `residual_check_mode` 中 `set_gas` 失败后不会尝试恢复旧气体（与 Python 相同——`bus.set_gas` 抛错直接进入外层 except，`gas_restore` 不会执行）；真机使用前需人工确认气体状态。
5. `memory.rs` 与 diagnostics/control_port 仍未移植（P4–P5）；Modbus 类 CLI 保持“计划在 P5”。

### P2 完成度小结

P2 计划所列「引擎 + 会话 + Excel + CLI」已全部落地：engine/simulator/stream_buffer/dwell/supply/excel/session/linkwatch/linkcheck/stream_probe/experiment_stats + CLI 全部对应模式（self-test/probe-hardware/link-check/link-check-live/link-watch/setpoint-check/residual-check/stream-probe）。`memory.rs`、`diagnostics.py`、`control_port.py`、Modbus 按方案分别留到 P4–P5。下一步 **P3：daemon（JSON RPC + 控制端口 + safe_stop + 单实例）、daemon_boot、daemon_client**。

