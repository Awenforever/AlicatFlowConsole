# UI / 功能遗留项（residual）

| ID | 现象 | 期望 | 状态 |
|---|---|---|---|
| R1 | unknown 角色图标偏大、灰色 | 与其它角色图标等视觉重量、使用醒目颜色 | **已处理**：固定琥珀色 #B54708、画布 12px |
| R2 | 网格卡片气体名后的单位被挤成省略号/消失 | 只显示 `Unit *` 且必须可读 | **已处理**：按 `Unit X` 文本宽度设最小宽度，布局不再压缩它 |
| R3 | 窗口标题贴边 | 左侧留白 | **已处理**：标题前加两个空格（窗口标题由系统绘制，只能改字符串） |

## 新增遗留（本轮讨论）

| ID | 内容 | 建议 |
|---|---|---|
| R4 | ~~设定值方言按 Unit ID 硬编码~~ **已实现**：新设备默认 `auto`，连接时用只读 VE 应答探测（10v23→明文，GP07→刻度），结果写入日志与 `dialect_notes`；模拟器补齐同一探测 | 剩余：结果不写盘（每次连接重新探测，代价一次事务）；**真机验证待台架开机** |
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
| M1 | Modbus 支持 | **读 PASS**：从站 1/10v23，types=[2,3,4,5,37,9]；FC16 设定值回写 14:58 曾 PASS，17:40 复测出现“应答超时”；已加读/写各一次重试，**待台架复电后复测**；Hold Valve 命令待复测 |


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
- FlowVision 旧版 2.0.23 与新版 2.2.1 已在 ustc-wmw 安装并启动测试通过；**逆向暂不开始**，等 residual 收尾后再说。
- AlicatFlowConsole 已部署到 ustc-wmw 并通过 `--self-test`；硬件到场后按 D1→D2→Modbus→D4 顺序跑。
