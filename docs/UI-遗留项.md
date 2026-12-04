# UI / 功能遗留项（residual）

| ID | 现象 | 期望 | 状态 |
|---|---|---|---|
| R1 | unknown 角色图标偏大、灰色 | 与其它角色图标等视觉重量、使用醒目颜色 | **已处理**：固定琥珀色 #B54708、画布 12px |
| R2 | 网格卡片气体名后的单位被挤成省略号/消失 | 只显示 `Unit *` 且必须可读 | **已处理**：按 `Unit X` 文本宽度设最小宽度，布局不再压缩它 |
| R3 | 窗口标题贴边 | 左侧留白 | **已处理**：标题前加两个空格（窗口标题由系统绘制，只能改字符串） |

## 新增遗留（本轮讨论）

| ID | 内容 | 建议 |
|---|---|---|
| R4 | ~~设定值方言按 Unit ID 硬编码~~ **已实现**：新设备默认 `auto`，连接时用只读 VE 应答探测（10v23→明文，GP07→刻度），结果写入日志与 `dialect_notes`；模拟器补齐同一探测 | 剩余：结果不写盘（每次连接重新探测，代价一次事务）；**wmw 真机已验证**：B=明文、A/E=刻度 |
| R5 | ~~表压零点的重连策略~~ **已确认**：零点=每次建立连接（首次或重连）后连续 N 秒读数的平均；重连即重取。实现：恢复连接时清空旧零点并在生成快照前重新开窗；样本间隔 > `ZERO_GAP_S`（2 s）窗口重启 | 代码与测试已按此收敛 |

## 说明

- R4 已确认：A/E 为 GP07 老固件，只认刻度写；B/F 为新固件，认明文写。将来任何新设备都不应手工配置方言。
- R5 现状：每次连接/重连后从该设备第一个压力样本开始计时，窗口 8 秒或 60 个样本，期间用滑动均值；重连会先清空旧零点。


## 台架相关 residual（2026-11-22 夜，台架不可达）

台架 `desktop-vilq6f0`（100.97.69.64）状态：Tailscale offline（last seen 3m），ICMP 3×timeout，SSH 22 timeout，`tailscale ping` 无回包 → 视为关机。以下必须在台架开机后做：

| ID | 事项 | 离线已完成的部分 |
|---|---|---|
| D1 | 真串口：扫描 → 连接 → 设定下发 → 断连恢复 | **PASS（2026-11-23 17:12，3/4 设备）**：B/A/E 全部 5/5 在线（31–47 ms）；三台同一设定值回写并读回 0.0 校验通过（含 GP07 刻度方言）；断开重连后 3 台恢复。C2H4/F 由操作员拔除 |
| D2 | daemon 长跑内存（曾报 2.2 GB） | **PASS（3 设备 10 分钟）**：WS 39.4→39.5 MB、private 24.9→25.8 MB、CPU 0.5 s，无尖峰 |
| D3 | `io_daemon` 默认随窗口启动 | **决策已定**：台架演练（D1/D2/D4）通过后改默认开启；之前保持关闭 |
| D4 | daemon 模式“已恢复”提示 | 单测覆盖；**需交互桌面会话确认**（台架当前无 GUI 会话） |
| R5 | 表压零点重连策略 | **已决定**：重连算连接，重连后重新取零点；代码与测试已完成 |
| M1 | Modbus 支持 | **全部 PASS（wmw）**：读（从站 1、types=[2,3,4,5,37,9]）、FC16 设定值、Hold Valve（HLD 可见并取消）、调零（修正为 PDU 999 写 + 状态位 1200 轮询） |


## 台架环境观察（2026-11-23）

- 仅 **COM12**（FTDI，S/N ABBCDSQPA）存在；COM11 与 COM13 适配器未接入 → 4 台中只有 CH4 Unit B 在线。
- R4 自动方言在真机 B（10v23）上识别为“明文”。
- Modbus 从站地址默认 **1**，与 ASCII Unit 字母无关（B 也在 1）。


