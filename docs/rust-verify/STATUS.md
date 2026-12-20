# Rust 重写 · 总状态 / 剩余差距（截至 P5c 第一段）

> 用途：P6 切换收口前的事实清单。逐阶段细节见 FEATURE-CHECKLIST.md 与 P1–P5 报告。
> 基线：分支 `rust-rewrite/2026-12` @ 本次提交（P5c 第一段）。

## 已落地并有测试/快照证据

| 阶段 | 范围 | 证据 |
|---|---|---|
| P0–P1 | 骨架、参考截图、core 模型/配置/气体/单位/物理/协议/串口/总线/发现/端口信息 + CLI（gas-catalogue、port-report、scan） | 报告 P1、core 单测/集成测试 |
| P2 | engine 全量、simulator、stream_buffer/dwell/supply、excel 读取（calamine+合并单元格）、session logger、linkwatch/linkcheck/stream_probe/experiment_stats、全部 bench CLI 模式 | P2-REPORT 三部分；88→100+ 测试 |
| P3 | daemon（JSON RPC、控制端口、safe_stop、rpc_conns 容错）、daemon_boot、DaemonEngine；--daemon 真实进程测试 | P3-REPORT；daemon_tests 11 + cli 进程测试 |
| P4a–P4d | egui/eframe 主窗口（主题/内嵌字体/36 自绘图标/标题栏/工具栏/工况表/日志面板/设备卡片/状态条/网格视图/只读占位）、4 个对话框（帮助/设置/设备/关于，字段可编辑+校验+配置写回）、daemon 指纹准备与直连回退、ExperimentStats、SessionLogger 接线、memory.rs、四态链路状态、日志搜索、单实例锁/session.running、离屏 --snapshot/--screenshot/--ui-smoke；离屏 wgpu 快照 15+ 张对照参考 | P4-REPORT；ui::snapshot_tests 19 |
| P5a–P5b | installer/uninstaller 核心（scope 路径/plan/payload 解压/数据目录/副作用 DryRun+RealEffects/install.json/uninstall/自删除）、静默 CLI、egui 向导（欢迎/进度/完成 + 卸载确认/进度/完成）+ 4 张快照 + 线程化 dry-run 流程测试 | P5-REPORT P5a/P5b；setup 测试 8 |
| P5c 第一段 | Modbus RTU 纯协议层（FC03/06/16、CRC、FloatPair，帧与 Python 一致）、demo_profile 演示铭牌 | P5-REPORT P5c；modbus 5 单测 |
| P5c 第二段 | 回环控制口（--control-port）：control_port.rs（state/set/zero/gas、10% 硬上限、hold≤30s、只读拒绝、审计）+ ControlBridge 接 UiState tick/poll 执行与自动归零 | P5-REPORT P5c 第二段；control_port 5 单测 + 端到端 1 测试（真实 TCP） |
| P5c 第三十段 | 成功归零后清除供气告警：`UiState.clear_supply_warnings()`（monitor.reset(None) + supply_warnings.clear()，移植 on_apply_finished/on_shut_finished）；`apply_selected`/`shut_all` 成功路径共用；`shut_all_for_test` 钩子；status_strip 测试扩充（注入旧告警→归零→告警清空、日志含“全部归零”）；209 tests | P5-REPORT P5c 第三十段；cargo test --workspace 209 passed |
| P5c 第二十九段 | 控制口寄存器/表命令落地：core `registers.rs`（parse_register_number/register_current/RegisterSameResult/RegisterWriteResult）；模拟器 `$R`/`$W` 寄存器文件 + `FlowBus::raw_transact`（AlicatBus 直通、SimulatorBus 支持）+ Engine `read_register/read_units_line/read_device_table/write_register_same/write_register`（守卫写：与 expect_current 不符则不写）；control_port `reg/reg_same/ls/table/reg_write` 实现与审计（默认主机仍明确报不可用）；app `EngineHandle` 注册方法 + `ControlBridge` 独立命令队列与回执通道 + `drain_bridge/sync_bridge` 防死锁改造；`register_tests` 3 个 + `control_port_bridge_serves_register_tools` 端到端；209 tests | P5-REPORT P5c 第二十九段；cargo test --workspace 209 passed |
| P5c 第二十八段 | 状态条“上次下发 / 首尾差”真实数据：`UiState.last_apply: Option<LastApply{index,duration_ms,skew_ms,success}>` + `apply_status_labels()`（移植 main_window._update_status 的 detail 解析：选中行=应用行→“上次下发 · N ms”，否则“上次下发: #n · N ms”；skew Some→“首尾差: N ms” 否则“—”；失败/未连接→破折号）；`apply_selected` 记录 LastApply（行号、时长、首尾差、成功）；成功应用清空供气告警并重置监视器；`paint_status` 两处占位改用实时标签；snapshot ui/status_last_apply.png（demo 实测 251 ms / 首尾差 37 ms）；201 tests；核对 FlowBar 为参考树死代码（仅声明未实例化），不构成行为差异 | P5-REPORT P5c 第二十八段；cargo test --workspace 201 passed |
| P5c 第二十七段 | 主窗口多尺寸矩阵：`MainLayout`（每帧记录 window/toolbar/workbook/logs/devices/status 矩形）+ `render_offscreen_with_layout`；测试 `ui_size_matrix_layout_invariants_and_snapshots`：List/Grid × (1120×720,1680×1000,1920×1080) 渲染并断言几何不变量（列宽比例、同列同宽、间距、状态条贴底、高度下限）与像素存在性（四设备色各≥20 采样像素、状态条有墨迹）；新增 docs/rust-verify/ui/matrix/ 6 张快照；200 tests | P5-REPORT P5c 第二十七段；cargo test --workspace 200 passed |
| P5c 第二十六段 | 扫描对话框补全：core `scan_context`（当前会话 enabled 设备→DiscoveredDevice 列表 + 占用端口集合，`main_window._scan_context`）+ `merge_known`（`_merge_known`：同 port+unit 行继承 connected/selected 与实时读数、缺失设备追加）+ 2 单测；`ScanState.known_devices/connected_ports`，真机 worker 跳过在用端口，`finish` 先合并；`open_scan_dialog` 计算会话上下文；`apply_scan_selection` 在拓扑变化且已加载工作簿时同步重载（日志“扫描结果已应用：已按新的设备与列映射重新加载工作簿”）；测试：已连接 demo 扫描行显示“已连接/Alicat Scientific (当前会话)/A 10v05…”，未连接行保持“未连接/(simulated)”，应用后“已加载”日志 +1 且 workbook 318 条，原样再应用不重载；ui/dialog_scan.png 刷新为已连接 4 行；199 tests | P5-REPORT P5c 第二十六段；cargo test --workspace 199 passed |
| P5c 第二十五段 | 网格态设备卡片状态着色/徽标/告警条（`grid_alert`：偏差优先、排除供气长文；`grid_badge`：在线复用 online_badge、离线 muted；`gauge_tone_color`：error 红/warn 琥珀/其余设备色；tile 侧轨 rail_color、表盘弧段与读数 gauge_color、设定值 sp_ink、图标下方状态徽标、右侧告警条 #FEECEC/#C0322F 或 #FEF3E2/#B54708）；snapshot ui/grid_alarm.png；197 tests | P5-REPORT P5c 第二十五段；cargo test --workspace 197 passed |
| P5c 第二十四段 | 扫描设备对话框（`scan_dialog.rs`：1120×620，状态行/演示徽章/重新扫描|取消扫描、两行帮助、不确定进度条、14 列表格含全选三态复选框与行勾选、滚轮滚动、应用连接主按钮；`ScanState` 工作线程 scan_ports_inner + poll/cancel；demo 同步）；core `scan_apply.rs`（`infer_role`、`connection_signature`、`apply_discovered` 移植 `_apply_discovered_devices`，8 单测）；`UiState.apply_scan_config/apply_scan_result`（demo 不落盘、真机 save_config；未变化保持连接；变化则重建引擎重连）；`Action::Scan` 打开对话框；`Dialog::Scan`；snapshot ui/dialog_scan.png；196 tests | P5-REPORT P5c 第二十四段；cargo test --workspace 196 passed |
| P5c 第二十三段 | 卡片状态着墨（`dim_color`、`flow_visual` 移植 `_flow_visual`/`theme.dim_color`；列表卡片侧轨随状态着色 离线灰 #CBD5E1/error #C0322F/warn #B54708/设备色；在线读数按 完美→设备色、有偏差→dim 色、告警/超满量程→红 #C0322F、无数据→灰；设定值字色 error/warn/muted/INK；迷你条同步着色）；snapshot ui/card_flow_visual.png，dim 色 4 组与 Python 参考值相等；185 tests | P5-REPORT P5c 第二十三段；cargo test --workspace 185 passed |
| P5c 第二十二段 | 卡片运行时跟踪接线：core `SettleTracker`（SETTLE_SECONDS=3.0，unknown/settling/converged/diverging/failed，3 单测）；`UiState.card_settle/card_recent/card_sig/supply_monitor/supply_warnings/supply_log_seen` + `update_card_tracking(now)`（每设备：供气监视 update/reset + 告警日志/解除日志；快照签名变化时 SettleTracker.update + 追加 mass_flow 至 recent，>60 去前 20）；`MainView::card_inputs_for` 把 settle/recent/supply_warning 传进 `card_strip_with`（徽标与提示条）；`reset_card_tracking`（断开清空）；snapshot ui/card_tracking.png；184 tests | P5-REPORT P5c 第二十二段；cargo test --workspace 184 passed |
| P5c 第二十一段 | 告警态设备卡片：core 新增 `view_state` 模块（`deviation_pct`、`build_card_state → CardState{online,connection,deviation_pct,flow_state,status_text,status_tone,alarms,gas_note,physics_hint,physics_warning}`，移植 build_device_view_state；7 单测）；UI `card_strip`/`online_badge`：告警优先于物理提示条（Error 红 #FEECEC/#C0322F、Warn 琥珀 #FEF3E2/#B54708、Info 蓝 #EEF4FF/#316CF4）、在线卡片状态徽标（告警/异常/重连中/离线）；`UiState.freeze_poll` 测试钩子；snapshot ui/card_alarm.png；180 tests | P5-REPORT P5c 第二十一段；cargo test --workspace 180 passed |
| P5c 第二十段 | 流动中设备卡片物理提示条（card_strip_hint：online+设备配置→velocity_mps+flow_unit_pair+physics_hint；列表卡片高度按需 +24px（STRIP_EXTRA_H），底部 18px 圆角 6 提示条：一致浅蓝 #EEF4FF/#316CF4、不一致浅橙 #FEF3E2/#B54708，10.5px 单行省略）；snapshot ui/card_flowing.png；172 tests | P5-REPORT P5c 第二十段；cargo test --workspace 172 passed |
| P5c 第十九段 | 提示条 Toast（ToastState/toast_rect/show_toast/paint_toast：深色 #101828 圆角 10 卡片，ok/warn/error/info 图标与配色，底边上方 68px 居中，到期清除；apply_selected/shut_all 接线）+ 设备卡片“设定流量”列随长实际值动态右移修正；snapshot ui/toast.png；171 tests | P5-REPORT P5c 第十九段；cargo test --workspace 171 passed |
| P5c 第十八段 | 工作表侧栏迷你地图（SheetRail）：sheet_groups/sheet_rail_visible/rail_bar_centers/rail_hit_index 纯函数 + paint_workbook 左缘 6 条圆角短条（当前组蓝 #316CF4、其余 #CBD5E1；悬停加宽加深+表名提示；点击选该表首行并滚动+日志）；snapshot ui_sheet_rail.png；170 tests | P5-REPORT P5c 第十八段；cargo test --workspace 170 passed |
| P5c 第十七段 | 日志滚动条可拖拽（scroll_from_thumb_drag 纯函数 + 轨道点击/滑块抓取/悬停加深色 + ResizeVertical 光标）+ 日志卡片宽度修正（left_bottom 右缘=左列右缘，右边框/圆角可见）；snapshot ui_logs_scrolled.png；169 tests | P5-REPORT P5c 第十七段；cargo test --workspace 169 passed |
| P5c 第十六段 | 暂存脚本随包证书与图标：build-release.ps1 复制 assets\alicat-root.cer、alicat-codesign.cer → _internal\assets\、alicat.ico → installer\；debug 冒烟 rc=0（payload.zip 5 文件 54474106B，zip 列表含两证书） | P5-REPORT P5c 第十六段；无应用代码改动，测试沿用 168 passed |
| P5c 第十五段 | release 构建与暂存实测：cargo build --release（app/setup rc=0；AlicatFlowConsole.exe 37.5MB、setup.exe 32.0MB、uninstaller.exe 31.6MB）+ build-release.ps1 -Profile release -SkipBuild 暂存（payload.zip 36.1MB 3 文件、installer\setup.exe+payload.zip）+ release 主程序 --gas-catalogue rc=0；staging 临时目录已清 | P5-REPORT P5c 第十五段；无代码改动，测试沿用 168 passed |
| P5c 第十四段 | 发布物暂存脚本 rust/packaging/build-release.ps1（构建/复用二进制→重命名卸载器→复制 config→setup --pack-payload→installer 目录）+ rust/README.md；debug -SkipBuild 冒烟通过（payload.zip 3 文件 54.5MB） | P5-REPORT P5c 第十四段；测试总数维持 168 |
| P5c 第十三段 | 诊断对话框隐藏项计数修正（按实际绘制卡片数 shown 计算“另有 N 项未显示”） | P5-REPORT P5c 第十三段；cargo test --workspace 168 passed |
| P5c 第十二段 | payload.zip 打包辅助：installer::pack_payload + setup --pack-payload（递归相对路径、Deflate 9、排序、空/缺失目录报错、CLI 退出码）；1 集成测试（打包→install 解压往返） | P5-REPORT P5c 第十二段；cargo test --workspace 168 passed |
| P5c 第十一段 | alicatd main_loop 改用 bus_select::make_bus（Modbus 配置的守护路径也走 ModbusBus）；STATUS 笔误修正 | P5-REPORT P5c 第十一段；cargo test --workspace 167 passed |
| P5c 第十段 | ModbusBus 接线：bus_select.rs（uses_modbus/make_bus，2 单测）用于 connect_real 直连回退；--modbus-probe/--modbus-setpoint-check/--modbus-hold-check/--modbus-tare-check CLI 落地（2 CLI 测试覆盖 ascii-only 跳过与无设备退出 2）；control_port 测试加固 | P5-REPORT P5c 第十段；cargo test --workspace 167 passed |
| P5c 第九段 | ModbusBus：ModbusTransport/RtuSerialTransport + ModbusBus 实现 FlowBus（寄存器常量、poll_device 组 Frame、set_setpoint、command/hold/cancel/shut、tare 旧式 999、read_info 固件/序列号、scan A–Z；6 内存从站单测） | P5-REPORT P5c 第九段；cargo test --workspace 164 passed |
| P5c 第八段 | 启动闪屏：MainView splash_until/paint_splash（600×400 白卡+阴影+品牌标+标题+360×5 进度条+状态+版本）、run_gui 1300ms 启用、snapshot_startup_splash（ui/startup_splash.png） | P5-REPORT P5c 第八段；snapshot_startup_splash |
| P5c 第七段 | 高 DPI：MainView.ui_scale + ctx.set_zoom_factor、--ui-scale 参数、离屏 125%/150% 快照（1750×1075、2100×1290） | P5-REPORT P5c 第七段；snapshot_high_dpi_125_and_150 |
| P5c 第六段 | 安装器 Shell Folders 注册表解析（expand_env_vars/parse_reg_query/query_shell_folder；Scope::detect 桌面/开始菜单优先注册表；3 个 lib 单测） | P5-REPORT P5c 第六段；cargo test --workspace 156 passed |
| P5c 第五段 | Excel 原生文件选择器（rfd 0.15）+ 诊断内联错误红字 | P5-REPORT P5c 第五段 |
| P5c 第四段 | 诊断 fix_hint 可点击动作接线（restart/reconnect/open_settings/open_device/port 保存配置） | P5-REPORT P5c 第四段；snapshot_tests 诊断修复测试 |
| P5c 第三段 | 诊断分析 diagnostics.rs（Finding/PortFix/match_candidates/propose_port_fix/analyze 全规则 + 5 单测）与 egui 诊断对话框（计数胶囊/严重级卡片/fix_hint/关闭，自检快照 dialog_diagnostics.png） | P5-REPORT P5c 第三段；snapshot_dialog_diagnostics |

