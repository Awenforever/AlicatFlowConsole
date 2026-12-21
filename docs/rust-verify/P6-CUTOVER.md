# P6 切换收口手册（草稿 · 待用户授权执行）

> 读者：项目维护者 / 操作员。用途：把 Rust 版 Alicat Manifold Vision 从 "功能基本齐备、离屏已验证" 推进到 "可替换旧 Python 部署"。
> 状态（2026-12-21 02:40 更新）：**P6 切换已在 ustc-mw 实际执行**（用户 2026-12-21 00:55 授权 1/2/3：仪表级验收留待用户在办公室现场做；真桌面屏幕级验收与旧 Python 部署切换已授权）。最终构建 = HEAD `11fc28d` + 3 项桌面验收修复（GUI 子系统去黑窗、load_workbook 写 cfg.excel.path、未连接列出已配置离线卡片）；machine 安装升级到 `C:\Program Files\Alicat Manifold Vision`（exe sha 前缀 7cafa1943223cae8）；生产配置取自旧 Python fix2（COM3=A He SLPM、COM4=B CH4 SCCM）写入 `C:\ProgramData\AlicatFlowConsole\config.json`；主入口=公共桌面/开始菜单/`C:\AlicatRig\启动 Alicat Manifold Vision.lnk` → Rust；回滚入口 `C:\AlicatRig\回滚 启动 Python 20261217-fix2.lnk` → 旧 Python exe（旧目录/数据未动）；备份 `C:\AlicatRig\_rust-backup-20261221\`；说明 `C:\AlicatRig\SWITCH-RUST-20261221.md`。真桌面交互验收（真实鼠标/键盘/屏幕像素，3 个 pass）已通过，详见 [REAL-ACCEPTANCE.md](REAL-ACCEPTANCE.md) §7。**仍未完成**：仪表级只读/写入验收（待仪表上电；通气类写入禁止）、其余 UI 细节（悬停态等）、代码签名/ico。
> 基线：分支 `rust-rewrite/2026-12`（P5c 第十一段后）、总账见 `docs/rust-verify/STATUS.md` 与 `P4-REPORT.md` / `P5-REPORT.md`。
> 事实日期：2026-12-20（Asia/Shanghai）。

## 1. 已具备的切换前证据

| 项 | 证据 |
|---|---|
| 单元/集成/CLI/快照测试 | `cargo test --workspace` → **167 passed**（app bin 24、cli 14、core 51、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 6 + wizard 2） |
| 视觉对照 | 离屏 wgpu 快照 18 张在 `docs/rust-verify/ui/`：主界面空态/演示+Excel 选中/网格/只读/小窗口 1120×720/高 DPI 125%（1750×1075）与 150%（2100×1290）、帮助/设置/设备/关于/诊断/启动闪屏、安装器欢迎/进度/完成与卸载确认 |
| 契约 | 配置 schema v1 读写、Excel 解析（calamine+合并单元格）、engine/simulator/daemon（JSON RPC 19 方法）、session logger、experiment stats、linkwatch/linkcheck/stream_probe、CLI 模式（gas-catalogue、port-report、scan、daemon、self-test、probe-hardware、residual-check、setpoint-check、link-check(-live)、link-watch、stream-probe、modbus-probe/tare/hold/setpoint-check、snapshot/screenshot/ui-smoke）、--control-port 回环控制口、安装/卸载静默 CLI 与 egui 向导 |
| 安全 | 只读安全模式贯穿 engine/daemon/control-port/diagnostics；默认不动部署/仪表；安装器默认仅 DryRun 测试 |

## 2. 切换前仍未完成 / 必须由用户拍板的项

1. **真桌面验证（需授权）**：在 invictus 真实桌面启动 Rust 窗口（eframe），观察标题栏/工具栏/工况表/日志/卡片/网格/对话框/闪屏/高 DPI 125%/150% 实际外观与交互；当前所有视觉结论来自离屏渲染。
2. **真机只读验收（需授权）**：连接真实 Alicat 仪表（ASCII 直连或 alicatd 守护或 Modbus）：`--probe-hardware`、`--self-test`、`--link-check*`、`--setpoint-check`（只读/回读）、`--modbus-probe`；任何写入类（`--setpoint-check` 写回、`--modbus-hold-check` 关阀、`--modbus-tare-check` 调零、UI 应用工况/全部归零/手动设定/改气体/调零）都必须逐项当窗授权。
3. **真实安装/卸载（需授权）**：用真实 payload 跑 setup 向导与卸载器（真实快捷方式/注册表/证书副作用、Shell Folders 重定向桌面）；当前仅 DryRun + 临时目录。
4. **未移植的 UI 细节**：FlowGauge 观察窗口放大/粒子动画与悬停/告警态多尺寸矩阵（主窗口 List/Grid × 3 尺寸矩阵与布局不变量 P5c 第二十七段已做；网格态状态着色/徽标/告警条 P5c 第二十五段已做；列表卡片：数值重叠 P5c 第十九段已修、物理提示条 P5c 第二十段已做、告警徽标与红色告警条 P5c 第二十一段已做、settle/recent/supply 运行时跟踪 P5c 第二十二段已接线、状态着墨 P5c 第二十三段已做；扫描设备对话框 P5c 第二十四段已做、第二十六段补全会话设备合并/跳过已连接端口/应用后自动重载工作簿：离线渲染/线程桩/demo 应用流程验证，真机串口探测未实测）、网格多尺寸矩阵（仅 1400×860 与 hidpi 缩放）、任务栏图标/旧窗口激活、确认对话框等（日志滚动条拖拽、工作表侧栏迷你地图、提示条 Toast 分别已于 P5c 第十七/十八/十九段实现）；对照参考 `docs/rust-ref/` 逐项决定 "补齐" 或 "接受差异"。
5. **其他已知差异**：`InfoRead.serial` 暂放 control；`CoreError::Protocol` 无独立状态码；Modbus `format_g4` 近似；RPC 帧为 4 字节长度+JSON（非 pickle）；`--hover-verify`（真实鼠标悬停抓屏）未移植；payload.zip 打包/签名链未移植。

## 3. 建议切换步骤（每步需用户确认后执行）

1. **冻结与备份**：记录旧 checkout `E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console` @ `refactor/compact-card-2026-12-01`（`3138d28`）与现有部署位置/配置快照；备份配置、实验统计、Excel 与数据目录（只复制，不修改）。
2. **双跑对照（不改部署）**：同一 config.example/生产配置、同一 Excel、演示模式与离屏：对比 Python 与 Rust 的 `--gas-catalogue`、`--port-report --port-report-json`、`--self-test --demo` 输出（字段/数值/状态文案），以及 `--screenshot` 与 `docs/rust-ref/` 参考图并排。
3. **真机只读验收（当窗授权）**：在目标主机运行 `AlicatFlowConsole.exe --probe-hardware` / `--link-check-live` / `--modbus-probe`（只读项），核对 A–Z 探针、固件/序列号、读数/类型/状态寄存器与旧版一致；记录串口占用与应用日志。
4. **真桌面 UI 验收（当窗授权）**：启动真实 eframe 窗口，逐屏核对 `docs/rust-verify/ui/` 与参考图；测试打开 Excel（rfd 原生选择器）、重新加载、扫描、设置/设备字段编辑保存、诊断与修复按钮、网格切换、只读模式、关闭/重开（单实例锁）；按用户意见修差异或记录接受。
5. **安装包构建与签名（待补）**：制作 `payload.zip`（Rust 三个二进制 + resources/assets）并按现有安装器打包流程产出 setup/uninstaller；在隔离测试机或临时目录先跑 `--silent --dry-side-effects`，再获授权后跑真实安装→启动→卸载→重装。
6. **切换入口与部署（当窗授权）**：按现有部署方式替换可执行文件/启动快捷方式；保留旧 Python 入口与回滚路径（指向 `3138d28` 构建产物）至少一个验收周期；更新部署文档与 CollabCenter PROJECT/LOG。
7. **收尾**：把本轮尚未完成项逐条关闭或书面接受；把 R12 关闭；最终读取 goal 并仅在所有验收证据齐全时标 complete。

## 3.1 双跑对照（已完成，2026-12-21）

- 见 [DUAL-RUN.md](DUAL-RUN.md)：`--gas-catalogue`、`--port-report --port-report-json` 逐字段一致；`--self-test` 除环境性字段（配置路径、时刻、apply_skew_ms 亚毫秒实测值）外逐字段一致。双跑发现并修复 `likely_holders` 自列问题（`portinfo::running_apps` 排除本进程 PID，2 个回归测试）。

## 4. 回滚

- 代码：旧 Python checkout 分支 `refactor/compact-card-2026-12-01` 保持不动（当前 `3138d28`），回滚即恢复旧入口/旧构建产物。
- 配置/数据：切换前复制的配置、实验统计、数据目录原样恢复；Rust 与 Python 配置 schema v1 兼容。
- 安装器：卸载器保留数据目录（默认）或按 `--remove-data`；测试机可整机快照回滚。

## 7. 切换后的构建迭代（2026-12-21）

| 时间 | 代码 HEAD | app sha256[0:16] | payload | 说明 |
|---|---|---|---|---|
| 02:35 | `b625a9f` | `7cafa1943223cae8` | `eb5c0a73b62d5e65` | P6 首次切换 |
| 03:34 | `5720e0a` / 文档 `44ec694` | `34c7286072411d61` | `81ea23f4ebd44cc8` | port-report `likely_holders` 不再自列 |
| 05:15 | `c25b991` | `8507a7e1ddddc1ec` | `61a03002ee9211e4` | 任务栏/窗口图标 + PE 图标资源 + VERSIONINFO + AppUserModelID |
| 06:13 | `b255359` | `936702bc55f14c97` | `bc7f7a786c761f83` | 只读药丸/degraded 闪烁/FlowGauge/MiniGauge/保温窗口+自动步进/session.json+raw logger（截至该 HEAD 的全部改动均已部署） |
| 07:10 | `e813ba1` | `a74e733cb791d1d7` | `d8139c9ea3b382ec` | 每表可见列子集（ui_sheet_columns 非交互契约）、ExcelImportDialog 导入预览与选择列对话框、显示列重开、重新加载走对话框、定位当前工况、applied 标记随加载/改列清除（REAL-ACCEPTANCE §7.10） |
| 08:30 | P5c 第四十五段 | `0f11d02fbd63f224` | `addb888e8ab2b10f` | Windows 任务栏按钮图标修复（P5c 第四十五段：taskbar_icon.py + win_anim.py 移植——ExtractIconExW + WM_SETICON + SetClassLongPtrW 窗口类图标；eframe setter 惰性）；REAL-ACCEPTANCE §7.12 |
| 08:41 | P5c 第四十六段 | `491c09fdf5d4487d` | `3d994c3f39f7ea7e` | Authenticode 签名构建（sign-build.ps1：app/uninstaller 签后打 payload，setup 再签；安装 exe 在 ustc-mw 验证 Status=Valid，Signer CN=Alicat Lab，DigiCert 时间戳）；REAL-ACCEPTANCE §7.13 |

每次均以 `setup.exe --silent --scope machine` 升级到 ustc-mw（rc=0，含 certificate 步骤）并复核 VersionInfo、`--port-report`（GameViewer* 仅此、COM3/COM4 open_ok）、配置 sha `F1787D3A535C30D5` 不变、staging 删除、进程 0；详见 REAL-ACCEPTANCE.md §7.7–§7.9。