## 字体嵌入（2026-11-23 合并）

- 合并 fix/macos-font-paths（7df7f11）：`.app` 内从 `Contents/Resources` 探测字体；`assets/fonts` 注册全部 ttf；CJK 栈首选 `Invictus Sans SC`（6 个字重）。
- Windows 验证：`tests/test_font_paths.py` 4/4、相关 UI 测试 14 项通过；打包后 `_internal/assets/fonts` 共 9 个字体（63.8 MB）；exe 截图正常。
- 体积：assets/fonts 63.8 MB；dist 161.1 MB；zip 82.9 MB（原约 45 MB）。如要减重可只留 Regular/Medium（约 -44 MB）。
- **macOS 真机打包验收未做**：当前环境没有 Mac/Apple 硬件。验收项：`.app/Contents/Resources/assets/fonts` 含 6 个 ttf；stderr 无 `alicat: could not register bundled font(s)`；界面中文使用 Invictus Sans SC。


## 台架状态（2026-11-23 17:40 之后）

- 台架再次离线（Tailscale last seen 12m），r62（含 Modbus 重试）未部署；复电后先跑：modbus-probe → modbus-setpoint-check → modbus-hold-check。
- R4 自动方言已真机验证：B(10v23)=明文、A/E(GP07)=刻度。


## 测试机迁移（2026-11-23 晚）

- 台架 `100.97.69.64` 已无法复电；设备实体转移至 **ustc-wmw**（见 `docs/ustc-wmw-测试机准备.md`）。
- FlowVision 旧版 2.0.23 与新版 2.2.1 已在 ustc-wmw 安装并启动测试通过；逆向已完成（`docs/re-flowvision/`），实现按批准清单落地。
- AlicatFlowConsole 已部署到 ustc-wmw 并通过 `--self-test`；硬件到场后按 D1→D2→Modbus→D4 顺序跑。


## 2026-11-25 清理轮（非 UI 收尾 + 12:51 清单）

**已完成并全量验证**

- 网格卡片告警条：改为先量仪表盘实际绘制顶部，空白够就用“设定值与仪表盘之间的空白”居中；不够就把条放进设定值行的右侧空白（不再压住设定值，也不再遮仪表盘/不增高卡片）。
- 切工况：先播左端指示条动画，再在动画结束后执行 apply，避免总线写入阻塞动画导致卡顿。
- 状态栏：右侧统计标签宽度随文本收紧（清掉旧的最小宽度），所有分隔符恢复等距。
- 串口协议下拉框改用 FlatCombo（此前的原生 QComboBox 是“丑下拉框”来源）。
- 来源列绑定声明单位后立即刷新单元格样式（超限染色/可编辑不必等下一轮刷新）。
- 崩溃策略收敛为两项（zero 默认 / keep），删除 hold；hard_shut 恒为 True；Excel 换算只做一次（绑定时的 scale）。

**仍需确认/未完成**

- 窗口底部被遮挡（Windows/桌面工具可用区差异）未复现；需在 wmw 真机截图确认后处理。
- 告警条位置已用 offscreen 截图验证；真机字体/缩放下的位置待目视确认。
- 超限单元格浅红/可编辑依赖真实 Excel 关联列，需用台账文件验证。

## wmw 实机状态（2026-11-25）

- FlowVision 2.0.23 与 2.2.1 均能启动（2.2.1 WS≈157 MB）。
- 串口：COM3（Prolific）载 A(He)+E(Air)，COM4（FTDI，S/N ABBCDSQPA）载 B(CH4)；三台均在线并通过 probe/设定回写/daemon。


## wmw 上电后实机验证（2026-11-25 12:04-12:17）