## 未完成 / 已知差距（P6 切换前必须处理或明确接受）

### A. 功能缺口
1. **诊断**：P5c 第三段已移植 diagnostics.py（analyze 规则）+ 诊断对话框；P5c 第四段已接 fix_hint 动作（restart/reconnect/open_settings/open_device/port/port_options；port 类直接采用 new_port 或候选首项并保存；对话框底部已绘制内联错误红字；最多 8 条、打开时计算一次、无 Qt 对照图）。**控制口**：P5c 第二段已移植传输与命令层（state/set/zero/gas、10% 硬上限、hold≤30s、只读拒绝、审计、自动归零）；寄存器/表命令 reg/reg_same/ls/table/reg_write 已于 P5c 第二十九段在直连/demo 引擎落地（守护进程模式明确报不支持；真机未实测）。
2. **Modbus**：P5c 第一段协议层 + 第九段 ModbusBus（RtuSerialTransport + ModbusBus 实现 FlowBus，6 内存从站单测）+ **第十段接线**：bus_select.rs（全启用端口 modbus → ModbusBus，否则 AlicatBus）已用于窗口 connect_real 直连回退路径；--modbus-probe/--modbus-setpoint-check/--modbus-hold-check/--modbus-tare-check CLI 已实现（结构同 bench_check.py；ascii-only 路径有 CLI 测试）。**仍缺**：真实 Modbus 串口设备未测试（守护与直连的写入/调零/保位需当窗授权）；read_info 序列号暂放 InfoRead.control；raw_logger 未接。P5c 第十一段：alicatd main_loop 也已改用 bus_select（全部启用端口 modbus → ModbusBus）。
3. **UI 对话框/屏**：扫描设备对话框（C3；P5c 第二十四段已做 + 第二十六段补全会话合并/跳过已连接端口/应用后重载工作簿：离线渲染+线程桩+demo 应用流程验证；真机串口探测未实测）、提示条仅在应用/归零路径接入（P5c 第十九段）、流动中与告警态卡片（G3 后半）、网格多尺寸矩阵（G4 后半；P5c 第二十七段已做 List/Grid × 3 尺寸矩阵的不变量+像素断言，缺告警/悬停态矩阵与逐像素参考回归）、真实桌面高 DPI 125%/150% 验证（G18：P5c 第七段已加 --ui-scale 与离屏 125%/150% 快照；真桌面未验证）、真实桌面启动闪屏验证（G14：P5c 第八段已做同窗首帧闪屏+离屏快照；不是独立置顶窗口且无参考图）、--hover-verify 与 --auto-scan/--click-scan/--show-scan/--screenshot-size/--screenshot-delay 等开发钩子。**打开 Excel 已改用 rfd 原生文件选择器（P5c 第五段，未在真实桌面点击验证）**。
4. **主窗口细节**：状态条四态判定为简化规则（P5c 第二十八段已把“上次下发/首尾差”接真实 ApplyResult 数据；_headline_tone/set_health、完整状态机细节未移植）；raw_serial.log/session.json/condition_summary 窗口侧未写；Windows 原生任务栏图标/单实例激活旧窗口（relaunch/taskbar_icon/win_anim/thread_guard）未移植；高 DPI。
5. **安装器**：P5c 第六段已加 Shell Folders 注册表解析（Desktop / Programs / Common Programs，含重定向桌面；reg query 解析失败回退 env 路径，单测 3 个）；真实副作用（快捷方式/注册表/证书）实测、真实证书指纹解析、代码签名/图标资源（P5c 第十二段已加 installer::pack_payload + setup --pack-payload；P5c 第十四段已加 rust/packaging/build-release.ps1 暂存脚本（debug 冒烟通过）与 rust/README.md；P5c 第十六段：暂存脚本已随包 _internal/assets 两张证书与 installer/alicat.ico（debug 冒烟 5 文件 zip）；仍无 Authenticode 签名、无 ico PE 资源嵌入；P5c 第十五段已实测 release 构建（三 exe rc=0）与 -Profile release -SkipBuild 暂存（payload.zip 36115892 B / installer 31.9MB setup）及 release 主程序 --gas-catalogue rc=0）、--uninstall 无 --dir 查注册表、向导“立即启动”未 spawn、真实窗口外观/透明阴影未验证仍未做。

