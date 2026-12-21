# Rust 重写 · 功能核对清单（P0 基线）

> as-of：2026-12-19 · 来源：Python/PySide6 参考版 @ `3138d28`（分支 `refactor/compact-card-2026-12-01`）
> 读法：每行是一块必须在新 Rust 版里复现的行为/界面；状态在对应阶段通过后改为“已移植”并附 Rust 侧证据。
> 依据：`README.md`、`docs/使用说明.md`、`docs/VERIFICATION.md`、`tests/` 89 个测试文件、`docs/RUST-REWRITE-PLAN.md` `6.3。

## A. 配置、数据目录与启动

| # | 行为 | Python 参考 | 对应测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| A1 | 配置 schema v1 全字段读写、未知字段保留、默认占位设备、`ui_scan_confirmed` | `alicat_console/models.py`、`config.py` | `test_config_writes`、`test_version_single_source` | `core::model/config` / P1 | 已移植（P1；含未知字段保留） |
| A2 | 数据目录解析（`ALICAT_FLOW_CONSOLE_HOME` → `data-path.txt` → exe 旁 `AlicatFlowConsole-data` → TEMP）与原子保存 | `config.py` | `test_config_writes` | `core::config` / P1 | 已移植（P1；原子保存/环境覆盖/BOM 已测） |
| A3 | 启动顺序、单实例锁、残留 `session.running` 恢复提示 | `app.py`、`session.py` | `test_startup_order`、`test_recovery_notice`、`test_lazy_imports` | `app::main` / P3–P4 | 部分（P4c/P4d：单实例锁 alicat-console.lock（活进程拒绝第二实例并提示、死进程锁可抢占）、session.running 崩溃标记与下次启动 WARN 提示、正常退出移除标记、非 demo 启动前 prepare_daemon_for_connect；启动顺序=配置→锁→daemon→窗口→标记；闪屏未做） |
| A4 | 全部 CLI 参数名/默认值/互斥（`--demo`、`--daemon`、`--read-only`、`--config`、`--excel`、`--output` 等约 39 个） | `app.py` | `test_cli_modes` | `app::main` / P1–P5 | 已移植（P1–P4d：gas-catalogue/port-report/scan/self-test/probe-hardware/link-*/setpoint-check/residual-check/stream-probe/daemon 均已实现；--snapshot/--screenshot/--ui-smoke 于 P4d 实现为离屏 wgpu 渲染；仅 --hover-verify 与 Modbus 类未实现） |
| A5 | 只读模式开关与安全锁栅格化/状态栏标识 | `app.py`、`main_window.py`、`engine.py` | `test_readonly_switch`、`test_write_guard` | `core::engine` + `ui` / P2+P4 | 部分（P2 引擎只读栅格 + P4a 工具栏只读开关/离线徽标改“只读”；完整只读状态栏四态在 P4b） |

## B. 协议、传输与物理量

| # | 行为 | Python 参考 | 对应测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| B1 | Alicat ASCII 帧构建与解析、噪声重同步、不完整帧、多机总线回显 | `protocol.py`、`transport.py` | test_core、`test_frame_integrity`、`test_frame_noise`、`test_transport`、`test_transport_resync` | `core::protocol/transport` / P1 | 已移植（P1；协议/传输纯逻辑；真实串口硬件回归待授权） |
| B2 | `??M*` 厂商/型号、`??D*` 数据表两种布局（WIDTH 与 min/max）、LS 末尾格式码与单位 | `protocol.py`、`bus.py`、`discovery.py` | test_manufacturer、`test_capability_table`、`test_discovery`、`test_discovery_range` | `core::protocol` / P1 | 已移植（P1） |
| B3 | 设定值方言：text 明文 vs counts 刻度自动识别、各自命令格式与回读 | `protocol.py`、`bus.py`、`engine.py` | `test_counts_setpoint`、test_core、`test_write_verification` | `core::protocol/engine` / P1–P2 | 待移植 |
| B4 | 单位换算与显示（SCCM/SLPM、PSIA/kPa、°C、m/s）、精度/小数位、量程条、单位写入 `sets` | `units.py`、`physics.py`、`protocol.py` | `test_units`、`test_units_write`、`test_unit_scale`、`test_pressure_units`、`test_velocity_units`、`test_precision` | `core::units/physics` / P1 | 已移植（P1；单位换算/精度/物理量/velocity_mps；量程条 UI 在 P4） |
| B5 | 气体表 127 条 + `gas_register_for_firmware`（GP07→46，否则 125）、气体名读写 | `gases.py`、`bus.py`、`models.py` | test_gas_identity、`test_gas_register` | `core::gases` / P1 | 已移植（P1；气体寄存器读取与 bus.set_gas 已移植，引擎调用在 P2） |
| B6 | Modbus 总线/寄存器（R4 已定不启用；默认关闭、仅保留只读诊断） | `modbus.py`、`modbus_bus.py` | `test_modbus`、`test_modbus_bus` | `core::modbus` / P5（低优先） | 部分（P5c 第一/九/十段：modbus.rs 协议层 + modbus_bus.rs ModbusBus 实现 FlowBus + bus_select.rs（uses_modbus/make_bus）用于窗口 connect_real 直连回退 + --modbus-probe/--modbus-setpoint-check/--modbus-hold-check/--modbus-tare-check CLI 按 bench_check.py 实现；2 bus_select 单测 + 6 内存从站单测 + 2 CLI ascii-only 测试；P5c 第十一段：alicatd main_loop 也改用 bus_select（守护路径支持 ModbusBus）；真实 Modbus 设备/写入未测（需当窗授权）） |

## C. 发现、扫描与应用

| # | 行为 | Python 参考 | 对应测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| C1 | 扫描串口 A–Z、读固件/气体/压力/温度/流量/设定/控制/型号/厂商；GP07 不答 LS 时用 `??D*` 取单位；不把 LS 格式码当量程 | `discovery.py` | `test_discovery`、`test_discovery_range`、`test_capability_table` | `core::discovery` / P1 | 已移植（P1；demo/纯逻辑测试通过；ustc-mw 真机扫描待授权） |
| C2 | 扫描应用：同 Unit ID 且同气体才配旧设备；占位不串标签/单位/量程；单位变化清零量程并提示确认；同气同单位保留自定义标签/角色/已确认量程 | `main_window._apply_discovered_devices` | `test_scan_apply`、`test_scan_apply_refresh` | `core::scan_apply`(逻辑提到 core) + `ui` / P1–P4 | 待移植 |
| C3 | 扫描对话框视觉（扫描中/结果表/状态列/勾选/重新扫描/应用连接） | `ui/dialogs.py` | 无专用单测（交互冒烟+真桌面） | `ui` / P4 | 待移植（截图参考待补拍，见 `docs/rust-ref/README.md`） |

## D. 引擎、工况与安全

| # | 行为 | Python 参考 | 对应测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| D1 | 轮询 200 ms、设备在线/离线判定、表压零点（连接后 8 s 均值）、告警（流量偏差/供气异常/HOLD 等） | `engine.py`、`supply.py` | `test_flowing_rule`、`test_negative_state`、`test_physics_and_tare`、`test_strip_warnings`、`test_deviation_consistency` | `core::engine` / P2 | 部分（P2a：Engine 连接/轮询/表压零点/重试/自动方言/读身份已移植；趋势与 UI 告警显示在 P4） |
| D2 | 工况表读写：通用 Excel 多表/扁平布局、表头与列映射、设备来源列、`Sheet` 仅多表出现、当前行/状态胶囊 | `excel_loader.py`、`excel_cols.py`、`header_truth.py`、`ui/table_delegate.py` | `test_header_units`、`test_linked_reload`、`test_source_rebind_guard`、`test_row_state_guard`、`test_table_fill`、`test_table_invalidation`、`test_gauge_pressure` | `core::excel` + `ui` / P2+P4 | 部分（P2b：generic auto Excel 读取器 + merged cells + dwell 列 + retarget 已移植，318 条件/参考目标值一致；Excel 写回与表格 UI 在 P4；P5c 第四十一段：每表可见列子集 ui_sheet_columns 非交互契约已移植——`sheet_columns.rs`（workbook_key/normalize/filter/to_config）、load_workbook 按保存选择过滤条件并回写归一化配置、表格列按可见字母显示、text_source_columns 仅可见列；快照 ui/sheet_columns_filtered.png；ExcelImportDialog 列选择对话框于 P5c 第四十二段移植（`ui/import_dialog.rs`：每表标签页 + 前 80 行预览 + 点击表头勾选/取消 + 当前表/全部 全选·清空 + 继承列开关/部分继承 + 取消/应用；`open_import_dialog`/`reopen_import_preview`/`apply_import_outcome`；打开 Excel、重新加载、表头“显示列”均走对话框；应用后过滤条件、限制表格列、写 `cfg.ui_sheet_columns[key]` 并持久化；取消不变；快照 `ui/excel_import_dialog.png`、`ui/excel_import_applied.png`；表头 Target“定位当前工况”于 P5c 第四十三段接入：`locate_current`（applied_index（最近成功 last_apply）优先否则 selected_condition；纵向居中，横向不变，选中定位行；加载/改列时清 last_apply）；表头 Link“链接 Excel”（源联动双向同步，需 xlsx 写回）与 Gear 仍未移植） |
| D3 | 应用工况：输入源→目标设定、淡入淡出/驻留（dwell）、写后回读校验、偏差容差、首尾差、执行状态机（待执行/执行中/已应用/已执行/已归零） | `engine.py`、`dwell.py` | `test_dwell`、`test_write_verification`、`test_flowing_rule`、`test_event_filters` | `core::engine` / P2 | 部分（P2a：apply/verify/首尾差/安全锁/dwell 已移植；Excel 目标加载在 P2b；P5c 第三十九段：窗口侧保温窗口已接线——apply 成功后按 `dwell_seconds` 开 `SummaryRecorder` 窗口，每次 poll 喂样本，到期写 `condition_summary.csv` + 逐设备“均值 …（n 点，elapsed s，极差 …）”日志；自动步进开启且非只读时选下一工况并应用（末工况关自动步进并记日志）；归零取消保温窗口；`set_auto_step` 记开/关日志；DX/STATUS 见 P5-REPORT 第三十九段） |
| D4 | 安全门：满量程未确认禁写、非有限/负值/超量程拒绝、只读拒绝、`shut_device` 归零+`hold_closed`、`crash_policy=zero|keep`、设定值有限性 | `bus.py`、`engine.py`、`daemon.py` | `test_write_guard`、`test_crash_safety`、`test_scan_apply_refresh` | `core::bus/engine/daemon` / P2–P3 | 已移植（P2a：WriteGuard/只读/归零+HC/安全锁；daemon crash_policy 待 P3） |
| D5 | 卡片手动设定与精度（步进器、范围、单位、确认） | `ui/device_card.py`、`engine.py` | `test_precision`、`test_selection_and_hover` | `ui` / P4 | 部分（P2a：Engine::manual_setpoint 精度/守卫已移植；卡片 UI 在 P4） |
| D6 | 卡片趋势（60 s 窗口、触发条件、sparkline 绘制）与流缓冲 | `stream_buffer.py`、`ui/trend.py` | `test_stream_buffer`、`test_sparkline_trigger`、`test_streaming` | `core::stream_buffer` + `ui` / P2+P4 | 部分（P2a：StreamBuffer 已移植并测试；趋势绘制 UI 在 P4） |
| D7 | 链路看门狗与判定（真实掉线→恢复才算 recovered；各边沿原子落盘） | `linkcheck.py`、`linkwatch.py`、`dev_watch.py` | `test_link_health`、`test_link_watch_verdict`、`test_stream_probe` | `core::link` / P2 | 已移植（P2c：LinkWatchdog + linkcheck + link_verdict + stream_probe 已移植；无端口/缺端口路径已测；真机拔插验证属授权项） |
| D8 | 诊断：端口占用/权限/缓存、设备诊断项与建议、内存/资源信息 | `diagnostics.py`、`portinfo.py`、`control_port.py` | `test_diagnostics`、`test_control_port`、`test_memory` | `core::diagnostics` / P2+P5 | 部分（P4c：memory.rs；P5c 第二段：control_port.rs 回环控制口；P5c 第三段：diagnostics.rs——Finding/PortFix/SystemPortInfo、same_hex、match_candidates、propose_port_fix、analyze（不存在的串口组/端口不存在含候选修复、未连接/全部离线/设备离线、气体不一致、故障状态 ADC·OPL、错误、重试计数、延迟>500ms、满量程≤0、同串口组 Unit 重复、未选来源列、未加载 Excel、只读提示；按 error→warn→info 稳定排序）+ egui 诊断对话框（诊断结果计数/错误·警告·提示 胶囊/最多 8 条卡片含严重级色条·徽标·标题·详情·fix_hint/关闭；ui_dialog_diagnostics.png 自检快照）；fix_hint 已可点击（P5c 第四段：restart/reconnect 重连、open_settings、open_device、port/port_options 更新串口并保存；第四段见 P5-REPORT）；无 Qt 诊断对话框对照图；diagnostics 端口枚举用 present_ports 的 device/serial/vid_pid） |

## E. 会话、日志与统计

| # | 行为 | Python 参考 | 对应测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| E1 | 会话目录与 CSV/JSON（measurements/events/apply_log/condition_summary/raw_serial/session.json）、`session.running` 标记 | `session.py` | —（通过集成/真机验证） | `core::session` / P2 | 已移植（P2b SessionLogger + P4c：窗口 push_log→ui.log+events.csv、每次轮询在线设备→measurements.csv、apply/shut→apply_log.csv；会话目录 logs_dir/<stamp>-pid-seq；测试验证 events/measurements/apply_log 落盘；P5c 第三十九段：保温窗口到期写 condition_summary.csv 行（window_s 按 Python `round(…,3)` 的 float 文本，如 `30.0`）；P5c 第四十段：窗口侧 session.json（run_gui 启动时写：app/version/started/runtime/windows/config_path/read_only/demo/ports/devices/poll_interval_ms）与 raw_serial.log（直连总线 raw_bus_logger→raw_queue→drain_raw_frames→SessionLogger.raw，行格式 `{ts} [{port}] {dir} 'text'` Python repr；daemon/demo 不产原始帧）） |
| E2 | 实验计时/平均、内存诊断、统计 | `experiment_stats.py`、`memory.py` | `test_memory` | `core::stats` / P2 | 部分（P2b：ExperimentStats 计时/持久化/summary 已移植；memory.rs 与 UI 显示在 P4） |
| E3 | 运行日志面板：级别/过滤芯片/搜索/复制/清空/条数上限/时间戳 | `ui/log_panel.py` | 交互冒烟；`test_log_cap`、`test_log_levels` | `ui::log_panel` / P4 | 待移植 |
| E4 | 页脚状态栏字段与守护状态四态（healthy/degraded/down/local）、安全锁、内存 | `ui/components.py`、`ui/theme.py` | 视觉基准 `status_*` | `ui` / P4 | 待移植 |

## F. 守护进程与 IPC

| # | 行为 | Python 参考 | 对应测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| F1 | `--daemon` 进程：控制端口 8766 / RPC 8767、poll loop、hello/ping/state/set/zero_all/hold_all/stop | `daemon.py`、`daemon_client.py` | `test_daemon`、`test_daemon_client`、`test_daemon_ping`、`test_control_port` | `core::daemon` / P3 | 已移植（P3：IoDaemon 控制端口 + JSON RPC + poll loop + hello/ping/state/set/zero_all/hold_all/stop；DaemonEngine 客户端；--daemon CLI 真实进程测试） |
| F2 | `ensure_daemon/stop_daemon/restart_daemon`、`--config`/`--daemon-port` 传参、`_daemon_command`、可达缓存 | `daemon_boot.py` | `test_daemon_boot`、`test_daemon_argv`、`test_daemon_reach` | `core::daemon_boot` / P3 | 已移植（P3：ensure_daemon/stop_daemon/restart_daemon/daemon_command/daemon_reachable(_cached)/config_fingerprint；可达路径与命令断言已测） |
| F3 | 配置指纹变化才重启；持久化先于重启；失败回退直连串口 | `main_window._prepare_daemon_for_connect`、`daemon_boot` | `test_scan_apply_refresh`、`test_daemon_profile` | `core::daemon_boot` + `ui/state` / P3 | 已移植（P4c：daemon_profile_action / prepare_daemon_for_connect：指纹缺失或变化→save_config→restart_daemon→写新指纹；失败或 io_daemon=false→直连回退；窗口 Scan→connect_real；daemon-backed 状态测试通过） |
| F4 | RPC 连接集合跟踪：健康探测连接开合不得误触发 safe-stop；客户端断开/静默按 `crash_policy` 安全停止；`_rpc_busy` 与轮询互斥 | `daemon.py` | `test_daemon`、`test_scan_apply_refresh（探测用例）` | `core::daemon` / P3 | 已移植（P3：rpc_conns 连接集合、探测不误触发 safe-stop、断开/静默 safe-stop、keep/zero 策略、read_only 跳过、_rpc_busy 互斥均有测试） |
| F5 | 演示模式模拟器与异常注入（`ALICAT_SIM_ANOMALY`）、演示配置 4 台设备 | `simulator.py`、`demo_profile.py` | `test_simulator_unit`、`test_flowing_rule`（部分） | `core::simulator` / P1–P2 | 已移植（P2a SimulatorBus/FakeDevice + P5c demo_profile：DEMO_LABELS 4 条实验室铭牌、apply_demo_labels 仅改已知设备标签不持久化；UiState 启动模拟器时自动套用；演示模式 4 设备；ALICAT_SIM_ANOMALY 环境读取与 worker 的覆盖待后续） |

## G. 界面（视觉清单，对应 `docs/rust-ref/` 截图）

| # | 屏幕/状态 | Python 参考 | 对应参考图（P0 已采 15 张） | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| G1 | 状态栏四态（healthy/degraded/down/local） | `ui/components.py` `StatusStrip` | status_healthy.png / status_degraded.png / status_down.png / status_local.png | `ui::status` / P4 | 部分（P4c 第二段：状态条左侧四态 LinkState{Local,Healthy,Degraded,Down}：本地/健康=绿勾“尚未加载工况”（或有工况时压力+稀释剂）、降级=橙色警告“部分设备离线（n/m 在线）”、断开=红色警告“设备未连接（n/m 在线）”；实验摘要接 ExperimentStats；内存接真实工作集；健康/降级/断开分支为状态级测试，未做参考图逐像素核对。P5c 第二十八/三十一/三十二/三十三段：上次下发/首尾差/轮询/保持计时/源列 chips 接真实数据，恒画“当前工况 #n/N”标题与健康图标（local 按 headline_tone：绿勾 #12B76A/琥珀警告 #B54708/红底白叉 #F04438；daemon healthy/degraded/down 图形），健康 headline 的 error/warn/ok 聚合与 Python _refresh_status 一致；P5c 第三十四段：只读时在 chips 后显示 #FEF3E2/#B54708 “只读” 药丸，工具栏只读切换先离开演示、进入演示先解除只读（同 set_read_only_mode/set_demo_mode）；P5c 第三十五段：daemon degraded 红/琥珀 650 ms 交替的 15px 圆盘闪烁，四态图形按 _paint_daemon 几何（healthy 绿底白勾 r=7、down 红底白叉 r=7、degraded 红/琥珀纯圆 r=7）；local 灰点仍未单独绘制） |
| G2 | 运行日志面板（4 条级别日志） | `ui/log_panel.py` | `log_panel.png` | `ui::log_panel` / P4 | 部分（P4c：日志面板筛选/计数/复制/清空不变；设备搜索框为真实 TextEdit 可输入（实时过滤）、状态下拉可点击循环 全部状态/在线/离线、设备下拉循环 全部设备/各气体；日志面板内搜索（P4c）与滚动条拖拽已做：P5c 第十七段 滚动条可抓取/点击轨道、悬停加深、ResizeVertical 光标，scroll_from_thumb_drag 纯函数单测，滚动快照 ui/logs_scrolled.png；日志卡片宽度修正为左列宽（右边框圆角可见）；键盘翻页/真实鼠标拖动未验证；P5c 第四十七段：日志行悬停高亮（`QFrame#logRow:hover { background:#F8FAFC }`，`paint_logs` 计算 hover_row 画整行圆角 4 底色，溢出时让出右侧滚动条带）+ 指针驱动离屏渲染原语 `render_offscreen_at_pointer` + `hover_matrix_log_rows_highlight_at_three_sizes`（1180×700/1400×860/1700×1000，悬停行带内 #F8FAFC≥35% 带面积、上下行 0、带外除状态条时钟 0 变化；快照 ui/hover_log_row_1180x700.png / hover_log_row_1400x860.png / hover_log_row_1700x1000.png）） |
| G3 | 设备卡片列表态（流动中进度条/告警） | `ui/device_card.py` | `card_list.png`；另 `docs/goldens/list-*.png` | `ui::cards` / P4 | 部分（P4a：列表态卡片（离线/在线/只读、遥测、流量条、实际/设定值、窄窗自适应）；流动中动画/告警态在 P4b；P5c 第十九段：修正流动中长实际值（如 194.513 sccm）与“设定流量”列重叠——设置值列随实际值+单位宽度右移；ui/toast.png 可见 194.513/196.700 并排不重叠；P5c 第二十段：流动中卡片物理提示条已做（card_strip_hint 调 physics_hint；出流卡片高度 +24px 并显示 18px 提示条：标况一致浅蓝 #EEF4FF/#316CF4、不一致浅橙 #FEF3E2/#B54708；ui/card_flowing.png 可见 3 张出流卡片带“标况不一致 偏差 84.2% …”提示条、未出流 N2 无提示条）；P5c 第二十一段：告警态卡片已做——core `view_state::build_card_state`（偏差/漂移/告警/故障/通讯异常/供气异常/气体待同步/工作点与波动警告，7 单测）；列表卡片告警徽标（告警红/异常琥珀/重连/离线）+ 告警优先的底部条（红 #FEECEC/#C0322F、琥珀 #FEF3E2/#B54708、蓝 #EEF4FF/#316CF4）；ui/card_alarm.png 快照（3 张告警卡 + 1 张健康出流卡）；P5c 第二十二段：运行时跟踪已接线——core `view_state::SettleTracker`（3 单测）+ `UiState.update_card_tracking`（每设备 settle 相位/recent 流量历史/供气监视器与告警日志/解除日志）+ `MainView::card_inputs_for` 传入徽标与提示条；ui/card_tracking.png 可见“疑似供气异常：实际仅 35% 设定值 · 流量偏差 1.1%（±2% 内）”“波动 ±2.2%FS · 需填管径 · 标况不一致 …”；P5c 第二十三段：状态着墨已做——`dim_color` + `flow_visual`（移植 `_flow_visual`：完美→设备色、有偏差→dim 色、告警/超满量程→红 #C0322F、无数据→灰）；侧轨随 status tone 着色（离线灰/error 红/warn 琥珀/设备色），设定值字色随 tone（error 红/warn 琥珀/muted 灰/INK）；ui/card_flow_visual.png 快照（告警红读数红轨、偏差暗绿读数琥珀轨、超满量程红读数、完美紫读数）；重连脉冲仍未做（FlowBar 经核对为参考树死代码：仅声明未实例化，不构成差异，见 P5c 第二十八段）；P5c 第二十五段：网格态着色/徽标/告警条已做（grid_alert/grid_badge/gauge_tone_color；侧轨 rail_color、表盘弧段与读数 gauge_color、设定值 sp_ink、图标下状态徽标、右侧单行告警条；ui/grid_alarm.png；观察窗口放大/粒子动画/渐变弧未做））；P5c 第四十八段：卡片悬停环（device_card.CardBorder 移植）——`ui/card_ring.rs`（150 ms OutCubic progress、`int(235·progress)` alpha、内缩 1.1、pen 1.6、圆角 10；`CardRings` 按设备 id 逐卡动画；3 单测）；`paint_devices` 网格/列表按指针所在卡设目标 1/0 并 16 ms 重绘，环以卡墨色（`rail_color`：error 红/warn 琥珀/设备色）画在卡末（含离线分支）；`hover_matrix_device_card_ring_in_list_and_grid_views`（列表/网格 1400×860 第 1 张卡悬停：基线 0、悬停 2636/1432 环样蓝像素、其余卡 0 变化；快照 ui/hover_card_ring_list.png、ui/hover_card_ring_grid.png）；编辑态环（内联编辑器）未移植） |
| G4 | 设备卡片网格态与多尺寸矩阵 | `ui/device_card.py`、`card_metrics.py` | `docs/goldens/grid-*.png`；`tools/check_card_matrix.py`（Rust 侧重建） | `ui::cards` / P4 | 部分（P4b：网格态 2×2 卡片（弧形量程仪表/大数值/全量程小表盘/设定值/底部遥测）已实现，快照 docs/rust-verify/ui/main_demo_excel_grid.png；多尺寸卡片矩阵与流动动画待 P4c；P5c 第二十五段：网格态状态着色/徽标/告警条已做，见 G3；P5c 第二十七段：主窗口多尺寸矩阵已做——List/Grid × (1120×720,1680×1000,1920×1080) 6 张 docs/rust-verify/ui/matrix/ 快照（另 1400×860 两张既有）+ 布局不变量（列宽比例 0.449/0.353、日志与工况表同列同宽、间距 12、状态条 28 贴底、高度下限）+ 像素断言（四设备色、状态条墨迹）；悬停/告警态多尺寸矩阵与逐像素参考回归未做。P5c 第三十六段：FlowGauge 观察窗表盘完整移植（表盘状态机/40 ms tick/粒子/渐变弧/指针波纹/读数；观察窗放大 `_observation_window`：±2%FS 围绕 setpoint、1.35×离差立即放大、25% 缓动关闭、最近 6 样本 spread×2；Rust 卡仍为 284×167、参考 310×229。P5c 第三十七段：右侧全量程小表盘 MiniGauge 完整移植（240° 细轨道、放大窗扇区+加重弧段、五刻度、设定标记、弹簧泪滴指针、下方“{full_scale:g} 单位”小写标签；`_place_grid_right` 槽位公式；Rust 槽 56.8×55、参考 62×60） |
| G5 | 全局设置对话框 | `ui/compact_settings.py` | `dialog_settings.png` | `ui::dialogs` / P4 | 部分（P4d：全局设置对话框串口页可编辑——COM 口/波特率 TextEdit、协议下拉 ASCII↔MODBUS、行选中高亮、添加串口组/删除选中/用作选中 COM；保存/应用校验后写回 cfg.ports 并 save_config 到配置路径，日志提示已保存；Excel/安全/显示/运行 标签页仍只读展示，字段编辑待后续） |
| G6 | 设备设置对话框 | `ui/compact_device_dialog.py` | `dialog_device.png` | `ui::dialogs` / P4 | 部分（P4d：设备设置对话框字段可编辑——显示名称/Unit ID/串口组/实验角色（点击循环）/期望气体/单位/满量程/最大设定/管径/数据来源比例·偏移/空值策略（循环）/应用前校验勾选；保存/应用校验（非空、非负有限数、最大设定≤满量程、Unit ID≤2 字符）后写回设备与首个映射并 save_config，错误就地红字提示不落盘） |
| G7 | 帮助对话框 | `ui/help_dialog.py` | `dialog_help.png` | `ui::dialogs` / P4 | 已移植（P4b：帮助对话框 6 专题可切换 + 每专题问答卡片 + 关闭；搜索框为占位待实装） |
| G8 | 主窗口·演示空态（无 Excel、无设备） | `ui/main_window.py` | `main_demo_empty.png`（1400×860） | `ui::main` / P4 | 已移植（P4a：离屏 wgpu 快照 docs/rust-verify/ui/main_empty_demo.png；与参考并排核对，差异见 P4-REPORT §P4a） |
| G9 | 主窗口·演示已连接（4 台演示设备） | 同上 | `main_demo_connected.png` | `ui::main` / P4 | 部分（P4a：演示已连接 4/4 的卡片已在 G11 快照中；纯连接未加载 Excel 参考对照待 P4b） |
| G10 | 主窗口·加载 Excel 工况表 | 同上 | `main_demo_excel.png` | `ui::main` / P4 | 部分（P4a：已加载 Excel 的已选态见 G11 快照；未选中/多 sheet 侧栏待 P4b） |
| G11 | 主窗口·选中第 1 工况 | 同上 | `main_demo_excel_selected.png` | `ui::main` / P4 | 已移植（P4a：离屏 wgpu 快照 docs/rust-verify/ui/main_demo_excel_selected.png；318 条件真实工作簿、选中第 1 行；差异见 P4-REPORT §P4a） |
| G12 | 主窗口·网格视图切换 | 同上 | `main_demo_excel_grid.png` | `ui::main` / P4 | 已移植（P4b：网格视图切换（列表/网格按钮互换图标、右栏 0.353 比例、2 列卡片、窄卡自动隐藏刻度）；快照 docs/rust-verify/ui/main_demo_excel_grid.png） |
| G13 | 主窗口·只读模式激活 | 同上 | `main_demo_readonly.png`、`docs/goldens/fast-*.png` | `ui::main` / P4 | 已移植（P4b：只读模式激活（工具栏蓝底锁定、退出演示后未连接占位“尚未扫描设备”虚线框、日志“只读安全模式已开启/已退出演示模式”）；快照 docs/rust-verify/ui/main_readonly.png） |
| G14 | 启动闪屏 | `ui/startup_splash.py` | **待补拍**（真桌面或动效帧） | `ui::splash` / P4 | 部分（P5c 第八段：启动闪屏——MainView 启动后 1300ms 显示 600×400 闪屏（白色圆角卡+柔和阴影+品牌标+标题+360×5 进度条+状态文字+右下版本号），run_gui 自动启用；离屏快照 ui/startup_splash.png 已查看；与 Python 独立 StayOnTop 半透明窗口+主窗等待 preload 的语义不同：此处为同窗首帧叠加，真实桌面未验证） |
| G15 | 扫描设备对话框（扫描中/完成/空/失败） | `ui/dialogs.py`（DeviceScanDialog） | 无参考截图（待授权真桌面补拍） | `ui::scan_dialog` / P5c 第二十四段 | 部分（P5c 第二十四段：1120×620 对话框；标题+红点关闭、状态行（运行蓝/完成灰/失败红）+ 运行中 1–3 点动画、演示模式徽章、重新扫描/取消扫描、两行帮助（应用连接高亮）、6px 不确定进度条、14 列表格（全选三态复选框+行复选框、行高 28、奇偶底色、超宽省略、滚轮+细滚动条、空态文案+issues 列表）、“应用连接”主按钮+已勾选计数/错误红字；`ScanState`：demo 同步 scan_ports；真机后台线程 scan_ports_inner（进度/取消）；core `scan_apply`（infer_role/connection_signature/apply_discovered，8 单测）+ `UiState.apply_scan_config/apply_scan_result`（demo 只改内存；真机保存配置；未变化保持连接；变化重建引擎重连）；snapshot ui/dialog_scan.png；测试 scan_dialog_demo_table_snapshot_and_apply / scan_dialog_worker_poll_and_cancel / scan_apply_config_persists_for_real_hardware_without_connecting；P5c 第二十六段补全：core `scan_context`/`merge_known`（当前会话设备合并：已连接行显示“已连接/Alicat Scientific (当前会话)”并继承实时读数与固件；缺失设备追加；真机 worker skip 在用端口）；应用后拓扑变化且已加载工作簿时自动重载（日志“扫描结果已应用：已按新的设备与列映射重新加载工作簿”，workbook 318 条，未变化不重载）；core 2 新单测 + demo 测试扩充；未做：真机串口探测实测、行 tooltip、列宽拖拽） |
| G16 | 诊断/紧凑诊断/关于/文件选择/工作表侧栏/提示条四 tone/模态遮罩 | `ui/compact_diagnostics.py`、`diagnostics_dialog.py`、`file_dialog.py`、`sheet_rail.py`、`components.py` | **待补拍**（离屏或真桌面） | `ui` / P4 | 部分（P4b 关于对话框；P5c 第三段 诊断对话框（720×600：结果计数、错误/警告/提示胶囊、严重级色条卡片、标题/详情/fix_hint、最多显示 8 条、关闭；ui_dialog_diagnostics.png；诊断修复按钮已接动作；内联错误红字已绘制）；P5c 第五段：打开 Excel 使用 rfd 原生 Windows 文件选择器；扫描/其他文件选择/模态遮罩仍待；P5c 第十九段：提示条 Toast 已做（深色圆角卡+四态图标配色、底边上方 68px 居中、到期清除；apply_selected/shut_all 两路径接线；ui/toast.png；无淡入淡出动画、未逐个接 Python 全部 show_toast 调用点）；P5c 第十八段：工作表侧栏迷你地图 SheetRail 已做（左缘 6 条、当前组蓝、悬停加宽加深+表名提示、点击跳该表首行；纯函数单测 + ui/sheet_rail.png 快照；无波浪动画、未真实鼠标验证） |
| G17 | 悬停/按下/选中/禁用/拖拽排序/面板宽度自适应临界/工具提示 | `ui/view_state.py`、`card_board.py`、`drag_handle.py` | 部分见 `docs/goldens/*`；其余 **待补拍** | `ui` / P4 | 部分（P4d：模态遮罩拦截底层点击、Esc/红点关闭；对话框标签页/帮助专题/设备页/字段编辑/下拉循环/勾选、筛选下拉循环、设备搜索 TextEdit 均为真实交互；拖拽排序/工具提示/高 DPI 未做）；P5c 第四十七段：日志行悬停高亮（#F8FAFC）+ 1180×700/1400×860/1700×1000 三尺寸像素矩阵；P5c 第四十八段：设备卡片悬停环（150 ms OutCubic，设备/状态墨色）+ 列表/网格双视图像素矩阵（`render_offscreen_at_pointer`/kittest Harness 指针驱动）） |
| G18 | 高 DPI 125%/150% | Qt 自动缩放 + 令牌 | **待补拍**（真桌面改缩放或按 `ui_scale` 设置） | `ui` / P4 | 部分（P5c 第七段：--ui-scale 与 ctx.set_zoom_factor；1.25/1.5 离屏快照 ui/main_hidpi_125.png（1750×1075）、main_hidpi_150.png（2100×1290）；真桌面 DPI 未验证） |
| G19 | 安装器向导三页（欢迎/进度/完成）与卸载器界面 | `installer/ui.py`、`chrome.py` | 历史证据见 `docs/evidence/` 与 `docs/INSTALLER.md`；**待补 P5 专用对照图** | `setup` / P5 | 部分（P5a/P5b：安装/卸载核心逻辑 + 静默 CLI + egui 向导——欢迎页（品牌 hero/安装位置可编辑/更改/快捷方式勾选/取消·安装）、进度页（标题/步骤文字/300×6 进度条）、完成页（蓝色星标/一切就绪/立即启动勾选/完成）、卸载确认页（确认文案/数据目录勾选/取消·卸载）；4 张离屏 wgpu 快照与流程测试；真实副作用执行与真实桌面对照仍待后续（P5c 第六段：Shell Folders 注册表解析已加——Desktop/Programs/Common Programs，重定向桌面生效；P5c 第十二段：payload.zip 打包辅助 pack_payload / --pack-payload 已加，1 集成测试；P5c 第十四段：rust/packaging/build-release.ps1 暂存脚本（debug -SkipBuild 冒烟通过）与 rust/README.md；P5c 第十五段：release 构建与暂存实测 rc=0；P5c 第十六段：暂存随包 _internal/assets 两证书与 installer/alicat.ico；P5c 第三十八段：应用 exe 由 build.rs 用 rc.exe 嵌入 `1 ICON assets/alicat.ico` + `1 VERSIONINFO`（FileDescription/ProductName Alicat Manifold Vision、FileVersion 0.4.0、CompanyName Alicat Scientific、OriginalFilename AlicatFlowConsole.exe），eframe 窗口 with_icon(256px 帧) + AppUserModelID `Alicat.ManifoldVision`；已部署 ustc-mw 并核实安装 exe 的 VERSIONINFO 与 ExtractAssociatedIcon 图标；Authenticode 签名仍待）） |