| 项 | 结果 |
|---|---|
| 扫描 | COM4=Unit B(CH4)、COM3=Unit E(Air)；Unit A(He) 未出现 |
| probe | 2/2 在线；B 方言=明文、E 方言=刻度；8.27 s |
| setpoint-check | B/E 均回写 0.0000 并读回校验通过 |
| Modbus probe | 从站 1 可读，设定/状态寄存器正常 |
| Modbus setpoint | before=0、readback=0、verified=true |
| Modbus Hold | held 状态出现 HLD，cancel 后恢复空状态，ok=true |
| daemon 10 min | WS 40.9→41.1 MB、private 26.1→26.2 MB、CPU 1.4 s，平稳 |
| FlowVision | 2.0.23/2.2.1 均可启动 |

仍缺：Unit A(He) 未上电/未接线；D4 GUI“已恢复”提示未做（需交互桌面目视）。


## 三设备复测（2026-11-25 13:02-13:14）

He 通讯线重插后：Unit A(He) 出现在 COM3，与 Air(E) 共链；CH4(B) 在 COM4。

| 项 | 结果 |
|---|---|
| probe | **3/3 在线**；B=明文、A/E=刻度 |
| setpoint-check | 三台均回写 0.0000 并读回 verified |
| daemon 10 min | WS 41.2→41.3 MB、private 26.6→26.7 MB、CPU 1.6 s，平稳 |
| 桌面启动 | 1920x1080 下窗口完整可见，底部未被任务栏遮挡（wmw 实测截图） |
| D4 | 桌面自动化启动 GUI 后未自动连上 daemon（显示未连接/尚未扫描设备），弹窗未被触发；需按正常流程连接设备后再验证 |


## D4 复核（2026-11-25 13:32，wmw 交互桌面）

- 通过计划任务在 wmw 的 session 1 启动 GUI，再强杀；下次启动时运行日志出现 **“上次运行未正常退出，已重新接管设备；设定值请确认后再继续。”**（告警 1 条），恢复提示链路生效。
- 截图：runtime/d4/shots2/connected.png（含该告警行）。toast 在窗口显示后 1.2 s 弹出、8 s 消失，截图时已过窗口期。
- 结论：D4 PASS（以日志与代码路径为证；toast 可见性由既有单测覆盖）。


## H1–H5 实机 residual（2026-11-25 13:46-13:55，wmw）

| 项 | 结果 |
|---|---|
| H1 流量调零 $$V | **PASS**：B/A/E 均返回完整帧，零点变化可读，总量 total 不变 |
| H1 压力调零 $$P | **不支持**：B 返回空/`?`，A/E 0.45 s 超时（GP07 固件无此命令） |
| H2 改气体 | **B PASS**：CH4→N2 回读 N2、恢复 CH4 回读 CH4；A/E 拒绝 `$$W125`（GP07 不支持寄存器写） |
| H4 counts 紧急归零 | **命令路径 PASS**：A/E 按 counts 方言发 0，回读 0；因本来已零，未见动态变化 |
| H5 Modbus tare | **部分**：命令 4 有应答但状态=4（设备拒绝），未完成调零 |

本轮同时修掉两个真实缺陷：PyInstaller 未打包 `alicat_console/data/alicat_gases.json`（导致 exe 里所有气体名都“不在气体表”）；`set_gas` 手拼 `E$$W125=7` 少了 FlowVision 的空格（改为 `build_register_write`）。


### 单位/气体真机复核（2026-11-25 14:35）

- H2 全部 PASS：B(CH4→N2→CH4)、A(He→N2→He)、E(Air→N2→Air)，帧回读一致。
- 气体寄存器按固件分：10v23=125，GP07=46（此前统一用 125 是 A/E 失败的原因）。扫描/连接时由固件自动选择（`gas_register_for_firmware`），显式配置优先。
- 单位：三台均无写单位能力；代码里 `set_units` 改为显式拒绝，显示单位只走软件换算。


## H1/H5 复核（2026-11-25 14:47-14:55，逆向后修正）