### B. 验证缺口
6. **真机/真实桌面**：未在 invictus 真实桌面弹出 eframe 窗口（离屏 wgpu 渲染为准）；未在 ustc-mw/valentines 真机扫描或运行（需用户当窗授权）；真实串口（AlicatBus）经 daemon/直连的设备读写、setpoint/tare/gas/stream 等写操作未执行；--link-watch/--setpoint-check/--residual-check 真机未跑。
7. **安装/卸载**：未在真实系统执行（仅 DryRun + 临时目录），未验证真实注册表/快捷方式/证书效果。
8. **Qt 安装器窗口对照**：无参考截图，仅按 ui.py 尺寸/文本/配色复刻并自检。

### C. P6 切换收口步骤（建议；详细草稿见 `P6-CUTOVER.md`）
1. 决定“必须补齐”与“明确接受”的差距清单（需用户确认；真机类需当窗授权）。
2. 补齐 P5c 第二段（diagnostics/control_port/ModbusBus+CLI）及用户认为必须的 UI 尾巴。
3. 在用户桌面上实际运行 Rust 窗口并截图与参考并排验收（--screenshot/--snapshot 可用，真窗需授权）。
4. 双跑对照（同配置、同 Excel、演示模式）：核心输出（self-test JSON、engine 测试、快照）一致性报告。
5. 更新部署/安装包构建设置与切换文档、退役旧 Python 入口（需用户点头，不在本会话擅动部署）。
6. 最终更新 CollabCenter PROJECT/LOG、关闭 R12 并把 goal 标 complete。