## H. CLI 与诊断模式（输出契约）

| 模式 | Python 参考 | 样例/测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|
| `--gas-catalogue --output` | `tools/cli_diagnostics.py` `gas_catalogue_mode` | `docs/rust-ref/cli/gas-catalogue.json`（127 条）；`test_cli_modes` | `app::cli` / P1 | 已移植（P1；JSON 与参考样例逐字段相等） |
| `--port-report [--port-report-json]` | `port_report_mode`、`portinfo.py` | `docs/rust-ref/cli/port-report.json` | `app::cli` / P1 | 已移植（P1；JSON 结构/样例字段对照一致） |
| `--scan` | `app.py` | `test_cli_modes`；真机只读验证另行授权 | `app::cli` / P1 | 已移植（P1；invictus 本地只读运行 rc=2/0 台响应；ustc-mw 真机待授权） |
| `--probe-hardware`（含 `--probe-json` 等） | `probe_hardware` | 历史真机 JSON 见 `docs/evidence/` | `app::cli` / P2 | 已移植（P2a；只读 Engine+AlicatBus，--demo 可测试模拟器；真机待授权运行） |
| `--self-test`（不接硬件） | `self_test` | `test_cli_modes` | `app::cli` / P2 | 已移植（P2b：模拟器端到端 + Excel 加载；无 Excel 输出与 Python 参考逐字段一致；带 Excel 时 excel_conditions=318/sheets=6/errors=0 与参考一致） |
| `--setpoint-check` / `--residual-check` / `--stream-probe` / `--link-watch` / `--link-check-live` | `cli_diagnostics.py`、`linkcheck.py` | `test_link_watch_verdict`、`test_stream_probe` 等 | `app::cli` / P2 | 已移植（P2c：--setpoint-check/--residual-check/--link-watch/--link-check/--link-check-live/--stream-probe 均已实现并接入；无硬件路径有 CLI 测试；真机写入类（写零/tare/气体/stream）只实现、真机须当窗授权；Modbus 类在 P5） |
| `--hover-verify` / `--screenshot` / `--ui-smoke` / 其余 UI 诊断 | `app.py`、`ui` | 旧验收脚本引用 | `app::cli + `tools/rust` / P4–P5 | 部分（P4d：--snapshot/--screenshot/--ui-smoke 以 egui_kittest wgpu 离屏渲染同一 paint 代码输出 1400×860 PNG（非 Qt 系统级抓屏）；--hover-verify 仍返回 2） |

> CLI 样例的可再生方式：见 `docs/rust-ref/README.md`「CLI 样例」；Rust 侧 P1/P2/P5 用同名模式对照字段名与结构（键顺序不重要）。

## I. 安装器、签名与构建

| # | 行为 | Python 参考 | 证据/测试 | Rust 落点/阶段 | 状态 |
|---|---|---|---|---|---|
| I1 | setup.exe 机器级安装到 `C:\Program Files...`（R10 行为）：拖拽/选择目录、公共桌面与开始菜单快捷方式、HKLM 卸载项、保留数据除非 `--remove-data`、卸载自删除 | `installer/actions.py`、`paths.py`、`system.py`、`__main__.py` | `docs/INSTALLER.md`、tools/ 验收记录 | `setup` / P5 | 待移植 |
| I2 | setup.exe 向导视觉与 2026-12-16 最终版一致（无标题文字、logo 256 帧、v0.4.0 灰字、13px 字号、实心蓝底白勾、蓝链接“更改”、完成页“一切就绪”+蓝渐变四角星徽章+“立即启动 Alicat Manifold Vision”勾选框+“完成”） | `installer/ui.py`、`chrome.py` | 2026-12-16 真桌面证据（`docs/evidence/`） | `setup` / P5 | 待移植 |
| I3 | 签名：先签 app.exe/uninstaller.exe → 打 payload/setup → 签 setup.exe；三份 Valid（CN=Alicat Lab）；证书/私钥不入 git | `tools/sign_build.ps1`、`docs/SIGNING.md`、`docs/代码签名.md` | `docs/INSTALLER.md`、`tools/verify_trust.py` | `tools/rust/build.ps1` / P5 | 已移植（P5c 第四十六段：`rust/packaging/sign-build.ps1` 移植 `tools/sign_build.ps1`——`signing\alicat-codesign.pfx`（gitignored）+ `pfx-password.txt` → `Set-AuthenticodeSignature SHA256`（先试 DigiCert 时间戳、失败离线；签后复核状态；缺材料跳过 exit 0）；`build-release.ps1` 在复制 app/uninstaller 后、`--pack-payload` 前签名，`setup.exe` 复制到 `installer\` 后再签；本地暂存三份 Valid（app 491c09fdf5d4487d 带时间戳 / uninstaller 8dae7a43422bd909 离线 / setup e288667c7daae06d 带时间戳）；部署 ustc-mw 后安装 exe 491c09fdf5d4487d `Get-AuthenticodeSignature`=Valid（Signer CN=Alicat Lab O=Alicat OU=Manifold Vision C=CN，签发者 Alicat Lab Root CA，指纹 ACA01F11…，DigiCert 时间戳）；uninstaller Valid；根证书已在 LocalMachine/CurrentUser Root；任务栏图标仍品牌红标；见 REAL-ACCEPTANCE §7.13） |
| I4 | 构建产物与体积/字体子集（现有 zip 约 56 MB、setup 约 96 MB） | `build.ps1`、`AlicatFlowConsole.spec`、`tools/subset_fonts.py` | `test_bundle_budget`、`test_subset_fonts` | `tools/rust/build.ps1` / P5 | 待移植 |
| I5 | 旧版验收网：ruff/静态/视觉/卡片矩阵/交互冒烟/基准/单测 | `tools/acceptance_check.py` | `docs/VERIFICATION.md` | `tools/rust/acceptance.ps1` / P4–P6 | 待移植 |

## J. 尚未确定/不纳入

- Modbus 启用（R4 决定不启用；保留代码默认关闭，P5 按用户确认）。
- 通气组（R9，无气瓶，不在 Rust 重写验收内）。
- macOS/Linux 构建（非目标）。

---

统计（P0 初见）：A 5 / B 6 / C 3 / D 8 / E 4 / F 5 / G 19 / H 7 行 / I 5 = 62 项；其中 P0 已备参考图 13 张（15 张中 2 张为命令样例无关，按图算 13 张 UI 参考）+ 2 份 CLI JSON 样例；其余“待补拍/待补参考”在 P4 开始前后补齐（补拍需真桌面或授权串口经 `apture 脚本增补）。