- **H5 Modbus 调零 PASS**：FlowVision 的 `SpecialCommand(4,1)` 用 PDU 999 写两个 ushort，然后轮询设备状态寄存器 1201–1202（PDU 1200）的“调零运行中”位。此前我把运行位读成 PDU 1201（偏一），并把通用状态块当成命令结果，才出现“状态 4”。修正后命令完成、回读 ok。
- **H1 压力调零**：对 B/A/E 发 `$$P` 在 450 ms 与 1500 ms 均无应答；FlowVision 自己也是 500 ms 超时（`Pressure.Tare()`），同帧格式的 `$$V` 正常。结论：这三台 MFC 只支持流量调零，压力调零不是它们的能力（H1 的验收项“流量零点/总量不变”已全部 PASS）。
- 代码修正：`ModbusBus.tare_device` 改走 old-style 两寄存器命令 + 1200 运行位轮询；ASCII 调零超时提到 1500 ms。


## H6 传输恢复（2026-11-25 15:22-15:25，wmw，物理拔插 He 线）

单进程 `--link-watch` 记录到完整边沿：

| t (s) | 设备 | 状态 | 证据 |
|---|---|---|---|
| 60.7 | He/A | 掉线 | `应答不完整：收到 47 字节但没有结束符`（失步/残帧，被正确丢弃） |
| 72.5 | He/A | 恢复 | 无需重启进程，无需重开串口 |
| 73.6 → 82.7 | He/A | 再次掉线→恢复 | 接触抖动期间继续自愈 |

**H6 PASS**：打开握手/失步排空/重连均在同一会话内完成，未出现脏帧卡死，也未触发重开串口。

## U4 累计列显隐（2026-11-25）

- 设备与数据源仪表盘的“累计”列改为按可用性显隐：没有任何设备提供累计值时，表头与行单元格都不占宽度。


## 收口（2026-11-25 17:10）

- 三台设备在 wmw 全部在线：A(He)+E(Air)/COM3、B(CH4)/COM4；probe、设定回写、方言、daemon 10 分钟均 PASS。
- H1 流量调零三台 PASS；压力调零 `$$P` 三台均无应答（FlowVision 同命令同超时），登记为设备无此能力。
- H2 改气体三台 PASS（寄存器按固件：10v23=125、GP07=46），写后帧回读一致。
- H5 Modbus 调零 PASS（PDU 999 两 ushort + 状态寄存器 1200 运行位轮询）。
- H6 物理拔插 PASS（残帧丢弃、自动恢复、无需重开串口）。
- 单位：所有设备均无写单位能力，`set_units` 显式拒绝；显示单位仅为软件换算，下发数值永远按设备单位换算。
- D4 PASS（恢复提示写入运行日志；toast 由既有单测覆盖）。U4 完成；U7（保温进度环/跳过按钮）留待真实实验后决定。


## 2026-11-25 晚 UI 修复（操作员 7 项）

- 设置窗口慢：每次关闭后在后台重建一个热实例；下次打开直接复用（首次仍是冷构建）。
- 协议下拉框：用 Show/Hide 插桩复现了两种故障——选择后 30/120/300 ms 再点会被旧 400 ms 抑制器吞掉（600 ms 才恢复）；120 ms 内双击出现两次 showPopup 而没有 hide。改为自维护 `_opened` 状态、抑制器只覆盖同一按下的那一轮事件，并在弹出后校正高度。插桩复测：单击 1 次 show；120 ms 双击 show→hide；选择后 30/120 ms 再点均能重开。
- 表格内下拉框：FlatCombo 先填不透明白底，表格选中行改为透明（不再透出蓝色选区）。
- 设备与数据源 dashboard：离屏重复打开 8 次未复现消失；已给设备表设置最小高度并保持可见。若现场仍出现，请截图。
- 卡片单位：移除可点击单位菜单（`UnitButton` 改为只读标签），显示一律取设备回读单位；换算仍由软件完成。
- 压力调零：删除 engine/bus/bench 中的 `tare_pressure` 路径（三台 MFC 均无应答）；流量调零保留。


## 2026-11-26 网格卡片内尺寸不一致

