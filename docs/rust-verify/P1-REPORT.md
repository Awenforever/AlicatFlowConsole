# Rust 重写 · P1 报告（核心基础库 + 只读 CLI）

> 日期：2026-12-20 · 分支 §rust-rewrite/2026-12§ · 基线 §120918b§（P0）→ P1 提交见 git log
> 工作树：§..\alicat-flow-console-rust§（原 Python 参考 checkout 未动）

## 交付

§rust/crates/alicat-core/src/§（13 个模块，约 2,630 行）：

| 模块 | 行数 | 对应 Python |
|---|---|---|
| error.rs | 35 | errors.py |
| model.rs | 349 | models.py（含全部配置/快照/结果结构体） |
| config.rs | 312 | config.py（默认配置、读写、BOM、迁移、校验、数据目录） |
| gases.rs | 110 | gases.py + 内嵌 §resources/alicat_gases.json§（127 条） |
| units.rs | 97 | units.py |
| physics.rs | 160 | physics.py + ui/view_state.velocity_mps |
| util.rs | 17 | （新增小助手 format_g） |
| protocol.rs | 428 | protocol.py（帧解析/构建、噪声修复、能力表、厂商块、气体身份…） |
| transport.rs | 349 | transport.py（serialport 4.10；read-only 白名单/重同步/多行表/探测） |
| bus.rs | 324 | bus.py（AlicatBus：连接/轮询/设定守卫/方言/气体/流模式/扫描…） |
| discovery.rs | 231 | discovery.py（demo 与真实扫描、LS 尾、候选波特率、??D* 单位回退） |
| portinfo.rs | 185 | portinfo.py（端口体检、占用进程、文本/JSON 报告） |
| lib.rs | 34 | 版本常量与导出 |

§rust/crates/alicat-app/src/main.rs§（242 行）：完整 clap 参数面（对应 app.py 约 39 个参数）；已实现
§--gas-catalogue§、§--port-report [--port-report-json]§、§--scan§；其余模式明确报“尚未在 Rust 版实现（计划 P2/P4/P5）”并退出码 2；默认仍是 P0 的 eframe 占位窗（P4 替换）。

## 验证

- §cargo test --workspace§ → **rc=0，43 passed**：
  - cli_tests 5（版本/daemon 桩、未实现模式退出码、gas-catalogue 对比、port-report JSON 形状、文本模式）
  - alicat-core 单测 1（版本常量）
  - config_tests 9（默认配置、3 个仓库参考配置 round-trip、未知字段保留、缺失文件/BOM、坏 JSON、原子保存、迁移、校验、数据目录环境覆盖）
  - discovery_tests 11（demo 扫描、LS 尾、候选波特率、流量/压力单位、FPS 码、velocity、物理规则、气体表 127、写守卫与只读拒绝）
  - protocol_tests 17（标准/累加帧、状态码、错误类别、精度/半入舍入、counts 方言、帧噪声修复与 1500 次变异不 panic、能力表两种布局、厂商块、气体身份/寄存器、重同步/流式帧、LV/LS 解析、只读白名单、容差）
- CLI 输出对照参考样例（§docs/rust-ref/cli/§，采集自 Python §3138d28§）：
  - §--gas-catalogue§ JSON 与 §gas-catalogue.json§ **逐字段相等**（app/mode/source/count=127/first/last）
  - §--port-report --port-report-json --config config.example.json§：顶层键、行键与顺序一致；§present§ 同为 §["COM1","COM3","COM4"]§；空占位端口行 §error_kind=absent§、§verdict="端口不存在（设备未连接或被拔掉）"§ 与参考一致。§likely_holders§ 为环境相关（Rust 运行时列出 §AlicatFlowConsole.exe§ 自身及 §GameViewer*§；参考采样时刻为 §[]§），非字段差异
  - §--scan§ 在 invictus 本地只读运行（§config.example.json§）：rc=2（无 Alicat 应答），字段 §app/mode/time/config/ports/port_errors/found§ 齐全；§present§ 同 COM1/COM3/COM4，COM3 打开失败（信号灯超时），未发现仪表；§--output§ 文件与 stdout 同一 JSON。**未在 ustc-mw 运行**（需用户授权；按安全边界留待后续）
- §cargo check --workspace§ rc=0（无警告输出于构建日志尾部）

## 与 Python 的已知差异/说明（均记录，不影响 P1 验收）

1. §BusLogger§ 为 3 参数 §(port_id, direction, text)§（Python 的 raw_logger 就是这样用的）；§SerialTransport§ 的 logger 仍是 2 参数。
2. §serialport§ 枚举给不出的 pyserial 友好描述：未知/PCI/蓝牙端口 §description§ 用端口名，USB 端口用 product/manufacturer；§hwid§ 为媒体类型或 §USB VID:PID=xxxx:xxxx§。P4 前可补 SetupAPI/WMI 友好名（只影响扫描对话框显示文本）。
3. §config_from_value§ 比 Python 更完整：保留未知字段（§extra§）并读取 §excel_backup_dir§（Python §config_from_dict§ 丢弃这两者）。写出的已知字段顺序与 dataclass 一致。
4. §portinfo.report§ 的 §expected_serial§ 仍恒为空字符串——与 Python §getattr(cfg, "serial", "")§ 对齐（字段名实为 §serial_number§，属既有行为）；需要修时在 P4/P5 一并决定。
5. §is_read_only_command§ 严格按 Python 正则迁移（带空格的 §A $$R1§ 仍不在白名单内）。
6. Rust 版 §app_data_dir§ 始终按“exe 旁 §AlicatFlowConsole-data§”解析（Python 未冻结时用源码根 §runtime§）；测试/开发用 §ALICAT_FLOW_CONSOLE_HOME§ 覆盖。
7. §--stream-probe§ 为可选值参数（§num_args = 0..=1§，缺省值为空串），语义同 Python §nargs="?" const=""§。
8. 真实硬件开放/读写（transport/bus 的串口部分）在 P1 只做了纯逻辑与 demo/CLI 验证；真机读写（写零等）仍遵守授权边界，归 P2 验证。

## 下一步（P2，尚未开始）

§core::engine§（轮询状态机/方言识别/表压零点/告警/apply/verify/安全门）、§dwell/supply/stream_buffer§、§session/stats§、§excel§ 读写（含 umya-spreadsheet/calamine 保真 spike），CLI §--self-test§/§--probe-hardware§/§--setpoint-check§/§--residual-check§/§--stream-probe§/§--link-watch§，并移植对应单测。