- 现场截图：两列卡片外框同宽同高，但右列仪表/读数明显比左列大（约 14%），即每张卡内部缩放比例不同。
- 未能在离屏/真实桌面 probe 复现（4 张卡在 900/950/1200/1500/最大化宽度下 scale 全一致）；按“某张卡 apply 失败或 resize 后未重算”处理。
- 修复：`_sync_grid_heights` 在卡片尺寸变化时也强制重算 scale（不再只看数值差），单卡失败只记日志不拖累其它卡；窗口 resize 落定后调用 `CardBoard.normalize_scales()`，清掉每张卡的 `_applied_scale` 后统一重算并重排。


## 2026-11-26 dashboard 闪空与表格选区底色

- dashboard 闪空根因：`_refresh_dashboard` 先删除全部行再重建；任意一行构造异常（快照 data_table 形状异常）都会让整块保持在空状态，直到下一次轮询成功——现场看到的就是“一会消失一会出现”。改为先构建完整一批行、全部成功后才整体替换；单行失败降级为占位行并记日志。离屏连续 40 次 refresh，`_dash_rows` 从未为 0。
- 单元格蓝色：全局 `QTableView/QTableWidget::item:selected*` 改为透明，FlatCombo 自身填不透明白底；离屏像素检查选中行单元格为 `#F2F4F7`（不再是蓝色）。


## 2026-11-26 Excel 后网格尺寸不一致 / 扫描窗口闪小框

- 网格复现（手动网格 + 加载工况表）：导入后 `_rebuild_cards` 重建卡片，但棋盘宽度未变，没有触发 `resizeEvent`，新卡停在设计尺寸——实测三张卡高度 282/184/208、`_applied_scale=0`、gauge 152/72/78，与现场截图一致。修复：`CardBoard.set_order()` 在 grid 模式重排后立即 `_sync_grid_heights` + `_enforce_grid_geometry`；复测所有卡 487×360、scale 1.622、gauge 354×230。
- 扫描窗口小框：`DeviceScanDialog` 在 `showEvent` 里才 attach macOS chrome，改变了 window flags，Windows 已在平台默认尺寸映射过一帧——这就是闪的小窗口。改为构造期 attach chrome，窗口在最终尺寸前保持 opacity 0，60 ms 后 `_reveal()` 再显示；5 ms 采样的原生窗口矩形（show 路径 100 帧、点击路径监控）全部为 1120×620（150% DPI 下 1680×930），无小帧。

## 2026-11-30 基线冻结与扫描窗口

- 全局设置：下拉框统一为 `CleanCombo`，字段 H=33、弹层行 28、选中/悬停指示条 20 并留边；表格内点击开/关与滚动不再截断指示条动画。
- 启动：启动画面显示 logo/进度；设置与设备设置提前预热；主窗口在 splash 结束后才 show；启动阶段的扫描/诊断预热因交互变慢已撤回。
- 设备设置：期望气体与设备卡片同源（`gases.gas_names()`）、不可编辑；单位改为只读字段，修复重影。
- 对话框按钮 hover/pressed/focus 文字颜色统一；设置/设备/诊断/扫描关闭后清除状态栏 status tip。
- 扫描设备窗口：移除唯一的 ctor `attach_mac_chrome` + `exec` 内 `fit_before_show`/DWM 禁用路径，改为与全局设置、诊断相同的默认 MacDialog 首次显示路径。**仍需真机确认 200×110 小窗是否消失。**


## 2026-12-01 扫描小窗根因与冻结

- 根因：`DeviceScanDialog` 的 `demo_label` 在 `QHBoxLayout` 尚未安装到 dialog 时被 `setVisible(True)`，无父 QLabel 短暂成为顶层窗口；WinEvent 抓到 `Qt693QWindowIcon 202x97`，Qt Show 监控抓到 `QLabel '演示模式' (960,461,65,21) parent None`。
- 修复：`QLabel("演示模式", self)`，构造时即有 parent；可见性在布局安装后设置。复测 Qt Show 监控不再出现顶层 label；操作员确认真机扫描小窗消失。
- 同时撤销“启动时预建扫描原生壳”的实验，启动阶段不再额外构造扫描窗口。
