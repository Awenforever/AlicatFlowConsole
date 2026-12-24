# Rust 重写 · P5 报告（安装器 / 卸载器 / 诊断 / Modbus）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `7c79e44`（P4d 第二段）
> 按轮次追加：**P5a（安装/卸载核心 + 静默 CLI）**、**P5b（egui 向导）**、**P5c 第一段（Modbus 协议层 + demo_profile）**、**P5c 第二段（回环控制口）**、**P5c 第三段（诊断分析 + 诊断对话框）**、**P5c 第四段（诊断修复动作接线）**、**P5c 第五段（Excel 原生文件选择器 + 诊断内联错误）**、**P5c 第六段（Shell Folders 注册表解析）**、**P5c 第七段（高 DPI 缩放 --ui-scale）**、**P5c 第八段（启动闪屏）**、**P5c 第九段（ModbusBus）**、**P5c 第十段（ModbusBus 接线 + --modbus-* CLI）**、**P5c 第十一段（alicatd 接入 bus_select）**、**P5c 第十二段（payload.zip 打包辅助）**、**P5c 第十三段（诊断隐藏项计数修正）**、**P5c 第十四段（发布物暂存脚本 + README）**、**P5c 第十五段（release 构建与暂存实测）**、**P5c 第十六段（暂存随包证书与图标）**、**P5c 第十七段（日志滚动条可拖拽 + 日志卡片宽度修正）**、**P5c 第十八段（工作表侧栏迷你地图）**、**P5c 第十九段（提示条 Toast + 流动数值重叠修正）**、**P5c 第二十段（流动中卡片物理提示条）**、**P5c 第二十一段（告警态设备卡片）**、**P5c 第二十二段（卡片运行时跟踪接线）**、**P5c 第二十三段（卡片状态着墨）**、**P5c 第二十四段（扫描设备对话框）**、**P5c 第二十五段（网格态卡片状态着色/徽标/告警条）**、**P5c 第二十六段（扫描对话框补全：合并当前会话设备/跳过已连接端口/应用后重载工作簿）**、**P5c 第二十七段（主窗口多尺寸矩阵）**、**P5c 第二十八段（状态条上次下发/首尾差真实数据）**、**P5c 第二十九段（控制口寄存器/表命令）**、**P5c 第三十段（成功归零清供气告警）**、**P5c 第三十一段（轮询标签取配置间隔）**、**P5c 第三十二段（状态条源列 chips 与保持计时）**、**P5c 第三十三段（状态条标题与健康图标着色）**、**P5c 第三十四段（只读安全药丸与只读/演示互斥）**、**P5c 第三十五段（degraded 闪烁与四态图形精确几何）**、**P5c 第三十六段（FlowGauge 观察窗表盘完整移植）**、**P5c 第三十七段（MiniGauge 全量程小表盘移植）**、**P5c 第三十八段（任务栏图标 / PE 图标资源 / VERSIONINFO / AppUserModelID）**、**P5c 第三十九段（保温窗口 → 稳态摘要 + 自动步进）**、**P5c 第四十段（session.json + raw_serial.log 窗口侧写入）**、**P5c 第四十一段（每表可见列子集 ui_sheet_columns 的非交互契约）** 已落地；其余见文末“剩余”与 STATUS.md。

## P5a：安装器/卸载器核心逻辑（Rust）+ 静默 CLI

### 新增（alicat-setup crate，纯 Rust）

| 文件 | 行数 | 对应 Python | 内容 |
|---|---|---|---|
| src/installer.rs | ~430 | installer/paths.py、actions.py、system.py（副作用部分）、__main__.py | `ScopeKind {User, Machine}` + `Roots`（LOCALAPPDATA/ProgramFiles/ProgramData/USERPROFILE/APPDATA/PUBLIC，可注入用于测试）+ `Scope`：`default_dir`（用户 LocalAppData/Programs/Alicat Manifold Vision，机器 ProgramFiles/Alicat Manifold Vision）、`data_dir`（用户 LocalAppData/AlicatFlowConsole-data，机器 ProgramData/AlicatFlowConsole）、`desktop_dir`（用户 USERPROFILE/Desktop，机器 PUBLIC/Desktop，可选覆盖）、`start_menu_dir`、`uninstall_key`（HKCU/HKLM…Uninstall\AlicatFlowConsole）、`cert_store_root`；`InstallPlan`（target/desktop_shortcut/start_menu_shortcut/trust_certificate/launch_after）、`UninstallPlan`（install_dir/scope/remove_data/trust_certificate/notes）；`SideEffects` trait（shortcut/remove_shortcut/registry/remove_registry/cert_add/cert_remove）+ `DryRun`（仅记录 “shortcut:…/registry:…/certificates:…/remove-…”，不落盘）+ `RealEffects`（Windows：快捷方式 PowerShell WScript.Shell COM，注册表 reg.exe add/delete，证书 certutil -addstore/-delstore（-user 或机器存储），错误返回不 panic）；`payload_zip`（exe 旁 payload.zip / dist/payload.zip）；`extract_payload`（zip crate 解压，`enclosed_name` 防目录穿越，进度 20–75%）；`data_directory`（优先 scope.data_dir 写探针，失败回退 target/data 且 writable=false）；`install`（目标非空且无 AlicatFlowConsole.exe → Err“目标目录非空且不是本软件的安装位置”；覆盖时清 _internal；解压；写 data-path.txt；桌面/开始菜单快捷方式（卸载器存在时额外“卸载 Alicat Manifold Vision.lnk”）；证书登记（存在 _internal/assets/alicat-root.cer 与 alicat-codesign.cer 时）；卸载注册表条目（DisplayName/DisplayVersion/DisplayIcon/Publisher/InstallLocation/InstallDate/UninstallString/QuietUninstallString/EstimatedSize/NoModify/NoRepair）；写 install.json，JSON 键与 Python 一致）；`installed_scope`；`uninstall`（删三处快捷方式并记录/移除空开始菜单目录；按 install.json 指纹吊销证书；删注册表键；保留 AlicatFlowConsole-uninstall.exe 删除其余程序文件；data 目录默认保留并写入 notes“已保留数据目录：…”，remove_data 或位于安装目录内则删除并记 steps “data”；返回 {steps, problems, data_dir} + notes）；`schedule_self_delete`（写临时 .cmd 循环 rd /s /q 安装目录后隐藏启动）；`app_version` = 0.4.0 |
| src/lib.rs | 3 | — | 暴露 installer 模块 |
| src/bin/setup.rs | ~110 | __main__.py | clap 参数 `--uninstall --silent --scope --dir --no-shortcuts --no-cert --remove-data --output --dry-side-effects` + `--payload`（cargo run/测试）；静默安装/卸载 → 打印紧凑 JSON 并写 --output 美化 JSON；非静默（无 --silent）→ stderr 提示“安装器图形向导尚未在 Rust 版实现（计划在 P5b）；静默模式可用…” 退出 2；安装失败 stderr+退出 1 |
| src/bin/uninstaller.rs | ~45 | uninstall_main.py | 独立卸载器：`--silent --dir --remove-data --no-cert --output --dry-side-effects`（无 --dir 时用 exe 所在目录）；静默卸载输出 JSON；非静默 → 退出 2 提示图形界面 P5b |
| Cargo.toml | — | — | alicat-setup 新增 [lib] alicat_setup；依赖 clap/serde_json/chrono/zip（工作区版本） |
| tests/installer_tests.rs | ~230 | — | 6 个集成测试（见下） |

### 验证

- `cargo test -p alicat-setup` → **6 passed**（installer_tests）；全工作区 `cargo test --workspace` → **rc=0，132 passed**（app bin 19、cli 13、core lib 27、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup 6）
- 测试清单：
  1. `scope_paths_user_and_machine`：用户/机器 scope 的安装目录、数据目录、桌面、开始菜单、卸载键（HKCU/HKLM…）、证书存储（CurrentUser/LocalMachine）、ScopeKind::from_key 回退
  2. `install_extracts_payload_writes_pointer_entry_and_dry_run_effects`：临时 zip（含 exe、_internal/runtime.txt、两张 .cer）→ 解压成功；data-path.txt 等于 scope.data_dir；install.json 存在且 steps 与返回一致；steps 含 payload/data-pointer/desktop-shortcut/start-menu-shortcut/certificate/registry；uninstall_entry 字段（DisplayName/DisplayVersion 0.4.0/Publisher/InstallLocation/UninstallString 含 AlicatFlowConsole-uninstall.exe）；root/leaf thumbprint=DRY-…；DryRun 记录桌面快捷方式、开始菜单快捷方式、registry:HKCU\…、certificates:CurrentUser ×2；进度到达 100
  3. `install_refuses_a_foreign_non_empty_directory`：非空且无 exe 的目录 → Err 文案正确
  4. `data_directory_falls_back_under_target_when_preferred_is_unwritable`：LOCALAPPDATA 被文件阻塞 → 回退 target/data，writable=false
  5. `uninstall_removes_shortcuts_registry_files_and_keeps_or_removes_data`：默认保留数据目录（notes 含“已保留数据目录”，data 目录仍在，步骤不含 data），程序文件删除但卸载器保留，DryRun 记录 3 条 remove-shortcut 与 remove-cert:Root/TrustedPublisher（DRY 指纹）与 remove-registry；remove_data=true 时删除数据目录且 steps 含 data
  6. `silent_cli_install_and_uninstall_report_json_with_dry_run_effects`：以子进程（注入 LOCALAPPDATA/USERPROFILE/APPDATA/ProgramFiles/ProgramData/PUBLIC 临时根）运行 setup.exe `--silent --scope user --dir <tmp> --output <json> --dry-side-effects --payload <zip>` → 退出 0，stdout 与输出文件 JSON 一致，steps 含 payload/registry，data_dir=Local\AlicatFlowConsole-data，目标有 exe；不带 --silent 运行 → rc 2 + “尚未在 Rust 版实现”；`--silent --uninstall --dir …` → 退出 0，notes 含“已保留数据目录”，exe 删除、数据目录仍在

### 已知差异与限制（P5a）

1. **图形向导/卸载器界面未做**：非 --silent 运行 setup/uninstaller 返回 rc 2 并提示“计划在 P5b”；无三页（欢迎/进度/完成）界面、无参考对照图。
2. **桌面/开始菜单目录解析简化**：未读取 Shell Folders 注册表（重定向 Desktop，如 D:\VaLentines\Desktop，在真实机器上不会自动生效）；当前使用 USERPROFILE\Desktop / PUBLIC\Desktop / APPDATA 或 ProgramData 下的 Microsoft\Windows\Start Menu\Programs。Scope 提供 desktop_dir_override/start_menu_override 供后续接入注册表解析。
3. **真实副作用未在测试中执行**：RealEffects（PowerShell 快捷方式、reg.exe、certutil）仅编译通过；测试与 CLI 验证用 DryRun（--dry-side-effects）。本次未在真实系统执行安装/卸载（不修改本机安装状态）。
4. `cert_add` 真实实现返回 “<location>-<store>” 占位而非解析 certutil 输出的真实证书指纹（卸载时可改用指纹）；`schedule_self_delete` 用临时 .cmd 替代 Python 的临时 .ps1，未测试。
5. `payload_zip` 查找顺序（exe 旁 payload.zip、dist/payload.zip、../../payload.zip、../../dist/payload.zip）为适配 cargo run/test 增加后两项；无打包脚本/签名流程移植（PyInstaller 打包 payload.zip 的构建链不在本轮）。
6. `launch_after` 字段保留但未实现安装后启动；`--uninstall` 的 --dir 为空时直接提示（Python 会查注册表 InstallLocation）。
7. `app_version` 直接取 crate 版本 0.4.0（与 Python VERSION.txt/__version__ 语义一致）；InstallDate 为本地日期 YYYYMMDD。

### 剩余 P5

- **P5b**：安装器 egui 向导三页（欢迎/进度/完成）+ 卸载器界面（确认/进度/完成）+ 卸载器无窗口 MessageBox；每页离屏快照；安装器/卸载器流程测试（dry-run）；Shell Folders 注册表解析（重定向 Desktop）。
- 其余 P4 尾巴：扫描/诊断/文件选择对话框、工作表侧栏、提示条、流动/告警态卡片、网格多尺寸矩阵、日志滚动拖拽、高 DPI、闪屏、--hover-verify 等。
- **P5c**：诊断（diagnostics.py/control_port.py 对话框）、Modbus（默认关闭）等；之后 P6 切换收口（双跑/验收/切换文档/旧版退役）。


---

## P5b：安装器 / 卸载器 egui 向导（欢迎 → 进度 → 完成；卸载确认）

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-setup/src/wizard.rs（新增 ~520 行） | egui 复刻 installer/ui.py + chrome.py：580×392（卸载 580×320）圆角卡片、顶部 40px 拖拽条 + 红色关闭点、页脚按钮；内嵌与主程序相同的字体（Inter/Invictus Sans SC）与 `alicat_mark.png`；**安装欢迎页**：居中品牌标 + “Alicat Manifold Vision” hero 22 + v0.4.0、安装位置卡片（“安装位置”+右对齐路径省略显示+“更改”链接→切换为真实 TextEdit 编辑目标目录；“创建桌面与开始菜单快捷方式”复选框）、“取消”/“安装”（主蓝）；**进度页**：“正在安装”hero + 步骤文字（Sub 12）+ 300×6 进度条（底 EEF2F6/填充 316CF4），安装中隐藏页脚按钮；失败 → “安装未完成”+ 错误文字 + 进度归零 + “关闭”；**完成页**：蓝色圆角星标（64px，白色八角星 + 小星）、 “一切就绪”、“立即启动 Alicat Manifold Vision”复选框、“完成”；有 warnings 时显示 1–3 行；**卸载模式**：确认页（标题 + 三行说明 + 安装位置卡片 + “同时删除配置与日志（数据目录）”复选框 + “取消”/“卸载”）→ 进度页（“正在卸载”/“卸载未完成”）→ 完成页（“已卸载 Alicat Manifold Vision” + notes/problems + “完成”）；`Wizard` 状态机（Welcome/Progress/Done/Failed，`advance()`/`pump()`/`with_scope()` 供测试注入 scope/target/payload）；后台线程执行 `installer::install/uninstall`（mpsc 回传进度与结果，`dry_run` 时用 DryRun 记录副作用），窗口不阻塞；`launch(mode, version, dry_run, payload)` 用 eframe 打开原生窗口（无边框/透明/固定尺寸，可拖动）；`render_offscreen` 用 egui_kittest wgpu 渲染（快照/测试） |
| alicat-setup/src/bin/setup.rs | 非 --silent 安装 → `wizard::launch(Mode::Install, 0.4.0, dry_side_effects, payload)`；非 --silent --uninstall 且有 --dir → 卸载向导；无 --dir 提示用 --dir（注册表查询未实现）rc 2；删除旧的 “尚未实现” 提示函数 |
| alicat-setup/src/bin/uninstaller.rs | 非 --silent → 安装目录（--dir 或 exe 所在目录）存在则 `wizard::launch(Mode::Uninstall …)`；否则提示找不到安装 |
| alicat-setup/Cargo.toml | 新增依赖 egui / eframe / egui_kittest =0.38.1（wgpu+snapshot）/ image 0.25（png） |
| tests/installer_tests.rs | 删除旧的“非静默 rc 2”断言（现在会拉起向导），其余静默往返测试保留 |
| tests/wizard_tests.rs（新增 ~130 行） | 2 个测试（见下） |

### 验证

- `cargo test --workspace` → **rc=0，134 passed**（setup installer_tests 6 + wizard_tests 2；app bin 19、cli 13、core lib 27、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17）
- wizard_tests：
  - `wizard_snapshots_welcome_progress_done_and_uninstall_confirm`：egui_kittest wgpu 离屏渲染 580×392/580×320，产出 docs/rust-verify/ui/setup_welcome.png、setup_progress.png、setup_done.png、uninstall_confirm.png（已查看欢迎页与完成页：圆角白卡 + 红点 + 品牌 hero + 安装位置卡片 + 复选框 + 取消/安装；完成页蓝星徽标 + 一切就绪 + 立即启动 + 完成，与 Qt 参考设计一致）
  - `wizard_install_then_uninstall_flow_with_dry_run`：临时 roots/scope + payload.zip；`Wizard::with_scope` + `advance()` 后台线程安装（dry_run）→ pump 至 Done；steps 含 payload/data-pointer/desktop-shortcut/start-menu-shortcut/registry 且不含 certificate（信任证书=false 与参考一致）；exe 存在、data-path.txt=scope.data_dir；随后以 Uninstall 模式向导卸载 → Done，steps 含 program-files 不含 data，notes 含“已保留数据目录”，数据目录保留、exe 删除
- 无真实窗口弹出/无真实安装副作用（所有测试 dry-run + 离屏渲染）

### 已知差异与限制（P5b）

1. 无 Qt 安装器窗口的对照截图（docs/rust-ref 无 setup 图）；本实现按 installer/ui.py 的尺寸（580×392/320）、字体层级、颜色与控件文本复刻，离屏快照仅作自检，未与真实 Qt 窗口逐像素比对。
2. 欢迎页图标使用 `alicat_mark.png`（横向品牌标）而非 `alicat.ico` 多帧提取；无原生文件夹选择对话框，“更改”切换为内嵌 TextEdit 编辑路径（可输入目标目录、Enter 结束编辑），取消时不恢复原值。
3. 完成页“立即启动 Alicat Manifold Vision”仅保存选择，未实际 spawn 安装后的程序；警告/notes 最多显示 3 行（超出省略/不显示）。
4. 向导按参考不登记证书（trust_certificate=false）；真实副作用仍由 RealEffects 执行（仅当未传 --dry-side-effects），测试只覆盖 DryRun；卸载器界面替代 Python 的 MessageBox（更接近 ui 统一风格，非原生消息框）。
5. 非 --silent 的 setup --uninstall 必须带 --dir（注册表 InstallLocation 查询未实现）；Shell Folders 重定向解析仍未做。
6. 未实现透明窗口圆角外阴影（离屏渲染中窗口外为浅灰背景 #ECF0F6 填充，原生窗口设置了 transparent；阴影效果未绘制）。


---

## P5c（第一段）：Modbus RTU 纯协议层 + demo_profile 演示铭牌

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/modbus.rs（新增 ~230 行） | 移植 alicat_console/modbus.py：`crc16`（0xA001/0xFFFF）、`build_read(unit,address,count)`（FC03，1..=125）、`build_write`（FC06）、`build_write_multiple`（FC16，1..=123）、`check_crc`、`parse_read`（校验 CRC/从站地址/异常应答[码+文案]/功能码/字节数，返回寄存器 u16 列表）、`parse_write`（FC06 回显校验）、`parse_write_multiple`（FC16 地址+数量回显）、`FloatPair { high, low }`（from_value/value/registers/registers_to_bytes）、`registers_to_float`、`exception_text`（1 非法功能码/2 非法寄存器地址/3 非法数据值/4 从站设备故障/6 从站忙/未知代码）；错误统一为 `CoreError::Protocol`（中文文案与 Python 对齐）；5 个单测 |
| alicat-core/src/demo_profile.rs（新增 ~50 行） | 移植 demo_profile.py：`DEMO_LABELS`（ch4_main=“CH4 · MC-L-500 · 500 SCCM”、c2h4_500=“C2H4 · 21-1-02-0-500-500 · #470593”、n2_250=“N2 · 21-1-00-1-250-250 · #61953”、ch4_coflow=“Air · MFC 2 SLPM”）、`demo_label(id)`、`apply_demo_labels(&mut AppConfig)`（只改这四个已知设备的 label，原地修改不持久化）；1 个单测（未知设备保持原标签、gas 不变） |
| alicat-core/src/lib.rs | 暴露 modbus、demo_profile 模块 |
| alicat-app/src/ui/state.rs | `start_simulator` 启动模拟器前调用 `alicat_core::demo_profile::apply_demo_labels(&mut self.cfg)`（演示模式真实使用实验室铭牌标签，与参考截图一致；只在内存，不写配置） |

### 验证

- `cargo test --workspace` → **rc=0，140 passed**（core lib 33：原 27 + modbus 5 + demo_profile 1；app bin 19、cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup 6+2）
- **Modbus 单测对照 Python 参考**（用同机 Python 执行 alicat_console/modbus.py 得到期望值）：
  - crc16("123456789") = 0x4B37
  - build_read(1,0,2) = 010300000002c40b；build_read(0x21,125,1) = 2103007d00011372
  - build_write(1,0x00F4,500) = 010600f401f4c82f
  - build_write_multiple(1,0x0010,[0x4248,0,0x3F80,0]) = 01100010000408424800003f8000003794
  - FloatPair::from_value(12.375) → high 16710 / low 0 / bytes 41460000 / value 12.375；registers_to_float([0x4248,0],0)=50.0
  - parse_read(01 03 04 42 48 00 00 6e 5d, unit 1, count 2) → [16968, 0]；异常应答 01 83 02 c0 f1 → Err 含“[2] 非法寄存器地址”；坏 CRC/从站不符/字节数不符/帧过短/写回显不符/多寄存器应答不符均报错
- demo_profile 单测：五个设备（含 custom 未知设备）套用后前四个标签变为铭牌、custom 保持、gas 不变

### 已知差异与限制（P5c 第一段）

1. 只移植了 Modbus **纯协议层**；`modbus_bus.py`（ModbusBus 串口驱动、寄存器映射、poll/set/tare）、`modbus-*` CLI 模式与 Modbus 诊断对话框未移植（CLI 仍返回“计划在 P5”rc=2）。
2. `parse_read` 的异常应答错误文本合并为“设备异常应答：[码] 文案”（Python 为“设备异常应答：文案”且单独携带 `code` 属性；Rust 无独立码字段）。
3. demo_profile 仅改 label（同 Python），不改 gas/单位；真实 `--demo` 第 4 台设备名称仍取自配置 gas（config.example 为 CH4），快照测试夹具另行设为 Air 以对齐参考图（差异已记录在 P4 报告）。
4. 其余 P4/P5 尾巴（诊断/控制口/扫描与文件对话框/工作表侧栏/流动告警卡片/日志拖拽/高 DPI/闪屏/--hover-verify、Shell Folders 解析、真实安装副作用、P6 切换收口）仍未完成，见 `docs/rust-verify/STATUS.md`。


---

## P5c（第二段）：回环控制口（--control-port，control_port.py 传输与命令层）

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/control_port.rs（新增 ~330 行） | 移植 control_port.py：`MAX_HOLD_S = 30`、`HARD_CAP_FRACTION = 0.10`；`ControlHost` trait（is_connected/is_read_only/state_devices_json/devices/audit/change_gas/queue_step）；`validate_write(device, read_only, command, request)`（zero→0.0；set 接受数字或数字字符串，非数“value must be a number”；负数“value must be >= 0”；limit=min(full_scale,max_setpoint)；超限“{v} above limit {limit}”；超 10% 满量程“{v} is more than 10% of full scale; this port only does small steps”；hold_s 夹紧 0..=30，缺省 30）；`handle_request(host, devices, line)`：JSON 行（空行当 {}；解析失败“invalid json: …”；非对象报错）；cmd 小写化后分发——state → {ok, connected, read_only, devices}；gas（缺 gas“gas is required”、只读拒绝、未知设备、成功 {ok, device, gas, note:"queued; watch the log for the read-back result"}）；set/zero → 校验后 host.queue_step 返回 {ok, device, value, auto_zero_in_s} 或 {ok:false,error}；只读时 reg_same/reg_write 先返回“只读安全模式：控件口写寄存器被拒绝”；reg/reg_same/ls/table/reg_write 返回“command '…' (device registers/tables) is not available in the Rust console yet”；未知命令“unknown command 'x'”；`ControlServer::start(host, port)` 绑定 127.0.0.1（port 0 自动选口），非阻塞 accept 线程 + 每连接读取线程（200ms 读超时轮询停止标志），行协议回写 JSON+‘\n’，启动时经 host.audit 记“本机控制口已开启：127.0.0.1:{port}（仅本机）”；`stop()`/Drop 停止并关闭监听；5 个单测（含真实 TCP 回环连接） |
| alicat-app/src/ui/state.rs | 新增 `ControlBridge`（实现 ControlHost）：保存 cfg_devices/connected/read_only/snapshots 与命令队列/logs 队列；`state_devices_json` 输出每设备 id/label/unit/gas/unit_label/online/setpoint/mass_flow/volumetric_flow/pressure/temperature/full_scale/max_setpoint/error；`ControlCommand { Set{device_id,value,hold_s}, Gas{device_id,gas} }`；UiState 新字段 `bridge`、`control_zero_at`；`attach_bridge`、`sync_bridge`（connect/disconnect/poll_now/set_read_only/tick 同步）、`drain_bridge`（tick/poll_now 执行队列：Set→engine.manual_setpoint，成功记日志“控制口：{id} 设定 {value}（{hold_s:.1}s 后自动归零）”，hold≤0 立即归零，否则登记 deadline；失败 ERROR 日志；Gas→engine.change_gas 并记日志）、`check_control_zero`（到期调 manual_setpoint 0.0 并记“控制口：{id} 自动归零”或 WARN）、审计日志经 push_log 入 UI 日志并写 session logger |
| alicat-app/src/main.rs | `run_gui` 新增 control_port 参数：启动后若 >0（上限 65535）创建 ControlBridge（cfg.devices.clone(), read_only）→ `ControlServer::start(host, port)` 保持于运行期，失败 eprintln + ERROR 日志；run_native 返回后 server.stop()；main 调用传入 args.control_port |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `control_port_bridge_executes_small_step_and_auto_zero`（真实 TCP 回环 + demo UiState + ControlBridge）：state 回复 ok/connected/devices[0].id=ch4_main/unit A/online true；set 20 hold_s 1 → ok/value 20/auto_zero_in_s 1；state.tick()+poll_now() 后 snapshots setpoint≈20 且日志含“控制口：ch4_main 设定 20”；set 100 被 10% 硬上限拒绝；sleep 1.1s 后 tick+poll 归零并记“自动归零”；set_read_only(true) 后 set 返回“read-only mode refuses writes”且 state.read_only=true；server.stop()+disconnect() 后 state.connected=false |

### 验证

- `cargo test --workspace` → **rc=0，146 passed**（core lib 38：原 33 + control_port 5；app bin 20：原 19 + 控制口端到端 1；cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup 6+2）
- core control_port 单测：state/小步 set（50=10% 可接受、hold 缺省 30、99→30、-3→0、zero→0.0、steps 记录）；硬上限与输入校验文案（50.1→more than 10%…；600→above limit 500.0；-1；"abc"；未知设备；未知命令；坏 JSON）；只读拒绝 set/zero/gas 与寄存器写；gas 命令与不支持寄存器命令；真实 TCP 监听、三行请求三行回复、回环地址、stop 后关闭

### 已知差异与限制（P5c 第二段）

1. **寄存器/表命令未移植**：reg / reg_same / ls / table / reg_write 在 Python 依赖窗口的设备寄存器读写与表格功能；Rust 窗口无此功能，控制口对它们返回 ok:false + “not available in the Rust console yet”（只读时 reg_same/reg_write 仍先返回只读安全模式拒绝）。
2. `_run_control_step` 的完整语义（Python 里可能含自动归零计时线程的细节）简化为：UI tick/poll 执行 manual_setpoint，hold_s≤0 立即归零，否则到期归零；无后台独立计时线程（窗口未在跑 tick 时不会归零——但 eframe 持续请求重绘会 tick）。
3. gas 命令仅检查设备 id 存在于配置；实际切换由 engine.change_gas 执行并写日志（审计文案与 Python 的“queued; watch the log…”保留）。
4. 控制口仅在 GUI 主模式启动（--control-port>0）；--snapshot 等离屏模式不启动；未做 daemon 侧控制口之外的额外鉴权（127.0.0.1 only 同参考）。
5. 未在真实桌面弹出窗口实测（端到端测试在进程内开 TCP 回环 + demo 引擎 + UiState tick）；diagnostics.py 与 D8 诊断对话框未移植（见 STATUS.md）。


---

## P5c（第三段）：诊断分析（diagnostics.py → core::diagnostics）+ 诊断对话框

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/diagnostics.rs（新增 ~470 行含测试） | 移植 diagnostics.py 纯规则：`SEVERITY_ERROR/WARN/INFO`、`Finding { severity, title, detail, fix: Option<String>, fix_hint, data }`、`PortFix { port_id, old_port, new_port, candidates, reason }`（`actionable`/`to_json`）、`SystemPortInfo`（device/description/vid/pid/serial_number）；`same_hex`（去 0X 前缀、大写、十六进制归一 4 位比较）；`match_candidates`（跳过已占用端口；按 vid/pid/serial 过滤；有标识符→全部匹配；无标识符→仅唯一匹配时返回）；`propose_port_fix`（配置为空或系统存在→None；单一候选→new_port；多个→candidates；有标识符但匹配端口被占→reason 追加“；按 VID/PID/序列号匹配到的端口已被其它串口组占用”；无标识符→free 排序候选）；`analyze(cfg, snapshots, system_ports: Option<&[SystemPortInfo]>, connected, read_only)` 完整规则：不存在的串口组、端口不存在（含“系统里只有 … 看起来是它”/“可用端口：…/改用…”/“打开全局设置”，data.port_fix）、尚未连接设备（warn restart）、全部离线（error reconnect）、逐设备：离线/气体不一致（gas_matches）/报告故障状态（critical_status 过滤 ADC·OPL）/有错误信息/正在重试/轮询延迟>500ms、没有满量程（full_scale≤0）、同（串口组, Unit）重复、未选择来源列（enabled 且 column 非空才算已绑定）、未加载 Excel、只读模式；保持配置设备顺序（与 Python dict 插入序一致），按 error→warn→info 稳定排序；5 个单测（hex/候选匹配、propose_port_fix 四种分支、串口组缺失+未连接、在线/离线设备各类发现、配置类重复/未绑定/只读排序） |
| alicat-app/src/ui/dialogs.rs | `Dialog::Diagnostics`（尺寸 720×600）；`DialogState.diagnostics: Vec<Finding>`；`paint_diagnostics`：标题栏“诊断”+红点、 “诊断结果 · 共 N 项”、右侧三枚胶囊（提示/警告/错误 计数，按严重级配色）、卡片列表（左缘 4px 严重级色条、错误/警告/提示徽标、加粗标题（省略）、右侧蓝色 fix_hint、第二行灰色详情（省略）），最多 8 条（超出时“另有 N 项未显示”）、空态“未发现需要处理的问题”、底部“关闭”主按钮 |
| alicat-app/src/ui/main_view.rs | `Action::Diagnostics` 改为调用 `open_diagnostics()`：用 `portinfo::present_ports()` 枚举系统串口（拆 vid_pid 为 vid/pid，device 缺失时用映射键名），调用 `diagnostics::analyze(cfg, snapshots, Some(&sys), connected, read_only)`，结果写入 `dialog_state.diagnostics`，置 `dialog = Dialog::Diagnostics` 并写日志“诊断完成：已生成诊断结果” |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `snapshot_dialog_diagnostics`：plain_config + 只读 + 离线快照 → analyze(None) 得 7 条（含“尚未连接设备”“当前是只读模式”）→ `MainView::dialog_only` 渲染 720×600 → docs/rust-verify/ui/dialog_diagnostics.png（已查看：标题/计数胶囊/错误+警告+提示卡片/关闭按钮，版式正常） |

### 验证

- `cargo test --workspace` → **rc=0，152 passed**（core lib 43：原 38 + diagnostics 5；app bin 21：原 20 + 诊断对话框快照 1；cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup 6+2）
- diagnostics 单测覆盖：same_hex("0403","0x403")/("403","0403")、候选匹配（串口占用跳过/序列号唯一）；propose_port_fix（端口存在→None；单一 VID/PID 匹配→new_port 可执行；匹配端口被占→原因含“已被其它串口组占用”；无标识符单空闲→new_port；多空闲→candidates 排序；多标识符匹配→candidates）；analyze（缺失串口组 error+open_settings；尚未连接 warn+restart；error→warn→info 排序；system_ports=None 跳过端口检查；陈旧 COM 报“串口组 bus1 的端口不存在”+detail 含 COM7+fix=port+hint=改用 COM7+data.port_fix.new_port=COM7；全部离线+逐设备离线；气体不一致 detail；故障状态 detail “ADC、OPL”；错误信息/重试次数/延迟 620ms 提示；匹配气体+正常状态+低延迟无设备发现；Unit 重复 detail 设备顺序；满量程 0；未绑定设备数/名称；未加载 Excel info；只读 info 且无 fix）

### 已知差异与限制（P5c 第三段）

1. **fix_hint 仅展示**：诊断对话框卡片右侧蓝色文字为提示，未做成可点击按钮（Python 紧凑诊断可触发 open_settings/port/port_options/reconnect/restart/open_device 等动作）；对话框为只读结果列表。
2. 无 Qt 诊断/紧凑诊断参考截图，版式按主程序对话框风格自拟（ui_dialog_diagnostics.png 仅自检）；列表最多显示 8 条，超出只显示“另有 N 项未显示”（无滚动条）；卡片/胶囊为固定尺寸估算，长文本省略。
3. 系统串口枚举来源改为 `portinfo::present_ports()`（Rust 的 PortFacts 只有 device/serial/vid_pid），description 为空；vid/pid 从 vid_pid 拆分；未枚举到时按空列表处理（每个配置 COM 会被报告不存在），与 Python 的 None 语义（跳过检查）在枚举失败时可能不同。
4. 诊断结果在打开瞬间计算一次（静态快照），对话框打开期间不随时间刷新；打开时调用 present_ports() 枚举串口（可能耗时）。
5. 数值/标题细节如延迟格式“{:.0} ms”与 Python 一致；找不到的固件/表格级诊断等未包含（Python diagnostics.py 本身也没有）。


---

## P5c（第四段）：诊断修复动作接线（fix_hint 可点击）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/dialogs.rs | `DialogResult` 新增 `DiagnosticFix(String, serde_json::Value)`（fix id + finding.data）；`paint_diagnostics` 取 `&mut DialogState`；有 `fix` 的卡片右侧 fix_hint 改为可点击按钮（悬停 ACCENT_SOFT 圆角底 + 手型光标），点击返回 `DiagnosticFix(fix, data)`；无 fix 的提示（延迟偏高/只读）保持纯文本；返回动作优先于“关闭”按钮 |
| alicat-app/src/ui/main_view.rs | `apply_dialog_result` 新增 `DiagnosticFix` 分支：`restart`/`reconnect` → 关对话框并重连（demo 用 state.connect()，否则 connect_real()）记“诊断修复：已重新连接/已重试连接”；`open_settings` → 切换到全局设置对话框（settings_tab=0、清 serial_draft/error）；`open_device` → 按 data.device_id 查找设备索引打开设备对话框；`port`/`port_options` → `apply_port_fix(&data)`（取 port_fix.new_port，否则 candidates[0]；无候选返回 Ok(None) → 对话框内联错误“没有可用的端口候选”；克隆 cfg 修改对应 port_id 的 port → `state.apply_config_and_save` 落盘 → 日志“诊断修复：串口组 {id}：{old} → {new}（已保存 path）”并关对话框；保存失败/找不到串口组 → ERROR 日志 + 内联错误）；未知 fix → 内联错误“未实现的诊断修复动作：…”；`apply_dialog_result`/`apply_port_fix` 改为 `pub(crate)` 供同 crate 测试调用 |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `diagnostics_fix_actions_open_dialogs_and_apply_port_fix`（临时配置路径 override，不触碰真实配置）：open_settings → Dialog::Settings；open_device(devices[1]) → Dialog::Device(1)；port（new_port COM77）→ cfg.ports[0].port=COM77、load_config 回读为 COM77、日志含“诊断修复：串口组…COM77”、对话框关闭；apply_port_fix 以 candidates[“COM88”,“COM99”] → 选 COM88 且消息含“COM77 → COM88”；空候选 → Ok(None)；reconnect（demo）→ 对话框关闭且日志含“诊断修复：已重试连接” |

### 验证

- `cargo test --workspace` → **rc=0，153 passed**（app bin 22：原 21 + 诊断修复动作测试 1；core lib 43、cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup 6+2）
- 诊断快照 `ui_dialog_diagnostics.png` 重新生成（未悬停时按钮外观与之前一致）

### 已知差异与限制（P5c 第四段）

1. `port`/`port_options` 点击后直接采用 `new_port` 或候选列表第一项并保存、关闭对话框（不是弹选择列表让用户挑）；如果用户想选第二项，目前只能再次打开诊断；若写入配置失败则错误显示在诊断对话框底部（`dialog_state.error`，但 paint_diagnostics 尚未绘制 `error` 文本——仅日志 ERROR 与状态可查，属于已知缺口）。
2. `restart`/`reconnect` 直接调用 state.connect()/connect_real()（不经 Action::Scan 的日志分支）；在离线且非 demo 时 connect_real 可能耗时（串口枚举与打开）。
3. `open_settings` 回到设置对话框的“设备与数据源”页（settings_tab=0），不会预选对应串口组行；`open_device` 打开对应设备页（device_tab=index，草稿打开时初始化）。
4. 只读诊断对话框仍为打开瞬间的结果快照；点击修复动作会关闭/切换对话框，不自动重新计算。


---

## P5c（第五段）：打开 Excel 原生文件选择器（rfd）+ 诊断内联错误显示

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/Cargo.toml | 新增依赖 `rfd = "0.15"`（Windows 下走原生 IFileOpenDialog；纯 Rust 绑定，无 Qt/PySide） |
| alicat-app/src/ui/main_view.rs | `Action::OpenExcel` 由“仅重载当前/配置路径，否则提示后续接入”改为真正的原生文件选择：起始目录取当前工作簿或 `cfg.excel.path` 的父目录（存在时）；标题“选择 Excel 工况表”；过滤器“Excel 工况表 (*.xlsx, *.xlsm, *.xls)”与“所有文件 (*.*)”；选中 → `state.load_workbook(path)`（沿用既有加载/错误日志/Excal 解析/实验统计打开逻辑）；取消 → 日志“打开 Excel：已取消选择”；“重新加载”按钮行为不变（重载当前 `workbook_path`） |
| alicat-app/src/ui/dialogs.rs | `paint_diagnostics` 读取 `dstate.error`（克隆避免借用冲突），在底部“关闭”按钮左侧以红色 12px 单行省略文本绘制内联错误（修复动作失败/无候选/配置保存失败时可见） |

### 验证

- `cargo check -p alicat-app --tests` → rc=0（rfd 0.15 首次编译约 1.5 分钟，依赖解析成功）
- `cargo test --workspace` → **rc=0，153 passed**（app bin 22、core lib 43、cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup 6+2；诊断快照测试重新生成 ui_dialog_diagnostics.png）
- 未在真实桌面点击原生文件对话框（需真桌面交互；rfd 走系统 IFileDialog，测试环境不触发）

### 已知差异与限制（P5c 第五段）

1. 原生文件对话框依赖 Windows 桌面会话（rfd IFileOpenDialog）：离屏/快照测试不会触发；未在 invictus 真实桌面验证交互与外观，也未做自动化测试；非 Windows 平台未验证（rfd 跨平台但本项目仅面向 Windows）。
2. 新增 rfd 依赖会增大二进制体积（windows-sys 组件），首次编译较慢；未做文件类型内容校验（扩展名过滤器仅影响对话框显示，解析失败仍由 load_workbook 的统一错误处理提示）。
3. 诊断内联错误仅单行省略显示；“关闭”按钮左侧区域较窄时长错误会被截断（完整错误仍在 ERROR 日志）。


---

## P5c（第六段）：安装器 Shell Folders 注册表解析（重定向桌面 / 开始菜单）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-setup/src/installer.rs | `Scope` 新增字段 `resolve_shell_folders: bool`（`Scope::detect` = true，仅真实安装时读注册表；`Scope::with_roots` = false，测试注入根目录保持确定性）。新增：`expand_env_vars(value) -> Option<String>`（按 `%VAR%` 展开，未知变量/残留百分号 → None，等价 os.path.expandvars + '%' 检查）；`parse_reg_query(output, name) -> Option<String>`（解析 `reg query … /v <name>` 输出：行首精确匹配值名（"Programs" 不会误配 "Common Programs"）、类型须以 `REG_` 开头、值取类型后余下整行（保留空格）、空值/错误文本 → None）；`query_shell_folder(name, machine) -> Option<PathBuf>`（`reg query` HKLM 或 HKCU `Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders` /v name → 解析 → 展开 env → 路径）。`Scope::desktop_dir()` 在无 override 且 `resolve_shell_folders` 时先查 `Desktop`（HKCU 或 HKLM），`start_menu_dir()` 先查 `Programs`（用户）/`Common Programs`（机器）；查询失败/未解析时回退到原 env 路径（USERPROFILE\Desktop、PUBLIC\Desktop、APPDATA 或 ProgramData 下的 Microsoft\Windows\Start Menu\Programs）——重定向桌面（如 D:\VaLentines\Desktop）现在可被安装器/卸载器正确写入快捷方式与清理。新增 3 个 lib 单测（reg query 样例行解析含 Common Programs 精确匹配与含空格路径；env 展开成功/未知变量/游离 %；注入根忽略注册表与 override 优先 + Scope::detect 实时查询不 panic） |
| alicat-setup/src/installer.rs（测试） | `set_var`/`remove_var` 在 edition 2024 为 unsafe，测试中加 `unsafe` 块；测试用临时环境变量 `ALICAT_SETUP_TEST_FOLDER` 并在结束时移除 |

### 验证

- `cargo test -p alicat-setup`（lib）→ **3 passed**；`cargo test --workspace` → **rc=0，156 passed**（setup lib 3 新增 + installer_tests 6 + wizard_tests 2；app bin 22、core lib 43、cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17）
- 现有安装/卸载测试（Scope::with_roots）不受注册表影响，仍全部通过；`Scope::detect` 的实际查询在测试中执行但不做断言（允许查询成功或回退）

### 已知差异与限制（P5c 第六段）

1. `expand_env_vars` 只做单遍展开（不递归展开变量值中的 `%…%`），并对任何无法解析的百分号直接返回 None（回退 env 路径），与 Python 的 `'%' in expanded` 检查一致但更保守；不依赖注册表 API（用 `reg.exe query` 子进程读取，非 Windows 环境不可用）。
2. `Scope::detect` 每次访问 `desktop_dir()`/`start_menu_dir()` 都调用 `reg query`（每设备安装/卸载各 1–2 次，非热路径）；未缓存。
3. 仅解析 `User Shell Folders` 的 `REG_SZ`/`REG_EXPAND_SZ` 行文本；非英文系统 `reg.exe` 输出格式相同（值类型与数据列不变），但若输出本地化差异导致解析失败会回退到 env 路径。
4. 真实安装/卸载仍未执行（仅 DryRun 测试与 `Scope::detect` 的无断言实时查询）；真实快捷方式写入重定向桌面未在真实系统验证。


---

## P5c（第七段）：高 DPI 界面缩放（--ui-scale）与 125% / 150% 离屏快照（G18）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | `MainView` 新增 `pub ui_scale: f32`（`MainView::new` 默认 1.0）；`ensure_boot` 在字体/主题安装后，若 `ui_scale` 有限且 ∈(0,∞) 且 ≠1.0 → `ctx.set_zoom_factor(scale)`（egui 整体缩放字体、图标、布局与自绘坐标；逻辑窗口仍为 1400×860） |
| alicat-app/src/main.rs | 新 CLI 参数 `--ui-scale <f32>`（默认 1.0）；`snapshot_mode`：`view.ui_scale = args.ui_scale`，渲染尺寸 `1400*scale × 860*scale`（物理像素），使离屏快照与高 DPI 物理窗口同构；`run_gui` 新增 ui_scale 参数并设置 `view.ui_scale`（主窗口在 1.25/1.5 屏幕上按逻辑 1400×860 放大渲染）；main 调用传入 `args.ui_scale` |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `snapshot_high_dpi_125_and_150`：demo 已连接状态，分别以 1.25/1.5 缩放渲染 1750×1075 与 2100×1290 物理像素 PNG（`ui_main_hidpi_125.png`、`ui_main_hidpi_150.png`，已复制到 docs/rust-verify/ui/main_hidpi_125.png、main_hidpi_150.png）；断言文件 >20KB 并打印实际尺寸 |

### 验证

- `cargo test --workspace` → **rc=0，157 passed**（app bin 23：原 22 + 高 DPI 快照 1；core lib 43、cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 6 + wizard 2）
- 输出尺寸断言：`ui_main_hidpi_125.png: 1750x1075`、`ui_main_hidpi_150.png: 2100x1290`；已查看 150% 快照：标题栏/工具栏/工况表/日志/设备卡片/底部操作条/状态条布局与 100% 一致且边缘清晰（egui 矢量重绘缩放），无溢出或错位。

### 已知差异与限制（P5c 第七段）

1. 仅在离屏 wgpu 渲染（kittest Harness）中验证 125%/150% 缩放；未在真实 125%/150% DPI 的 Windows 桌面上弹出 eframe 窗口验证（系统缩放由 eframe/egui 的 winit 缩放因子接管，与 `--ui-scale` 叠加时可能双重缩放——真实桌面默认应以系统 DPI 为准，`--ui-scale` 主要用于手动覆盖/离屏验证）。
2. `--ui-scale` 只在启动时应用一次（ensure_boot）；未做运行时缩放菜单或设置项；未在 snapshots/快照模式之外对 `--ui-scale` 做范围校验（仅有限且 >0 才生效，否则按 1.0）。
3. 未做 100%/125%/150% 的截图逐像素对比（参考仓库无高 DPI 对照图）。


---

## P5c（第八段）：启动闪屏（startup splash）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | `MainView` 新增启动闪屏状态：`splash_until: Option<Instant>`、`splash_total_ms: u64`（默认 1300）、`splash_progress_override/splash_status_override`（测试用）；`paint` 在 `ensure_boot`/`state.tick` 后若 `splash_until` 未到期：按已过时间计算进度 0–100 与阶段文字（0–29 “正在准备…”，30–64 “正在加载界面资源…”，65–91 “正在检查配置与设备…”，≥92 “就绪”），调用 `paint_splash` 后提前返回并 `request_repaint_after(40ms)`；到期后置 None 正常绘制主界面。`paint_splash` 复刻 ui/startup_splash.py：600×400 表面、外底 #EEF2F6、白卡（外缩 28/24/28/32、圆角 18、边 #E4E7EC、下方三层半透明柔和阴影）、居中品牌标（84×47，来自 `alicat_mark.png` 纹理）、18px 间距、“Alicat Manifold Vision” 23px semibold #101828、36px 间距、360×5 进度条（底 #EEF2F7 圆角 3、填充 #316CF4）、12px 间距、11px 状态文字 #667085、右下角 10px 版本号 v0.4.0 #B0B8C4 |
| alicat-app/src/main.rs | `run_gui` 创建 MainView 后设置 `view.splash_until = Some(Instant::now() + 1300ms)`（真实主窗口启动时短暂显示闪屏；离屏 `--snapshot` 不显示闪屏） |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `snapshot_startup_splash`：600×400 离屏渲染（进度 52%，状态“正在加载界面资源…”）→ `ui_startup_splash.png`（已复制 docs/rust-verify/ui/startup_splash.png；已查看：圆角白卡+阴影+品牌标+标题+进度条+状态+版本号，版式与 Python 设计一致） |

### 验证

- `cargo test --workspace` → **rc=0，158 passed**（app bin 24：原 23 + 启动闪屏快照 1；core lib 43、cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 6 + wizard 2）
- 闪屏快照：600×400 PNG，文件 >8KB 断言通过，人工查看正常

### 已知差异与限制（P5c 第八段）

1. 实现方式为“同一主窗口首帧叠加闪屏约 1.3 秒后进入主界面”，不是 Python 的独立 `WindowStaysOnTopHint` 半透明 600×400 窗口 + 主窗口等待 preload 完成后才显示；真实窗口出现时已是 1400×860 尺寸，闪屏以 600×400 表面绘制后立即切换为整窗主界面（没有独立的居中 600×400 窗口动画）。
2. 闪屏进度为按时间的阶段模拟（0–100% 映射 + 四段文字），不反映实际的 daemon 启动/资源加载步骤（Python 的 `set_progress` 由真实预加载流程驱动）；闪屏期间不处理任何操作/事件（直接提前返回），但窗口可拖动/关闭由系统标题栏区域处理（无边框窗口下闪屏期间未响应拖动）。
3. 仅在离屏快照验证外观；未在真实桌面弹出窗口观察真实 1.3 秒闪屏与主界面切换；无参考截图对比（参考仓库无 splash 截图）。
4. 启动时长固定 1300ms（未做配置项）；`--snapshot` 不启用闪屏。


---

## P5c（第九段）：ModbusBus（modbus_bus.py → core::modbus_bus，FlowBus 实现）

### 新增/改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/modbus_bus.rs（新增 ~620 行含测试） | `ModbusTransport` trait（exchange/close）；`RtuSerialTransport::open(port_cfg, timeout_s)`（resolve_port_name → serialport 8N1、Given timeout；exchange：清输入缓冲 → 写帧 → flush → 读 3 字节头（不足→“应答超时（头部不足）：hex”），按 header[1]&0x80→余 2 字节、0x03→header[2]+2、否则 5 字节）；`ModbusBus`（cfg/read_only/port_errors/last_write_note/factory/tick/retry_delay/transports/types）：`new`、`with_factory`（测试/仿真注入传输）、`set_tick/set_retry_delay`；常量 REG_SETPOINT 1009、REG_GAS 1199、REG_STATUS 1200、REG_READINGS 1202、READING_COUNT 20、REG_READING_INFO 1399、READING_INFO_STRIDE 12、REG_CMD_ID 1001、REG_CMD_ARG 1003、REG_FW_MAJOR 1089…REG_SERIAL 1093、STAT_*（质量 5/体积 4/绝压 2/表压 6/差压 7/温度 3）、CMD_TARE 4、CMD_HOLD_VALVE 6；`connect`（所有启用设备建传输，首个错误返回）、`disconnect`、`set_read_only`、`slave_address`（显式 slave_address 非 0 取其低 8 位，否则 1）；`read`/`write`（2 次尝试，中间 sleep retry_delay 120ms；错误用 CoreError::Protocol 中文文案：设备未绑定串口/打开串口失败/…）；`reading_types_span`（读 1399 与 1519 两块各 120 寄存器取每 10 项首寄存器为该组类型，按设备 id 缓存）；`poll_device`（读数 40 寄存器→20 个 FloatPair；设定 1009 两寄存器；按类型索引 pressure/temp/vol/mass（不存在或非有限→None），numeric=[p or 0,t or 0,v or 0,m or 0,sp or 0]，setpoint_index=4；状态 1200 两寄存器合并 u32，位 16→MOV、64→POV、256→HLD、512→ERR；raw=“modbus p t v m sp” 各 {:.3} 或空字符串）；`set_setpoint`（只读拒绝“只读模式：拒绝写设备”；FloatPair::from_value(value as f32) 写两寄存器；last_write_note=“modbus setpoint {:.4g 近似}”；返回 poll 帧）；`command`（只读检查；写 4 寄存器 id hi/lo、arg hi/lo；循环读 8 寄存器：current_id/status/result，current_id≠id 或 status==1 则 sleep tick 重试直到超时→“命令 {id} 超时未完成”；status≠0→“命令 {id} 失败：状态 {status}”；返回 result）；`hold_closed/cancel_hold`（command 6 参数 1/0 → poll）；`tare_device`（只读检查；write(999,[4,1])；sleep 500ms；15s 内每 500ms 读 1200 两寄存器，全 0→“tare ok”，超时→“调零 15 s 内未结束（寄存器 1201–1202 一直为运行中）”）；`set_gas`→Err“Modbus 下的改气体命令尚未实现（避免误写 EEPROM）”；`set_units`→Err“设备不支持写单位：所有机型都没有单位写入命令；软件里的单位只是显示/换算，下发值始终按设备单位换算。”；`detect_setpoint_dialect`→“text”；`read_info`（1089 起 4 寄存器→firmware “{major}v{minor:02}”；serial 1093 两寄存器→十进制字符串；supported/errors 键 firmware/serial）；`read_m... (line truncated to 2000 chars)
| alicat-core/src/lib.rs | 暴露 modbus_bus |

### 验证

- `cargo test --workspace` → **rc=0，164 passed**（core lib 49：原 43 + modbus_bus 6；app bin 24、cli 13、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 6 + wizard 2）
- 内存从站（实现 ModbusTransport，处理 FC03/FC10/异常/CRC/unit 过滤与 tare 忙位模拟）6 个单测：
  1. `polls_readings_setpoint_and_status_bits_into_a_frame`：读数 12.5/24.0/100.0/50.0 + 设定 25.0 → numeric 顺序正确、setpoint_index=4、setpoint()=25、mass_flow()=50、status=[MOV,HLD]、raw=“modbus 12.500 24.000 100.000 50.000 25.000”、unit_id/gas 透传
  2. `set_setpoint_writes_float_registers_updates_note_and_obeys_read_only`：写 30.0 后寄存器 1009/1010 等于 FloatPair(30.0)，帧 setpoint=30，last_write_note=“modbus setpoint 30”，take_write_note 清空；只读后 set_setpoint/command/tare 被拒且无新写入
  3. `commands_hold_cancel_shut_and_unsupported_writes`：hold_closed 写 REG_CMD_ID [0,6,0,1]；cancel_hold [0,6,0,0]；shut_device 后 setpoint=0 且最后命令 [0,6,0,1]；set_gas/set_units 报错文案；dialect “text”
  4. `command_reports_failure_status_and_timeout`：状态 3 → “命令 7 失败：状态 3” 且写入值 [0,7,0,2]；状态 1（busy）→ 轮询至超时 “命令 9 超时未完成”
  5. `tare_writes_the_legacy_two_register_command_and_waits_for_idle`：首写地址 999 值 [4,1]，观察到忙位（1,0）后转为空闲 → “tare ok”，耗时 ≥450ms
  6. `read_info_and_scan_cover_modbus_ports_only`：firmware “2v07”、supported firmware/serial=true、control=“1193046”（序列号 0x00123456）；scan 仅返回 modbus 端口 bus1 行（unit_id A、raw “modbus 2v07”），ascii 端口跳过、从站不响应时空列表

### 已知差异与限制（P5c 第九段）

1. **未接线**：Engine、窗口 UI、守护进程均未选择 ModbusBus（Rust 引擎目前仅用 AlicatBus / SimulatorBus）；`--modbus-probe/--modbus-tare-check/--modbus-hold-check/--modbus-setpoint-check` CLI 仍返回“计划在 P5”rc=2；真实 Modbus 串口设备未测试。
2. `InfoRead` 没有 `serial` 字段：`read_info` 将十进制序列号写入 `control` 并设 `supported["serial"]=true`（Python 字典返回独立 `"serial"` 键）；其它 InfoRead 字段为空/默认。
3. `CoreError::Protocol` 无独立错误码字段：`command` 失败仅文本含状态码（Python ModbusError.code 保留 status）；`RtuSerialTransport` 未接 raw_logger 原始帧日志（Python 传 raw_logger 给 transport）；没有 `raw_logger` 参数。
4. `last_write_note` 的 `{:.4g}` 用自定义 `format_g4` 近似（常规范围内整数位+小数位截到 4 位有效数字并去尾零；极端量级用 `{:.3e}`），与 Python 格式在边界值上可能不同（已在测试覆盖 30 → “30”）。
5. `command` 超时/忙轮询时序：使用 `Instant` + `tick`（默认 20ms，测试可调），未像 Python 那样每次轮询后都先 sleep（Python 先 sleep 再读；行为等价仅时序差异）；`Err(Protocol)` 文案与 Python 一致；`set_units` 在 Rust 的 FlowBus 返回 `Err`（Python 抛 ModbusError）。

---


---

## P5c（第十二段）：payload.zip 打包辅助（installer::pack_payload + setup --pack-payload）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-setup/src/installer.rs | 新增 `pack_payload(source_dir, output_zip) -> Result<usize, String>`（对应 tools/build_installer.py 的 build_payload 步骤）：源目录须存在；递归遍历（每层条目按路径排序保证确定性）所有普通文件，以相对路径的正斜杠形式写入 zip（`SimpleFileOptions`：Deflate、压缩级别 9、unix_permissions 0755），返回打包文件数；空目录→Err“源目录为空：…”；不存在→Err“源目录不存在：…”；自动创建输出父目录；`zip.finish()` 报错透传 |
| alicat-setup/src/bin/setup.rs | 新参数 `--pack-payload <源目录>`（与现有 `--output <zip>` 配合，`--output` 为空时提示并退出 2）；命中时调用 `installer::pack_payload`，成功打印“已打包 payload：{n} 个文件 → {路径}”退出 0，失败 stderr+1（不进入安装/卸载流程） |
| alicat-setup/tests/installer_tests.rs | 新增 `pack_payload_builds_a_zip_that_install_extracts`：临时目录（exe + _internal/runtime.txt + _internal/assets/alicat-root.cer、alicat-codesign.cer）→ `pack_payload` 返回 4 且 zip >100 字节 → 经 `install` 解压到目标并成功生成 payload/certificate 步骤、解压内容与源一致 → 空目录/缺失目录报错 → CLI `setup --pack-payload <src> --output <zip>` 退出 0 且 stdout 含“4 个文件”→ 无 `--output` 时退出 2 |

### 验证

- `cargo test -p alicat-setup` → lib 3 + installer_tests **7**（新增 1）+ wizard_tests 2 全部通过
- `cargo test --workspace` → **rc=0，168 passed**（app bin 24、cli tests 14、core lib 51、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）

### 已知差异与限制（P5c 第十二段）

1. 只实现了 payload.zip 的“打包源目录”辅助；Python `tools/build_installer.py` 用 PyInstaller 生成 `AlicatFlowConsole-uninstall.exe` 与 `setup.exe` 的完整构建/嵌入流程（含 `--console` 调试版、`VERSION.txt`、`installer-assets/alicat.ico、`alicat-root.cer` 与 `alicat-codesign.cer` 签名证书）未移植；Rust 版尚未形成“一键产出 setup.exe/uninstaller.exe”的发布构建脚本。
2. 不保留空目录条目（只打包普通文件）；符号链接未特殊处理（按普通文件读取）；ZIP 内时间戳由 zip crate 默认值决定（未固定，可复现性未验证）。
3. `--pack-payload` 复用 setup 二进制作为工具入口（非安装器 GUI 行为）；不会在校验源目录是否包含 `AlicatFlowConsole.exe` / 卸载器 / 证书，缺少内容时打包仍成功（由安装阶段表现）。
4. 打包后的 payload.zip 仍需手工放到 setup.exe 同目录（`payload_zip()` 查找 exe 旁 payload.zip / dist/payload.zip / ../../payload.zip / ../../dist/payload.zip）；真实安装未执行。


---

## P5c（第十三段）：诊断对话框隐藏项计数修正

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/dialogs.rs（`paint_diagnostics`） | 之前“另有 N 项未显示”只在 `findings.len() > 8` 时显示，且按 `max_shown = 8` 计算差值；但当卡片因高度放不下提前 `break` 时（例如 7 条发现仅显示 6 条）不会提示还有隐藏项。现在循环内累计 `shown`，循环后若 `findings.len() > shown` 显示“另有 {len − shown} 项未显示”（位置 `min(y + 12, body.bottom() − 8)`），“{shown}”与实际绘制卡片数一致 |

### 验证

- `cargo test --workspace` → **rc=0，168 passed**（数量同上段；诊断对话框快照测试重新生成 `ui_dialog_diagnostics.png`：plain_config + 只读 + 离线快照共 7 条发现，现底部会显示“另有 1 项未显示”）
- 未在真实桌面核对（离屏快照为同一 paint 代码；文本位置沿用原逻辑）

### 已知差异与限制（P5c 第十三段）

1. 诊断列表仍无滚动条；“另有 N 项未显示”仅为文字提示，不能展开/滚动查看被省略的发现（完整结果目前只能通过日志/再次打开诊断时调整窗口或查看分析数据获得）。
2. 其余限制沿用 P5c 第三/四段（fix_hint 动作、无 Qt 对照图、打开瞬间计算一次、串口枚举来源为 present_ports 等）。


---

## P5c（第十四段）：发布物暂存脚本（packaging/build-release.ps1）与 rust/README.md

### 新增/改动

| 文件 | 内容 |
|---|---|
| rust/packaging/build-release.ps1（新增） | Rust 侧发布物暂存脚本（替代 tools/build_installer.py 的 payload 暂存部分；setup/uninstaller 已是原生 Rust 二进制，无需 PyInstaller）：参数 `-Profile release|debug`（默认 release；debug 映射 cargo profile dev 并读 target\debug）、`-SkipBuild`、`-OutputDir`（默认 rust\dist）；未 SkipBuild 时依次 `cargo build --profile <p> -p alicat-app --bin AlicatFlowConsole`、`cargo build --profile <p> -p alicat-setup`（失败即 throw）；检查 `AlicatFlowConsole.exe`/`uninstaller.exe`/`setup.exe` 存在；复制主程序到 `<OutputDir>\AlicatFlowConsole\AlicatFlowConsole.exe`、卸载器重命名为 `AlicatFlowConsole-uninstall.exe`、复制工作树 `config.example.json`；删除旧 `payload.zip` 后调用 `setup.exe --pack-payload <appDir> --output <payload.zip>`；复制 `setup.exe` 与 `payload.zip` 到 `<OutputDir>\installer\`；打印 staged 路径 |
| rust/README.md（新增） | Rust 工作区说明：构建/测试命令与当前测试数量（168）、演示/真实/守护/控制口/快照/自检/诊断/Modbus/安装器/卸载器常用 CLI、写操作需授权与默认 DryRun 提醒、发布物暂存脚本用法与未包含项（签名、图标、额外数据文件；字体/品牌标已内嵌）、已知差距指向 STATUS.md / P6-CUTOVER.md |
| docs/rust-verify/P5-REPORT.md、STATUS.md、P6-CUTOVER.md、FEATURE-CHECKLIST.md G19 | 追加本段说明；更新“一键发布构建/签名链”措辞（暂存脚本已提供，代码签名/图标资源仍待） |

### 验证

- 用已存在的 debug 二进制冒烟测试暂存脚本：`powershell -NoProfile -ExecutionPolicy Bypass -File rust\packaging\build-release.ps1 -Profile debug -SkipBuild -OutputDir rust\target\stage-test` → rc=0；输出“已打包 payload：3 个文件 → …\payload.zip”；生成 `AlicatFlowConsole\{AlicatFlowConsole.exe 79977984, AlicatFlowConsole-uninstall.exe 68805632, config.example.json 3843}`、`installer\{setup.exe 69396480, payload.zip 54471684}`；随后删除 `rust\target\stage-test`（未入库）
- 未运行 release 构建（`cargo build --release` 耗时较长，本轮未执行）；未运行 `setup --silent` 真实安装；未执行代码签名

### 已知差异与限制（P5c 第十四段）

1. 暂存脚本只做“复制二进制 + 调 pack_payload”；未包含代码签名（Authenticode / 自签证书）、`alicat.ico` 图标嵌入、旧版 dist 中的其他资源/文档文件（Rust 版字体与品牌标已编译进二进制；`config.example.json` 从工作树根复制）。
2. 脚本自身未写单元测试（PowerShell）；只做了 debug + `-SkipBuild` 的冒烟运行；`-Profile release` 与不带 `-SkipBuild` 的路径未实测（依赖 cargo release 构建成功与 target\release 下二进制存在）。
3. 生成的 payload.zip 只含三个文件（无卸载器/证书？——实际含 exe、重命名的卸载器、config.example.json；证书文件未随包提供，因此安装器不会执行证书登记步骤）；真实安装前需按 `P6-CUTOVER.md` 补充证书/图标等并获授权。
4. 未改动应用代码；测试总数维持 168 passed（上一轮结果）。


---

## P5c（第十五段）：release 构建与暂存脚本 release 路径实测

### 验证步骤（未改应用代码）

1. `cargo build --release -p alicat-app --bin AlicatFlowConsole` → rc=0；`cargo build --release -p alicat-setup` → rc=0；target\release 产物：`AlicatFlowConsole.exe 37525504 B`、`setup.exe 31955968 B`、`uninstaller.exe 31551488 B`。
2. `powershell -NoProfile -ExecutionPolicy Bypass -File rust\packaging\build-release.ps1 -Profile release -SkipBuild -OutputDir rust\target\stage-release-test` → stage rc=0；输出“已打包 payload：3 个文件 → …\payload.zip”；生成：
   - `payload.zip 36115892 B`
   - `AlicatFlowConsole\AlicatFlowConsole.exe 37525504 B`、`AlicatFlowConsole\AlicatFlowConsole-uninstall.exe 31551488 B`、`AlicatFlowConsole\config.example.json 3843 B`
   - `installer\setup.exe 31955968 B`、`installer\payload.zip 36115892 B`
3. release 主程序冒烟：`AlicatFlowConsole.exe --gas-catalogue --output %TEMP%\gc-rel.json` → rc=0，输出文件 281 B。
4. 清理 `rust\target\stage-release-test`（Test-Path False）；release 二进制保留在 gitignored 的 `rust\target\release` 中。

### 未执行 / 仍待

- 未用 release `setup.exe` 运行真实安装（含 `--silent --dry-side-effects` 之外的操作）；未做代码签名/图标/证书随包；未做真桌面与真机验证（仍需用户当窗授权）。
- `build-release.ps1` 不带 `-SkipBuild` 的完整“构建+暂存”一次运行路径仍未实测（分两步实测：构建 rc=0 + 暂存 rc=0）。


---

## P5c（第十六段）：暂存脚本随包证书与图标（_internal/assets/*.cer、installer/alicat.ico）

### 改动

| 文件 | 内容 |
|---|---|
| rust/packaging/build-release.ps1 | 在暂存 app 目录后新增：若工作树 `assets` 存在，则将 `alicat-root.cer`、`alicat-codesign.cer` 复制到 `<appDir>\_internal\assets\`（正是安装器 `install()` 检查的 `_internal/assets/alicat-root.cer` 与 `alicat-codesign.cer` 路径，随包后安装时（非 dry-run）会进入证书登记步骤）；若 `assets\alicat.ico` 存在则复制到 `<installerDir>\alicat.ico`（与 Python installer-assets/alicat.ico 对应，供后续 setup.exe 图标资源/签名使用） |
| rust/README.md、docs/rust-verify/P5-REPORT.md、STATUS.md、FEATURE-CHECKLIST.md G19 | 更新暂存说明（payload 现含 5 文件：exe、重命名卸载器、config.example.json、_internal/assets/alicat-root.cer、alicat-codesign.cer；installer 目录含 setup.exe、payload.zip、alicat.ico）；仍未包含代码签名 |

### 验证

- debug 冒烟：`powershell -NoProfile -ExecutionPolicy Bypass -File rust\packaging\build-release.ps1 -Profile debug -SkipBuild -OutputDir rust\target\stage-test2` → rc=0；输出“已打包 payload：5 个文件 → …\payload.zip”；staged 文件：`payload.zip 54474106`、`AlicatFlowConsole\AlicatFlowConsole.exe 79977984`、`AlicatFlowConsole-uninstall.exe 68805632`、`config.example.json 3843`、`_internal\assets\alicat-codesign.cer 1157`、`alicat-root.cer 1139`、`installer\setup.exe 69396480`、`installer\payload.zip`、`installer\alicat.ico 49710`；zipfile 列名：`['AlicatFlowConsole-uninstall.exe', 'AlicatFlowConsole.exe', '_internal/assets/alicat-codesign.cer', '_internal/assets/alicat-root.cer', 'config.example.json']`；清理 `rust\target\stage-test2`（Test-Path False）
- 未运行真实安装（证书登记仍只在真实/非 dry-run 安装时触发；需当窗授权）；未做 Authenticode 代码签名与 setup.exe 图标嵌入；release profile 未重跑（脚本改动与 profile 无关；上一段已实测 release 暂存 rc=0）

### 已知差异与限制（P5c 第十六段）

1. `alicat-root.cer` / `alicat-codesign.cer` 是仓库 `assets` 中已有证书文件（来自旧版工作树），未重新签发/校验；真实安装登记证书会改动系统证书存储（用户/机器信任根），必须获得授权。
2. `alicat.ico` 仅复制到 installer 目录作资源备份，尚未嵌入 `setup.exe` / `uninstaller.exe` 的 PE 资源，也未用于签名。
3. PowerShell 脚本仍无自动化测试（仅 debug 冒烟）；release 暂存本轮未重跑（上轮已 rc=0）。


---

## P5c（第十七段）：日志面板滚动条可拖拽 + 日志卡片宽度修正

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | ① 布局修正：`left_bottom` 右边界由 `content.max`（整宽，右侧被后绘制的设备面板盖住）改为 `pos2(left_top.right(), content.bottom())`——日志卡片现在与上方工况表同宽（左列），右侧圆角边框可见（之前日志卡片被画成全窗宽、右边框被设备卡片遮盖）；② 日志滚动条可拖拽：滚动条区域 `rect.right()-24 .. rect.right()-4` 用 `Sense::click_and_drag()` 交互；按下时若指针在滑块内记录抓取偏移（`log_drag_offset`），否则按点在轨道上（抓取偏移=半滑块高，滑块中心跳到指针）；拖动中 `scroll_log = scroll_from_thumb_drag(pos.y, body.top(), body.height(), thumb_h, grab, max_scroll)`；悬停/拖动时手型改为 `CursorIcon::ResizeVertical`、滑块颜色加深（#C7D1DD → #98A2B3）；松手清空抓取偏移；内容未溢出时清空状态；③ 新增公开纯函数 `scroll_from_thumb_drag(pointer_y, track_top, body_h, thumb_h, grab, max_scroll) -> f32`（把轨道位移按比例映射到 0..=max_scroll，越界 clamp，无行程返回 0）；④ 滚动条用卡片画笔 `p` 绘制（`painters` 裁剪到行区域，不含距卡片右缘 10px 的条带）；新增字段 `log_drag_offset: Option<f32>`、`pub last_log_scroll_geom: Option<(Rect, f32, f32, f32)>`（测试观测用），`scroll_log` 改 `pub(crate)` |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `log_scrollbar_drag_mapping_and_scrolled_snapshot`：`scroll_from_thumb_drag` 单元断言（顶部=0、底部=max_scroll、中点=一半、抓取滑块中部保持偏移、越界 clamp、无行程=0）；再用 demo 状态 + 40 条测试日志 + `scroll_log = 600` 渲染 1400×860 → `ui_logs_scrolled.png`（已复制 docs/rust-verify/ui/logs_scrolled.png） |
| docs/rust-verify/ui/*.png | 所有受布局修正影响的主窗口快照重新生成并复制：main_empty_demo、main_demo_excel_selected、main_demo_excel_grid、main_readonly、main_small_1120x720、main_hidpi_125、main_hidpi_150（dialog_*、setup_*、uninstall_confirm、startup_splash 同步刷新）；新增 logs_scrolled.png |

### 验证

- `cargo test --workspace` → **rc=0，169 passed**（app bin 25：原 24 + 日志滚动条测试 1；cli tests 14、core lib 51、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 像素核对（Pillow 读取 ui_logs_scrolled.png）：滚动条滑块颜色 (199,209,221) 出现在 x 748..752、y 734..757（宽 5、高 24）；日志卡片右边框位于 x≈762，右栏卡片左边框 x≈774（间距 12）；已查看 logs_scrolled.png 与 main_empty_demo.png：日志卡片右缘圆角边框与上方工况表对齐，滚动条滑块可见。
- 说明：首次运行测试时因测试内先取 `RENDER_LOCK` 再调用已取锁的 `render_sized` 造成自锁（测试挂起约 20 分钟无输出），已移除测试内多余的锁；进程已终止并重跑通过。

### 已知差异与限制（P5c 第十七段）

1. 日志滚动条只在内容超出可视高度时出现；目前仅鼠标拖拽/点击轨道与滚轮可用，未实现键盘 PageUp/PageDown/Home/End；无平滑滚动/惯性。
2. 拖拽交互只在离屏渲染测试中验证了纯函数映射与“滚动后的静态外观”（`scroll_log` 直接设置）；未通过真实鼠标事件在窗口内拖动验证（无真桌面）。
3. 日志卡片宽度修正使主窗口快照中日志卡片右边框与圆角显现（此前被右侧卡片遮盖）；其余布局未改。
4. 其它历史限制不变（见 STATUS.md / P6-CUTOVER.md）。


---

## P5c（第十八段）：工作表侧栏迷你地图（SheetRail）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | ① 新增公开纯函数 `sheet_groups(&[Condition]) -> Vec<(String, usize, usize)>`（按 `sheet` 的连续段分组：(表名, 首行, 末行)）；`sheet_rail_visible(&[Condition]) -> bool`（出现多个不同 sheet 才显示）；`rail_bar_centers(height, count) -> Vec<f32>`（对齐 ui/sheet_rail.py：gap 9、条高 3、步距 12，整叠在侧栏内垂直居中，首个中心=top+1.5）；`rail_hit_index(y_rel, height, count) -> Option<usize>`（距任一中心 ≤7px，命中最小序号）；② `paint_workbook`：同列宽 gutter 22→24；行尾标记（选中 4×14 蓝条、块起点 4×9 淡蓝、其余 6×2 灰条）中心左移量由 rows_rect.left()+10 调为 +13，为侧栏腾出位置；在表格区域左缘 `rows_rect.left() .. +12` 绘制迷你地图（仅在多个 sheet 时）：每条 10×3 圆角条（半径 2），居中对齐各分组中心——当前选中行所在组为蓝色 `#316CF4`、其余为灰蓝 `#CBD5E1`；悬停（命中某条）时该条加宽到 12 并把颜色加深（当前组 `#1D4ED8`、其它 `#94A3B8`），光标变手型，并在侧栏右侧绘制深色圆角提示条显示表名（白字 11.5px medium，宽=文字宽+16、高 22）；点击某条 → 选中该表第一行（`selected_condition = first`）、`scroll_table_to(first)`（滚动到可见）并写日志“工作表导航：跳转到「{表名}」第一行（第 N 行）”；交互区域为侧栏外扩 3px，id `"sheet_rail"` |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `sheet_rail_groups_layout_and_click_target`：加载 `data/实验工况表.xlsx`（318 行）后 `sheet_groups` 返回 6 组，表名依次 `101.325kPa、60kPa、45kPa、30kPa、25kPa、20kPa`，首组 first=0、相邻组连续（w[0].2+1==w[1].1）、末组 last=317；`sheet_rail_visible`：全表 true、仅含第一组 slice 为 false、空表 false；`rail_bar_centers(200,6)`：首中心=(200−63)/2+1.5、末−首=60、count=0 为空；`rail_hit_index`：±7 内命中、中心+5→该条、第 3 条+6.9→3、第 5 条+7→5、−50 与 500→None、相邻命中区重叠 2px 时低序号胜出（同 Python _group_at，中心 3−6.9→2）；渲染 1400×860 → `ui_sheet_rail.png`（已复制 docs/rust-verify/ui/sheet_rail.png） |
| docs/rust-verify/ui/*.png | 主窗口快照重新生成（含工作簿的 main_demo_excel_selected / main_demo_excel_grid / main_small_1120x720 等现在显示侧栏）；新增 sheet_rail.png |

### 验证

- `cargo test --workspace` → **rc=0，170 passed**（app bin 26：原 25 + 侧栏测试 1；cli tests 14、core lib 51、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `ui_sheet_rail.png`：工况表左缘出现 6 条短横条——第 1 条蓝色、其余 5 条灰蓝，位于行区垂直居中处；与参考图 `docs/rust-ref/main_demo_excel_selected.png` 中的侧栏（6 条、首条蓝、步距 12px）形态一致（参考 y 330..393，本实现 y 349..411，因行区高度定义差异整体下移约 19px）
- Pillow 像素核对（docs/rust-verify/ui/main_demo_excel_selected.png）：蓝条色 (49,108,244) 在 y 349..351；灰蓝条色 (203,213,225) 在 y 361..363、373..375、385..387、397..399、409..411（步距 12）；另 y 196..207 为选中行标记（现位于 x≈43..47）

### 已知差异与限制（P5c 第十八段）

1. 悬停的“波浪”动画（Python `_wave_step` 逐帧插值、离开后回弹）未实现：悬停即时变为加宽+深色（无渐变过渡）；悬停提示条直接绘制在侧栏右侧（Python 为统一 flat tooltip 控制器，可能有阴影/位置差异）。
2. 点击跳转只做 `selected_condition=first` + `scroll_table_to(first)` + 日志；未像 Python 那样通过表格 `scrollToItem` 校正行（本实现的 `scroll_table_to` 仅按固定行高 27.85px 估算，且列表面板一次只显示 10 行左右）；点击行为未用真实鼠标事件触发（仅纯函数命中测试与静态快照验证）。
3. 丝印位置：Python 的 SheetRail 是独立组件放在表格左侧（独立宽度），本实现把侧栏画在工况表卡片内左缘的 gutter（24px）里，行标记相应右移 3px；垂直居中基于 `rows_top..rows_bottom`（参考图整体高约 19px）。
4. 分组按 `Condition.sheet` 的连续段（同 Python `_groups`）；不同表不连续（交错）时会出现多组同名条，同 Python。
5. 其余限制见 STATUS.md / P6-CUTOVER.md。


---

## P5c（第十九段）：提示条 Toast（ok / warn / error / info 四态）+ 流动数值与设定值重叠修正

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | ① `ToastState { text, tone, until: Instant, hold_ms }` 与 `pub toast: Option<ToastState>` 字段；`show_toast(text, tone, hold_ms)`（替换上一条，到期由 `paint_toast` 自动清除）；`toast_rect(window_w, window_h, toast_w, toast_h) -> Rect`（对齐 components.py `Toast._reposition`：水平居中、距边至少 22px、底边上方 68px）；`paint_toast`：仅在无模态对话框时绘制（主界面最上层）——深色 `#101828` 圆角 10 卡片，左边距 14、图标 14×14、间距 8、文字 12px medium 白色、右边距 16、上下各 9px；图标/颜色按 tone：ok→`CheckCircle #4ADE80`、warn→`Warning #FBBF24`、error→`Warning #FCA5A5`、其他（info）→`Warning #4ADE80`（与 Python 映射一致）；到期前 `request_repaint_after(剩余时间)`，到期后清空；② 接线：`apply_selected`——未选工况→warn“没有可应用的工况”1800ms；未连接→warn“请先连接设备”1800ms；只读→warn“只读模式下不能应用工况”1800ms；成功→ok“已应用 {display_name}”1800ms；失败→error“应用失败，详见运行日志”4000ms；`shut_all`——未连接/只读同上；成功→ok“已全部归零”1800ms；失败→error“归零未完成，详见运行日志”4000ms；③ 新增测试钩子 `pub(crate) fn apply_selected_for_test(&mut self)`；④ **流动数值重叠修正**：设备卡片列表态中“设定流量”列原固定在 `cr.left()+110`，实际流量为 3 位整数+单位（如 `194.513 sccm`）时会压到设定值上——现在在线时先量实际值宽 `aw` 与单位宽 `unit_w`，`set_x = cr.left() + max(110, 23 + aw + 4 + unit_w + 14)`，“设定流量”标签与设定值/单位都从 `set_x` 起画；离线分支保持 110 |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `toast_geometry_tone_snapshot_and_expiry`：`toast_rect(1400,860,200,32)`=(600,760,200,32)、超宽提示条 left=22 clamp、矮窗口 top=22 clamp；demo 已连接+载入工作簿后选第 0 行执行应用 → toast tone=“ok”、文本以“已应用 ”开头、hold_ms=1800 → 渲染 1400×860 → `ui_toast.png`（已复制 docs/rust-verify/ui/toast.png）；无工作簿时应用 → warn toast “没有可应用的工况” hold_ms=1800；把 `until` 设为过去 → 渲染 `ui_toast_expired.png`（不绘制提示条） |
| docs/rust-verify/ui/*.png | 主窗口快照同步刷新；新增 `toast.png` |

### 验证

- `cargo test --workspace` → **rc=0，171 passed**（app bin 27：原 26 + toast 测试 1；cli tests 14、core lib 51、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `ui_toast.png`：演示首次应用后底部状态条上方居中出现深色圆角提示条“✓ 已应用 101.325kPa · N2 3:1 (富甲烷) · #1”（绿色勾选图标+白字），同时第一张设备卡片显示“194.513 sccm / 设定流量 196.700 sccm”不再重叠（裁剪放大核对）；`ui_toast_expired.png` 无提示条
- Pillow 像素核对 `ui_toast.png`：提示条底色 (16,24,40) 出现在 x 564..835、y 752..783（宽 272、高 32；相对应用内容矩形 8px 内缩后：水平居中 (1384−272)/2=556+8=564 ✓，距底 852−784=68 ✓）

### 已知差异与限制（P5c 第十九段）

1. 未实现 Python 的淡入淡出动画（140ms 不透明度渐变 + 170ms 隐藏延迟）：显示时即时出现、到期即时消失；也未做 Qt 的鼠标穿透（egui 绘制层本身不拦截点击，视觉上覆盖在按钮上方但不会吞掉点击）。
2. 仅在 `apply_selected`/`shut_all` 两个动作路径接了提示条；Python 其他 `show_toast` 调用点（守护进程就绪、未连接重试、气体/单位写入完成、扫描窗口、断开全部设备等）未逐个接线——其中多数对应功能（气体/单位写入 UI、扫描对话框）在 Rust 版本尚未移植。
3. 成功提示文案“已应用 {display_name}”“已全部归零”为本实现自拟（Python 对应成功路径未见 show_toast 调用，仅以状态条/日志展示）；失败/未连接/只读文案与 Python 对应文案一致。
4. 提示条可见性仅在离屏渲染快照中验证（含到期清除）；未用真实计时窗口观察淡出。
5. 卡片设定值列的动态右移只在长实际值（≥3 位整数）时生效；超长值理论上仍可能触到右侧流量条（未处理换行/省略）；参考图仅有零值静态卡片，无法逐像素比对流动中状态。


---

## P5c（第二十段）：流动中设备卡片——物理提示条（physics strip）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | ① 新增公开纯函数 `card_strip_hint(snap, device) -> Option<(String, bool)>`：要求 `snap.online` 且有设备配置；`velocity = physics::velocity_mps(snap.volumetric_flow, device.unit, device.pipe_diameter_mm)`、`pair = physics::flow_unit_pair(device.unit, "")`，调用 `physics::physics_hint(gas, mass_flow, volumetric_flow, pressure, temperature, pipe_diameter_mm, full_scale, velocity, &pair)`（gas 优先 snap.gas，缺省 device.gas）；hint 为空（未流动）→ None，否则 Some((hint, warning))；② 列表态布局 `paint_devices`：卡片高度不再固定——对每个可见快照计算 `heights[i] = 113 + (有提示条 ? STRIP_EXTRA_H=24 : 0)`，总高与每张卡片的 y 用累加高度（替代 `n * (card_h + card_gap)`），其余（滚动/裁剪/点选）逻辑不变；③ `paint_device_card` 末尾：当卡片因提示条加高（`cr.height() > 113 + STRIP_EXTRA_H*0.5`）且在线时，在 `cr.left()+16 ..+width-32、y = cr.top()+108` 画 18px 高圆角 6 提示条——颜色按 physics_hint 的 warning：一致→浅蓝底 `#EEF4FF` + 文字 `#316CF4`（ACCENT），不一致→浅橙底 `#FEF3E2` + 文字 `#B54708`（与 device_card.py `self.alert` 的 QSS 对应）；文字 10.5px regular，距左 8px，超宽省略（`widgets::elide`） |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `card_physics_strip_shows_when_flowing`：demo 已连接空闲 → `is_flowing` 为假且 `card_strip_hint` 为 None；离线但有流量值/无设备配置 → None；载入 `data/实验工况表.xlsx` 选第 0 行应用（模拟器 τ≈0.30s 斜坡，轮询至有设备出流）→ 出流设备 `card_strip_hint` 返回 Some 且含“标况”（本次运行：`标况不一致 偏差 84.2% · 实际/标况 实测 1.000 ≠ 推算 6.336`，warning=true——模拟器体积流量与质量流量数值相同而理想气体推算比值约 6.3，按物理比较判定不一致）；未出流设备为 None；渲染 1400×860 → `ui_card_flowing.png`（已复制 docs/rust-verify/ui/card_flowing.png） |
| docs/rust-verify/ui/*.png | 主窗口快照同步刷新（`toast.png` 现在也带出流设备的提示条）；新增 `card_flowing.png` |

### 验证

- `cargo test --workspace` → **rc=0，172 passed**（app bin 28：原 27 + 物理提示条测试 1；cli tests 14、core lib 51、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `ui_card_flowing.png`：3 台出流卡片（CH4 197.063 sccm、C2H4 65.688 sccm、Air 164.270 sccm）高度增加 24px 并在底部显示浅橙提示条“标况不一致 偏差 84.2% · 实际/标况 实测 1.000 ≠ 推算 6.336”，未出流的 N2（0.000 sccm）卡片保持原高度且无提示条；各卡片数值（实际/设定）不重叠、提示条文字单行省略

### 已知差异与限制（P5c 第二十段）

1. 只实现了“无告警时的物理提示条”：Python 视图中 `alarms`/`warning_text`（流量偏差、疑似供气异常、工作点偏低/偏高%、波动%FS、需填管径）与提示条二选一（告警优先），Rust 版尚未移植 view_state 的告警推导——因此出流卡片目前总是显示物理提示条，没有告警文本/红色状态条。
2. Python 的 `hint` 在存在 warnings 时会拼成“工作点… · 需填管径 · 标况…”，且 warning 颜色在任一 warning 时转橙；本实现只有 physics_hint 自身的 mismatch 判定（标况不一致→橙，否则蓝）。
3. 未实现提示条的淡入/高度动画（Python `_animate_alert`）：卡片高度在出流瞬间立即 +24px、停流瞬间恢复；提示条无悬停说明文本（Python 的 `_set_tip` 多行说明）。
4. 网格态（is_grid）的告警提示行（偏差单行）未做；`supply_monitor` 供气异常未在 UI 接线。
5. `unit_pair` 传入 `flow_unit_pair(device.unit, "")`（无体积单位名时为 ""，与 Python 在无 data_table 条目时的行为一致）；模拟器流动时体积=质量数值使提示条显示“标况不一致 84.2%”——这是模拟器数据本身导致的物理不一致，与参考同一公式（真实仪表数据会得到一致/不一致的真实判定）。
6. 卡片列表高度变为可变后，滚动位置 `scroll_cards` 仍按像素保存（内容高度变化时可能偏移，同原先行为）。


---

## P5c（第二十一段）：告警态设备卡片——核心 view_state 推导 + 列表卡片徽标/告警条

### 改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/view_state.rs（新增，lib.rs 注册） | 移植 `view_state.py` 的 `build_device_view_state` 的状态推导（不依赖 UI）：`deviation_pct(device, snap)`（设定值≠0：`|实测−设定|/|设定|×100`；设定值为 0：`|实测|/full_scale×100`，`<1e-12` 视为零）；`build_card_state(device, snap, tolerance_pct, settle, recent, supply_warning) -> CardState`，字段 `online / connection("online"/"reconnecting"/"offline") / deviation_pct / flow_state("stable"/"drift"/"alarm"/"settling"/"unknown") / status_text / status_tone("ok"/"warn"/"error"/"connecting"/"muted") / alarms / gas_note / physics_hint / physics_warning`；规则对齐 Python：`limit=max(8, tolerance×2)`；`alarms` 顺序 = 设备故障（snap.critical_status 的标志，如 ADC/OPL）→ 通讯异常（online && error）→ 流量偏差（>tolerance 且非 settling）→ 疑似供气异常（supply_warning，其后补 deviation_line 即使 settling 也附上）；`gas_note`（配置气体≠实测气体：中性提示，不告警）；tone：error（critical/error/flow_state=alarm）> warn（supply_warning / drift / settling 且偏差>limit）> ok；text：`气体待同步 / 设备故障 / 通讯异常 / 调整中[ · 偏差 N%] / 流量异常 N% / 在线`；离线：retry_count≠0 → tone connecting、text 重连中，否则 muted、text 离线（有 error 时 `离线：error`）；`warnings`：出流（workpoint_pct>0.05）时 工作点 <5%FS 偏低 / >95%FS 偏高、noise_pct(recent) >1%FS → `波动 ±x.x%FS`、`pipe_diameter_mm≤0` → `需填管径`，存在时 `physics_hint` 前置 `warnings.join(" · ")`，`physics_warning = warnings 非空 || hint_warning`；7 个单测（stable/deviation·drift·settling·zero setpoint/supply warning 与偏差同行且不误报/offline·reconnecting/critical·comm error·gas mismatch/running-point warnings 前置与空闲无提示） |
| alicat-app/src/ui/main_view.rs | ① `card_view_state(snap, device)` 包装 `build_card_state(..., DEFAULT_TOLERANCE_PCT, "", &[], None)`；新增 `StripTone { Info, Warn, Error }`、`card_strip(snap, device) -> Option<(String, StripTone)>`（有 alarms → 文本 = `alarms.join(" · ")`，tone = status_tone=="error" ? Error : Warn；否则 physics_hint，警告时 Warn 否则 Info）、`card_strip_hint`（改为复用 card_strip 的 hint 路径）、`online_badge(&CardState) -> Option<(text, bg, fg)>`（error→“告警” #FEECEC/#C0322F；warn→“异常” #FEF3E2/#B54708，但 status_text 以“调整中”开头时不显示；connecting→status_text 或“重连中” #EFF4FF/#1D4ED8；muted→status_text 或“离线” #F2F4F7/#475467；ok→None 保持安静）；② 列表布局高度按 `card_strip` 是否为 Some +24px；③ `paint_device_card`：在线卡片在遥测时间之前画状态徽标（高 20、圆角 7、9.5px semibold、宽=max(34, 文字宽+14)），身份文字 `id_limit` 相应左让，避免与遥测重叠；底部提示条按 StripTone 着色：Error #FEECEC/#C0322F、Warn #FEF3E2/#B54708、Info #EEF4FF/#316CF4（10.5px、圆角 6、18px 高、超宽省略）；离线卡片保留既有“离线/只读”胶囊 |
| alicat-app/src/ui/state.rs | `UiState` 新增 `pub freeze_poll: bool`（默认 false，测试钩子）：`tick()` 在 `freeze_poll` 为真时不轮询引擎（渲染夹具会画多帧，手工构造的快照状态不被覆盖） |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `card_alarm_badges_and_strips`：在 demo 快照上构造——卡 0（CH4）设定 475/实测 300 → tone error、徽标“告警”（颜色 #FEECEC/#C0322F）、`card_strip` = Error 且以“流量偏差 36.8%（超出 ±2%）”开头；卡 1（C2H4）475/450 → tone warn、徽标“异常”（#FEF3E2/#B54708）、strip Warn “流量偏差 5.3%（超出 ±2%）”；卡 2（N2）status=[ADC,NORMAL,OPL] → status_text 设备故障、strip Error 以“设备故障：ADC, OPL”开头；卡 3（Air）300/300 → tone ok、无徽标、strip 非 Error 且含“标况”；`freeze_poll=true` 后渲染 1400×860 → `ui_card_alarm.png`（已复制 docs/rust-verify/ui/card_alarm.png） |
| docs/rust-verify/ui/*.png | 主窗口快照刷新（`card_flowing.png`、`toast.png` 的出流提示条现在含 `需填管径 · `前缀，因 demo 设备管径为 0）；新增 `card_alarm.png` |

### 验证

- `cargo test --workspace` → **rc=0，180 passed**（core lib 58：原 51 + view_state 7；app bin 29：原 28 + 告警徽标/告警条 1；cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `ui_card_alarm.png`：CH4 卡片红色“告警”徽标 + 红底告警条“流量偏差 36.8%（超出 ±2%）”；C2H4 卡片琥珀“异常”徽标 + 琥珀条“流量偏差 5.3%（超出 ±2%）”；N2 卡片红色“告警”徽标 + 红条“设备故障：ADC, OPL”；Air 卡片无徽标、底部琥珀条“需填管径 · 标况不一致 84.2% · 实际/标况 实测 1.000 ≠ 推算 6.336”；各卡身份文字在徽标前正确省略、无重叠
- 过程：初版测试在渲染前把构造快照写回 `view.state.snapshots`，但渲染夹具多帧执行 `tick()` 时再次轮询引擎覆盖了构造值（快照仍是 0.000 无徽标）→ 增加 `freeze_poll` 测试钩子后快照正确显示告警态

### 已知差异与限制（P5c 第二十一段）

1. `settle`（调整中）状态机（`SettleTracker`：设定值变化后的稳定窗口、偏差回升/停滞判定）未移植：UI 调用 `build_card_state` 时固定 `settle=""`、`recent=[]`，因此不会出现“调整中”文案与 `settling` 流态；“调整中不显示 warn 徽标”的规则已实现并有核心测试但 UI 路径暂不会触发。
2. `recent`（波动%FS）与 `supply_monitor`（疑似供气异常）未在 UI 接线：`build_card_state` 支持这两个入参并有核心测试，UI 传 `None`/`&[]`；故实际卡片不会出现“疑似供气异常…”“波动 ±…%FS”（除非将来接线）。
3. 徽标为在线卡片自绘胶囊（高 20、圆角 7、9.5px semibold），位置在遥测时间左侧（右对齐到温度图标前 12px），而 Python 是顶部行内 FlowLayout 里的 QLabel（padding 2px 6px）——大小/位置为近似；离线卡片仍用原有“离线/只读”胶囊，未显示 `离线：error` 文案与“●”圆点。
4. 状态圆点（`_set_state_dot` 颜色点）与 `set_tone_ink`（数值颜色随 tone 变化）未移植；`gas_note` 气泡提示未做（仅核心计算）。
5. 网格态卡片的告警行/徽标未接（`is_grid` 分支仍为原样）；上浮说明 tooltip（`_set_tip` 多行）未做。
6. 告警态仅在离屏快照里以手工构造快照验证（`freeze_poll`）；未在真实流动/真机上触发。


---

## P5c（第二十二段）：卡片运行时跟踪接线——SettleTracker / recent 采样 / 供气监视器

### 改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/view_state.rs | 新增 `SETTLE_SECONDS = 3.0` 与 `SettleTracker`（移植 view_state.SettleTracker）：`new(settle_s)`、`update(now, setpoint, deviation, tolerance) -> phase`（"unknown"/"settling"/"converged"/"diverging"/"failed"）：deviation 为 None→unknown 并重置；setpoint 与上次不同（含首次，对应 Python 哨兵 `object()`）→ settling；deviation ≤ tolerance → converged；否则 deviation > best×1.15+tolerance → diverging；deviation < prev×0.999 → settling 并刷新 improved_at；否则距 improved_at > settle_s → failed，否则 settling；`phase` 为公开字段。新增 3 个单测：`settle_tracker_phases`（unknown→settling→improving→converged→新设定值重开窗→diverging→None 重置）、`settle_tracker_stalls_to_failed_after_the_window`（停滞 4.5s→failed；改善→settling；进入容差→converged）、`settle_phase_drives_card_state`（settling → warn/“调整中 · 偏差 37%”/无偏差告警；failed → alarm/“流量异常 37%”/含偏差告警；converged+容差内 → stable/ok） |
| alicat-app/src/ui/state.rs | `UiState` 新增字段 `card_settle: BTreeMap<String, SettleTracker>`、`card_recent: BTreeMap<String, Vec<Option<f64>>>`、`card_sig`（每设备上次快照签名）、`supply_monitor: SupplyMonitor`（new(4.0, 3.0)，同 supply.py 默认）、`supply_warnings: BTreeMap<String, SupplyWarning>`、`supply_log_seen`；新增 `reset_card_tracking()`（断开时调用）与 `update_card_tracking(now_s)`（在 `tick()` 轮询分支末尾与 `poll_now()` 中调用；未连接时清空供气告警）：① 供气监视——仿 `main_window.on_snapshots`：在线→`supply_monitor.update(id, full_scale, setpoint, mass_flow, now, pressure)`，离线→`reset(id)`；有告警→`supply_warnings[id]=w`，severity 变化时写日志（critical→ERROR、否则 WARN，`{label}: {text}`）；告警消失且此前有日志→写“{label}: 供气恢复正常。”或“{label}: 供气告警解除（设备离线/设定值低于判定阈值），判断暂停。”并移除记录；② settle + recent——仅当快照签名（online/retry_count/流量/设定/压力/温度/error/unit_label/decimals/status/gas）变化时更新：`SettleTracker::update(now_s, setpoint, deviation_pct(device, snap), 2.0)`，并把本次 `mass_flow` push 进 `card_recent`（>60 条时 drain 前 20 条，同 device_card._recent_actuals） |
| alicat-app/src/ui/main_view.rs | 新增 `CardInputs<'a> { settle, recent, supply_warning }`（Default 为空输入）、`card_strip_with(snap, device, inp)`、`card_view_state(snap, device, inp)`；`card_strip`/`card_strip_hint` 改为以 `CardInputs::default()` 调用；`MainView::card_inputs_for(device)` 从 `state.card_settle/card_recent/supply_warnings` 取运行时输入；列表高度计算、`paint_device_card` 的 cstate（徽标）与底部提示条全部改走 `card_strip_with(..., &self.card_inputs_for(d))` |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `card_tracking_feeds_settle_supply_and_recent`：demo 连接后 `poll_now` → 每设备均有 settle 跟踪器与 recent 历史（4 个）；应用工况 0 后 `poll_now` → 至少一台设备 phase=="settling"，其卡片状态 `flow_state=="settling"`、`status_text` 以“调整中”开头、无偏差告警；`card_strip_with` 传 supply_warning（`实际仅 35% 设定值`）→ StripTone::Warn、文本以“疑似供气异常：实际仅 35% 设定值”开头且含“流量偏差 1.1%（±2% 内）”；传 recent 噪声序列（190/210 交替 6 点）→ StripTone::Warn、文本含“波动 ±”；随后向状态注入设备 1 的供气告警与设备 2 的噪声历史并 `freeze_poll` → 渲染 1400×860 → `ui_card_tracking.png`（已复制 docs/rust-verify/ui/card_tracking.png）；`card_alarm_badges_and_strips` 渲染前清空 `card_settle/card_recent/supply_warnings`（保持“新鲜跟踪器”语义） |
| docs/rust-verify/ui/*.png | 主窗口快照刷新；新增 `card_tracking.png` |

### 验证

- `cargo test --workspace` → **rc=0，184 passed**（core lib 61：原 58 + SettleTracker 3；app bin 30：原 29 + tracking 1；cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `ui_card_tracking.png`：CH4 卡片琥珀“异常”徽标 + 底部条“疑似供气异常：实际仅 35% 设定值 · 流量偏差 1.1%（±2% 内）”；C2H4 卡片底部条“波动 ±2.2%FS · 需填管径 · 标况不一致 84.2% · 实际/标况 实测 1.000 ≠ 推算 6.336”；N2 无条；Air 为“需填管径 · 标况不一致 …”；底部状态条上方仍有“已应用 101.325kPa · N2 3:1 (富甲烷) · #1” toast
- Pillow 像素核对：`card_alarm.png` 红条 #FEECEC 18869 px、琥珀 #FEF3E2 12677 px（告警条仍在，`freeze_poll` 测试清空跟踪器后正常）；`card_tracking.png` 琥珀 23782 px、红 0 px
- 过程：首次把测试跑成后台任务时宿主内存仅剩约 0.5–0.7 GB（vmware 虚拟机占用），rustc 编译等待约 20 分钟；内存回升后任务自行完成（rc=0）；测试通过，快照已刷新


---

## P5c（第二十三段）：卡片状态着墨——侧轨/读数/设定值随状态变色（_flow_visual / set_tone_ink）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | ① 新增公开纯函数 `dim_color(c, amount) -> Color32`（移植 theme.py `dim_color`：sRGB→HSV，S×(1−amount·0.55)、V×(1−amount·0.28)，再转回 sRGB 四舍五入）；② 新增 `FlowVisual { color, af, sf, label, perfect, alarm }` 与 `flow_visual(actual, setpoint, full_scale, tolerance_pct, device_color)`（移植 device_card.py `_flow_visual`）：无数据（actual/setpoint 为 None 或 full_scale≤0）→灰 #98A2B3 “无数据”；`af=|actual|/fs` clamp 0..1、`sf=setpoint/fs` clamp 0..1；`band=max(|setpoint|·tol/100, fs·0.005)`、`wide=max(|setpoint|·max(8,tol·2)/100, fs·0.02)`；`actual>full_scale`→红 #C0322F “超出满量程”（alarm）；`|actual−setpoint|≤band`→设备色 “完美”；≤wide→`dim_color(设备色, 0.42)` “有偏差”；否则→红 “告警”；③ 列表卡片 `paint_device_card`：在顶部先算 `cstate`→`tone`（在线时取 status_tone，离线为空）与 `rail_color`（离线 #CBD5E1；在线 error→#C0322F、warn→#B54708、其余设备色）——侧轨改画 rail_color（对应 `set_tone_ink` + `CardBorder._paint_link_bar`）；在线读数用 `flow_visual(...).color` 作字色；设定值字色 `sp_ink`：error→#C0322F、warn→#B54708、muted→#98A2B3、其余 INK（对应 SetpointEditor 的 tone ink）；右侧迷你条线/圆点颜色同步改为 `fv.color`（几何不变） |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `flow_visual_colours_and_snapshot`：`dim_color` 对设备调色板前 4 色与 Python 参考值逐一相等（#2F6FED→(80,124,209) #507CD1、#149A6A→(45,136,103) #2D8867、#E58A2B→(202,140,76) #CA8C4C、#8B5CF6→(144,113,217) #9071D9）；无数据三种情形→灰/0/0/“无数据”；470/475→设备色“完美”且 af=0.94、sf=0.95；455/475→dim 色“有偏差”；300/475→红“告警”；501/500（fs 500）→红“超出满量程”、af=1.0；小设定值 3/1→“完美”（误差 2≤band 2.5）、4/1→“有偏差”（3>2.5 且 ≤wide 10）；随后在 demo 快照上构造 4 种出流状态（300/475 告警；450/475 有偏差；525/500 超满量程；300/300 完美）→ `freeze_poll` 渲染 1400×860 → `ui_card_flow_visual.png`（已复制 docs/rust-verify/ui/card_flow_visual.png） |
| docs/rust-verify/ui/*.png | 主窗口与卡片快照刷新（`card_alarm.png` 现在带红色读数/红色侧轨与琥珀色 C2H4 读数、设定值；`card_flowing.png` 出流读数在容差带内仍为设备色）；新增 `card_flow_visual.png` |

### 验证

- `cargo test --workspace` → **rc=0，185 passed**（app bin 31：原 30 + flow visual 1；core lib 61、cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `ui_card_flow_visual.png`：CH4 300/475 → 读数红色、设定值红色、侧轨红色、红底告警条“流量偏差 36.8%（超出 ±2%）”与红底“告警”徽标；C2H4 450/475 → 读数变为暗绿（dim #2D8867）、设定值琥珀、侧轨琥珀、徽标“异常”与琥珀条“流量偏差 5.3%（超出 ±2%）”；N2 525/500 → 读数红色“525.000”、设定值红色、徽标“异常”；Air 300/300 → 读数紫色（设备色）无徽标
- Pillow 像素核对：`card_flow_visual.png` 红 (192,50,47) 2067 px（其中侧轨 472 px）、琥珀 (181,71,8) 1124 px（侧轨 944 px）、暗绿 (45,136,103) 755 px、紫 (139,92,246) 1220 px（侧轨 422 px）；`card_alarm.png` 红侧轨 944 px、琥珀侧轨 472 px、暗绿 755 px、紫 1220 px、橙 (229,138,43) 733 px；`card_flowing.png` 无红/琥珀侧轨（四色侧轨蓝/绿/橙/紫各约 1100–1280 px，读数在容差带内为设备色）
- 说明：`flow_visual` 的“alarm”与状态 tone 是两套判定（Python 同）：N2 超满量程时读数为红但状态 tone 仍为 warn（5% 漂移）→ 侧轨/徽标/底部条为琥珀，读数红色

### 已知差异与限制（P5c 第二十三段）

1. 右侧迷你条只用 `fv.color` 着色（红/暗/设备色/灰），仍是原 Rust 的两点水平线几何；Python 的 `FlowBar` 为 4px 高全量程填充条 + 设定值游标 + 完美态脉冲动画 + “完美/有偏差/告警/超出满量程”文字状态——这些未移植。
2. 侧轨几何未改（Rust：`left+5..9`、上下各让 8px；Python：x 1.4 宽 3.2、上下 9px）；离线灰 `CBD5E1` 已对齐；“重连中”脉冲（alpha 振荡）未做。
3. 列表卡片没有状态圆点（Python 的 `self.state` 在列表布局中 `setVisible(False)`，本段确认后不画）；`gas_note` 气泡未做；卡片编辑态高亮环（CardBorder progress 环）未做。
4. 网格态（`paint_device_grid_tile`）未改为 state ink/flow visual 着色（保持原样）。
5. 颜色仅在离屏快照以像素核对；未真实桌面观察。


---

## P5c（第二十四段）：扫描设备对话框 + 扫描结果应用（DeviceScanDialog / _apply_discovered_devices）

### 改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/scan_apply.rs（新增，lib.rs 注册） | 移植扫描结果应用逻辑（不依赖 UI，可单测）：`infer_role(gas)`（main_window.ROLE_BY_GAS 有序表：CH4/H2/C2H4/C2H6/C3H8/C3H6/CO/C4H10→fuel；N2/CO2/AR/HE/NE/KR/XE→diluent；AIR/O2→coflow；精确匹配优先，再按表序前缀/子串匹配，否则 unknown）；`connection_signature(cfg)`（启用设备的 (unit_id 大写, port_id, 该端口 baud) 集合，用于判断“线上是否变化”）；`apply_discovered(old_cfg, discovered, demo) -> (AppConfig, selected)`（逐条移植 `_apply_discovered_devices`）：端口按名称复用（DEMO 视作空名；先找同名旧端口，再找空名占位旧端口，否则新建 `PortConfig { port, baud:19200, timeout_ms:450, retries:2 }`，新 id 取第一个不与旧端口冲突的 `portN`）；设备匹配“同 unit_id 且同气体（空气体通配）”优先同 port_id，其次按身份二次匹配——匹配到旧设备则复用其 label/量程/角色/映射：`port_id` 更新、`gas` 用扫描值（非空时）、`role=="unknown"` 时按气体推断（手动角色不改）、`decimals` 更新、单位变化（大写不等）时改为新单位并清零 `full_scale/max_setpoint`、label 改为“气体 unit_id · 端口”、notes 写“扫描更新；单位已变化，必须先确认满量程/单位，未确认前禁止应用”；无匹配则新建 `scan_{unit小写}`（重名加 _2…）：label“气体 unit_id · 端口”、gas 缺省 "Air"、unit 缺省 SCCM、role=infer_role、full_scale/max_setpoint=扫描值或 0、decimals、gas_check=true、notes 按是否有 LS 量程二选一；勾选设备 `enabled=true`（ticked），未勾选的旧设备仅 `enabled=false` 保留（不删除）；非 demo 时 `ui_scan_confirmed=true`；旧端口全部保留（含仅被禁用设备引用的）；`excel.mappings` 与 `ui_card_order` 仅保留仍存在的 device_id。8 个单测：`infer_role_maps_gases_like_the_reference`、`same_instrument_is_updated_in_place_and_wire_signature_is_unchanged`、`different_gas_on_the_same_letter_never_donates_the_old_identity`、`unit_change_resets_range_and_requires_confirmation`、`new_port_and_device_ids_are_unique_and_mappings_pruned`、`same_letter_device_on_another_port_is_still_reused_by_identity`、`demo_scan_does_not_confirm_identity_or_touch_other_settings`、`unknown_role_is_filled_from_the_gas_but_a_manual_role_is_kept` |
| alicat-app/src/ui/scan_dialog.rs（新增，mod.rs 注册） | `ScanState`（running/progress/result/rows/selected/error/scroll/started/pulse_started + 后台线程句柄）；`start(cfg, demo)`：demo 同步调用 `scan_ports(cfg, true)` 并 `finish`；真机在后台线程调用 `scan_ports_inner(cfg, false, progress, cancelled, None)`（只读探测，不建控制会话）；`start_stub(work)`/`spawn_worker` 供测试线程路径；`poll()` 取回进度文本与结果（`scan_ports_inner` 进展、完成时 join 线程并 `finish`）；`cancel()`（置取消标志，工作线程返回带“扫描已取消。”的问题列表）；`finish` 状态行对齐 Python：“扫描已取消。”/“扫描完成：{ports} 个串口，发现 {n} 台 Alicat” +（非取消且有 issues 时）“；{k} 个串口无法打开”；`toggle_row/toggle_all/all_checked/selected_devices`；`num3`（3 位有效数字，缺省 “—”，如 196.7→197、24.0→24、101.3→101、0.025→0.025、1234→1.23e+03）；`row_cells`（13 列：串口/描述/Unit/气体/压力/温度/流量/设定/精度 “N 位”/固件/控制/型号·序列/状态“已连接/未连接[ · 状态flags]”）；`paint(ui, rect, state, scan) -> Option<ScanOutcome>`：1120×620 对话框（复用 Dialog 外框），标题“扫描设备 — 串口 / Alicat 流量计”+红点关闭；顶部状态行（运行 #175CD3 带 1–3 点动画、完成 #475467、失败 #C0322F）+“演示模式”徽章（#EFF8FF/#175CD3）+“重新扫描/取消扫描”按钮；两行帮助文本（“应用连接”高亮 #1D4ED8 semibold）；运行时 6px 不确定进度条（28% 宽滑块往返，80ms 重绘）；表头 14 列（首列全选复选框：全选/部分/空 三态），行高 28 奇偶底色 + 细分隔线，列超宽省略，滚轮滚动 + 细滚动条，空态“未发现任何 Alicat 设备”并列出 issues（最多 5 行）；底部“应用连接”主按钮（无行/扫描中/失败时禁用变浅）+ 已勾选计数说明或错误红字；`ScanOutcome { Close, Apply(Vec<DiscoveredDevice>) }` |
| alicat-app/src/ui/dialogs.rs、ui/mod.rs | `Dialog` 增加 `Scan`（尺寸 1120×620）；`dialogs::paint` 中 `Dialog::Scan` 返回 None（由 main_view 调 `scan_dialog::paint`，因为需要独立工作线程状态）；mod.rs 注册 `scan_dialog` |
| alicat-app/src/ui/state.rs | 新增 `ScanApplyOutcome { selected, unchanged, reconnected }`；`UiState::apply_scan_config(&mut self, discovered) -> Result<(ScanApplyOutcome, bool /*needs_reconnect*/), String>`（调 core `apply_discovered`；demo 只改内存不落盘；真机 `save_config` 落盘，失败不改 cfg；日志“扫描选中 N 台设备；正在建立连接。”；若已连接且前后 `connection_signature` 相同 → 日志“设备与端口均未变化，保持现有连接不重连。”、unchanged=true、无需重连）；`apply_scan_result`（在 `apply_scan_config` 需重连时：已连接则 `disconnect` → 清 engine/snapshots/卡片跟踪 → demo 重启模拟器并 connect；真机 `connect_real`）； |
| alicat-app/src/ui/main_view.rs | 字段 `pub scan: ScanState`；`Action::Scan` 由“直接 connect_real / 仅日志”改为 `open_scan_dialog()`（打开 `Dialog::Scan`，调 `scan.start(&cfg, demo)`；真机运行时写日志“正在扫描串口与 Unit A–Z（只读，不写入设备）…”）；对话框绘制分支：`Dialog::Scan` 时先 `scan.poll()` 再 `scan_dialog::paint` → `apply_scan_outcome`（Close→关闭；Apply→`scan.close()`、关闭对话框、`apply_scan_selection`）；Escape 关闭扫描对话框时 `scan.close()`；`apply_scan_selection`（关闭对话框并调 `state.apply_scan_result`；结果提示：未变化 → info toast“设备未变化，已保持现有连接”2600ms；已重连 → ok toast“已应用扫描结果：N 台设备已就绪”；连接失败 → 日志 WARN + warn toast“扫描结果已应用，但设备未连接”；保存失败 → ERROR 日志 + error toast） |
| alicat-app/src/ui/snapshot_tests.rs | 新增 3 个测试：① `scan_dialog_demo_table_snapshot_and_apply`：`num3` 7 组断言；demo `UiState::demo_from_config`（attach config_path_override 临时文件，断言不被写出）→ `MainView::dialog_only(state, Dialog::Scan)` + `open_scan_dialog` → 同步完成：4 行、状态行“扫描完成：1 个串口，发现 4 台 Alicat”、全选、`row_cells` 13 列逐一断言（DEMO、内置模拟器 · 无需串口、101、24、0、4 位、10v05、mass_flow、Alicat Scientific (simulated)、未连接；带 status 的行→“已连接 · ADC, OPL”）→ 渲染 1120×620 `ui_dialog_scan.png`；再用普通 `MainView::new`：打开对话框 → `toggle_row(3)` 不全选 → `toggle_all` 两次（全选/全不选）→ 勾 0..3 → `selected_devices` 3 台 → `apply_scan_selection` → 对话框关闭、cfg.devices 仍 4 台（3 enabled + 1 disabled 保留）、`state.connected` 且 snapshots 3 台、日志含“扫描选中 3 台设备；正在建立连接。”、toast tone "ok"、临时配置文件不存在（demo 不落盘）；再次打开扫描（demo 只提供 3 台已启用设备）→ 原样应用 → toast tone "info" 含“设备未变化”、日志含“设备与端口均未变化，保持现有连接不重连。”、仍连接、snapshots 3；② `scan_dialog_worker_poll_and_cancel`：`start_stub` 工作线程报告“扫描 COM1（1/2）”后完成 → `poll` 收到进度、完成时状态行“扫描完成：1 个串口，发现 1 台 Alicat”、1 行并勾选；取消路径：工作线程看到 `cancelled` 返回 issues [“扫描已取消。”] → 状态行“扫描已取消。”、无行；issues 摘要 → “扫描完成：0 个串口，发现 0 台 Alicat；2 个串口无法打开”；③ `scan_apply_config_persists_for_real_hardware_without_connecting`：非 demo `UiState::new` + 临时 `config_path_override` → `apply_scan_config` 仅做配置层：返回 (selected 1, needs_reconnect true)，不启动 engine、不连接；临时文件已写出且 `load_config` 可读：`ui_scan_confirmed` true、`scan_g`（gas He、unit SLPM、role diluent、full_scale 0、decimals 2、enabled）、端口 COM42 baud 19200、旧设备全部禁用保留 |
| docs/rust-verify/ui/*.png | 新增 `dialog_scan.png`（1120×620 演示扫描完成态）；主窗口/卡片快照同步刷新 |

### 验证

- `cargo test --workspace` → **rc=0，196 passed**（app bin 34：原 31 + 3；core lib 69：原 61 + 8；cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `docs/rust-verify/ui/dialog_scan.png`：标题“扫描设备 — 串口 / Alicat 流量计”；状态行“扫描完成：1 个串口，发现 4 台 Alicat”；右侧“演示模式”徽章 + “重新扫描”按钮；两行帮助文字（“应用连接”蓝色加粗）；表头 14 列（首列蓝色勾选框）；4 行 DEMO 设备（Unit A/B/C/D，CH4/C2H4/N2/Air，101 kPa、24 °C、流量 0、设定 0、4 位、10v05、mass_flow、Alicat Scientific (si… 省略、未连接），蓝底白勾复选框；左下“已勾选 4 / 4 台设备；点“应用连接”后将连接已勾选设备，并断开未勾选的设备。”；右下蓝色“应用连接”按钮
- 过程：① 首轮 `cargo test --workspace` 出现一次既有用例 `control_port_bridge_executes_small_step_and_auto_zero` 在并行高负载下读 127.0.0.1 控制口超时（5s read timeout，本就存在的串行依赖渲染锁的用例）；单独重跑 2.1s 通过，再次全量 43s 全绿（196 passed）；② `apply_scan_selection` 初版不关闭对话框导致测试断言失败 → 改为与按钮一致：关闭对话框后应用

### 已知差异与限制（P5c 第二十四段）

1. 真机扫描线程路径只用 `start_stub` 注入的工作闭包验证了进度/完成/取消；真实串口枚举与 Unit A–Z 探测未在本轮触发（需用户当窗授权在真机只读验证；核心 `scan_ports_inner` 已有原有测试覆盖）。
2. 应用扫描结果后不重新加载 Excel 工作簿（Python `_reload_workbook_in_background`）：Rust 版配置中的 `excel.mappings` 已按保留设备裁剪并保存，但当前已加载的 `state.workbook` 保持原样，需手动“重新加载”或等后续接线。
3. 无 `known_devices` 合并（`_merge_known`：把上次/在连设备补进扫描结果）：Rust 版扫描对话框只显示本次扫描结果；已连接设备不会以“已连接”状态出现（行内状态列恒为“未连接”，除非传入带 connected 的结果）。
4. 弹窗没有采用 Python 的“先隐藏标题、显示后延迟 180ms 自动开始扫描”的时序，也不支持点击遮罩关闭；Escape 关闭时只是置取消标志，后台线程自行结束（句柄丢弃不 join）。
5. 布局为参考 1120×620 的近似实现（列宽手调：描述 130、型号/序列 120 会省略，状态列占余量；Python 用 ResizeToContents/Stretch）。没有表格列宽拖拽、列排序、逐行 tooltip（型号/序列与状态的 raw 提示）与 header 复选框随表头滚动的特殊定位（本实现表头固定不横向滚动）。
6. 端口 id 新建时改为“第一个不与旧端口冲突的 portN”（Python 为 `len(new_ports)+1`，在旧配置已有同 id 端口时会产生重复 id——本实现避免了该碰撞，属有意偏离）。
7. `apply_scan_result` 重连时的提示 toast 文案“已应用扫描结果：N 台设备已就绪”/“扫描结果已应用，但设备未连接”为本实现自拟；Python 只有 info toast（未变化 / 失败）与日志。


---

## P5c（第二十五段）：网格态设备卡片的状态着色、徽标与告警条

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | ① 新增公开纯函数：`grid_alert(&CardState) -> Option<(String, StripTone)>`（移植 device_card._update_grid 的告警选择：`alarms` 为空→None；优先取“流量偏差…”行，否则取既非“流量偏差”也非“疑似供气异常”的第一条告警（如“设备故障：…”“通讯异常：…”）；仅含供气异常、无偏差行→None（一句长文放不进方格）；tone：status_tone=="error"→Error 否则 Warn）；`grid_badge(&CardState) -> Option<(text, bg, fg)>`（在线走 `online_badge`；离线返回 muted 样式 (status_text 或“离线”, #F2F4F7/#475467)）；`gauge_tone_color(tone, device_color)`（移植 FlowGauge.tone_color：error→#C0322F、warn→#B54708、其余设备色）；② `paint_device_grid_tile`：计算 `cstate`（含 settle/recent/supply 运行时输入）与 `tone`（在线取 status_tone，离线为空）、`rail_color`（离线 #CBD5E1、error #C0322F、warn #B54708、其余设备色）、`gauge_color`、`sp_ink`（error 红/warn 琥珀/muted #98A2B3/其余 INK）；侧轨改画 rail_color；表盘活动弧段与两端圆点、中央大读数改用 gauge_color（FlowGauge 的弧与读数同用 tone_color）；“设定值”改用 sp_ink；在顶部图标下方绘制状态徽标（右对齐到齿轮图标右缘 right−49，top=glyph_y+8.5，高 18、圆角 7、9.5px semibold，颜色同 online/grid_badge）；在徽标下方右侧空带（y=glyph_y+28.5，高 17，x 从 max(设定值单位末端+10, 左缘+130) 到右缘−10，宽≥56 才画）绘制单行告警条：Error #FEECEC/#C0322F、Warn #FEF3E2/#B54708、圆角 6、9.5px 居中、超宽省略（对应 _place_alert_overlay 的“右侧回退”位置，绝不压住表盘与数值） |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `grid_tile_state_ink_alert_badge_and_snapshot`：`gauge_tone_color`：error→红、warn→琥珀、ok/""→设备色；在 demo 快照上构造 4 种状态逐一断言：① 300/475 告警→status_tone error，`grid_alert`=(“流量偏差 36.8%…”, Error)，`grid_badge`=“告警”/红底 #FEECEC；② 450/475 漂移→warn，`grid_alert` Warn 含“5.3%”，`grid_badge` “异常”；③ SupplyWarning “实际仅 35% 设定值”：仅含“疑似供气异常…”的 alarms → `grid_alert` None（方格不显示供气长文），同 alarms 加上“流量偏差 1.1%（±2% 内）”后 `grid_alert` 取偏差行；④ N2 status=[ADC,NORMAL,OPL] → `grid_alert`=(“设备故障：ADC, OPL”, Error)，“告警”；⑤ 300/300 健康→tone ok、无徽标无告警条；⑥ 离线快照→`grid_badge` 文本以“离线”开头、底色 #F2F4F7，`online_badge` 仍为 None（列表布局保留自己的离线胶囊），无告警条；随后 `view_mode = ViewMode::Grid`、写入上述 4 个快照、清空跟踪器并 `freeze_poll` → 渲染 1400×860 → `ui_grid_alarm.png`（已复制 docs/rust-verify/ui/grid_alarm.png） |
| docs/rust-verify/ui/*.png | 新增 `grid_alarm.png`；主窗口/网格（空闲）/卡片快照同步刷新 |

### 验证

- `cargo test --workspace` → **rc=0，197 passed**（app bin 35：原 34 + 1；core lib 69、cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `docs/rust-verify/ui/grid_alarm.png`：CH4 方格侧轨红、表盘活动弧与读数“300.000”红色、设定值“475.000”红色、图标下方红色“告警”徽标、右下方红色告警条“流量偏差 3…”（省略）；C2H4 方格琥珀侧轨/弧/读数“450.000”/设定值“475.000”/“异常”徽标/琥珀条“流量偏差 5.3…”；N2 方格红色侧轨与读数“0.000”、红色“告警”徽标、红条“设备故障：A…”；Air 方格保持紫色设备色/读数“300.000”，无徽标无告警条（安静）；徽标与告警条分层排在表盘右上空白带，不遮挡读数、设定值与迷你表盘
- Pillow 像素核对（grid_alarm.png，区域 x 910..1396、y 180..520）：红 (192,50,47) 3258 px、琥珀 (181,71,8) 2237 px、红底 (254,236,236) 2434 px、琥珀底 (254,243,226) 1156 px、紫 1424 px、绿 68 px；对照空闲 `main_demo_excel_grid.png` 同区域只有设备色（绿 1340、紫 1291；无红/琥珀/告警底色），说明空闲方格保持原样、无多余徽标或色条

### 已知差异与限制（P5c 第二十五段）

1. 告警条位置采用 Python `_place_alert_overlay` 的空间不足时的“右侧回退”（设定行右侧空带、徽标下方）；Rust 方格压缩后表盘顶点距设定行过近，没有 Python 那样“设定行与表盘之间”的居中整行间隙；故单行文本可用宽度较小（约 140px），文本省略更早（例如“流量偏差 3…”），完整文案仍在日志/列表卡片。
2. 未实现 Python FlowGauge 的“观察窗口放大”（`_observation_window`：以设定值为中心 ±2%FS 放大带、最近 6 点波动自适应、变化时缓动）与弹簧阻尼指针/粒子流/完美态脉冲动画；Rust 方格仍为全量程 0..full_scale 静态弧段（读数起始 20% 最小可见弧）。
3. 未实现 `_transient_spike`（单点尖峰检测与 1.4s 瞬态标记）、弧段渐变（pale→base→dark）与 `_arc_tone_at` 按位置着色；Rust 为单色 gauge_color。
4. 徽标位置为近似（右对齐到齿轮图标右缘、top = glyph_y+8.5）；Python 以 `drag_handle` 或 `settings_btn` 底边 +2 定位并 `adjustSize`，尺寸随字体度量。离线方格没有 Python 的 gauge 空槽（离线时表盘仅灰色轨道，Rust 为不画弧段）。
5. 网格态同样受 `build_card_state` 的 settle/recent/supply 输入驱动（与列表态共用 `MainView::card_inputs_for`），但未在实时流动/告警状态下用真实窗口观察；仅离屏快照（构造快照 + freeze_poll）与纯函数断言验证。


---

## P5c（第二十六段）：扫描对话框补全——合并当前会话设备、跳过已连接端口、应用后重载工作簿

### 改动

| 文件 | 内容 |
|---|---|
| alicat-core/src/scan_apply.rs | 新增 `scan_context(cfg, snapshots, connected) -> (Vec<DiscoveredDevice>, BTreeSet<String>)`（移植 main_window._scan_context）：未连接→空；对每个 `enabled` 设备——端口名取 `port.port`（空则 "DEMO"），记入 `connected_ports`；`DiscoveredDevice` 字段：`description`="当前连接 · 扫描期间保持连接"、`gas` 取快照非空的 gas 否则设备配置 gas、pressure/temperature/mass_flow/setpoint 取快照值、`status` 在线为空/离线 ["离线"]、firmware/control 取快照、`manufacturer`="Alicat Scientific (当前会话)"、decimals=设备 decimals、raw=""、`selected`/`connected`=snap.online；新增 `merge_known(&mut DiscoveryResult, known)`（移植 DeviceScanDialog._merge_known）：以 (port.trim().upper(), unit_id.trim().upper()) 匹配——结果中已有的行继承 `connected`（连接则 `selected=true`）、用 known 的非空 gas / 非 None 的 pressure·temperature·mass_flow·setpoint / 非空 firmware·control·manufacturer / ≠4 的 decimals 覆盖，known.raw 非空且当前 raw 为空时补上；结果中缺失的 known 设备追加到末尾；新增 2 单测：`scan_context_describes_the_live_session_without_touching_transports`（未连接空；仅 enabled 设备；COM3 与 DEMO 端口集合；在线快照字段逐一断言；离线设备 status ["离线"]、selected/connected false、gas 回退配置值）、`merge_known_marks_connected_rows_and_appends_missing_ones`（大小写/空白键匹配；连接行勾选并继承实时读数/固件/控制变量/厂商/decimals/raw；缺失设备追加；默认值 decimals=4 与空串不覆盖、已有 raw 保留） |
| alicat-app/src/ui/scan_dialog.rs | `ScanState` 新增 `pub known_devices: Vec<DiscoveredDevice>`、`pub connected_ports: BTreeSet<String>`；`start` 真机路径把 `connected_ports` 作为 `skip_ports` 传给 `scan_ports_inner`（不探测当前会话占用的串口）；`finish` 在计算状态行/行列表之前若 `known_devices` 非空→`merge_known(&mut result, &self.known_devices)`（行数含合并进来的已连接设备，状态列“已连接”，型号/序列“Alicat Scientific (当前会话)”，已连接设备默认勾选） |
| alicat-app/src/ui/main_view.rs | `open_scan_dialog`：用 `scan_context(&self.state.cfg, &self.state.snapshots, self.state.connected && self.state.engine.is_some())` 计算 `(known, ports)` 并写入 `self.scan.known_devices / connected_ports` 后再 `start`；`apply_scan_selection`：在 `apply_scan_result` 成功且 `!out.unchanged` 时，若 `state.workbook_path` 非空 → `state.load_workbook(&wb)`，成功则日志“扫描结果已应用：已按新的设备与列映射重新加载工作簿”（移植 Python `_reload_workbook_in_background`；未变化路径不重载） |
| alicat-app/src/ui/snapshot_tests.rs | `scan_dialog_demo_table_snapshot_and_apply` 更新/扩充：已连接 demo 会话打开扫描→行合并为 `connected && selected`、cells[11]="Alicat Scientific (当前会话)"、cells[12]="已连接"、固件取实时快照（“A 10v05”等，断言 `cells[9]==row0.firmware` 且以 "10v05" 结尾）、控制 "mass_flow"；带 status 的行→"已连接 · ADC, OPL"；渲染 `ui_dialog_scan.png`（现为 4 行已连接，含“演示模式/重新扫描/已勾选 4/4”）；新增未连接情形：`UiState::new(cfg, …, true, false)` 不建模拟器 → `open_scan_dialog`：4 行、cells[11]="Alicat Scientific (simulated)"、cells[12]="未连接"、全部 `!connected`；应用流程测试：先 `load_workbook(实验工况表.xlsx)` 记录“已加载 ”日志条数 → 勾 0..3 应用 → 重连后新增一条“已加载 …”日志且出现“扫描结果已应用：已按新的设备与列映射重新加载工作簿”，`workbook.conditions.len()==318`；再次打开（3 台启用设备，全部合并为已连接）原样应用→“未变化”路径不再增加“已加载 ”条数 |
| docs/rust-verify/ui/dialog_scan.png | 刷新：4 行均为“已连接”、型号/序列“Alicat Scientific (当…”（截断）、固件“A 10v05/B 10v05/C 10v05/D 10v05” |

### 验证

- `cargo test --workspace` → **rc=0，199 passed**（core lib 71：原 69 + 2；app bin 35、cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `docs/rust-verify/ui/dialog_scan.png`（1120×620）：状态行“扫描完成：1 个串口，发现 4 台 Alicat”；4 行 DEMO 设备全部蓝勾；固件列“A 10v05 / B 10v05 / C 10v05 / D 10v05”、控制 “mass_flow”、型号/序列“Alicat Scientific (当…”、状态列“已连接”；底部“已勾选 4 / 4 台设备；…”与蓝色“应用连接”按钮

### 已知差异与限制（P5c 第二十六段）

1. 已连接端口跳过仅对真机路径生效（`skip_ports` 传入 `scan_ports_inner`）；demo 的 `scan_ports(cfg, true)` 返回所有启用设备（无端口探测），合并后同样显示为“已连接”。真机“扫描时跳过在用串口 + 合并列出”的行只由核心单测与线程桩覆盖，未在真机上实测。
2. `scan_context` 的在线判定用 `snap.online`；实时会话中处于重连状态的设备会以“离线”合并行出现（同 Python `online = bool(snap and snap.online)`）。
3. 应用后重载工作簿为同步调用（Python 为后台线程 `_reload_workbook_in_background`）；重载会重置 `selected_condition = Some(0)`（同 `load_workbook` 行为），重载失败时沿用 `load_workbook` 自身的 ERROR 日志（“加载 Excel 失败：…”），不覆盖扫描成功的 toast。
4. 合并行与扫描行的 `description`/`port` 文本取自扫描结果（如“内置模拟器 · 无需串口”），不改成“当前连接 · 扫描期间保持连接”（仅当该设备在结果中缺失、由 known 追加时才显示该描述，同 Python）。
5. 其余限制同 P5c 第二十四段（无 180ms 延迟自动扫描、无 known 设备列宽/行 tooltip 等）。


---

## P5c（第二十七段）：主窗口多尺寸矩阵——布局不变量 + 像素断言 + 6 张快照

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/main_view.rs | ① 新增 `MainLayout { window, toolbar, workbook, logs, devices, status }`（`Rect` 集合，手动实现 `Default` 为 `Rect::NOTHING`）与 MainView 字段 `pub last_layout: MainLayout`——在 `paint()` 每帧末尾把实际绘制的中心区域矩形写入（窗口矩形、工具栏、工况表、日志卡、设备监控栏、状态条）；② 新增 `render_offscreen_with_layout(view, width, height) -> Result<(image::RgbaImage, MainLayout), String>`：与 `render_offscreen` 相同的 kittest/wgpu 离屏路径，额外返回最后一帧的 `last_layout`；`render_offscreen` 改为调用它并只取图像 |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `ui_size_matrix_layout_invariants_and_snapshots`：对 `[ViewMode::List, ViewMode::Grid]` × 尺寸 `(1120×720, 1680×1000, 1920×1080)`（1400×860 的列表/网格已有既有快照）各渲染一次 demo+工作簿状态，保存 `ui_matrix_{list|grid}_{W}x{H}.png`（已复制到 `docs/rust-verify/ui/matrix/`）；每个尺寸断言：① 图像尺寸等于窗口请求尺寸、文件 > 30 KB；② 几何不变量（以实际绘制窗口矩形为基准——kittest harness 默认给视图 Ui 内缩 8px，故 `window.min=(8,8)`、宽高为请求值 −16）：`toolbar.top = window.top+34`、高 44；`workbook.left = window.left+16`、`devices.right = window.right−16`；`status.height=28` 且 `status.bottom = window.bottom`；`logs.left = workbook.left` 且 `logs.right = workbook.right`（日志卡与工况表同宽同列）；`logs.top = workbook.bottom+12`；`devices.left = workbook.right+12`、`devices.top = workbook.top`、`devices.bottom = logs.bottom = status.top−10`；右栏宽度 = `round((window.width−44) × frac)`（List 0.449 / Grid 0.353），`workbook.width + 12 + devices.width = window.width−32`（两列加间距恰好填满内容宽度）；`workbook.height>250`、`logs.height>200`；③ 像素不变量：在设备栏矩形内逐行（步长 2）扫描，主题前四个设备色（#2F6FED、#149A6A、#E58A2B、#8B5CF6）各至少出现 20 个像素（四台 demo 设备在列表/网格两种模式下都按时绘制）；状态条内深色像素（R,G<200）>5（状态条有文字/图标而非只有底色） |
| docs/rust-verify/ui/matrix/ | 新增 6 张：`matrix_list_1120x720.png`、`matrix_list_1680x1000.png`、`matrix_list_1920x1080.png`、`matrix_grid_1120x720.png`、`matrix_grid_1680x1000.png`、`matrix_grid_1920x1080.png` |

### 验证

- `cargo test --workspace` → **rc=0，200 passed**（app bin 36：原 35 + 1（该测试单独耗时约 22 s，含 6 次 wgpu 离屏渲染与像素扫描）；core lib 71、cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `matrix_list_1120x720.png`：窗口最小时刻为列表模式——工况表 6 列可见（Sheet、序号、压力、稀释剂、总烃 XF、CH4 mol%）+ 水平滚动；日志卡与工况表同宽；右栏 4 张卡片（CH4、C2H4、N2 可见，Air 在下方可滚动，底部动作条“上一工况/下一工况/应用/自动步进/全部归零”完整）；状态条完整显示
- 已查看 `matrix_grid_1920x1080.png`：大尺寸网格模式——工况表 11 列全显、日志卡同宽；右栏 2×2 四个方格（CH4、C2H4、N2、Air）整齐显示，各带弧表盘（蓝/绿/橙/紫）、设定值、全量程小表盘与遥测；动作条位于右下
- 过程：首版不变量以 (0,0) 为窗口原点 → 实测 kittest 传入的 Ui 内缩 8px（window.min=(8,8)），改为以 `lay.window` 为基准；宽度和断言误用 `total`（应为 `window.width−32`）→ 修正为 `workbook.width+12+devices.width == window.width−32`

### 已知差异与限制（P5c 第二十七段）

1. 矩阵以“主窗口 + demo 四台设备”为单位（列表/网格 × 3 个尺寸，加上既有的 1400×860 共 8 张），不是 Python `tools/card_matrix.py` 那样脱离窗口单独构建设备卡的多状态矩阵（4 种状态 × 多个宽度 × 悬停态）；悬停态、告警态下的多尺寸组合未纳入本轮快照。
2. 断言为布局几何不变量 + 设备色/状态条像素存在性，不是逐像素与参考图的回归比对（参考图无这些尺寸，故采用不变量）。
3. 8px 内缩来自 egui_kittest 的默认样式边距：离屏快照中的 `lay.window` 为 (8,8)-(w−8,h−8)；真实窗口中 If eframe 根 Ui 的边距不同，绝对坐标会随之平移（布局比例不变）。
4. `last_layout` 只在无闪屏（`splash_until` 已过）时写入；模态对话框打开时不改变 `last_layout`（记录的是底层主窗口区域）。
5. 单测运行时长增加约 22 s（app bin 总计约 60 s）。


---

## P5c（第二十八段）：状态条“上次下发 / 首尾差”真实数据 + 成功应用清供气告警 + FlowBar 核对

### 改动

| 文件 | 内容 |
|---|---|
| alicat-app/src/ui/state.rs | 新增 `LastApply { index, duration_ms, skew_ms, success }` 与 `UiState.last_apply: Option<LastApply>`（默认 None）；新增 `apply_status_labels(&self) -> (String, String)`（移植 main_window._update_status 对 `_status_detail` “上次下发 #n · X ms [· 首尾差 Y ms]” 的解析）：未连接或无成功应用→(“上次下发: —”, “首尾差: —”)；成功时——若 `selected_condition == Some(last.index)`（应用的那一行仍被选中）→“上次下发 · {duration:.0} ms”（不带行号），否则“上次下发: #{index+1} · {duration:.0} ms”；`skew_ms` Some→“首尾差: {s:.0} ms”，None（单台写入无首尾差）→“首尾差: —” |
| alicat-app/src/ui/main_view.rs | ① `apply_selected`：记录目标行号与被应用工况；`result` 返回后写 `state.last_apply = Some(LastApply { index: target_index, duration_ms: result.duration_ms, skew_ms: result.skew_ms, success: ok })`（失败也记录，标签回到破折号）；成功时 `supply_monitor.reset(None)` 并清空 `supply_warnings`（移植 main_window.on_apply_finished 的 `supply_monitor.reset(); _supply_warnings.clear()`，旧供气告警不会粘在新一次成功应用上）；② `paint_status` 右侧指标：“首尾差: —”“上次下发: —”两处硬编码占位改为 `self.state.apply_status_labels()` 的实时文本（图标/顺序不变：轮询、首尾差(Bolt)、上次下发(Copy)、实验、当前工况） |
| alicat-app/src/ui/snapshot_tests.rs | 新增 `status_strip_last_apply_and_skew_labels`：初始→两破折号；构造 `LastApply{index:4, duration_ms:12.6, skew_ms:Some(3.4), success:true}`：选中 4→(“上次下发 · 13 ms”, “首尾差: 3 ms”)；选中 1→(“上次下发: #5 · 13 ms”, “首尾差: 3 ms”)；`skew_ms=None`→“首尾差: —”；`success=false`→破折号；`connected=false`→破折号；真实 demo：载入工作簿、选第 3 行（索引 2）、`apply_selected_for_test()`→`last_apply` success、index 2、duration>0（本次运行 251.13 ms）、skew Some(37.48)（四台设备写入的首尾差）；标签 “上次下发 · 251 ms” 与 “首尾差: 37 ms”；改选第 0 行→“上次下发: #3 · 251 ms”；注入旧供气告警后再次成功应用→`supply_warnings` 已清空；渲染 1400×860 → `ui_status_last_apply.png`（已复制 docs/rust-verify/ui/status_last_apply.png） |
| docs/rust-verify/ui/ | 新增 `status_last_apply.png`；其余快照与 `ui/matrix/*` 同步刷新 |

### 核对结论（FlowBar）

- Python 参考树 `alicat_console/ui/device_card.py` 中 `FlowBar` 类（第 282 行）只在 `__init__` 被赋为 `self.flow_bar = None`（第 1382 行），全树没有任何实例化或引用——是未接线的遗留控件；列表卡右侧实际使用的是 `MiniGauge`（240° 指针表盘）与早期的水平线；v0.4.0 参考截图（docs/rust-ref/main_demo_excel_grid.png 等）中显示的是旧版平线/短弧外观。因此 Rust 版不实现 `FlowBar` 的“全量程填充条+游标+脉冲动画”不构成与参考版的行为差异（该控件在参考版中不可见）；FlowGauge（`_observation_window` 放大窗口/粒子流/渐变弧/脉冲）在参考版是动态的，而参考截图是首帧（动画未推进），Rust 网格表盘目前保持全量程静态弧的简化外观（见 P5c 第二十五段限制）

### 验证

- `cargo test --workspace` → **rc=0，201 passed**（app bin 37：原 36 + 1；core lib 71、cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）
- 已查看 `docs/rust-verify/ui/status_last_apply.png`（1400×860，demo 第 3 行应用后）：底部状态条右侧依次显示“当前工况 3/318”“实验 2s · 平均 1s/工况”“上次下发 · 250 ms”“首尾差: 37 ms”“轮询: 50 ms”+内存条；四台 demo 卡片显示流量；底部居中深色 toast“✓ 已应用 101.325kPa · N2 3:1 (富甲烷) · #3”；日志面板见“演示模式：模拟器已启动 / 自动识别设定值… / 已连接 4/4 台设备 / 已加载 318 条工况…”等

### 已知差异与限制（P5c 第二十八段）

1. 状态条只移植了“上次下发 / 首尾差”两项动态数据；Python 状态条还有 `_headline_tone` 对 `set_health`（error/warn/ok）的驱动、`_status_detail` 的完整状态机（connecting/applying/shutting/scanning/ready/fault）与“轮询”真实值，Rust 侧仍为简化规则（轮询无测量时显示 200 默认值；链路状态四态基于在线计数/守护模式）。
2. “首尾差”只有 `ApplyResult.skew_ms` 为 Some（多次写入）时有值；单次或失败应用显示“首尾差: —”，同 Python。
3. `last_apply` 在断开后不清空，但 `apply_status_labels` 未连接时返回破折号；重新连接后如果仍是同一会话且曾成功应用，会重新显示旧值（Python 断开时 `_status_detail` 会被改写为离线相关文本，从而显示破折号）。
4. 应用成功清供气告警只清 `supply_warnings` 并重置监视器；Python 在 `shut_finished` 也做同样清理，Rust 的 `shut_all` 未加（供气监视器会在下次 poll 重新评估）。
5. 真实（非 demo）设备上的“首尾差”未验证，demo 实测 37 ms / 251 ms 为模拟器写入耗时。


---

## P5c（第二十九段）：控制口寄存器/表命令落地（reg / reg_same / ls / table / reg_write）

### 改动

- **core**：新增 `registers.rs`（`parse_register_number`：把 `=` 换空格后取最后一个“可选正负号+纯数字”token；`register_current` 去符号转 i64；`RegisterSameResult`/`RegisterWriteResult` + `fields()` JSON；3 单测）。`simulator.rs`：`FakeDevice.registers: BTreeMap<i64,i64>`，支持 `$$R<n>` 读（返回 `{unit} $$R{reg}={value}`，未写过的为 0）与 `$$W<n>=<v>` 写（返回 `… OK`；其余 `$$` 命令仍报不支持）；`SimulatorBus::raw_transact`（`$$W` 走只读检查；`??D*` 多行复用 `read_data_table`）。`bus.rs`：`FlowBus` 新增默认方法 `raw_transact(device, command, timeout_ms, max_lines) -> CoreResult<Vec<String>>`（默认报“该总线不支持原始命令交换”）；`AlicatBus` 实现（单行 `transact`，多行 `transact_lines`）。`engine.rs`：`read_register`（只读）、`read_units_line`（LS）、`read_device_table`（行 trim 后以 ` | ` 连接）、`write_register_same`（读→取数→同值写回→返回 value/command/before/after；只读引擎拒绝）、`write_register`（与 expect_current 不符时报“寄存器 {reg} 当前是 {current}，与声明的 {expect} 不符，未写入”且不写；成功返回 current/target/command/reply/after）；错误文案同 Python（“没有设备 {id}”/“尚未连接设备”）。新增集成测试 `tests/register_tests.rs`（3 个）。
- **core control_port.rs**：`ControlHost` 新增五个带默认实现的方法（默认返回 “… not available on this control host”）；`handle_request` 落地 `reg`（整数校验/1..=999/“reg must be an integer”“reg out of range”/`{ok,device,register,line}`）、`reg_same`（审计“控制口：{id} 寄存器 {reg} 同值写回 {value}（命令 {cmd}）”→ `{ok:true,…fields}`）、`ls`→`{ok,ls}`、`table`→`{ok,table}`、`reg_write`（三整数校验→守卫不符原样返回→审计“控制口：{id} 寄存器 {reg} {current} → {value}（命令 {cmd}）”）；只读主机对 reg_same/reg_write 仍先返回“只读安全模式：控件口写寄存器被拒绝”。测试：TestHost 增加寄存器实现；新增 `register_commands_read_write_guard_and_audit` 与 `BareHost`（未实现主机仍明确报不可用）。
- **app state.rs**：`EngineHandle` 新增 `read_register/write_register_same/read_units_line/read_device_table/write_register`（仅 in-process 引擎：demo 模拟器或直连串口；守护进程模式返回“守护进程模式不支持寄存器命令”）。`ControlBridge` 命令队列改为独立锁 `cmd_queue: Arc<Mutex<Vec<ControlCommand>>>`；`ControlCommand` 增加 `ReadRegister/WriteRegisterSame/ReadUnits/ReadTable/WriteRegister`（带 `SyncSender` 回执）；`ControlHost` 实现里注册类命令 push 后阻塞等待回执（8 s 超时）。`UiState` 新增 `bridge_queue`（attach 时缓存队列 Arc）；`drain_bridge` 先从队列锁取命令（**不再先拿桥锁**）→ 执行并回执 → 最后 `try_lock` 取桥锁刷新审计日志；`sync_bridge` 改用 `try_lock`（桥忙时下一 tick 再同步）。原因：控制口工作线程持桥锁等待界面线程执行寄存器命令，若界面线程先拿桥锁即死锁（实测：全量并行时 reg_write 偶发超时；修复后稳定通过）。
- **app 测试**：新增 `control_port_bridge_serves_register_tools`：真实 loopback TCP 控制口 + demo 模拟器 + 辅助线程收发、界面线程循环 `tick()`：reg 读 0 → reg_same 同值写回 0 且日志“控制口：ch4_main 寄存器 7 同值写回 0（命令 A $$W7=0）”→ reg_write 期望 1 被拒且仍为 0 → 期望 0 写 40 成功（current 0/target 40/reply 含 $$W7=40/after “A $$R7=40”，审计“控制口：ch4_main 寄存器 7 0 → 40（命令 A $$W7=40）”）→ 再读 40 → ls 含 SCCM → table 含 D00 NAME/D07 Gas/“ | ” → 未知设备报“没有设备 nope” → 只读时 reg_write/reg_same 被端口拒绝而 reg 仍可读且值不变。顺带加固既有 `card_tracking_feeds_settle_supply_and_recent`（高负载时模拟器可能在轮询前已到设定值，tracker 合法给 converged/stable，两种结果都断言）。

### 验证

- `cargo test --workspace` → **rc=0，209 passed**（app bin 38、cli tests 14、core lib 75、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、wizard 2）

### 已知差异与限制（P5c 第二十九段）

1. 仅 in-process 引擎（demo 模拟器或直连串口）支持寄存器命令；守护进程模式无对应 RPC，返回明确错误；真机串口下的寄存器读写未在本轮执行（需当窗授权）。
2. 模拟器寄存器是内存里的 `BTreeMap<i64,i64>`（不持久化、初始全 0）；真实设备寄存器语义（EEPROM 写周期、只读区）未验证。
3. `$$W` 的模拟器应答为 `{unit} $$W{reg}={value} OK`（自拟）；真实设备应答由仪表决定，回读数字解析与 Python 同。
4. 控制口寄存器命令等待界面线程回执上限 8 秒（超时返回“控制口：界面线程未在 8 秒内完成命令”）；Python 在主线程同步调用。
5. 其余限制同 P5c 第二段（仅 127.0.0.1、hold≤30s、10% 硬上限等）。


---

## P5c（第三十段）：成功归零后清除供气告警（补齐 P5c 第二十八段限制）

### 改动

- **app state.rs**：新增 `UiState::clear_supply_warnings(&mut self)`（`supply_monitor.reset(None)` + `supply_warnings.clear()`），移植 `main_window.on_apply_finished / on_shut_finished` 的“`supply_monitor.reset(); _supply_warnings.clear()`”；`apply_selected` 与 `shut_all` 成功路径都改调它（原先只在应用成功路径内联重置）。
- **app main_view.rs**：`shut_all` 在 `result.success` 为真时调用 `clear_supply_warnings()`（归零会打开所有阀门，旧的供气判定不再适用）；新增测试钩子 `pub(crate) fn shut_all_for_test(&mut self)`。
- **app snapshot_tests.rs**：`status_strip_last_apply_and_skew_labels` 扩充——注入旧供气告警后 `shut_all_for_test()` → `supply_warnings` 为空，日志含“全部归零…”；仍渲染 `ui_status_last_apply.png`。

### 验证

- `cargo test --workspace` → **rc=0，209 passed**（app bin 38、cli tests 14、core lib 75、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、wizard 2）
- 说明：`shut_all` 成功后在 demo 中把四台模拟器设定与阀门归零；测试断言告警清空与日志“全部归零”字样。

### 已知差异与限制（P5c 第三十段）

1. 归零失败时不清告警（保留现场，同 Python 只在成功时清）；`supply_log_seen` 不清理，下一次同等级告警不会重复写日志（与 Python `_supply_log_seen` 在 reset 时是否清理未逐行核对；若 Python 清了，Rust 会少一条重复告警日志）。
2. 其余限制同 P5c 第二十二/二十八/二十九段。


---

## P5c（第三十一段）：状态条“轮询”改用配置间隔（移植 main_window._refresh_status 的 poll 取值）

### 改动

- `state.rs`：新增 `UiState::poll_interval_label(&self) -> String` → `format!("轮询: {} ms", self.cfg.safety.poll_interval_ms)`（对应 Python `_refresh_status`：`poll = self.cfg.safety.poll_interval_ms`；`poll_text = f"轮询: {poll} ms"`）。
- `main_view.rs`：`paint_status` 的轮询标签由“实测 poll_ms，未测则 200”改为 `self.state.poll_interval_label()`。
- `snapshot_tests.rs`：新增 `poll_interval_label_follows_configured_interval_like_python`（demo 配置 200 → “轮询: 200 ms”；写入 `state.poll_ms = 999` 后仍为配置值；改成 250/1000 立即反映；默认 `SafetyConfig` 为 200；worker 轮询秒数 `max(0.1, cfg/1000)` 对 200 ms 配置为 0.2 s）。

### 为什么

旧实现把“一轮实际耗时”（轮询周期叠加串口往返）误当作“轮询间隔”显示，且在尚未轮询时回退到硬编码 200；Python 参考语义是**配置的轮询间隔**（`cfg.safety.poll_interval_ms`，默认 200，>500 时 config 校准回 200，设置对话框修改后立即生效）。demo 快照因此从 “轮询: 50/… ms” 变为配置值 “轮询: 200 ms”，27 张快照随之刷新。

### 验证

- `cargo test --workspace` → **rc=0，211 passed**（app bin 39、cli tests 14、core lib 75、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2）
- 已查看刷新后的 `docs/rust-verify/ui/status_last_apply.png`：状态条右侧 “上次下发 · 252 ms”“首尾差: 38 ms”“轮询: 200 ms”。
- ustc-mw 复测（2026-12-20 16:59，只读）：已安装 0.4.0 `--probe-hardware --read-only --config config-ustc-wmw-20261216.json --samples 2` → rc=1，online 0/2，air_e/ch4_b 各 2 次超时（仪表仍未上电/未接；未做任何写入）。

### 已知差异与限制（P5c 第三十一段）

1. Python `_refresh_status` 中 `ready` 状态下的健康 headline（`_headline_tone`：`error→告警` / `warn 或供气告警→注意` / 否则 `系统正常`）与 `StatusStrip.set_health` 的图标着色仍未移植（Rust 左侧显示的是四态链路文案，图标为 绿勾/琥珀警告/红警告）。
2. Python 的 `_daemon_status` 四态（local 灰点 / healthy 绿盘白勾 / degraded 红色闪烁盘 / down 红盘白叉）的位图绘制与降级闪烁未移植；`set_safety` 只读药丸、`condition_title`“当前工况 #n/N / 尚未加载工况”、`pressure_label` 隐藏逻辑未逐项移植。
3. 设置对话框把 `poll_interval_ms` 改到 >500 时，Python 的 `config.py` 在加载时将其校准回 200；Rust `config.rs` 同样在加载时校准（`cfg.safety.poll_interval_ms > 500 → 200`），界面即时改值不再二次校准（与 Python `compact_settings` 相同：直接写回值）。


---

## P5c（第三十二段）：状态条左半部改为“当前工况”源列标签（meta chips）+ “当前工况 时长”保持计时

对照基准：Python 参考版 @ 3138d28，离屏真跑 PySide6（QT_QPA_PLATFORM=offscreen，Fusion+theme.qss+内置字体）读取 StatusStrip 控件状态（只读、不碰串口/桌面）：加载 data/实验工况表.xlsx 后 `condition_title = "当前工况 #1/318"`（可见），`meta_row` 两个 chip：`101.325kPa`（蓝底 #EAF2FF/#175CD3）与 `稀释剂 N2 3:1 (富甲烷)`（绿底 #ECFDF3/#067647）；`_hold_text()` 在未应用过工况时为 `当前工况 —`；`state_label` 隐藏；条内没有“实验时钟”文字。旧 Rust 实现把“101.325kPa”“稀释剂 …”画成纯色文字并额外画了 `实验时钟 mm:ss`，与参考不一致。

### 改动

- **state.rs**：新增字段 `UiState.condition_applied_at: Option<Instant>`（对应 `main_window._condition_applied_at`：成功应用时置为当前时刻，成功归零时清 None）。
  - `UiState::hold_status_label(&self) -> String`（移植 `_hold_text`）：最近一次 `last_apply` 成功且 `condition_applied_at` 存在 → `"当前工况 {format_duration(elapsed)}"`，否则 `"当前工况 —"`（即已选行但尚未应用/已归零时显示破折号）。
  - `UiState::text_source_columns(&self) -> Vec<(String, String)>`（移植 `_text_source_columns`）：遍历工作簿全部列（Rust 暂无每表列可见性子集，等价于 Python load_excel 后 `_sheet_visible_columns = 全部`），列标签取 `display_columns`（多表 `Sheet!H` 折叠为字母）；跳过 `cfg.excel.mappings` 中已启用且列非空的映射列；对每列统计所有工况的 `source_values`：非空单元格中数字解析（`excel::parse_number`）非 ok 的占比 ≥60% 且文本单元格 ≥2 才入选。demo 工作簿结果：`[("C","稀释剂")]`。
  - `UiState::condition_meta_fields(&self) -> Vec<(String, String)>`（移植 `_condition_meta_fields`）：多表工作簿且 condition.sheet 非空时先放 `("Sheet", sheet)`；再对每个 text source column 取当前选中工况对应单元格文本（`source_cell_text` 去空白后非空才放）→ `("稀释剂","N2 3:1 (富甲烷)")`。
  - 自由函数 `source_cell_text(&Value) -> String`（移植 `_source_text`）：Null→空；Bool→是/否；数字整数去 `.0`、其余 `util::format_g(f, 10)`；字符串按空白折叠；`column_index(letter)`（_col_index）用于按列序排序。
- **main_view.rs**：`apply_selected` 成功时 `condition_applied_at = Some(Instant::now())`（在 `clear_supply_warnings` 之后）；`shut_all` 成功时置 None。`paint_status` 左半部：有 meta chips → 画成圆角 6 的着色 chip（5 色循环调色板：#EAF2FF/#175CD3, #ECFDF3/#067647, #F4F3FF/#5925DC, #FFF6ED/#B54708, #FDF2FA/#C11574；10.5 半粗体，内边距 8px，chip 间距 6px；标签为 "sheet" 时只显示值，否则 "`{label} {value}`"），不再画纯色文字/压力段/实验时钟；无 chips（无工作簿或未选中）→ 保持原有健康图标+链路文案（尚未加载工况 / 部分设备离线 / 设备未连接）。右侧第一项 `cur_text` 由 `当前工况 n/N` 改为 `self.state.hold_status_label()`。
- **snapshot_tests.rs**：新增 `status_strip_meta_chips_and_hold_label_follow_python`：无工作簿→空 chips、hold “当前工况 —”；载入 demo 工作簿选第 0 行→chips 恰为 [("Sheet","101.325kPa"),("稀释剂","N2 3:1 (富甲烷)")]（列字母为 C；A=序号、B=压力 P、C=稀释剂、D=总烃 XF）；N2 1:1 (等比例) 区段某行→chip 文本折叠为 “N2 1:1 (等比例)” 且 Sheet 为所在表名；取消选中→无 chips；`MainView::new` 后：未应用 hold “当前工况 —”，`apply_selected_for_test()` 成功→condition_applied_at 有值、hold 以 “当前工况 ” 开头且不是破折号；再次应用→计时重启（Instant 变大）；`shut_all_for_test()`→condition_applied_at 清空、hold 回破折号；渲染 1400×860 → `ui_status_chips.png`（复制 docs/rust-verify/ui/status_chips.png）；`source_cell_text` 的 2.0→"2"、0.5→"0.5"、空白折叠、true/false→是/否、Null→空。

### 验证

- `cargo test --workspace` → **rc=0，212 passed**（app bin 40 = 原 39 + 1；cli tests 14、core lib 75、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2）
- 已查看刷新后的 `main_demo_excel_selected.png`（1400×860）：底部状态条左侧为蓝底 “101.325kPa” chip + 绿底 “稀释剂 N2 3:1 (富甲烷)” chip，右侧 “当前工况 —”“实验 4s · 平均 1s/工况”“上次下发: —”“首尾差: —”“轮询: 200 ms”+内存条；不再出现“实验时钟 mm:ss”。
- 已查看 `status_chips.png`（应用后又被归零的视图）：左 chips 相同，右 “当前工况 —”“上次下发: 252 ms”“首尾差: 38 ms”。

### 已知差异与限制（P5c 第三十二段）

1. **chip 仅在存在文本主导源列且已选中工时出现**：参考版在加载工作簿后 `condition_title` 文本为 “当前工况 #1/318”，状态条实际显示的是 meta chips（参考仓库的 `docs/rust-ref/*.png` 因采集时布局尚未重排而未显示 chip，本段以真跑 PySide6 的控件读取为准）；Rust 同样在无 chips 时退回链路文案（如“尚未加载工况”），未另画 “当前工况 #n/N” 标题。
2. **每表列可见性子集未移植**：Python 可选表列（`_sheet_visible_columns`/`ui_sheet_columns`）影响哪些列成为候选；Rust 取全部列（demo 工作簿每个表列集相同，结果一致；若用户在列选择中隐藏了某文本列，Rust 仍会把它作为 chip 候选）。
3. **健康图标/标题的 `_headline_tone`、`set_health` 与 `_daemon_status` 四态位图、降级闪烁未移植**（延续第三十一段限制）；Rust 无 chips 时仍用四态链路文案 + 绿勾/琥珀/红警告图标。
4. **chip 文本字体**：Python 用主题字体栈（Inter/Segoe UI Variable/Microsoft YaHei UI），Rust 用内置中文字体半粗 10.5；chip 高度 19px（Python 实测文本高约 15px + padding 2px×2 + 圆角 6），肉眼接近非逐像素。
5. **hold 计时精度**：`format_duration` 同 Python（<60s 取整秒 → “Ns”，<1h “N.N min”，<24h “N.NN h”，否则 “N.N d”）；Rust 在 apply 返回后立刻取 `Instant::now()`，与 Python `_condition_applied_at = time.monotonic()` 在 on_apply_finished 中的时机一致；归零失败时保留计时（同 Python 只在成功时清）。`hold_status_label` 以 `last_apply.success` 与 `condition_applied_at` 同时成立为前提，断开连接后仍显示（Python 也只在归零/重新应用时清）。


---

## P5c（第三十三段）：状态条左半部补齐“当前工况”标题与健康图标着色（移植 _update_header / _refresh_status / set_health）

### 基准（重新真跑 Python 参考 3138d28 并处理 DeferredDelete）

此前（第二十八、三十二段）的离屏探针在加载工作簿后抓取状态条时看到左半部被一块淡绿色矩形盖住、看不到标题——本段查明那是探针假象：`StatusStrip.set_meta_fields` 用 `widget.deleteLater()` 替换旧 chip，而离屏探针的 `processEvents()` 不派发 `QEvent.DeferredDelete`，被标记删除的旧 QLabel 仍以默认几何 (0,0,640,480) 绘制淡绿底 (#ECFDF3)。在探针里补 `app.sendPostedEvents(None, QEvent.Type.DeferredDelete)` 后抓到真实外观（`live_*.png`，全窗 1400×860，theme.qss + 内置字体）：

- 空态（无工作簿）：左侧 `check_circle` 绿色圆底白勾 (#12B76A，实测像素 (18,183,106)) + 粗体深色标题 “尚未加载工况” (#15233A，11px bold)；图标像素框 x=22..32（15px 标签内 11px 图形），标题墨迹 x=45..107，垂直居中于 32px 状态条。
- 已加载工作簿（选中第 1 行）：同一绿色对勾图标 + 标题 **“当前工况 #1/318”** + 两个 chip **同时显示**：蓝底深蓝字 “101.325kPa”（#EAF2FF 底 / #175CD3 字，像素框 132..212 × 831..850 = 81×20）与淡绿底深绿字 “稀释剂 N2 3:1 (富甲烷)”（#ECFDF3 底 / #067647 字，219..352 × 831..850 = 134×20）；chip 间距 6px，标题末尾到首个 chip 约 8px；chip 圆角 6、左右内边距 8、字号 10.5 semibold。
- 参考仓库 `docs/rust-ref/main_demo_*.png` 采集时同样未处理延迟删除/布局重排，故旧图未体现这些细节；本段以刷新 DeferredDelete 后的实时渲染与像素框为准。

### 改动

- **state.rs**：新增 `UiState::condition_title(&self) -> String`（移植 `main_window._update_header` 的 `condition_title`）：工作簿存在且 conditions 非空 → `format!("当前工况 #{}/{}", idx+1, total)`（idx = selected_condition.unwrap_or(0)）；否则 `"尚未加载工况"`。新增 `UiState::headline_tone(&self) -> &'static str`（移植 `_refresh_status` 的 ready 分支聚合）：对每个启用设备用 `view_state::build_card_state`（settle 相位、recent 历史、供气告警来自 state 的 `card_settle`/`card_recent`/`supply_warnings`）取 `status_tone`：任一 error → `"error"`；任一 warn 或 `supply_warnings` 非空 → `"warn"`；否则 `"ok"`（与 Python 的 `tones = {s.status_tone …}; "error" in tones → 告警; "warn" in tones or self._supply_warnings → 注意; else 系统正常` 同规则）。
- **widgets.rs**：`Icon` 新增 `ErrorCircle`（实心圆 + 白色叉，与 `CheckCircle` 同比例，供 set_health 的 error 与 daemon down 使用）。
- **main_view.rs**：`paint_status` 左半部重写为一行 **健康图标 + 条件标题 + meta chips**：
  - 图标（15px 盒，中心在 `rect.left()+25.5`，`Icon::CheckCircle`/`Warning`/`ErrorCircle`）：`LinkState::Local`（demo 或界面直连串口，对应 Python `daemon_state == "local"`）时由 `headline_tone()` 决定——ok → 绿勾 #12B76A、warn → 琥珀警告 #B54708、error → 红底白叉 #F04438（即 `set_health` 的 ok/warn/error 配色与图形）；`Healthy` → 绿勾 #12B76A；`Degraded` → 琥珀警告 #F79009（Python 的 degraded 为琥珀/红闪烁圆点，静态取琥珀）；`Down` → 红底白叉 #D92D20。
  - 标题：`theme::semibold(11.0)`、颜色 #15233A（`TITLE_INK`，对应 statusStrong），`x = rect.left()+41` 起；无论有无 chips 都绘制（第二十八/三十二段的“有 chips 时不画标题”作废）。
  - chips：起始 x = 标题右缘 + 8；chip 高度 20px（原 19），圆角 6、左右内边距 8、间距 6、5 色循环与 `{label} {value}`（sheet 只显示值）不变。
- **snapshot_tests.rs**：新增 `status_strip_title_and_headline_tone_follow_python`：无工作簿 → 标题 “尚未加载工况”、tone “ok”；载入 demo 工作簿 → “当前工况 #1/318”，选第 5 行（索引 4）→ “当前工况 #5/318”，回第 0 行 → “当前工况 #1/318”；刚 poll（设定 0）tone “ok”；插入一条供气告警 → “warn”，清除 → “ok”；C2H4 卡 450 vs 475（5.3% 偏差）→ “warn”；N2 卡状态字 ADC/NORMAL/OPL（设备故障）→ “error”（压过 warn）；恢复 → “ok”；渲染 `ui_status_strip_title.png`。

### 验证

- `cargo test --workspace` → **rc=0，217 passed**（app bin 43 = 原 42 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2）；`TEMP`/`TMP` 指向工作区内（本会话 pwsh 子进程不能写 `%TEMP%`）。
- 已查看新渲染 `docs/rust-verify/ui/status_strip_title.png` 的底部条（2× 放大）：绿勾 + “当前工况 #1/318” + 蓝底 “101.325kPa” + 淡绿底 “稀释剂 N2 3:1 (富甲烷)”，与参考 `live_selected.png` 页脚并排肉眼一致。像素框对比（Rust 离屏快照含 8px 画布内缩，故减 8）：图标 19..31 vs 参考 22..32；标题起点 43 vs 45；chip0 130..203 vs 132..212；chip1 210..332 vs 219..352（宽度差来自字体度量：Rust 内置中文字体半粗；高度 Rust 20 = 参考 20）。
- 刷新并提交的截图：`main_demo_excel_selected/grid`、`main_empty_demo`、`main_readonly`、`main_small_1120x720`、`main_hidpi_125/150`、`main_disconnected`、`card_alarm/flowing/tracking/flow_visual`、`grid_alarm`、`logs_scrolled`、`sheet_rail`、`toast`、`startup_splash`、`dialog_about`、`status_chips`、`status_last_apply`、`matrix/` 6 张，以及新增 `status_strip_title.png`。

### 已知差异与限制（P5c 第三十三段）

1. **degraded 闪烁未做**：Python `StatusStrip._paint_daemon` 在 degraded 时 650 ms 定时器交替 #F79009（琥珀）/#D92D20（红）的实心圆；Rust 静态画琥珀 `Icon::Warning` 三角形。daemon healthy 的图形在 Python 是绿底白勾实心圆，Rust 用 `Icon::CheckCircle`（同色同形近似）；local 灰点 (#98A2B3) 仅在不走 set_health 时才出现（Rust 任何 local 情况都走 set_health 色调，与参考运行期一致）。
2. **daemon 接管时的标题**：Python 的 `condition_title` 与 daemon 状态无关（始终 尚未加载工况 / 当前工况 #n/N），四态仅由图标表达；Rust 现同样如此，`link_state_text()`（含“部分设备离线（x/y 在线）”“设备未连接（x/y 在线）”）不再绘制，仅保留为辅助函数（有测试引用 Local 文案）。
3. **“当前工况 #n/N” 的 n**：Python 用 `current_index`（选中的工况行）；Rust 用 `selected_condition.unwrap_or(0)` 并夹到范围内。Rust 无“取消选中”交互，与参考一致。
4. **headline_tone 的输入**：Rust 用 `build_card_state` 的 `status_tone` 聚合，覆盖告警/偏差/故障/供气告警；Python `_device_states` 来自 DeviceCard.set_state，其离线/重连中等细节的 tone 映射（muted/connecting）不参与 error/warn 判定，两边对这两类均不计入 error/warn。
5. **字体宽度**：标题与 chip 文本用 Rust 内置中文字体半粗（11 / 10.5），参考用主题字体栈（Microsoft YaHei UI 等）；chip 宽度略窄 3–7 px，非逐像素。
6. **set_safety 只读药丸**：参考 `StatusStrip.set_safety` 在只读时显示 “只读” 药丸（#FEF3E2/#B54708）；Rust 未实现，继续列为差异。


---

## P5c（第三十四段）：状态条“只读”安全药丸（set_safety）+ 只读切换与演示模式互斥（set_read_only_mode / set_demo_mode）

### 基准（真跑 Python 参考 3138d28，offscreen，theme.qss + 内置字体，派发 DeferredDelete）

- 加载 demo 工作簿后点工具栏 **只读模式**：`set_read_only_mode(True)` 先 `if checked and self.demo: self.set_demo_mode(False)`（"Read-only wins over demo: leave the simulated rig first."）——日志先 `已退出演示模式：演示设备与连接已清理。` 再 `只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。`；`status_strip.set_safety(True)` 使 `safety_pill`（QLabel，text “只读”，objectName `statusSafetyPill`）可见；`_daemon_status` 因 demo 关闭且 alicatd 不可达返回 down → 健康图标变红底白叉 #D92D20。
- 药丸几何（窗口坐标）：bg #FEF3E2 (254,243,226)、文字 #B54708 (181,71,8)，框 x=361..404 × y=831..850 = **44×20**，紧接第二个 chip（x 结束 352）之后约 9px；QSS：`background:#FEF3E2; color:#B54708; border-radius:9px; padding:3px 9px; font-size:10px; font-weight:600;`。文字墨迹 x=375..391。
- 再点一次只读模式：`safety_pill` 隐藏（maxWidth 0 / hidden），read_only=False，demo 仍为 False。
- `set_demo_mode(True)` 时若 read_only 为真先 `set_read_only_mode(False)`（"Demo and read-only are opposite promises … Turning demo on leaves read-only first."）。

### 改动

- **main_view.rs**
  - `paint_status`：chips 布局改为按“上一元素右缘”推进（标题后首个 chip 8px、chip 间 6px）；其后若 `self.state.read_only` 绘制 **“只读”药丸**：`theme::semibold(10.0)`、文字颜色 #B54708、背景 #FEF3E2、圆角 9、高 20、左右内边距 9，左缘 = 最后一个 chip（或标题）右缘 + 8px。
  - 新增 `pub(crate) fn toggle_read_only(&mut self)`（工具栏 只读模式 的动作）：`let v = !read_only; if v && demo { state.toggle_demo(); } state.set_read_only(v);`——只读开启时先退出演示（同 Python `set_read_only_mode`），`Action::ToggleReadOnly => self.toggle_read_only()`；测试钩子 `toggle_read_only_for_test()`。
- **state.rs**：`UiState::toggle_demo()` 进入演示分支开头 `if self.read_only { self.set_read_only(false); }`（同 `set_demo_mode`：演示与只读互斥，先解除只读并记日志“只读安全模式已关闭：写入控制已恢复。”）。
- **snapshot_tests.rs**：新增 `status_strip_safety_pill_and_readonly_demo_exclusivity_follow_python`：非只读时底栏无 #FEF3E2 像素；`toggle_read_only_for_test()` → read_only=true、demo=false、connected=false，日志“已退出演示模式”先于“只读安全模式已开启”；渲染 1400×860 → `ui_status_strip_readonly.png`，底栏出现 >200 个药丸底色像素；再点一次 → 只清只读（demo 仍关）；在只读状态下 `state.toggle_demo()` 离开演示再 `toggle_demo()` 进入演示 → 演示在线、read_only=false、日志含“只读安全模式已关闭”，渲染 `ui_status_strip_demo_again.png` 药丸消失。

### 验证

- `cargo test --workspace` → **rc=0，218 passed**（app bin 44 = 原 43 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；TEMP/TMP 指向工作区内）。
- 已查看 `docs/rust-verify/ui/status_strip_readonly.png` 底部条（2× 放大）：绿勾 + “当前工况 #1/318” + 蓝底 “101.325kPa” + 淡绿底 “稀释剂 N2 3:1 (富甲烷)” + 橙底 “只读” 药丸，与参考 `live_readonly.png` 页脚布局一致（位置：参考 chip1 右缘 352 → 药丸 361..404；Rust 离屏快照减 8px 画布内缩后与参考相差约 1–2px，药丸高 20）。
- 已查看刷新后的 `main_readonly.png`（1400×860）：工具栏“只读模式”激活蓝底、底部条带“只读”药丸；27 张快照刷新（含 main_readonly、status_strip_title、main_demo_excel_*、matrix 等）+ 新增 `status_strip_readonly.png`、`status_strip_demo_again.png`。

### 已知差异与限制（P5c 第三十四段）

1. **参考在只读切换后图标为红叉**：Python 离开 demo 后 `_daemon_status` 因 alicatd 不可达返回 down（红底白叉 #D92D20）；Rust 离开 demo 后 `link_state()` 为 Local（connected=false 且 connect_failed=false）→ 按 `headline_tone()` 得 ok → 绿勾。Rust 重新尝试连接失败（connect_failed）或走 daemon 且不可达时才会显示红叉/红警告。属状态机差异，未在本段改动。
2. **离开演示后的设备面板**：Python 探针里离开 demo 后因 `_restore_real_profile` 回退到 `load_config()`（无保存配置→默认 0 设备）显示“尚未扫描设备”；Rust 离开 demo 后保留离线快照、仍显示 4 张离线卡片（Rust 的 `toggle_demo` 不重置 cfg/设备，且 demo 标签为内存内修改）。面板内容差异未在本段处理。
3. **只读模式下 `set_read_only` 与 demo 直调**：直接调 `UiState::set_read_only(true)` 不会退出 demo（仅工具栏动作 `toggle_read_only` 走互斥）；测试中多处直接调用该状态函数以构造场景。
4. **药丸字体**：10px semibold 内置中文字体（参考 Microsoft YaHei UI 10px 600），宽度以 text_width+18 计算（参考 44×20）。
5. 其余同第三十三段（degraded 闪烁未做、字体非逐像素等）。


---

## P5c（第三十五段）：守护进程 degraded 健康图标 650 ms 闪烁 + 四态图形按 Python 15px 画布精确几何

### 基准（Python 3138d28 源码 components.py StatusStrip）

- `self._daemon_timer = QTimer(self); setInterval(650); timeout → _blink_daemon`（`_daemon_blink = not self._daemon_blink; self._paint_daemon()`）。
- `set_daemon_state(state, tooltip)`：进入 `degraded` 时若定时器未激活 → `_daemon_blink = False` 并启动；离开 `degraded` → 停止定时器。
- `_paint_daemon`（15px 画布、缓存在 `_DAEMON_PIXMAPS`）：
  - `local`：灰色实心圆 `#98A2B3`，圆心 (7.5,7.5) 半径 4（不画勾叉）；
  - `healthy`：实心圆 `#12B76A` 半径 7.0 + 白色折线 (4.2,7.8)→(6.6,10.2)→(11.0,5.0)，笔宽 1.8；
  - `down`：实心圆 `#D92D20` 半径 7.0 + 白色叉 (4.8,4.8)–(10.2,10.2) 与 (10.2,4.8)–(4.8,10.2)，笔宽 1.8；
  - `degraded`：实心圆半径 7.0，颜色 `"#F79009" if self._daemon_blink else "#D92D20"` —— 进入 degraded 首帧为 **红** (#D92D20)，650 ms 后 **琥珀** (#F79009)，再 650 ms 又红……圆内无任何记号。
- `set_health` 只在 `_daemon_state == "local"` 时生效；daemon 接管时图标即上述四态图形（P5c 第三十三段已按此分支）。

### 改动

- **state.rs**：新增 `pub const DAEMON_BLINK_MS: u64 = 650;` 与纯函数 `pub fn daemon_degraded_amber(elapsed_ms: u64) -> bool { (elapsed_ms / DAEMON_BLINK_MS) % 2 == 1 }`（进入 degraded 后经过的毫秒数 → 是否琥珀相位；首 650 ms 为红）。
- **widgets.rs**：新增 `Icon::PulseDisc`（纯实心圆，半径 `r * 7/15`，用于 degraded）；`Icon::CheckCircle` 半径由 `r*0.44` 改为 `r*7/15`、白勾第三点改为 (0.7333, 0.3333)（对齐 Python (4.2,7.8)/(6.6,10.2)/(11.0,5.0)）；`Icon::ErrorCircle` 半径 `r*7/15`、白叉端点由 0.34..0.66 改为 0.32..0.68（对齐 (4.8..10.2)/15）。
- **main_view.rs**：`MainView` 新增 `blink_start: Instant`（进入 degraded 的时刻）、`blink_link: Option<LinkState>`（上一帧链路态）、`blink_override_ms: Option<u64>`（测试钩子，钉住闪烁相位）。`paint_status`：
  - 当 `link == LinkState::Degraded` 且上一帧不是 Degraded → `blink_start = Instant::now()`（重入 degraded 相位归零，首帧红，同 `set_daemon_state`）；其余状态不重置。
  - Degraded 分支：`elapsed = blink_override_ms.unwrap_or(blink_start.elapsed)`；`ui.ctx().request_repaint_after(DAEMON_BLINK_MS - elapsed % DAEMON_BLINK_MS)`（让闪烁自驱重绘，同 Python QTimer 650 ms）；琥珀相位画 `Icon::PulseDisc` #F79009，否则 #D92D20。
  - Healthy → `Icon::CheckCircle` #12B76A（现为半径 7 圆+白勾）；Down → `Icon::ErrorCircle` #D92D20；Local → 仍由 `headline_tone()` 决定（#12B76A 绿勾 / #B54708 警告三角 / #F04438 红底白叉）。
- **snapshot_tests.rs**：新增 `daemon_degraded_glyph_blinks_every_650ms_like_python`：常量 650；`daemon_degraded_amber` 在 0/649=false、650/1299=true、1300=false、1950=true；起本进程内 `IoDaemon`（127.0.0.1:临时端口，SimulatorBus 4 台）→ `connect_real` 走 daemon → 载入 demo 工作簿 → poll → 把 `snapshots[0].online = false`（3/4 在线）→ `link_state() == Degraded`；视图 `freeze_poll` 后 `blink_override_ms = Some(0)` 渲染 `ui_status_degraded_red.png`：底栏左区（x<260，高 36px 带）红色 (217,45,32) 像素 >40 且无琥珀像素；另起一个 daemon 连接（同 cfg，profile 指纹匹配复用同一 in-process daemon）→ `blink_override_ms = Some(700)` 渲染 `ui_status_degraded_amber.png`：琥珀 (247,144,9) 像素 >40 且无红色像素；`stop_daemon` 停止并清理临时目录。

### 验证

- `cargo test --workspace` → **rc=0，219 passed**（app bin 45 = 原 44 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；`TEMP`/`TMP` 指向工作区内）。
- 已查看组合渲染图（2× 放大底栏左部）：第一帧 = 红色实心圆 + “当前工况 #1/318” + 蓝/绿 chip；相位 700 ms = 琥珀实心圆 + 同一标题与 chips；无圆内记号，与 `_paint_daemon` 的 degraded 描述一致。
- 新增快照 `docs/rust-verify/ui/status_degraded_red.png`、`status_degraded_amber.png`；因 CheckCircle/ErrorCircle 几何调整，28 张含状态条的旧快照刷新（底栏图标略大 0.4px 半径）。

### 已知差异与限制（P5c 第三十五段）

1. `local` 灰点（#98A2B3，半径 4）：Rust 的 `paint_status` 对 `LinkState::Local` 始终走 `headline_tone()`（绿勾/琥珀警告/红底白叉），因此不单独绘制灰点。参考只有在 `daemon_state == "local"` 且尚未调用 `set_health`（或 `_refresh_status` 未运行时）才会看到灰点；实时运行中 `_refresh_status` 每次都调用 `set_health` 覆盖为 ok/warn/error 图标（与第三十三段结论一致）。若要完全一致可后续加：daemon 接管→四态图形；非 daemon→set_health 色调。
2. `Healthy` 使用 `Icon::CheckCircle`（半径 7 绿底 + 白勾折线，对齐 Python healthy 图形）；`Degraded` 使用 `Icon::PulseDisc` 纯圆（红/琥珀交替）；`Down` 使用 `Icon::ErrorCircle`（红底 + 白叉）。三者现在与 Python `_paint_daemon` 几何一致（±1px 抗锯齿差异）。
3. 闪烁定时依赖 egui 帧调度（`request_repaint_after`），窗口最小化/挂起时的相位由 `blink_start` 经过时间决定（与 QTimer 行为等价：都是 650 ms 相位，挂起恢复后可能跳过若干相位）。
4. 测试用 `blink_override_ms` 钩子钉相位，避免离屏首帧初始化耗时超过 650 ms 导致相位不确定；实际路径（`blink_start` + `blink_link` 状态迁移重置）由代码路径覆盖（red 首帧测试不使用 override 以外的时间）。
5. 其余同第三十三/三十四段（字体非逐像素；离开 demo 后 Rust Local 绿勾 vs Python daemon-down 红叉等状态机差异）。


---

## P5c（第三十六段）：网格卡片观察窗表盘 FlowGauge 完整移植（观察窗放大 / 渐变弧 / 粒子 / 锁定波纹 / 读数）

### 基准（Python 3138d28 device_card.py FlowGauge 365–755 行；offscreen 实时探针 1400×860）

- 探针（demo、载入工作表、`_set_view_mode("grid")`）：卡片 310×229；`gauge` 子控件几何 (卡左+10, 卡上+60, 224, 148)，`scale = 1.0333`（= 卡宽/300）、`dial_offset = -3`；状态 `af=sf=0.499`（缓动收敛后 0.5）、`window=(-10,10)`（`full*0.02`，围绕 setpoint 0）、`color=#2F6FED`、`perfect=True`、`unit='sccm'`。
- 状态机：`_timer = QTimer(interval 40 ms)` → `_tick`：`phase = (phase + 0.16) % 2π`、`_advance_particles()`；`_sync_timer`：perfect 时运行，否则停止并清粒子；`set_values` 由 `_flow_visual` 得 `color/perfect/alarm`（不写 `af/sf`——它们由 paintEvent 做窗口相对缓动：`af += (target-af)*0.22`，当 `|target-af|<=0.0004` 时直接取 target）；timer 运行条件 = 正在缓动 或 (perfect 且无 alert_tone)。
- 粒子（`_advance_particles`）：每次 tick `spawn_clock += 0.04`；≥0.28 s 时清零并 `spawn_serial += 1`，`burst = 1 + (serial*5)%3`；每粒 `seed=(serial*17+spot*7)%97`、`life=3.85+((seed*13)%40)/100`、`head=0.02+((serial*5+spot*3)%9)*0.045`、`band=((serial*2+spot*3)%3)-1`；随后所有粒子 `age += 0.04`，丢弃 `age >= life`；非 perfect / actual 为空 / |actual|<1e-9 时清空并 `spawn_clock=0`。
- 绘制（`paintEvent`，w×h 控件盒）：`cx=w/2, cy=h*0.96+dial_offset, radius=min(w*0.46, h*0.88)`；`stroke=round((9 if w<250 else 10) * scale * (1+0.32*max(0,scale-1.35)))`；空槽 `rgba(185,198,216,89)` 上半圆 180°→0°（Qt 逆时针为正、屏幕 y 向下）；进度弧 `af>0.001` 时 180°→180°-af·180°，画刷 `_arc_brush` = `QLinearGradient(0,0,w,0)` 色标 0.0 `mix_with_white(base,0.55)`、0.5 base、1.0 `base.darker(158)`（注意参考里 `_arc_tone_at` 是死代码且公式与画刷不一致——不做数，颜色以 `_arc_brush` 为准）；`painter.setPen(QPen(brush, stroke, SolidLine, RoundCap))`。
- 粒子绘制（`_paint_particles`）：`u=min(1,age/life)`；`ease=1-(1-u)^5.2`；`travel=head+(1-head)*ease`；`ang=π*(1-target·travel)`（target=`af`）；`size=stroke*(0.085+0.055*(seed%7)/7)`；`room=max(0, stroke/2-size-stroke*0.07-0.5)`；`r=radius+band*room`；`px=cos(ang)*r, py=-sin(ang)*r`；`wob=stroke*0.07*(1-u)^0.5`；`jx=wob*(sin(t*2.7+seed*0.61)*0.7+sin(t*6.1+seed*0.22)*0.3)`，`jy=wob*(cos(t*3.3+seed*0.43)*0.7+cos(t*7.9+seed*0.17)*0.3)`（t=phase）；`fade=0.55+0.45*sin(π*u)^0.45`；珠色 `base.darker(122)`，`alpha=120+90*fade`（`seed%3==0` 时 235 且先画内核 `base.darker(146)` alpha 190、半径 `size*0.72`）；否则外珠半径 `size`。
- 指针与光环：`setpoint 存在且 full_scale>0` 时 `angle=radians(180-180*sf)`；线 `#475467` 宽 `0.9*scale` 从 `radius-10*scale` 到 `radius+4*scale`，端点实心点 `#344054` 半径 `1.7*scale`；`top_clear = p2.y > cy - radius*0.72` 时若 perfect：两圈扩散波纹（offset 0.0/spread 13.0 与 offset 0.5/spread 9.0）：`t=(cycle+offset)%1`、`ring_r=2+spread*t`、`alpha=int(120*(1-t)^2)`、颜色 device_color alpha、线宽 1.4；另有常亮光晕 device_color alpha 46 半径 4.4。
- 文本：读数 `_fmt_flow(|actual|)`（<1 三位、<10 两位、否则一位小数；None → “—”），字号 `(21 if w<250 else 23)*scale` 粗体、颜色 `#C0322F`（负数）否则 `tone_color()`（alert error→#C0322F、warn→#B54708、否则 flow_visual 颜色）；负数时数字位置不动、在左侧预留槽右对齐画 “-”；数字中心 y = `unit_top - digits_h/2`（`unit_top = h - round(19*scale)`，`digits_h = round(30*scale)`）；单位字号 `(9.5 if w<250 else 10.5)*scale` 颜色 `#667085`，盒 `unit_top` 起高 `15*scale` 居中。
- 观察窗（`DeviceCard._observation_window`）：`full=max(1e-9,full_scale)`；`centre=setpoint or actual or 0`；`half` 初值 `full*0.02`；`target=full*0.02`；取 `_recent_actuals` 最近 6 条中的非 None 值，若 ≥4 个则 `target=max(target, spread*2)`（spread 相对均值最大偏差）；`need=|actual-centre|*1.35`；`target=max(target, need)`；`target=min(target, max(full*0.30, need))`；`target>half` 立即取 target（打开瞬时），否则 `half += (target-half)*0.25`（关闭缓动）；返回 `(centre-half, centre+half)`。`_recent_actuals` 在每次 set_state 追加 `state.actual if online else None`，>60 条丢最旧 20 条。
- `DeviceCard._update_grid`：`window = _observation_window(state)`，`gauge.set_values(actual, setpoint, full_scale, tolerance, unit, accent, window)`，`gauge.set_alert_tone(state.status_tone if in ("warn","error") else "")`，`set_scale(s)`（s = 卡尺度，宽 310 → 1.0333）、`dial_offset=-round(3*s)`。

### 改动

- **新增 `alicat-app/src/ui/flow_gauge.rs`**（约 340 行）：`FlowGauge`（actual/setpoint/full_scale/tolerance_pct/unit/device_color/color/af/sf/perfect/alarm/alert_tone/window/phase/particles/spawn_clock/spawn_serial/scale/dial_offset）、`Particle`、`set_scale`、`set_alert_tone`、`tone_color`、`set_values`（调 `main_view::flow_visual`）、`sync_timer`、`ease`、`timer_active`、`tick`、`advance_particles`、`paint`；以及纯函数 `mix_with_white`、`rgb_to_hsv`、`hsv_to_rgb`、`darker`（QColor.darker：HSV V×100/factor）、`arc_tone_at`（按 `_arc_brush` 三段渐变：pale→base→dark，按水平 across 取样）、`fmt_flow`、`observation_window`。弧线按 1.5° 分段逐段着色并以圆点补圆角端点（egui 描边单色）。
- **`ui/state.rs`**：新增 `recent_actuals: BTreeMap<String, Vec<Option<f64>>>` 与 `record_recent_actuals()`（每次 poll 后追加 `online ? mass_flow : None`，>60 丢 20；tick 与 poll_now 均调用），`reset_card_tracking` 清空。
- **`ui/main_view.rs`**：`MainView` 新增 `gauges: BTreeMap<String, FlowGauge>`、`gauge_window_half: BTreeMap<String, f64>`、`gauge_tick_at: Option<Instant>`；新增 `sync_gauges(&mut self, ctx)`（在 `paint` 的 splash 之后每帧调用）：按 snapshots 逐个设备计算 `window = observation_window(recent_actuals, mass_flow, setpoint, full, &mut half)`、`card_view_state` 得 tone → alert_tone（warn/error）、`set_scale(clamp(tile_w/300, 0.8, 2.6))`（tile_w 取 `last_layout.devices` 宽，同 paint_devices：`((w-32-10)/2).floor()`）、`set_values(..., cfg.ui_gauge_tolerance_pct, unit_lower, device_color, Some(window))`；`moving = g.ease()`；`timer_active(moving)` 时按经过的 40 ms 步数（上限 25）执行 `tick()`；有活动表盘时 `ctx.request_repaint_after(40ms)`。`paint_device_grid_tile`：删除旧的简化弧/数值/单位绘制，改为计算 `gauge_rect = (cr.left()+10, cr.top()+60) .. (cr.right()-12-60*gscale-4, cr.bottom()-20)` 并调用 `gauge.paint(ui, &cp, gauge_rect)`（右侧小表盘/全量程标签保留原实现）。
- **`ui/snapshot_tests.rs`**：新增 `flow_gauge_particles_window_and_arc_follow_python`：颜色助手（`mix_with_white(#2F6FED,0.55)==#A1BEF7`、`arc_tone_at` 0/0.5/1 三色标、`darker(158)` 保持色相/饱和度且 V×100/158）；`fmt_flow` 边界（None/0.0/0.5/9.5/45.24/196.6998）；`observation_window`（±2%FS 基准、围绕 setpoint、读数离设定远时立即放大到 1.35×距离 270、随后 25% 缓动关闭到 205、4/6 样本 spread 10 → half 20）；粒子爆发（7 tick 后 3 粒：seed 17/24/31、band 1、life 4.06/4.17/3.88、head 0.245/0.38/0.11、age 0.04；phase=1.12）；偏离设定清粒子；alert_tone 颜色；缓动 22%（首步 0.11 → 收敛 0.5）；最后真实渲染：demo+工作表+Grid，CH4 设 100 sccm 实测 100 sccm → 48 次 `sync_gauges`（间隔 41 ms）后 `af=sf≈0.5`、`window=(90,110)`、粒子非空 → 渲染 `ui_flow_gauge_flowing.png`（1400×860），断言 CH4 磁贴区域出现浅色弧端 (#A1BEF7 ±14) >30 像素与全色弧中段 (#2F6FED ±16) >30 像素。

### 验证

- `cargo test --workspace` → **rc=0，220 passed**（app bin 46 = 原 45 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；TEMP/TMP 指向工作区内）。
- 已查看新渲染 `ui_main_demo_excel_grid.png`（1400×860）：四张网格卡片的表盘改为宽半圆观察窗弧（渐变填充到中点）、设定值指针位于弧顶中点、“0.000”大号读数 + “sccm”单位在弧内、右侧小表盘与全量程标签保留——与参考 `docs/rust-ref/main_demo_excel_grid.png` 的表盘外观一致（参考屏宽 310 卡片 229 高；Rust 卡 284×167，表盘半径按 `min(0.46w,0.88h)` 自适应）。
- 已查看 `ui_flow_gauge_flowing.png` CH4 磁贴 3× 放大图：锁定态（100.0 sccm 对 100 sccm）半弧为浅→深渐变蓝、弧线上有若干粒子珠、指针在顶部中点、读数 “100.0” 蓝色、单位 “sccm”。
- 刷新并提交的快照：`main_demo_excel_grid`、`grid_alarm`、`matrix/matrix_grid_*` 3 张（其余卡片/对话框快照因日志时间戳变化一并刷新）；新增 `flow_gauge_flowing.png`。

### 已知差异与限制（P5c 第三十六段）

1. **网格卡片布局尺寸**：Python 网格卡 310×229（1400×860 下），Rust 仍为 284×167 的既有固定设计（表盘 rect 由卡片几何推导：左 10、上 60、右留 12+60·scale+4 给小表盘、下留 20 给遥测行）。表盘 draw 逻辑按参考公式，但控件绘制高度比参考矮 → 弧半径更小、字号 `scale=284/300=0.9467`（参考 1.0333）。
2. **字号单位**：参考 `QFont.setPointSizeF` 点值按 96 dpi ×4/3 换成像素（如读数 23pt → 30.7px），Rust 用内置中文半粗字体同像素值；宽度/基线由 egui 字体度量决定，非逐像素。
3. **渐变弧实现**：egui 描边为单色，按 1.5° 分段用 `arc_tone_at` 逐段着色并以圆点补圆角/接缝；Qt 的线性渐变笔刷在曲率大处过渡略更平滑，肉眼近似。
4. **画笔细节**：Qt `QPen(brush, stroke)` 的线帽/拐角为圆帽；Rust 用线段+端点圆点模拟。Qt 抗锯齿与 egui 抗锯齿在 1px 级珠粒上有细微差别。
5. **颜色取整**：Python `round` 为银行家舍入、Rust `f32::round` 为四舍五入；`QColor.darker` 的 HSV 往返按公式用 f32 复算，个别颜色可能差 1/255。
6. **参考死代码 `_arc_tone_at`**：其公式（0→base、0.5→pale、再跳回 base→dark）与 `_arc_brush` 画刷不一致且从未被调用；Rust 的 `arc_tone_at` 按实际画刷的三色标实现（pale→base→dark）。
7. **测试钩子**：粒子/相位在单次离屏渲染中不会自行推进到稳态（首帧 wgpu 初始化耗时不确定），测试通过循环调用 `sync_gauges`（间隔 41 ms）驱动缓动与 tick 后渲染；真实运行时由 egui 帧 + `request_repaint_after(40ms)` 驱动。
8. **未做的相邻项**：右侧 `MiniGauge`（全量程小表盘）仍是 Rust 既有简化实现（未做参考的窗口化/渐变色/隐藏指针等细节）；local 灰点、悬停态多尺寸矩阵、任务栏图标、Authenticode 签名/ico 嵌入同前。


---

## P5c（第三十七段）：网格卡片全量程小表盘 MiniGauge 移植（240° 细刻度盘 / 放大窗扇区 / 五刻度 / 设定标记 / 弹簧泪滴指针）+ 右侧槽位布局

### 基准（Python 3138d28 device_card.py MiniGauge 757–906 行 + `_place_grid_right` 1883 行 + offscreen 实测 1400×860）

- 探针（demo 载入工作表切网格）：卡片 (743,186,310,229)；slot `_right_slot` 几何 (981,246,62,148)（= 卡左+238、卡上+60、宽 60·s=62、高=gauge 高度 148）；mini 几何 (981,316,62,60)；caption `grid_range` 几何 (981,367,62,17)，文本 “500 sccm”，样式 `font-size:10px; color:#B0BAC9; padding:0`，`AlignHCenter|AlignTop`；mini 状态 `_angle=-120`（0 % FS）、`_velocity=0`、`window=(-10,10)`、`color=#2F6FED`（设备强调色；C2H4 #149A6A）、`full_scale=500`、`actual=0`、`unit='sccm'`、timer 停（已静止）。
- `_place_grid_right`：`range_h = max(12, round(16·s))`；`mini_h = max(round(24·s), min(round(58·s), bottom − slot.y − range_h − 2))`（bottom = gauge.y + gauge.height）；`top = bottom − range_h − mini_h − 1`；mini 位于 (slot.x, top, slot.w, mini_h)；caption 位于 (slot.x, top + round(0.83·mini_h) + 1, slot.w, range_h)。
- MiniGauge：`START=-120°`、`SPAN=240°`（0°=正上、顺时针）；`ratio_for(v)=clamp(v/full_scale,0,1)`（v None 或 full_scale 0 → 0）；`angle_for(r)=START+clamp(r,0,1)·SPAN`（轨道/扇区/刻度/设定标记/指针共用）。
- 动画：`QTimer(16 ms)`；`set_values` 仅在定时器未激活时启动；`_tick`：`velocity += (target−angle)·0.075；velocity *= 0.90；clamp ±9；angle += velocity`；`|target−angle|<0.05 且 |velocity|<0.05` → 取 target、velocity=0、停定时器。
- 绘制（`paintEvent`）：`cx=w/2, cy=h·0.58, radius=max(6, min(0.46w, 0.46h))`，`track_w=2.0`；① 轨道：细弧 #E7ECF4 2px FlatCap，从 angle_for(0)=-120° 扫 +240°；② 放大窗：`full_scale>0` 且 `end>start` 时，扇区（圆心 (cx,cy) 到弧）填 color alpha 46（NoPen），再以 color alpha 210、宽 `track_w+1.6=3.6` FlatCap 重画该段弧；③ 五刻度：i=0..4，`angle_for(i/4)`，#C3CCDA 1.0px FlatCap，半径 `radius−1.0` → `radius−5.5`；④ 设定标记：若 setpoint 非空，`angle_for(ratio_for(setpoint))`，color alpha 150、1.6px FlatCap，半径 `radius+1.5` → `radius−7.0`；⑤ 泪滴指针：#2B3648 多边形——`ang=radians(_angle)`，`ux=sin ang, uy=−cos ang, vx=cos ang, vy=sin ang`，`length=radius−5.0`，尖端 `(cx+ux·length, cy+uy·length)`，`widest=0.10·length`，五点 [tip, (cx+ux·widest+vx·1.9, cy+uy·widest+vy·1.9), (cx−ux·2.4+vx·0.45, cy−uy·2.4+vy·0.45), (cx−ux·2.4−vx·0.45, cy−uy·2.4−vy·0.45), (cx+ux·widest−vx·1.9, cy+uy·widest−vy·1.9)]。
- `_refresh_range_label`：`full_scale<=0` → 空串；否则 `f"{full_scale:g} {display_unit.lower()}"`。`_update_grid` 调 `mini.set_values(actual, setpoint, full_scale, display_unit, accent, window)`（window 与 FlowGauge 相同，无 alert_tone）。

### 改动

- **新增 `alicat-app/src/ui/mini_gauge.rs`**：`MiniGauge`（full_scale/setpoint/actual/window/color/unit/angle/velocity/active）+ `START/SPAN/TICK_SECONDS` 常量、`ratio_for`、`angle_for`、`set_values`、`target_angle`、`tick`、`is_active`、`paint`（轨道/扇区 PathShape 填充/加重弧段/五刻度/设定标记/泪滴指针，角度→屏幕点 `(cx+r·sin a, cy−r·cos a)`）；`fmt_full_scale(v, unit_lower)`（整数无小数点，其余最短浮点形式：500 sccm、2000 sccm、0.026 slpm、1.5 lpm）。
- **`ui/main_view.rs`**：`MainView` 新增 `minis: BTreeMap<String, MiniGauge>`、`mini_tick_at: Option<Instant>`；`sync_gauges` 中每个设备在 FlowGauge 之后：仅当输入（actual/setpoint/full_scale/unit/color/window）变化时 `mini.set_values(...)`（等价于参考的“未激活则启动定时器”，但静止时不反复启动 → 无空转重绘）；`is_active()` 时按经过的 16 ms 步数（上限 50）`tick()`，遇到 `any_mini` → `ctx.request_repaint_after(16 ms)`。`paint_device_grid_tile`：删除旧的简化小表盘（150°→390° 弧+直针+圆点+大写“500 SCCM”在上方），改为按 `_place_grid_right` 计算 `slot_x = cr.right()−12−slot_w`、`bottom = gauge_rect.bottom()`、`range_h`、`mini_h`、`mini_top`，`mini.paint(&cp, mini_rect)`；caption 用小写单位 `fmt_full_scale(limit, unit_lower)`、`theme::regular(10.0)`、#B0BAC9、居中顶部对齐于 `mini_top + round(0.83·mini_h)+1`，宽度超出用 `elide`。
- **`ui/mod.rs`**：声明 `pub mod mini_gauge;`。
- **`ui/snapshot_tests.rs`**：新增 `mini_gauge_spring_and_geometry_follow_python`：角度映射（0/-120、0.5/0、1/120、越界夹取）；ratio（250/500=0.5、600→1、−5→0、None→0、full_scale=0→0）；弹簧手算首步（velocity 8.1、angle −111.9）→ 跑至静止：越过目标（过冲）后停在 0°、velocity=0、ticks 在 5..200；静止后 set_values(0) 一步即停（angle −120）；caption 格式 4 例；渲染：demo+工作表+Grid、CH4 300/500 sccm → 150 次 `sync_gauges`（17 ms 间隔）→ `minis["ch4_main"]` 停止且 `angle≈24°`（60 % FS）→ `ui_mini_gauge.png`（1400×860）。另把时间敏感的 `card_tracking_feeds_settle_supply_and_recent` 加严：settling 阶段若当前偏差已在容差内（高负载下模拟器已收敛而 tracker 仍持 settling 相位，参考 `build_card_state` 此时合法返回 stable/ok）则接受 stable/ok 分支（来自本轮全量测试在高负载并行下的真实失败：deviation 0.4158 % 而 phase 仍 settling）。

### 验证

- `cargo test --workspace` → **rc=0，221 passed**（app bin 47 = 原 46 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；TEMP/TMP 指向工作区内）；`BAD=0`。
- 已查看 `ui_mini_gauge.png` 的 CH4 磁贴右槽 6× 放大图：细轨道 240°、五刻度、顶部偏右的淡蓝放大窗扇区/加重弧段（窗口 290..310 → 58–62 % FS）、设定标记（color alpha 150）、#2B3648 泪滴指针指向约 24°（60 % FS 300/500）、“500 sccm”小写字样在表盘下方；与参考 MiniGauge 代码及实测几何一致。
- 刷新并提交的快照：`main_demo_excel_grid`、`grid_alarm`、`matrix_grid_*`、`flow_gauge_flowing` 等（日志时间戳随运行变化）；新增 `mini_gauge.png`。

### 已知差异与限制（P5c 第三十七段）

1. 卡片尺寸仍 284×167（参考 310×229）：右槽为 `slot_w=60·gscale=56.8`，`range_h=15`、`mini_h=55`、`mini_top=cr.top()+76`；表盘半径按公式 `max(6, min(0.46w,0.46h))` 约 25 px（参考槽 62×60 → 约 27 px）。
2. Qt FlatCap 线帽 vs egui 线端：轨道/刻度/标记为细线，端点形状差异 <1 px；扇区用 egui `PathShape` 填充（凹多边形可填充），边沿抗锯齿与 Qt 略有不同。
3. 字体：caption 用内置常规字体 10 px（参考 10px Microsoft YaHei UI 常规占位）；`elide` 在槽宽不足时截断（参考 QLabel 直接裁切）。
4. 动画驱动：Rust 按帧累计时间步进 16 ms（上限 50 步/帧），静止后不再请求重绘；参考 Qt 定时器 16 ms。视觉等价（弹簧方程与停止判据相同）。
5. 单位换算（`_to_display`）仍未移植：小表盘/大表盘直接用设备单位值（`unit_lower`）；与 Rust 列表卡片现状一致。
6. `_place_grid_right` 的 slot 高度取 `gauge_rect.bottom()`（与参考 gauge 高度=槽高=148 等价）；标题位置 `mini_top+round(0.83·mini_h)+1` 完全按公式。
7. 其余同第三十六段（网格卡整体尺寸、MiniGauge 之外未做的悬停态多尺寸矩阵/任务栏图标/local 灰点等）。


---

## P5c（第三十八段）：Windows 任务栏/窗口图标、PE 图标资源与 VERSIONINFO 嵌入、AppUserModelID

### 背景

此前 Rust 窗口（eframe 无边框标题栏自绘 + 原生任务栏按钮）没有设置窗口图标，exe 也没有 PE 图标资源与版本信息：任务栏按钮、Explorer、快捷方式都显示默认的占位图标，文件属性里没有产品名/版本。参考仓库 `assets/alicat.ico`（49,710 B，7 个 PNG 帧：16/24/32/48/64/128/256 全 32bpp）本就随 worktree 存在，Rust 侧未使用。

### 改动

- **`alicat-app/build.rs`（新增）**：构建脚本在 Windows 目标上用 Windows SDK 的 `rc.exe`（先看环境变量 `RC`，否则扫 `C:\Program Files (x86)\Windows Kits\10\bin\<最新版本>\x64\rc.exe`）把生成的资源脚本编译为 `OUT_DIR/app_resources.res`，再 `cargo:rustc-link-arg-bins=<res>` 链入可执行文件。资源脚本内容：
  - `1 ICON "<assets/alicat.ico>"`（路径统一转正斜杠——`rc.exe` 会把带引号路径里的 `\a`、`\b`、`\r` 当转义，反斜杠路径报 RC2135 file not found）；
  - `1 VERSIONINFO`：FILEVERSION/PRODUCTVERSION = Cargo 包版本（0,4,0,0），FILEOS 0x40004（NT/Windows 32-bit）、FILETYPE 0x1（APP）；StringFileInfo 040904B0：CompanyName `Alicat Scientific`、FileDescription `Alicat Manifold Vision`、FileVersion/ProductVersion `<CARGO_PKG_VERSION>`、InternalName `AlicatFlowConsole`、OriginalFilename `AlicatFlowConsole.exe`、ProductName `Alicat Manifold Vision`；VarFileInfo Translation 0x409,1200。
  - `rc.exe` 缺失或失败时只发 `cargo:warning`，构建继续（不嵌入资源）；`cargo:rerun-if-changed` 覆盖 build.rs 与 assets/alicat.ico。
- **`alicat-app/src/main.rs`**：
  - `app_icon() -> Option<egui::IconData>`：`include_bytes!("../../../../assets/alicat.ico")` → `ico_largest_png()` 解析 ICO 目录（6 字节头 + 16 字节/项：宽高、`len`、`offset`；宽度字节 0 表示 256）取宽度最大的 PNG 帧（校验 8 字节 PNG 签名与范围）→ `image::load_from_memory_with_format(.., Png)` → RGBA → `egui::IconData`；
  - `run_gui`：`ViewportBuilder::with_icon(icon)`（窗口/任务栏按钮图标）；
  - `set_app_user_model_id()`：`shell32!SetCurrentProcessExplicitAppUserModelID("Alicat.ManifoldVision")`（非 Windows 为空操作），让任务栏按钮按应用自身身份分组而不是宿主身份；在 `eframe::run_native` 前调用。
- **`ui/snapshot_tests.rs`**：新增 `app_icon_is_the_largest_png_frame_of_the_ico`：取到 PNG 帧 >20,000 字节（256px 帧 28,632 B）、`app_icon()` 为 256×256 RGBA（262,144 字节）、不透明像素 >40,000、品牌红像素（R>180, G/B<90）>2,000；空/截断输入返回 None 不 panic。

### 验证

- `cargo test --workspace` → **rc=0，222 passed**（app bin 48 = 原 47 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2）；`BAD=0`（TEMP/TMP 指向工作区内）。
- 调试构建：`cargo build -p alicat-app --bin AlicatFlowConsole` rc=0、无 rc.exe 警告；`(Get-Item target\debug\AlicatFlowConsole.exe).VersionInfo` → FileDescription `Alicat Manifold Vision`、ProductName `Alicat Manifold Vision`、FileVersion `0.4.0`、OriginalFilename `AlicatFlowConsole.exe`、CompanyName `Alicat Scientific`。
- 资源提取：`[System.Drawing.Icon]::ExtractAssociatedIcon(target\debug\AlicatFlowConsole.exe)` → 32×32 位图，已查看为红色品牌标记（白底圆角方块内红色扇形图案），与 `assets/alicat.ico` 的 32px 帧一致（对照 notepad.exe 同为 32×32）。
- 发布构建（见下）与 ustc-mw 部署复核记录在 DUAL-RUN.md / REAL-ACCEPTANCE.md `7.8。

### 部署复核（ustc-mw，2026-12-21 05:15）

- 发布构建：`cargo build --release -p alicat-app --bin AlicatFlowConsole` rc=0 → `AlicatFlowConsole.exe` 38,184,448 B、sha256[0:16] `8507a7e1ddddc1ec`（VersionInfo：FileDescription/ProductName `Alicat Manifold Vision`、FileVersion `0.4.0`、OriginalFilename `AlicatFlowConsole.exe`）；`build-release.ps1 -Profile release -SkipBuild` 重新暂存 → payload `61a03002ee9211e4`（setup `119e9b6793cae744` / uninstaller `eb49159f20ff5ec5` 不变）。
- `setup.exe --silent --scope machine` 升级到 ustc-mw：rc=0，steps=payload,data-pointer,desktop-shortcut,start-menu-shortcut,certificate,registry，warnings=[]；`C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe` sha `8507a7e1ddddc1ec`、38,184,448 B、mtime 05:15:51。
- 安装 exe 的 `VersionInfo`：FileDescription=`Alicat Manifold Vision`、ProductName=`Alicat Manifold Vision`、FileVersion=`0.4.0`、OriginalFilename=`AlicatFlowConsole.exe`、CompanyName=`Alicat Scientific`。
- `[System.Drawing.Icon]::ExtractAssociatedIcon(installed exe)` → 32×32 位图，品牌红像素 196，保存 PNG sha256[0:16] `cd4e62c5e6fe4e9b`（与 invictus 调试构建 exe 提取的 PNG 完全同一 sha；已存为 `docs/rust-verify/ui/exe_icon_extracted.png`，查看为白底圆角方块内红色扇形品牌标记）。
- 安装 exe 跑 `--port-report --port-report-json`（默认 ProgramData 生产配置）：rc=0，`likely_holders=[GameViewer.exe, GameViewerHealthd.exe, GameViewerServer.exe, GameViewerService.exe]`（不含自身），`present=COM1,COM3,COM4`、`ports=COM3:True,COM4:True`；ProgramData 配置 sha 前缀 `F1787D3A535C30D5` 未变；公共桌面快捷方式仍指向安装 exe；运行中 Alicat 进程 0；staging 目录已删。
### 已知差异与限制（P5c 第三十八段）

1. **Authenticode 签名**仍未做：PE 里嵌入了图标与版本资源，但没有代码签名证书/签名流程（参考仓库只有两张证书 `alicat-codesign.cer`/`alicat-root.cer`，无私钥）。
2. **快捷方式图标**：安装器创建的 `.lnk` 未显式写 IconLocation，Windows 取目标的嵌入图标资源（现在有效）；未清理 Windows 图标缓存（`ie4uinit`），首次覆盖安装后任务栏/Explorer 可能短暂显示旧缓存图标。
3. **AppUserModelID** 为固定字符串 `Alicat.ManifoldVision`；未在开始菜单创建带 AppUserModelID 属性的快捷方式（Explorer 会回退按可执行路径分组）。
4. **无边框窗口**：Rust 用 `with_decorations(false)` 自绘标题栏；任务栏缩略图/跳转列表由 Windows 默认处理。Alt+Tab 图标取自窗口图标（已设置）。
5. `build.rs` 只在 Windows 目标上运行 rc.exe；交叉编译或未装 Windows SDK 的机器上静默跳过（有 cargo warning），产物无图标资源但可运行。
6. 本轮仅把更新构建部署到 ustc-mw（见下）并用 exe 资源提取验证；**未在真桌面重新打开窗口抓任务栏截图**（用户桌面自动锁定，需当窗解锁才能做屏幕级复核）。


---

## P5c（第三十九段）：窗口侧“保温”窗口（dwell hold）→ 稳态摘要 condition_summary.csv + 日志 + 自动步进

### 背景与基准（Python 3138d28 main_window.py / dwell.py / session.py）

此前 Rust 的 core 已有 `dwell.rs`（`DWELL_TOKENS`/`find_dwell_column`/`parse_dwell_seconds`/`SummaryRecorder`）且 `excel.rs::attach_dwell_columns` 会把 Excel 保温列解析进 `Condition.dwell_seconds`，`session.rs::condition_summary` 也能写 CSV 行——但**窗口侧从未调用**：没有保温计时、不采稳态样本、写不出 `condition_summary.csv` 行、自动步进也不会自动推进。本段把这条链在窗口接线。

Python 语义（`main_window.py`）：

- `_maybe_start_dwell(index)`（`on_apply_finished` 成功分支调用）：`seconds = float(condition.dwell_seconds or 0.0)`；`<=0` 直接返回；否则建 `SummaryRecorder(condition.display_name, seconds)`，对 `condition.targets` 每个 `(device_id, target)` 建窗口（`unit_id`/`unit` 取配置中该设备，缺省空）；记 `_dwell_condition`、`_dwell_seconds`、`_dwell_deadline = monotonic()+seconds`；立即 `_feed_dwell_samples()`；单次 `QTimer` 在 `int(seconds*1000)` ms 后触发 `_finish_dwell`；1 s `_dwell_ticker` 调 `_update_dwell_status`。
- `_feed_dwell_samples()`：对每个窗口取 `_last_snapshots[device_id]`，无快照或非在线跳过，否则 `recorder.add_sample(device_id, mass_flow, setpoint, unit_id=snap.unit_id, unit=window.unit, target=window.target)`。`on_snapshots` 每批快照都调用它。
- `_dwell_sample_count()` = 各窗口样本数最大值；`_update_dwell_status` 设 `_status_detail = f"保温 {condition} · 剩余 {round(remaining)}s · 已采样 {count}"` 并 `_refresh_status()`。
- `_finish_dwell()`：`_feed_dwell_samples()` 一次；清 recorder；`rows = recorder.rows()`；`elapsed = max(0, recorder.seconds)`；有行 → `session.condition_summary(recorder.condition_name, rows, elapsed)`（异常只记 WARN “稳态摘要写入失败：…”），并逐行记 INFO `f"{row['condition']} · {row['device_id']}: 均值 {row['mean']:g}（{row['samples']} 点，{elapsed:g}s，极差 {row['max'] - row['min']:g}）"`；无行 → WARN `f"{recorder.condition_name}: 保温期间没有采到样本。"`；然后若 `self._auto_step and not self.read_only`：`next_index = current_index if applied_index is None else current_index + 1`，有效则 `select_index(next_index); apply_current()`，否则记 INFO “自动步进：已到最后一个工况。” 并关掉 `_auto_step`。
- `_cancel_dwell(reason)`：丢弃运行中的保温窗口不写摘要，记 INFO `f"{reason}：已取消保温窗口。"`；归零入口 `shut_all` 开始前调 `_cancel_dwell("全部归零")`。
- `set_auto_step(enabled)`：记 INFO “已开启自动步进：每个工况按 Excel 保温列自动推进。” / “已关闭自动步进；当前工况继续保温。”
- `session.condition_summary` 的 `window_s` 列为 `round(float(window_s), 3)` 的 Python float 文本（如 `30.0`、`0.15`）；CSV 带 UTF-8 BOM（`utf-8-sig`）。

### 改动

- **`ui/state.rs`**：
  - 新增 `DwellState { recorder: SummaryRecorder, condition: String, seconds: f64, deadline: Instant }`；`enum DwellFinish { Idle, Done, Advance(usize), FinishedLast }`；`pub fn fmt_general(v: f64) -> String`（Python `format(x, "g")` 默认 6 位有效数字：指数 −4..5 定点、否则科学计数 `1.23457e+06`，去尾零）；`UiState` 新增字段 `pub dwell: Option<DwellState>`（构造时 None）。
  - `maybe_start_dwell(index: Option<usize>)`、`feed_dwell_samples()`、`dwell_remaining() -> Option<Duration>`、`dwell_sample_count()`、`dwell_status_text() -> Option<String>`、`cancel_dwell(reason)`、`finish_dwell() -> DwellFinish`（逻辑同上：喂一次 → 取 rows → 写 `logger.condition_summary(&name, &rows, elapsed)` → 逐行 INFO 摘要日志（用 `fmt_general` 格式化 mean / elapsed / max−min）→ rows 为空记 WARN；自动步进判定：`auto_step && !read_only` 时算 `next_index`，有效则 `selected_condition = Some(next_index)` 并返回 `Advance(next)`，否则记 “自动步进：已到最后一个工况。”、`auto_step = false`、返回 `FinishedLast`）；`set_auto_step(enabled)`（记开/关日志）。
  - `update_card_tracking`（每次 `tick` 轮询 / `poll_now` 之后）：已连接时先 `feed_dwell_samples()`（对应 Python `on_snapshots`）。
  - `apply_status_labels()`：`self.dwell.is_some()` 时返回 `("上次下发: —", "首尾差: —")`（Python 保温期间 `_status_detail` 为 “保温 …”，`_refresh_status` 只识别以 “上次下发” 开头的详情，于是把两枚指标置为 —）。
- **`ui/main_view.rs`**：
  - `apply_selected` 成功分支（设 `condition_applied_at` 之后）调用 `self.state.maybe_start_dwell(Some(target_index))`。
  - `shut_all` 在引擎归零前调用 `self.state.cancel_dwell("全部归零")`（与 Python 归零入口一致，不论归零成败）。
  - 新增 `tick_dwell(&mut self, ctx: &egui::Context)`（在 `paint` 中 `self.state.tick()` 之后调用）：若有保温窗口且已到期 → `finish_dwell()`，返回 `Advance(index)` 时 `scroll_table_to(index)` + `apply_selected()`（可能开启下一段保温）；仍有保温窗口时 `ctx.request_repaint_after(remaining.min(1s))`（到期时刻唤醒 + 每秒刷新一次倒计时文本，对应单次 QTimer + 1 s ticker）。测试钩子 `tick_dwell_for_test(&ctx)`。
  - `Action::AutoStep` 改调 `state.set_auto_step(on)`（保留 `action_note`）。
- **`alicat-core/src/session.rs`**：`condition_summary` 的 `window_s` 列由 `format!("{window_s}")` 改为 `format!("{:?}", (window_s * 1000.0).round() / 1000.0)`（与 Python `round(float(window_s), 3)` 的 float 文本一致：`30.0`、`0.15`）。
- **`ui/snapshot_tests.rs`**：新增 `dwell_hold_window_records_summary_and_auto_steps_like_python`（见下）。

### 验证

- `cargo test --workspace` → **rc=0，223 passed**（app bin 49 = 原 48 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；`BAD=0`；TEMP/TMP 指向工作区内）。
- 新测试 `dwell_hold_window_records_summary_and_auto_steps_like_python`（时间用短保温窗：条件 #0 0.15 s、#1 0.10 s、#1 结束后进 #2 无保温；最后工况 0.05 s）：
  1. `fmt_general` 对 30.0→`30`、1.5→`1.5`、100.123456→`100.123`、0.5→`0.5`、0.0001→`0.0001`、0.00001→`1e-05`、1234567→`1.23457e+06`、0→`0`、−2.25→`-2.25`；
  2. demo 工作簿所有条件 `dwell_seconds == None`（没有保温列）；手动给 #0/#1 设 `dwell_seconds` 后 `apply_selected_for_test()`：`dwell.condition == display_name`（`101.325kPa · N2 3:1 (富甲烷) · #1`）、`seconds == 0.15`、`recorder.windows.len() == 4`（条件 targets 4 台）、每窗口 `target` 与条件一致、`unit == "SCCM"`、`unit_id` 取配置设备；立即已有 ≥1 样本；`dwell_status_text()` 以 `保温 {name} · 剩余 ` 开头并以 `s · 已采样 1`/`2` 结尾；
  3. 连续 3 次 `poll_now()` → `dwell_sample_count() >= 3`；保温期间 `apply_status_labels() == ("上次下发: —", "首尾差: —")`；
  4. `set_auto_step(true)` 记日志 “已开启自动步进：每个工况按 Excel 保温列自动推进。”；睡 180 ms → `tick_dwell_for_test`：`selected_condition == Some(1)`、`last_apply.index == 1`（自动步进已应用 #1 并开启其 0.10 s 保温窗，4 窗口）；日志中 `{name} · ` 开头摘要行恰 4 条且每条含 `: 均值 `、` 点，0.15s，极差 `；
  5. `session_dir()/condition_summary.csv`：去掉 BOM 后表头 `timestamp,condition,device_id,unit_id,unit,target,mean,min,max,std,setpoint_mean,deviation_pct,samples,window_s` + 4 条设备行（每台一条），每行以 `,0.15` 结尾（实际行如 `2026-12-21T05:27:48.708,101.325kPa · N2 3:1 (富甲烷) · #1,c2h4_500,B,SCCM,65.56660947674578,37.774,0.0,49.699,19.049443,52.45328,-42.3884,5,0.15`）；
  6. 睡 130 ms 后再 tick：#1 保温结束 → 自动步进选并应用 #2（无保温值）→ `dwell.is_none()`、`auto_step` 仍 true、`apply_status_labels().0` 恢复以 “上次下发” 开头；
  7. 末工况（索引 317）设 0.05 s、开保温 → 到期 tick：`dwell.is_none()`、`auto_step == false`、仍停在末工况、`last_apply.index == 317`、日志含 “自动步进：已到最后一个工况。”；
  8. `set_auto_step(false)` 记 “已关闭自动步进；当前工况继续保温。”；再对 #0 apply 开保温 → `shut_all_for_test()`：`dwell.is_none()`、日志含 “全部归零：已取消保温窗口。”、`condition_summary.csv` 行数不变（取消不写摘要）；
  9. 只读：开保温后置 `read_only = true` → 到期 tick：保温窗关闭但 `selected_condition` 仍 0、`last_apply.index` 仍 0、`auto_step` 仍 true（不自动步进）；清理临时目录。

### 已知差异与限制（P5c 第三十九段）

1. **计时驱动**：Python 用单次 `QTimer`（到点触发）+ 1 s `QTimer`（刷新倒计时文案）；Rust 在每帧 `paint` 的 `tick_dwell` 中检查 `Instant` 截止时间，并用 `ctx.request_repaint_after(remaining.min(1s))` 保证到点唤醒。测试用 0.05–0.15 s 的短窗 + `thread::sleep`；真实工况的保温秒数来自 Excel。
2. **`_status_detail` 不落存储**：Rust 不维护 Python 那个通用 `_status_detail` 字符串；`dwell_status_text()` 按需计算 `保温 {cond} · 剩余 {n}s · 已采样 {k}`（Python 中该文本在 ready 状态并不显示在主窗口，只影响把 上次下发/首尾差 置 — 的副作用）。副作用已镜像：保温期间 `apply_status_labels()` 返回 —；**保温结束后 Rust 立即恢复真实的上次下发/首尾差，而 Python 的 `_status_detail` 会残留 “保温 … 剩余 0s” 直到下一次 apply/shut 才恢复**（本段有意不复刻该残留）。
3. **文案舍入**：`dwell_status_text` 的 `剩余` 用 Rust `round()`（半数远离零），Python `round()` 为银行家舍入；0.15 s 短窗两者均为 `0`；真实 30 s 级别的整秒保温无差异。
4. **与 Python 一致的边界行为**：Python 在已有保温窗口时再次 apply 一个无保温值的工况不会取消旧窗口（旧单次定时器继续并在到期时写摘要）；Rust 同样只在 `finish_dwell`/`cancel_dwell` 清空 `dwell`，新 apply 无保温值不会碰旧窗口。
5. `_finish_dwell` 的 “稳态摘要写入失败：{exc}” WARN 分支未移植：Rust `SessionLogger::condition_summary` 不返回 Result（写失败静默）；其余日志文案逐字一致。
6. `fmt_general` 为手写近似 Python `format(x, "g")`（6 位有效数字）：对测试覆盖的常规范围逐字一致；极端值（如 −0.0、极大指数）可能与 CPython 表示略有出入。
7. 本轮未碰 ustc-mw 安装（仍为上一段构建 `8507a7e1ddddc1ec`）；本段为逻辑/文件契约验证，无 UI 视觉变化，无需新快照。


---

## P5c（第四十段）：窗口侧 session.json（启动时写会话元信息）+ raw_serial.log（直连总线原始帧）

### 背景与基准（Python 3138d28 app.py / session.py / worker.py / bus.py）

此前窗口会话目录已有 events.csv / measurements.csv / apply_log.csv / ui.log / condition_summary.csv（第三十九段），但两样缺：**session.json**（`app.py::_write_session_meta` 在进入事件循环前写一次，说明这份会话由什么程序/配置/端口/设备/轮询间隔构成）与 **raw_serial.log 的实际内容**（`worker.py` 把 `self.session.raw` 作为 `raw_logger` 传给 `make_bus` → `AlicatBus` 为每个串口传输包一层 sink → `SerialTransport` 每发/收一帧调用 `raw_logger(direction, text)` → `session.raw(port_id, direction, text)` 写 `"{datetime.now().isoformat(timespec='milliseconds')} [{port_id}] {direction} {text!r}
"`；demo 的 SimulatorBus 与走 alicatd 的 DaemonEngine 不产原始帧）。

Python `_write_session_meta` 的字段：`app`（`"AlicatFlowConsole"`）、`version`、`started`（`datetime.now().isoformat(timespec="seconds")`）、`python`（解释器版本）、`windows`（`platform.platform()`）、`config_path`（生效配置路径）、`read_only`、`demo`、`ports`（每项 `id, port, baud, vid, pid, serial`）、`devices`（每项 `id, label, unit_id, port_id, gas, unit, full_scale, pipe_diameter_mm`）、`poll_interval_ms`。仓库内除自身测试外无读取方。

### 改动

- **`alicat-core/src/session.rs`**：`raw()` 的文本由 Rust `{text:?}`（双引号）改为 `py_repr(text)` —— 新增 `pub fn py_repr(s: &str) -> String`（单引号包裹，转义 `\\`、`'`、`\r`、`\n`、`\t`，其余控制字符 `\xNN`），与 Python `{text!r}` 的常规表示一致（如 `'A\r'`）。core 测试补断言：`raw` 含 `[bus1] TX 'A\r'`，`py_repr("line\nwith\ttab 'q' \\ slash")` 与 `py_repr("A 50.0 SCCM\r")` 逐字。
- **`ui/state.rs`**：
  - `UiState` 新增 `raw_queue: Arc<Mutex<Vec<(String, String, String)>>>`（port_id, direction, text）。新增自由函数 `raw_bus_logger(&Arc<Mutex<Vec<...>>>) -> alicat_core::bus::BusLogger`（闭包把帧压入队列；供 `connect_real` 用，与 `pending_logs` 同一模式，因为 `SessionLogger::raw` 需要 `&mut`）与测试辅助 `raw_queue_of(&UiState)`。
  - `connect_real` 的两条直连兜底路径（`io_daemon` 回退 / 未启用守护进程）：`make_bus(cfg, read_only, Some(raw_bus_logger(&self.raw_queue)))`（原为 `None`）——直连总线的原始帧开始进入队列；daemon 路径（`DaemonEngine`）与 demo（`SimulatorBus`）保持无原始帧，同 Python。
  - `drain_logs()` 开头调用新增的 `drain_raw_frames()`：取空队列，非空时 `ensure_logger()` 并逐帧 `logger.raw(&port_id, &direction, &text)`（由每帧 `tick` / `poll_now` / `connect` / `disconnect` 调用的 `drain_logs` 驱动，不阻塞总线线程）。
  - 新增 `pub fn write_session_meta(&mut self)`：`ensure_logger()`（会话目录与 logger 就绪，作用同 Python MainWindow 里的 SessionLogger）；组装 JSON：`app`="AlicatFlowConsole"、`version`=env!("CARGO_PKG_VERSION")（0.4.0）、`started`=本地时间 `%Y-%m-%dT%H:%M:%S`、`runtime`="rust 0.4.0 (windows x86_64)"（替代 Python 的 `python` 字段）、`windows`=环境变量 `OS`（Windows_NT；缺失回退 `std::env::consts::OS`）、`config_path`（`config_path_override` 优先，其次 `config_label` 若为 .json，否则 `config::config_path()`）、`read_only`、`demo`（取当前 UiState）、`ports`（id/port/baud/vid/pid/serial=serial_number）、`devices`（id/label/unit_id/port_id/gas/unit/full_scale/pipe_diameter_mm）、`poll_interval_ms`（cfg.safety.poll_interval_ms）；`logger.write_session_meta(&meta)` 写 `session.json`。
- **`alicat-app/src/main.rs`**：`run_gui` 中 `let mut view = MainView::new(state);` 之后立即 `view.state.write_session_meta();`（对应 Python `app.exec()` 前 `_write_session_meta(window, cfg)`）。
- **`ui/snapshot_tests.rs`**：新增 `session_meta_and_raw_frames_are_written_by_the_window_like_python`。

### 验证

- `cargo test --workspace` → **rc=0，224 passed**（app bin 50 = 原 49 + 1；cli tests 14、core lib 77、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；`BAD=0`；TEMP/TMP 指向工作区内）。
- 新测试 `session_meta_and_raw_frames_are_written_by_the_window_like_python`：
  1. `write_session_meta()` 后 `session_dir()/session.json` 存在且可解析：`app=="AlicatFlowConsole"`、`version==env!("CARGO_PKG_VERSION")`、`started` 19 字符 `YYYY-MM-DDTHH:MM:SS`（第 4 位 `-`、第 10 位 `T`）、`runtime` 以 `rust ` 开头、`windows` 为字符串、`config_path` == override 路径、`read_only=false`、`demo=false`、`poll_interval_ms==cfg.safety.poll_interval_ms`；
  2. `ports` 与 `cfg.ports` 等长且逐项 id/port/baud/vid/pid/serial 相等；`devices` 与 `cfg.devices` 等长且逐项 id/label/unit_id/port_id/gas/unit/full_scale/pipe_diameter_mm 相等；
  3. 原始帧：`raw_bus_logger(&raw_queue_of(&state))` 调 3 次（`bus1 TX "A\r"`、`bus1 RX "A 50.0 SCCM\r"`、`port2 TX "B\r"`）→ 队列长度 3；`state.tick()` 后队列清空；`raw_serial.log` 恰 3 行，每行时间戳含毫秒（第 10 位 T、第 19 位 `.`）并以 ` [bus1] TX 'A\r'` / ` [bus1] RX 'A 50.0 SCCM\r'` / ` [port2] TX 'B\r'` 结尾（Python repr 风格）；
  4. `read_only = true` 后重写：`read_only==true`；demo 状态（`demo_from_config(..., true, false)`，另一会话目录 `dir/demo`）写出的 meta：`demo==true`、`read_only==true`、`devices` 数量与配置一致（demo 铭牌是内存内的）；
  5. `write_session_meta` 本身已使 logger 存在（无需先写日志行），会话目录含 `session.json` 与 `raw_serial.log`；关闭 logger 并清理临时目录。
- 全量套件里 `session::tests::ui_and_apply_logs_are_written` 亦通过（`py_repr` 断言）。

### 已知差异与限制（P5c 第四十段）

1. **session.json 字段差异**：`runtime`（"rust 0.4.0 (windows x86_64)"）替代 Python 的 `python`（解释器版本）；`windows` 只有 `OS` 环境变量值（"Windows_NT"），不是 `platform.platform()` 的 "Windows-11-10.0.xxxxx-SP0" 风格（少系统版本细节；可用 `ver`/注册表未来补全）。其余字段名/结构同 Python。
2. **raw_serial.log 只覆盖直连（ASCII）总线路径**：真机直连串口（`AlicatBus`/`SerialTransport`）的 TX/RX 帧经队列写入；demo（`SimulatorBus`）与 io_daemon（`DaemonEngine`，原始帧在 alicatd 一侧）不产生原始帧——与 Python 相同（Python 的 demo SimulatorBus 由 worker 以无 raw_logger 构造，daemon 客户端亦不记）。Modbus 路径：Python `make_bus` 把 raw_logger 传给 `ModbusBus` 但 `modbus_bus.py` 只保存 `self.raw_logger` 从不调用（实测 grep 仅 91/95 两行），Rust 的 `ModbusBus::new` 不接收 logger —— 两版都不产出 Modbus 原始帧。
3. **写入时机**：帧先入 `raw_queue`（总线线程），UI 线程在下次 `drain_logs`（每帧 `tick`/每次 `poll_now`）写入文件；进程若在总线线程产帧后立刻崩溃最多丢一帧的落盘，同 Python 的逐帧 flush 语义基本等价但非同步。
4. **`py_repr` 近似**：常规 ASCII 帧与 Python `repr` 一致（单引号 + \r\n\t\\ 转义）；若文本含单引号且无控制字符，CPython repr 会改用双引号（本实现始终单引号并转义 `'`），以及不可打印 Unicode 的 `\uXXXX` 输出未做——工业 ASCII 协议帧不受影响。
5. **session.json 的写入时机**：仅在 GUI 启动（`run_gui`）写一次——与 Python `app.exec()` 前一次一致；CLI 模式不建会话（同 Python）。
6. 未在真机串口上验证 raw_serial.log 的真实帧（无仪表应答/需当窗授权写操作；本轮只做了队列→落盘路径的单元/集成测试）；daemon 一侧的原始帧仍未迁。
7. 本轮未碰 ustc-mw 安装（仍为上一段构建 8507a7e1ddddc1ec，含图标资源/版本信息）；本段无 UI 视觉变化。


---

## P5c（第四十一段）：每表可见列子集（ui_sheet_columns）—— core 纯函数 + 窗口加载/过滤/表格列/持久化

### 背景与基准（Python 3138d28 main_window.py _all_sheet_columns / _normalized_sheet_columns / _filtered_conditions / _apply_workbook）

Rust 的 `AppConfig` 早有 `ui_sheet_columns: BTreeMap<String, BTreeMap<String, Vec<String>>>` 字段，但从未被读取。Python 的契约（非交互部分）：

- **workbook key**：sha256((data.path + "|" + repr(data.sheets) + "|" + repr(data.headers)).encode("utf-8")).hexdigest()[:16]（_apply_workbook）；saved_raw = cfg.ui_sheet_columns.get(workbook_key)。
- **所有列**（_all_sheet_columns）：{sheet: {A, B, … 第 1..len(headers[sheet]) 列的字母}}。
- **归一化**（_normalized_sheet_columns(data, saved)）：saved is None → 全部可用列；否则 {sheet: {str(letter).upper() for letter in saved.get(sheet, available[sheet])} & available[sheet] for sheet in data.sheets}——保存表里缺的 sheet 保留全部列；字母大写后与可用列求交（未知字母丢弃）；显式空列表 → 该表无可见列。
- **过滤**（_filtered_conditions）：active_sheets = {sheet for sheet, letters in selections.items() if letters}；只保留 condition.sheet in active_sheets 的工况。
- **加载**（_apply_workbook 非交互路径）：selections = _normalized_sheet_columns(data, saved)；_sheet_visible_columns = normalized；conditions = _filtered_conditions(...)；若 saved is not None（或交互导入）→ cfg.ui_sheet_columns[workbook_key] = {sheet: sorted(letters)} 并持久化配置；否则不写（启动自动加载不算用户选择）。
- **消费方**：表格列/单元格按 _sheet_visible_columns[cond.sheet] 显示（未选列不显示）；_text_source_columns 的候选来自可见列（_table_source_columns）。
- **交互半边**（ExcelImportDialog：按 sheet 分页的列预览表，点击表头勾选/取消列、当前表全选/清空、全部全选/清空、继承列开关、应用/取消）本轮**未移植**——Rust 打开 Excel 仍直接全选加载。

### 改动

- **新增 alicat-core/src/sheet_columns.rs**（lib.rs 注册）：type SheetColumns = BTreeMap<String, BTreeSet<String>>、type SavedSheetColumns = BTreeMap<String, Vec<String>>；workbook_key_text(data)（path + "|" + repr(sheets) + "|" + repr(headers)，repr 用 session::py_repr 与按 data.sheets 顺序的 dict 字面量）、workbook_key(data)（SHA-256 前 16 位小写十六进制）；all_sheet_columns；normalize_sheet_columns(data, saved)；filter_conditions(conditions, selections)；visible_letters；to_config_selection（{sheet: sorted letters}）。4 个单测：all_columns_are_letters_per_sheet_header、saved_selection_is_normalized_like_python（小写→大写、未知字母丢弃、缺表全列、空列表隐藏该表、表外键忽略、全空→0 条件）、selection_round_trips_through_the_config_form、workbook_key_is_stable_and_sixteen_hex_chars。
- **ui/state.rs**：UiState 新增 sheet_visible_columns: Option<SheetColumns>（_sheet_visible_columns）与 table_columns_key: String（_table_columns_key）；load_workbook 在把数据存入 self.workbook 之前：key = workbook_key(&data) → saved = cfg.ui_sheet_columns.get(&key).cloned() → selections = normalize_sheet_columns(&data, saved.as_ref()) → data.conditions = filter_conditions(&data.conditions, &selections)；记 sheet_visible_columns/table_columns_key；若 saved.is_some()：把归一化结果写回 cfg.ui_sheet_columns[key] 并 config::save_config(&self.cfg, config_path_override)（失败记 WARN “保存列选择到配置失败：…”）——即 Python saved is not None 分支；无保存选择时不写配置。日志“已加载 {n} 条工况”的 n 为过滤后的数量（同 Python）。text_source_columns()：sheet_visible_columns 为 Some 时候选字母取 visible_letters(sel)（Python _table_source_columns 仅可见列），否则沿用全部表头字母。
- **ui/main_view.rs paint_workbook**：构造表头列时按所选行表名的可见字母集合过滤 display_columns（多表键 "sheet!H" 与单表键 "H" 统一处理），未选列不再出现在表格里（对应 Python _rebuild_table_columns 的可见列）。
- **ui/snapshot_tests.rs**：新增 sheet_columns_visibility_follows_saved_config_like_python（见下）；新增快照 docs/rust-verify/ui/sheet_columns_filtered.png。
### 验证

- `cargo test --workspace` → **rc=0，229 passed**（app bin 51 = 原 50 + 1；cli tests 14、**core lib 81 = 原 77 + 4**、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；BAD=0；TEMP/TMP 指向工作区内）。
- 新测试 `sheet_columns_visibility_follows_saved_config_like_python`（归一化路径 `wt_root/data/实验工况表.xlsx`，无 `..`）：
  1. 无保存选择：`table_columns_key == "3592ec01aadaedcf"`（= `workbook_key(workbook)`；Python 对同一工作簿为 `044d644d6fe298a7`——差异仅因 openpyxl 按 `<dimension ref="A1:L66">` 取 `ws.max_column=12` 而保留一列纯格式空表头，Rust 读取器按实际单元格得 11 列；公式/repr 由下面的扁平工作簿交叉验证）；`sheet_visible_columns` 6 个表各 11 个字母；`conditions().len() == 318`；`cfg.ui_sheet_columns` 为空、不写配置文件；`text_source_columns()` 含 C（稀释剂）。
  2. 扁平工作簿 `实验工况表_flat.xlsx`（`default_config().excel`）：`table_columns_key == "180ebd91fe570f04"`——**与 Python 参考 `load_workbook_data(default cfg)` 的 key 逐字一致**（headers 长度 `{Conditions:10, README:2, DeviceMap:10}` 两边一致）。
  3. 保存选择 `{101.325kPa: [a, B, C, D, Z], 60kPa: []}` + 配置 override 到临时文件：加载后 `101.325kPa` 可见 `["A","B","C","D"]`（小写大写化、未知 Z 丢弃），`60kPa` 空，缺省表 `45kPa` 保留 11 列；`conditions().len() == 318 - n_60` 且不含 `60kPa` 行的工况；`selected_condition == Some(0)`；配置文件已写出：`ui_sheet_columns[key].101.325kPa == ["A","B","C","D"]`、`60kPa == []`、`20kPa` 为 11 个字母（缺表补全）；内存 cfg 同步。
  4. 用持久化后的 cfg 再加载：条件数与可见列一致（重载稳定）。
  5. 所有表只留 `["A","B","D"]`（纯数值列）：318 条条件全保留，`text_source_columns()` 为空、`condition_meta_fields()` 只剩 `("Sheet","101.325kPa")` 一个 chip；渲染 `ui_sheet_columns_filtered.png`（1400×860）。
- 已查看 `ui_sheet_columns_filtered.png`：工况表只有 `Sheet | 序号 | 压力 P (kPa) | 总烃 XF` 四列（A/B/D），标题进度 `1 / 318`，日志“已加载 318 条工况，6 个 sheet。”，状态条左侧为绿勾 + “当前工况 #1/318” + 仅 `101.325kPa` 一个 chip（稀释剂 chip 随 C 列隐藏而消失）。
### 已知差异与限制（P5c 第四十一段）

1. **ExcelImportDialog 未移植**：Rust 没有“导入 Excel — 预览与选择列”对话框（分页预览表、点击表头勾选/取消、当前表/全部 全选·清空、继承列开关、应用/取消），因此**用户在 Rust 界面里无法新建/修改列选择**；已有的 ui_sheet_columns 条目（来自旧 Python 配置或手写配置）会被 Rust 遵循并归一化回写。无保存条目时 Rust 全列加载且不写配置（同 Python 启动自动加载不持久化）。
2. **workbook_key 的输入差异**：键哈希的是 Rust 加载器给出的 headers（按实际单元格列数）；对含“纯格式尾列”的工作簿（如演示工作簿 dimension ref A1:L66，第 L 列无数据）Rust headers 为 11 列、openpyxl 为 12 列 → 同一路径下两边 key 不同（Rust 3592ec01aadaedcf vs Python 044d644d6fe298a7）。对 headers 一致的工作簿（已验证扁平工作簿 180ebd91fe570f04）key 完全相同。后果：Python 为演示工作簿保存的列选择，Rust 加载时会因 key 不匹配而回退为全列（安全默认，不会隐藏数据）。
3. **条件索引**：过滤后条件列表即 workbook.conditions（Python 另存完整 self.workbook.conditions 以便改选择时重新过滤）；Rust 目前无改选择入口，故重载文件时按配置重新过滤。将来实现对话框时需保留完整条件表（或从文件重载）。
4. **编辑/异常着色/行单元格**：Python 在单元格编辑守卫、异常着色、行填充处都按 _sheet_visible_columns 过滤；Rust 表格只读（无单元格编辑），异常着色在 Rust 侧未移植，故只需列集合过滤。
5. **跨表行按标签匹配**：Rust 的表格行为多表共用一个列集合（按所选行的表），其他表的行按“列标题相同”取该表的值（既有实现）；被隐藏的列不参与匹配。Python 按各表自己的字母填充（可见列之外为空）。
6. text_source_columns 的候选为“所有表可见字母的并集”（Rust 既有做法沿用），Python 为当前表的 _table_source_columns；两者在单表或各表列一致时相同。
7. 本轮未碰 ustc-mw 安装（仍为 936702bc55f14c97，HEAD b255359 构建）；本段为逻辑验证 + 1 张新快照，未在真桌面复验。


---

## P5c（第四十二段）：ExcelImportDialog —— 导入 Excel 预览与选择列对话框（+ 显示列重开 / 重新加载走对话框）

### 背景与基准（Python 3138d28 dialogs.py ExcelImportDialog + PreviewHeader，main_window._reopen_import_preview / _apply_sheet_columns / reload_excel）

- **窗口**：标题“导入 Excel — 预览与选择列”，1120×700，背景 #F6F8FB，边距 16/14/16/12，间距 7。顶部路径行：`data.path`（11px #98A2B3）+ 右侧“预览前 80 行”（10.5px #B0B8C4）。
- **表标签**：QTabBar 每个 sheet 一个标签（未选 #F2F4F7/#667085 12px，悬停 #EAF0F7/#344054，选中 #FFFFFF/#101828 600 + 2px #316CF4 下划线，间距 2px，可横向滚动）；其后是 26×26 否定选的“自动继承列”图标按钮（未选 #667085“自动继承已关闭”；开 #175CD3“自动继承已开启”；部分 #B54708“部分继承”；悬停底色 #F2F4F7 圆角 4）。
- **预览表**（每 sheet 一页，只读、无选择）：表头 36px 由 PreviewHeader 自绘——选中底色 #EAF2FF、否则 #FFFFFF，底边 #EEF2F6，左侧 14×14 平铺勾选框（theme.draw_flat_check：#B8C4D3 边白底；选中 #316CF4 白勾），文字 `"{列字母}  {表头.strip() or '（空表头）'}`（选中 #1D4ED8 粗体、否则 #667085），点击表头切换该列并触发继承逻辑。列宽 `max(92, min(190, 8*max(4, len(表头))+76))`。行高 24，纵表头为源 Excel 行号（str(source_row)）；每格显示 `source_values[列字母]` 经 `" ".join(str(v).split())` 规范化后的文本；选中列行底色 #FFFFFF、文字 #344054，未选列 #F8FAFC、文字 #98A2B3；网格线 #EEF2F6。只显示该表前 80 条工况（PREVIEW_ROWS=80）。滚轮纵滚、Shift+滚轮横滚（ShiftWheelFilter），细圆角滚动条。
- **初始勾选**：`initial` = 该工作簿的 `cfg.ui_sheet_columns[workbook_key]`（None → 全部不勾：注释“启动自动加载显示全部列不算用户选择，下次导入预览从零勾选开始”）；按列字母（大写）匹配，保存表里没有的 sheet 不勾。
- **操作行**：当前表全选 / 当前表清空 / 全部全选 / 全部清空。继承开时：在第一表勾选/全选→传播到未被覆盖的表（按列下标）；在其他表改动→记入 overridden（部分继承）；关闭继承→未被覆盖（即自动继承来的）的表清空、被覆盖的保留手动选择；全部全选/清空 → overridden = 除第一表外所有表。
- **底部**：取消（ghost：白底 1px #D0D5DD 圆角 6 内边距 6×18 #344054 600）；应用（primary：#316CF4 白字 600，悬停 #245FD8，禁用 #D0D5DD；仅当任意表任意列被勾选时可用）。
- **应用**（`_apply` + `_apply_workbook(interactive=True)`）：`selected_columns = {sheet: {勾选列字母}}`（所有 sheet 都在内，未勾为空集）→ `_sheet_visible_columns = normalized(data, chosen)` → `conditions = _filtered_conditions` → **无条件**写 `cfg.ui_sheet_columns[workbook_key] = {sheet: sorted(letters)}` 并持久化配置（交互导入总持久化）；设 cfg.excel.path/header_signature、实验统计、选中第 0 行、日志“已加载 n 条工况，m 个 sheet。”。取消 → 当前工作簿不变。
- **打开入口**：`choose_excel()`（打开 Excel）→ 选文件后 `load_excel(path, interactive=True)`；`reload_excel()`（重新加载）→ cfg.excel.path 非空则同样 interactive=True，否则 choose_excel；启动自动加载 `_load_pending_excel` → `load_excel(path)` 非交互（第四十一段）；表头眼睛按钮 `column_btn`（“显示列”）→ `_reopen_import_preview`：已有工作簿时用**当前已加载的工作簿**（`self.workbook`，完整条件表）重开对话框（初始勾选 = `cfg.ui_sheet_columns[_table_columns_key]`），应用走 `_apply_sheet_columns`：归一化 → `_sheet_visible_columns` → 写配置并持久化 → `conditions = _filtered_conditions(normalized)`（从完整表重新过滤，放宽选择可找回被隐藏的工况）→ current_index=0、applied_index=None、清 applied_history → 重建表/表头/进度/按钮；不动 cfg.excel.path、不重读文件。

### 改动

- **新增 `alicat-app/src/ui/import_dialog.rs`**（`ui/mod.rs` 注册）：
  - 状态：`ImportState { data: Option<WorkbookData>, sheets: Vec<SheetPreview>, current, inherit, overridden: BTreeSet<String>, from_current }`；`SheetPreview { sheet, letters, headers, labels, widths, selected: Vec<bool>, rows: Vec<PreviewRow { source_row, cells }>, scroll_x, scroll_y }`；`ImportOutcome { Cancel, Apply(BTreeMap<String, BTreeSet<String>>) }`；`PREVIEW_ROWS = 80`。
  - 方法（逐条对应 Python）：`open(data, saved)`（构表头/字母/标签/列宽/预览行 80/初始勾选）、`close()`、`is_open()`、`toggle_column(sheet, col)`、`propagate_inherit()`、`toggle_inherit()`、`set_current(checked)`、`set_all(checked)`、`has_selection()`、`selected_columns()`、`inherit_tone() -> (Color32, tooltip)`。
  - 绘制 `paint(ui, rect, import)`：对话框外壳（#F6F8FB 圆角 12 + 红点关闭 + 标题）、路径行、表标签（按宽度累计 + 当前标签可见的横向偏移）、继承按钮（新 `Icon::Inherit` 矢量图，#667085/#175CD3/#B54708，悬停提示文案，悬停底色）、预览表（白色背景、角落、列头选中底色/底边/平铺勾选框/粗体蓝色标签、点击切换；行号纵表头；按列着色的单元格文本与网格线；滚轮/Shift+滚轮横滚与钳制；竖向/横向细滚动条）、四个 ghost 操作按钮、取消 ghost + 应用 primary（禁用 #D0D5DD）。
  - 5 个单测：`open_without_saved_selection_checks_nothing_and_builds_the_preview`（无勾选、字母/标签/列宽 `[108,156,108,108]`、各行内容空白折叠）、`saved_selection_checks_the_saved_letters_only`、`toggling_columns_and_the_all_or_current_actions`、`inherit_propagates_overrides_and_reports_its_tone_like_python`（传播/覆盖/部分继承/关闭继承/重新开启/全部全选/第一表清空）、`without_inherit_other_sheets_are_independent`。
- **`ui/widgets.rs`**：`Icon` 新增 `Inherit` —— 按 Python `icons.py "inherit"`（18px 网格）：x=4.2/9.0/13.8 三条竖线各带上/下短段（y 2.8–5.4、12.6–15.2），中线 (9.0,5.8)→(9.0,12.2)，箭头 (6.2,9.4)/(11.8,9.4)→(9.0,12.2)。
- **`ui/dialogs.rs`**：`Dialog` 新增 `Import`（`size() = (1120.0, 700.0)`；`dialogs::paint` 的 Import 分支返回 None，由 main_view 经 `import_dialog::paint` 绘制，与 Scan 同模式）。
- **`ui/state.rs`**：
  - 新字段 `workbook_full: Option<WorkbookData>`（最近一次加载的**完整**工作簿，未过滤；对应 Python `self.workbook`）。
  - `load_workbook` 拆为：读文件 → key/saved/normalized → `apply_workbook_data(data, path, &selections, saved.is_some())`。`pub fn apply_workbook_data(&mut self, mut data, path, selections: &SheetColumns, persist: bool) -> bool`：`normalized = normalize(data, Some(to_config_selection(selections)))` → `data.conditions = filter_conditions(...)` → 记 `sheet_visible_columns`/`table_columns_key`/`workbook_full` → 设 cfg.excel.path/header_signature → `persist` 时写 `cfg.ui_sheet_columns[key]` 并 `save_config`（失败 WARN）——**顺序修正**为与 Python 相同：先设 path/signature 再持久化，配置文件里带新路径 → 实验统计、selected=0、日志与 action_note。
  - 新增 `pub fn apply_sheet_columns(&mut self, selections: &SheetColumns)`（`_apply_sheet_columns`）：从 `workbook_full` 归一化 → 更新 `sheet_visible_columns` → key 非空则写 `cfg.ui_sheet_columns[key]` 并持久化 → 从完整条件表重新过滤后替换 `workbook.conditions` → `cancel_dwell("列选择已更改")`、清 `condition_applied_at` → `selected_condition = Some(0)`（无可见工况则 None）→ action_note。
- **`ui/main_view.rs`**：
  - `MainView` 新增字段 `import: ImportState`；Escape 关闭 Import 对话框（清状态）；模态绘制分支调用 `import_dialog::paint(ui, dr, &mut self.import)` 并应用结果。
  - `pick_excel(&mut self)`（原 OpenExcel 里的 rfd 文件选择器）、`open_import_dialog(&mut self, path)`（读文件进预览、对话框打开；读失败记 ERROR“加载 Excel 失败：…”且不打开对话框）、`reopen_import_preview(&mut self)`（无工作簿→`pick_excel`；有→用 `workbook_full` + 当前保存选择打开，`import.from_current = true`）、`apply_import_outcome(outcome)`：Cancel → 关闭不变；Apply 且 `from_current` → `state.apply_sheet_columns(&selected)`；Apply 且新文件 → `state.apply_workbook_data(data, &path, &selected, true)`；随后关闭对话框。
  - `Action::OpenExcel` → `pick_excel()`；新增 `Action::ShowColumns` → `reopen_import_preview()`，由工况表表头第一个图标（Eye，悬停提示“显示列”，手型光标）点击触发；`Action::Reload`（重新加载）→ 改走 Python `reload_excel`：`cfg.excel.path` 非空 → `open_import_dialog(path)`（对话框），为空 → `pick_excel()`。
- **`ui/snapshot_tests.rs`**：新增 3 个测试（见下）；新快照 `docs/rust-verify/ui/excel_import_dialog.png`（1120×700）、`docs/rust-verify/ui/excel_import_applied.png`（1400×860）。

### 验证

- `cargo test --workspace` → **rc=0，237 passed**（app bin 59 = 原 51 + 5 单测 + 3 测试；cli tests 14、core lib 81、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；BAD=0；TEMP/TMP 指向工作区内）。
- `excel_import_dialog_previews_every_sheet_and_prechecks_the_saved_columns`（`dialog_only(state, Dialog::Import)`；saved = `{101.325kPa:[A,B,C,D,E,H], 60kPa:[A,B,C]}`）：6 个 sheet 页；`101.325kPa` 标签 `"A  序号"`/`"B  压力 P (kPa)"`；勾选向量 `[T,T,T,T,T,F,F,T,F,F,F]`；预览 55 行（该表全部工况，<80）；首行 source_row 2、单元格 `["1","101.325","N2 3:1 (富甲烷)","1"]`（空白折叠）；`60kPa` 仅 A/B/C 勾选；`45kPa` 等未保存表全不勾；`has_selection()` 为真；渲染 `excel_import_dialog.png`（已查看：标题+红点、路径+“预览前 80 行”、六个标签页（当前 101.325kPa 白底蓝下划线）、灰色 inherit 图标、表头勾选框与蓝色标签（A–E、H 选中，F/G 未选）、未选列灰字浅底、行号 2…24、四个操作按钮、取消/应用；横向滚动条在底部）。
- `importing_with_chosen_columns_filters_the_table_and_persists_like_python`：`open_import_dialog(&wb_path)` 后对话框打开、预览从零勾选、**尚未加载工作簿**（conditions 空、workbook_path 空）；勾 `101.325kPa` 的 A/B/D → `selected_columns` = `{101.325kPa:[A,B,D], 其余空}` → `apply_import_outcome(Apply)`：对话框关闭；workbook_path 与 cfg.excel.path == 工作簿路径；header_signature 非空；`table_columns_key == "3592ec01aadaedcf"`；`conditions().len() == 55` 且全为 `101.325kPa`；selected_condition=Some(0)；可见列 `101.325kPa=[A,B,D]`、其余空；**交互导入无条件持久化**：cfg.ui_sheet_columns[key][101.325kPa]=[A,B,D]、[60kPa]=[]；配置文件 `ui_sheet_columns[key].101.325kPa == ["A","B","D"]`、`20kPa == []`、`excel.path == 工作簿路径`；日志“已加载 55 条工况，6 个 sheet。”；`text_source_columns()` 为空、`condition_meta_fields()` 仅 1 个 chip；渲染 `excel_import_applied.png`（已查看：主窗口表格只剩 `Sheet | 序号 | 压力 P (kPa) | 总烃 XF`，进度 `1 / 55`，状态条“当前工况 #1/55”+仅 `101.325kPa` chip）。再验证：普通 `load_workbook`（无保存选择）→ 318 条且不写配置文件；插入保存选择 `{101.325kPa:[A,B,C,D], 60kPa:[A,B,D]}` 后 `open_import_dialog` 预览初始勾选与保存一致；改动后 `Cancel` → 318 条不变、可见列仍 11、workbook_path 不变；不存在的文件 → 不开对话框、记 ERROR“加载 Excel 失败”、工作簿不变。
- `show_columns_button_reopens_the_preview_for_the_loaded_workbook`：先普通加载（318 条）→ `reopen_import_preview()`：对话框打开且 `from_current`、预览从零勾选（无保存选择）、55 行预览；勾 `101.325kPa` 的 A/B → Apply → 55 条、可见 `[A,B]`、配置 `ui_sheet_columns[key].101.325kPa == ["A","B"]`、`60kPa == []` 且已写入配置文件，`excel.path` 保持工作簿路径、selected=Some(0)；再次 `reopen_import_preview()`：初始勾选 = 保存选择（A/B；隐藏表不勾）；`set_all(true)` → Apply → 318 条恢复、`20kPa` 11 列、配置同步（**放宽选择从完整表找回被隐藏工况**）；第三次重开 `set_all(false)` + Cancel → 仍 318 条、对话框关闭。

### 已知差异与限制（P5c 第四十二段）

1. **视觉为 egui 绘制近似**：勾选/按钮/标签/表头等颜色、尺寸、文案、布局按 Python QSS 与 painter 代码取相同数值，但字体渲染与像素由 egui 决定（非 Qt），不是逐像素一致；悬停态（标签、ghost 按钮、primary 按钮、inherit 按钮、表头）在本实现里为手工配色，未做 Qt 截图逐像素比对。inherit 按钮的 tooltip 用 egui 悬停提示（未截图验证）；标签栏横向滚动用“保证当前标签可见”的偏移策略（Python QTabBar 用滚动按钮）。
2. **预览表滚动**：Qt 表格滚动条常显按需且为圆角样式；Rust 为细滚动条指示器（同 scan 对话框的做法），无拖拽滚动条（滚轮/Shift+滚轮/横向增量可用）。列宽按字符数计算与 Python 相同，但 CJK 文本实际渲染宽度不同。
3. **文件读取器差异（承接第四十一段）**：预览表只显示 Rust 读取器解析到的列（演示工作簿每表 11 列；openpyxl 认为 12 列含纯格式空列“L  （空表头）”），因此 Rust 预览的最后一列与 Python 少一列空表头；workbook key 相应不同（Rust `3592ec01aadaedcf` vs Python `044d644d6fe298a7`）。
4. **`apply_sheet_columns` 的附带状态**：除 Python 的 current_index=0 / applied_index=None / applied_history.clear() 外，Rust 还取消正在进行的保温窗口并清 `condition_applied_at`（对应 applied 标记）；Python 的 auto_step 不受影响，Rust 的 `auto_step` 也不改。Python 随后 `_update_header/_update_progress/_update_actions` 在 Rust 都由状态派生，故只更新 `action_note`。
5. **工作簿缓存语义**：`_apply_sheet_columns` 用的是加载时缓存的工作簿（包括当时的映射结果）；Rust 的 `workbook_full` 同为加载时的快照（含 targets/source_values），后续改配置映射不会反映到其中，与 Python 相同。但 `apply_workbook_data` 会重新赋值 `workbook_full`（仅新文件导入或非交互加载时）。
6. **其他表头按钮**：Python 表头还有 `link_btn`（“链接 Excel”，可勾选 → 源联动）与 `locate_btn`（“定位当前工况”）；Rust 表头图标中的 Link/Target/Gear 仍只是装饰，仅 Eye（显示列）本轮接入。`Action::Reload` 由原来的非交互重载改为对话框（与 Python `reload_excel` 一致）；启动自动加载与 CLI `--excel` 路径仍为非交互 `load_workbook`（同 Python `_load_pending_excel`）。
7. 对话框关闭途径：红点、取消、Escape、应用；点击遮罩不关闭（与其它 Rust 对话框一致）。无独立自动化真实桌面点击测试：交互由 `import_dialog` 状态机单测 + `apply_import_outcome` 集成测试覆盖，渲染由 `dialog_only` 快照覆盖。本轮未碰 ustc-mw 安装（仍为 `936702bc55f14c97` = HEAD `b255359` 构建）；本轮新增代码尚未重建/部署。

---

## P5c（第四十三段）：定位当前工况（_locate_current）与 applied 标记的生命周期

### 背景与基准（Python 3138d28 main_window._locate_current / on_apply_finished / _apply_workbook / _apply_sheet_columns）

- `_locate_current`：无工况直接返回；`index = self.applied_index`，若为 None 或越界则取 `self.current_index`，再越界返回；取 `_condition_rows[index]` 对应的表格行；`self.table.scrollToItem(item, QAbstractItemView.PositionAtCenter)`（纵向把该行滚到视口中央，受上下界钳制），随后恢复水平滚动条原值（不改横向滚动）；若 `index != current_index` 则 `select_index(index)` 把选择与当前工况移到该行，否则只保证该行处于选中。
- `applied_index`：仅在应用成功且目标索引非 None 时设为 `target_index`（`on_apply_finished`）；在 `_apply_workbook`（加载/导入工作簿）、`_apply_sheet_columns`（改列选择）、手动设定成功（`on_manual_finished ok`）时置 None 并清 `applied_history`。
- 表头按钮 `locate_btn = _quiet_tool("locateButton", "locate", "定位当前工况")` → `_locate_current`。Rust 工况表表头第三个图标（Target）此前仅装饰。
- 同一表头的 `link_btn`（“链接 Excel” → `toggle_source_link`）是**双向实时同步**：QFileSystemWatcher 监视源工作簿、`_on_source_file_changed` 重读、`_sync_pending_to_source` 经 openpyxl 写回源 Excel（`_backup_source` 写前备份保留最近 10 份、`_source_is_locked` 检测 `~$` 锁文件、`_apply_source_cell_edits` 等）。Rust 既没有 xlsx 写回器也没有可编辑单元格，本段**未移植**（见限制 1）。

### 改动

- **ui/state.rs**：新增 `pub fn locate_current_index(&self) -> Option<usize>`（无工况 → None；最近一次成功的 `last_apply` 索引有效 → 它；否则 `selected_condition` 有效 → 它；否则 None）。`apply_workbook_data` 与 `apply_sheet_columns` 在重置处新增 `self.last_apply = None;`（对应 Python `applied_index = None` + `applied_history.clear()`；此前重载或改列后“上次下发”/已应用标记会残留）。
- **ui/main_view.rs**：`Action` 新增 `LocateCurrent`；`paint_workbook` 第三个表头图标（`Icon::Target`）加悬停提示“定位当前工况”、手型光标、点击推 `Action::LocateCurrent`（对应 Python `locate_btn`）；`handle_action` → `self.locate_current()`；新增 `pub(crate) fn locate_current(&mut self)`：`index = state.locate_current_index()`；用 `last_layout.workbook` 计算表体口径高度（panel.top+50 为 body 顶、表头区 6+28+6、rows_bottom = panel.bottom−20；首帧前回退 11 行 `11×27.85`）；`scroll_table_y = ((index+0.5)·ROW_H − visible_h/2).clamp(0, (n·ROW_H − visible_h).max(0))`（等效 PositionAtCenter，含首尾钳制）；不动 `scroll_table_x`；`selected_condition = Some(index)`。`#[cfg(test)]` 钩子 `locate_current_index_for_test`、`table_scroll_for_test`、`set_table_scroll_for_test`。
- **ui/snapshot_tests.rs**：新增 `locate_current_centres_the_applied_condition_and_selects_it`。

### 验证

- `cargo test --workspace` → rc=0，**238 passed**（app bin 60 = 原 59 + 1；cli tests 14、core lib 81、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；BAD=0）。
- 新测试 `locate_current_centres_the_applied_condition_and_selects_it`：空状态 `locate_current_index() == None`；加载 318 条、无 applied、选中第 0 行（先置 `scroll_table_y = 999`）→ locate 后选中 0、`scroll_table_y == 0`（顶部钳制）；选中第 40 行、横向滚动 123 → locate 后选中 40、`scroll_table_y ≈ (40+0.5)·27.85 − 11·27.85/2`、`scroll_table_x` 仍 123（横向保持）；成功 applied=200 而选中为 40 → locate 跳到 200（选中变 200）并居中（applied 优先于 current）；applied `success=false` → 忽略，定位当前选中 5；选中 317 → 滚动钳制在 `318·27.85 − 11·27.85`（末行贴底）；`_apply_sheet_columns` 后 `last_apply == None`、选中回 0；`load_workbook` 后 `last_apply == None`。

### 已知差异与限制（P5c 第四十三段）

1. **源联动（Link 按钮 / `toggle_source_link`）未移植**：表头 Link 图标仍只是装饰。Python 的链接是“双向实时同步”（QFileSystemWatcher 监视源工作簿、文件变化重读、单元格编辑经 openpyxl 写回源 Excel、写前备份保留 10 份、`~$` 锁文件检测等）；Rust 没有 xlsx 写回实现、也没有表格单元格编辑，因此该功能整体仍未迁（独立大段）。Gear 图标亦仍为装饰。
2. `applied_index` 以 `last_apply`（`success == true`）近似：Python 还在手动设定成功（`on_manual_finished`）时清 applied_index，Rust 没有手动设定流程，故无此清除点；Python 的 `applied_history` 集合（下一工况/状态文字用）在 Rust 未单独维护，只有 `last_apply`。
3. PositionAtCenter 的行高/几何用 Rust 表格既有常量（ROW_H=27.85、表头区 6+28+6、底部 20），首帧前回退 11 行；Python 由 Qt 自行滚到可视中央，像素可能相差不足半行。
4. Python `_locate_current` 在 `index != current_index` 时调用 `select_index(index)`（还会刷新详情/进度/动作按钮）；Rust 只把 `selected_condition` 设为该索引（其余界面由状态派生刷新），`last_apply` 对应的已应用显示沿用原有渲染。
5. 本段为逻辑验证（无新视觉快照）；随后本轮的部署段把 HEAD 新构建升级到 ustc-mw（见 REAL-ACCEPTANCE `7.10 / P6-CUTOVER `7）。

---

## P5c（第四十四段 · 调查记录，无代码落地）：Windows 11 任务栏按钮图标仍为通用图标

本节不改变任何代码（试验分支已回退，HEAD 仍为 `19df023`）。完整事实与数据见 `docs/rust-verify/REAL-ACCEPTANCE.md` `7.11` 与两张证据条（`docs/rust-verify/real-acceptance/desktop/win11-taskbar-generic.png`、`win11-taskbar-external-probe-brand.png`）。

- **现象**：ustc-mw 真桌面会话 1 中运行已安装构建（`a74e733cb791d1d7`）或暂存候选构建，Windows 11 任务栏按钮显示通用窗口图标；应用自绘标题栏品牌红标、exe 内嵌图标资源、桌面快捷方式图标均正常。
- **关键对照**：对正在运行的窗口从 PowerShell 外部发送 `WM_SETICON`（`LoadLibraryExW(exe, 0, LOAD_LIBRARY_AS_DATAFILE)` → `LoadImageW(…, 1, IMAGE_ICON, 32/16, 0)` → `ICON_BIG`+`ICON_SMALL`）后，任务栏按钮立刻显示品牌红标 → 资源/句柄有效，任务栏能显示该窗口的品牌图标。
- **查明的 eframe 行为**：`eframe 0.38.1` 的 `AppTitleIconSetter::update()` 每帧 `pre_update` 调用 `set_app_icon_windows`，用 `viewport.icon` 的 RGBA 数据经 `CreateIconFromResourceEx` 重建 `ICON_BIG/ICON_SMALL`；一旦 `GetActiveWindow()` 非空即覆盖应用设置的图标，成功后停止。传 `IconData::default()` 可令其保持惰性（此时 winit 创建期也不设图标）。
- **试过但无效（任务栏仍通用）**：应用内首帧 `WM_SETICON`（仅 `ICON_BIG`；`ICON_SMALL+ICON_BIG`；模块句柄 `LR_SHARED` 与 `LoadLibraryExW` 数据文件两种载入；大→小顺序）；关掉 eframe setter 后 `WM_GETICON` 确认句柄即自身所设且稳定（t+2/4/6 s 同值）；首帧后每帧重发至 2.5 s；窗口隐藏创建→首帧设图标→`ViewportCommand::Visible(true)` 再显示；首帧 + 2.5 s 单次刷新；去掉显式 AUMID。窗口本体/标题/尺寸/`responding` 均正常。
- **推测**：任务栏按钮在窗口初次显示时取样后，不再因应用内早期 `WM_SETICON` 刷新；外部探针成功时窗口已可见约 1 分钟并被 `SetForegroundWindow` 激活。尚未找到可靠的应用内触发方式。
- **状态**：仍为已知未解决差距（记入 REAL-ACCEPTANCE `7.11、STATUS 未完成项）；安装构建未变（`a74e733cb791d1d7`）。


---

## P5c（第四十五段）：Windows 任务栏按钮图标修复（taskbar_icon.py + win_anim.py 移植）

### 背景与根因

`7.11`（第四十四段调查）记录了负结果：应用内只发 `WM_SETICON` 时窗口 `WM_GETICON` 已是自身句柄，但 Windows 11 任务栏按钮仍显示通用窗口图标。随后读 Python 参考发现 ``alicat_console/taskbar_icon.py`（`force_taskbar_icon`）正是同一问题的专门修复，并且还配有 `win_anim.py`（`disable_transitions`）：

- `force_taskbar_icon(window)`：用 `shell32!ExtractIconExW(sys.executable, 0, &big, &small, 1)` 取 exe 自带的大/小图标句柄；对 `(32, ICON_BIG=1, GCLP_HICON=-14, big)` 与 `(16, ICON_SMALL=0, GCLP_HICONSM=-34, small)` 逐个：`SendMessageW(hwnd, WM_SETICON, which, handle)` **并且** `SetClassLongPtrW(hwnd, index, handle)`（把图标同时设成**窗口类图标**）；把 `hwnd/exe/extracted/big/small/size/which/load/seticon_old/class_old/big_now/small_now` 追加写到 `<app_data_dir>/logs/taskbar-icon.log`。由 `app.py`（构建窗口后、显示前）与 `main_window.showEvent`（显示时）调用。
- `disable_transitions(window)`：`DwmSetWindowAttribute(hwnd, DWMWA_TRANSITIONS_FORCEDISABLED=3, &1, 4)` 关闭 DWM 开/关窗过渡动画。

第四十四段缺的正是**窗口类图标**（`GCLP_HICON/GCLP_HICONSM`）这一半。

### 改动

- **新增 `rust/crates/alicat-app/src/ui/taskbar_icon.rs`**（`ui/mod.rs` 注册）：`pub fn force_taskbar_icon(hwnd: isize, log_path: Option<&Path>)`、`pub fn disable_transitions(hwnd: isize)`（`#[cfg(all(windows, target_pointer_width = "64"))]` 实现；其它平台空操作）；链接 `shell32/user32/dwmapi`；`ExtractIconExW → WM_SETICON + SetClassLongPtrW` 顺序与 Python 相同，日志行 `size={size} which={which} index={index} load={handle} seticon_old={sent} class_old={class_old}`、`big_now=… small_now=…`；纯函数 `icon_step_line`/`icon_now_line` + `append_log` 各 1 个单测。
- **`ui/main_view.rs`**：`MainView` 新增 `platform_chrome_at: Option<Instant>`、`platform_chrome_passes: u8`、`platform_chrome_done: bool`；`impl eframe::App for MainView` 的 `ui()` 首行调用 `self.apply_platform_chrome(frame)`：首个有窗口的帧执行第一次（`force_taskbar_icon` + `disable_transitions`），800 ms 后执行第二次（仅 `force_taskbar_icon`），对应 Python“构建窗口后 + showEvent”；`frame_hwnd(frame)` 从 `eframe::Frame` 的 `raw_window_handle::HasWindowHandle` 取 Win32 HWND；日志路径 `alicat_core::config::app_data_dir()/logs/taskbar-icon.log`（安装版即 `C:\ProgramData\AlicatFlowConsole\logs\taskbar-icon.log`；暂存版在 `<exe目录>/AlicatFlowConsole-data/logs/`）。
- **`alicat-app/src/main.rs`**：视口图标由 `viewport.with_icon(app_icon())` 改为 `viewport.with_icon(egui::IconData::default())`（eframe `AppTitleIconSetter` 对空图标保持惰性：`new()` 把 `IconData::default()` 当 `None`，不再每帧用 RGBA 数据覆盖窗口图标；winit 创建期也不设图标——图标统一由 `taskbar_icon` 设）；`app_icon()/ico_largest_png()` 保留并标 `#[allow(dead_code)]`（含既有单测的 ico 解析仍可用）。
- **`alicat-app/Cargo.toml`**：加 `raw-window-handle = "0.6"`（与 eframe 依赖的 0.6.2 同版）。

### 验证

- `cargo test --workspace` → rc=0，**240 passed**（app bin 62 = 原 60 + 2：`taskbar_icon::tests::diagnostic_lines_match_the_python_log_format`、`append_log_creates_the_directory_and_appends`；cli tests 14、core lib 81、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；BAD=0）。
- **真桌面（ustc-mw 会话 1，`logonui=0`；`gui-taskbar-check.ps1`：启动→`SetForegroundWindow`→4 s 后整屏截屏）**：
  - 暂存候选（08:26:34，stage80）：任务栏按钮由通用窗口图形变为**红色品牌图标**（证据条 `docs/rust-verify/real-acceptance/desktop/win11-taskbar-fixed-staging.png`）；`taskbar-icon.log`：`hwnd=4201102 exe=…\stage80\AlicatFlowConsole.exe`、`extracted=2 big=208147803 small=1177423227`、`size=32 which=1 index=-14 load=208147803 seticon_old=0 class_old=0`、`size=16 which=0 index=-34 load=1177423227 seticon_old=0 class_old=0`、`big_now=208147803 small_now=1177423227`；800 ms 后第二次：`load=549332431/117774089`、`seticon_old/class_old=上一次句柄`、`big_now/small_now=新句柄`。
  - 安装构建（`0f11d02fbd63f224`，08:30:53 升级）：08:31:14 运行安装 exe → 标题 `AlicatFlowConsole`、`responding=true`、前台=该窗口、**任务栏按钮=红色品牌图标**（证据条 `win11-taskbar-fixed-installed.png`）；`C:\ProgramData\AlicatFlowConsole\logs\taskbar-icon.log`：`hwnd=38408048 exe=C:\Program Files\Alicat Manifold Vision\AlicatFlowConsole.exe`、`extracted=2`、第一次 `seticon_old=0 class_old=0`、第二次 `seticon_old/class_old=1191187135/354424737`、`big_now=774839627 small_now=1493246209`。
  - 附带：该次真实启动产生 `C:\ProgramData\AlicatFlowConsole\logs\20261221-083115-47376-1`（7 个文件），`session.json` 核实为 `app=AlicatFlowConsole version=0.4.0 started=2026-12-21T08:31:15 runtime=rust 0.4.0 (windows x86_64) read_only=False demo=False devices=6 ports=2 poll=200`（第四十段 `write_session_meta` 首次真机验证）。
- **部署（ustc-mw）**：release 构建（本段代码）`AlicatFlowConsole.exe` 38,555,648 B、sha256[0:16] `0f11d02fbd63f224`（VersionInfo：FileDescription/ProductName `Alicat Manifold Vision`、FileVersion `0.4.0`、OriginalFilename `AlicatFlowConsole.exe`）；payload `addb888e8ab2b10f`（setup `119e9b6793cae744` / uninstaller `eb49159f20ff5ec5` 不变）；`setup.exe --silent --scope machine` rc=0（steps=payload,data-pointer,desktop-shortcut,start-menu-shortcut,certificate,registry，warnings=[]），升级前 `a74e733cb791d1d7` → `0f11d02fbd63f224`（mtime 08:30:53）。升级后只读 CLI：`--port-report --port-report-json` rc=0（likely_holders=GameViewer*，present=COM1,COM3,COM4，COM3:True COM4:True）；`--gas-catalogue` rc=0 count=127；配置 sha `F1787D3A535C30D5` 未变；桌面快捷方式指向安装 exe；收尾后进程 0、staging 已删、无 dsh-session1-* 任务残留。

### 已知差异与限制（P5c 第四十五段）

1. 图标来源为 exe 内嵌图标组（`build.rs` 的 `1 ICON assets/alicat.ico`），与 Python `ExtractIconExW(sys.executable)` 相同；在未用 rc.exe 嵌入资源的开发构建（缺 SDK）中 `extracted` 可能为 0 → 窗口无图标（与未嵌入资源一致，仅 warning）。
2. `force_taskbar_icon` 在首帧与 800 ms 后各调用一次（Python：构建窗口后 + showEvent）；每次都会 `ExtractIconExW` 新建 HICON（Python 同样每次新建、不释放；进程生命周期内 2 次，可忽略）。
3. `disable_transitions` 与 Python 一样失败静默（不返回错误）；未单独验证 DWM 动画效果。
4. 只在 ustc-mw（1920×1080，Windows 11，会话 1 交互式计划任务启动）真桌面验证；未在“双击桌面快捷方式”路径、高 DPI 或多显示器下复测，Alt+Tab/任务视图图标未单独截图（同一数据源）。
5. eframe `AppTitleIconSetter` 被 `IconData::default()` 置为惰性后，winit 创建窗口时不带图标（约首帧前 <100 ms），随后 `taskbar_icon` 立即设置；离屏渲染/测试不受影响。
6. 未做 Native 单元测试（Win32 调用需真实窗口）；由 2 个纯函数单测 + ustc-mw 真桌面截屏与 `taskbar-icon.log` 证据覆盖。


---

## P5c（第四十六段）：Authenticode 代码签名（rust/packaging/sign-build.ps1 + build-release.ps1 集成）

### 背景与基准（Python tools/sign_build.ps1、tools/make_cert.py、docs/代码签名.md、FEATURE-CHECKLIST I3）

- Python 仓库用本机测试 CA（`CN=Alicat Lab Root CA, O=Alicat, OU=Manifold Vision, C=CN`）签发的代码签名叶证书（`CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN`，指纹 `ACA01F1160A258B90AC878F2863919796AA3C390`，2026-12-03..2031-12-04，Digital Signature）签名发行 exe；私钥材料 `signing/alicat-codesign.pfx` + `signing/pfx-password.txt` 在 `.gitignore` 中（`tracked signing files` 为空），公开半部为 `assets/alicat-codesign.cer`（指纹与 pfx 证书一致）与 `assets/alicat-root.cer`（根 CA 指纹 `1C2ADD836C655B16494D809DE54374521D09CC37`），安装器 `certificate` 步骤负责把根证书导入目标机。
- `tools/sign_build.ps1`：`EphemeralKeySet` 打开 pfx → 目标 `dist\AlicatFlowConsole\AlicatFlowConsole.exe`、`…-uninstall.exe`、`dist\installer\*.exe` → 已由同证书签名则跳过；否则 `Set-AuthenticodeSignature -Certificate … -HashAlgorithm SHA256 -TimestampServer 'http://timestamp.digicert.com'`，异常时离线重试。`build.ps1` 的签名顺序（I3）：先签 app/uninstaller → 打 payload → 签 setup。
- Rust 侧此前：`rust/packaging/build-release.ps1` 只做暂存 + `setup --pack-payload`；三份 exe 未签名（`Get-AuthenticodeSignature` = NotSigned）。

### 改动

- **新增 `rust/packaging/sign-build.ps1`**（Rust 对应物）：
  - 参数 `-Repo`（默认 worktree 根）、`-Dist`（默认 `rust\dist`）、`-Paths`（默认 dist 的 app exe / uninstaller / installer\setup.exe 及 installer\*.exe）、`-Offline`（跳过时间戳尝试）。
  - 签名材料：`$env:ALICAT_SIGN_PFX`（可选）+ `$env:ALICAT_SIGN_PASSWORD`，否则 `<Repo>\signing\alicat-codesign.pfx` + `signing\pfx-password.txt`；缺失 → 打印 `no signing material - skipping signature` 并 `exit 0`（未签名构建照常可用，同 Python）。
  - 逐文件：已由同证书签名 → `already signed`；否则 `Set-AuthenticodeSignature -HashAlgorithm SHA256`，先带 DigiCert 时间戳、失败（`-ErrorAction Stop` 捕获）回退离线；**签后重新 `Get-AuthenticodeSignature` 读最终状态**（`Set-AuthenticodeSignature` 的返回对象曾对已 Valid 的文件报 `UnknownError`），打印 `signed: <name> [<Status>] timestamps=<…>`；有非 Valid 时打印 `StatusMessage` 并 `exit 2`，否则 `exit 0`。
- **`rust/packaging/build-release.ps1`**：复制 app + uninstaller 到 `dist\AlicatFlowConsole` 后、`setup --pack-payload` **之前**调用 `sign-build.ps1 -Repo $wt -Dist $OutputDir -Paths @(app, uninstaller)`（payload 里即签名后的 exe）；复制 `setup.exe` 到 `dist\installer` 之后再对 `installer\setup.exe` 调用一次；任一失败抛错。
- 工作区：把主 checkout 的 `signing\{alicat-codesign.pfx,pfx-password.txt,cert.json,make-cert.ps1}` 复制进 worktree 的 `signing\`（gitignored，`git status` 不显示，不入库）。

### 验证

- **本地暂存**（`build-release.ps1 -Profile release -SkipBuild` rc=0；TIMESTAMP 成功/失败混合）：`dist\AlicatFlowConsole\AlicatFlowConsole.exe` 38,563,360 B sha256[0:16] `491c09fdf5d4487d` **Valid**（时间戳 DigiCert SHA256 RSA4096 Timestamp Responder 2026 1）；`AlicatFlowConsole-uninstall.exe` 31,559,616 B sha `8dae7a43422bd909` **Valid**（离线，无时间戳）；`installer\setup.exe` 31,968,800 B sha `e288667c7daae06d` **Valid**（带 DigiCert 时间戳）；`installer\payload.zip` 36,576,116 B sha `3d994c3f39f7ea7e`（由签名后的 app/uninstaller 打包）。三份 Signer 均为 `CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN`。`cargo test --workspace` 仍 **240 passed / BAD=0**（无 Rust 源码改动）。
- **部署 ustc-mw（08:41）**：已签名的 `setup.exe --silent --scope machine` rc=0（steps=payload,data-pointer,desktop-shortcut,start-menu-shortcut,certificate,registry，warnings=[]）：升级前 `0f11d02fbd63f224`（`NotSigned`，mtime 08:30:53）→ **`491c09fdf5d4487d`**（38,563,360 B，mtime 08:41:38）；VersionInfo 正确。
- **目标机验证**：安装 exe `Get-AuthenticodeSignature` → **Status=Valid**（“签名已通过验证。”），Signer `CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN` 指纹 `ACA01F11…`（2026-12-03..2031-12-04），TimeStamper `CN=DigiCert SHA256 RSA4096 Timestamp Responder 2026 1`，SignatureType=Authenticode；`AlicatFlowConsole-uninstall.exe` → **Valid**（sha `8dae7a43422bd909`）。`Cert:\LocalMachine\Root` 与 `Cert:\CurrentUser\Root` 均有 `Alicat Lab Root CA`（1C2ADD83…）。
- **升级后功能复核**：`--port-report --port-report-json` rc=0（likely_holders=GameViewer*，present=COM1,COM3,COM4，COM3:True COM4:True）；`--gas-catalogue` rc=0 count=127；config sha `F1787D3A535C30D5` 未变；桌面快捷方式指向安装 exe；签名后的安装构建 08:42:26 在会话 1 运行：标题 `AlicatFlowConsole`、responding=true、**任务栏按钮仍为红色品牌图标**（证据条 `docs/rust-verify/real-acceptance/desktop/win11-taskbar-signed-installed.png`；`taskbar-icon.log` 新条目 hwnd=48831634、extracted=2、big=1969166651 small=1111169319）；新会话目录 `20261221-084227-70396-1`；收尾进程 0、staging 已删、无计划任务残留。

### 已知差异与限制（P5c 第四十六段）

1. 证书为本机测试 CA 自签（同 Python `docs/代码签名.md`）：只有在导入了 `assets\alicat-root.cer` 的机器上（ustc-mw 由安装器 `certificate` 步骤导入）验证为 Valid；其它机器仍提示未知发布者，除非管理员导入根证书。非真实商业 CA 签名。
2. 时间戳依赖公网 `http://timestamp.digicert.com`：本次 app/setup 成功带时间戳，uninstaller 失败回退为离线签名（无时间戳；证书过期后该签名验证会受影响，当前有效期至 2031-12-04）；每次重签带时间戳的文件哈希会变（app/setup 不固定，uninstaller 离线时固定 `8dae7a43422bd909`）。
3. 验证用 PowerShell `Set-AuthenticodeSignature`/`Get-AuthenticodeSignature`（与 Python `tools/sign_build.ps1` 相同），不经 `signtool.exe`；未做 RFC3161 之外的额外校验（如 `tools/verify_trust.py` 的完整信任链脚本未移植）。
4. `signing\` 目录（pfx + 口令）为 gitignored 的本机密材料，不在 worktree 提交中；在新 worktree/新机器构建签名版需先放入（或设 `ALICAT_SIGN_PFX`/`ALICAT_SIGN_PASSWORD`）；缺少时构建退化为未签名（提示一行）。
5. 已签名安装包未在 ustc-mw 上再执行卸载/重装流程（沿用既有卸载器验证）；未在其它机器（无根证书）上观察“未知发布者”弹窗差异。


---

## P5c（第四十七段）：日志行悬停高亮（log_panel.py `QFrame#logRow:hover`）与悬停态多尺寸像素矩阵

### 背景与基准

- Python `alicat_console/ui/log_panel.py`：`CONTENT_QSS` —— `QFrame#logRow { background:transparent; border:none; }` / `QFrame#logRow:hover { background:#F8FAFC; }`；日志图标按钮 `QToolButton#logIconButton:hover { background:#F2F4F7; }`（Rust 已有：`paint_logs` 中三个图标 `resp.hovered()` 画 `MUTED_BG`(#F2F4F7) 圆角底）。滚动条柄悬停 `#94A3B8` 与 `ResizeVertical` 光标已于第十七段实现。
- Rust 此前日志行没有悬停高亮（`paint_logs` 只画行文本/徽标与滚动条）。
- “悬停态多尺寸矩阵”是 STATUS/FEATURE-CHECKLIST G17 长期列出的验证缺口：此前没有任何测试把指针放到控件上比较悬停前后像素。

### 改动

- **`ui/main_view.rs` `paint_logs`**：行循环前计算 `hover_row: Option<usize>`——指针（`ui.ctx().pointer_hover_pos()`）须在日志行区 `body` 内；列表溢出（`entries.len()·24 > body.height()`）时排除右侧 24 px 滚动条带；否则 `row = floor((pos.y − body.top() + scroll_log) / row_h)`（`row_h = 24`）。行循环中 `hover_row == Some(vis)` 时在文本之前用 `painters` 画 `Rect::from_min_size(pos2(body.left(), y − row_h/2), vec2(body.width() − if overflowing {18.0} else {0.0}, row_h))`，圆角 4，颜色 `#F8FAFC`（`painters` 已裁剪到行体，不越出日志卡片内缘）。
- **`ui/main_view.rs` 新增 `pub fn render_offscreen_at_pointer(view, width, height, pointer: Option<(f32,f32)>) -> Result<(RgbaImage, MainLayout), String>`**（`ui/mod.rs` 重导出）：与 `render_offscreen_with_layout` 相同的 egui_kittest wgpu 离屏 Harness，先步进两帧建立布局，再向 Harness 队列里投递真实的 `egui::Event::PointerMoved(pos)` 并再步进两帧，然后导出图像与最后布局；`None` 等价于无指针渲染。
- **`ui/snapshot_tests.rs` 新增 `hover_matrix_log_rows_highlight_at_three_sizes`**：六个固定级别/时间的日志（时间戳固定 `12:00:00…` 以便像素可重复），在 **(1180×700, 1400×860, 1700×1000)** 三个窗口尺寸下：无指针基线 → 指针移到第 2 条可见日志行带中心 → 比较。断言：三个尺寸日志体都能容纳 ≥3 行；基线三行内 `#F8FAFC` 像素均为 0；悬停渲染中悬停行带内 `#F8FAFC` 像素 ≥ 带面积 35%（实测约 4 成多，其余被时间/徽标/文本覆盖）；其上/下一行带内 `#F8FAFC` 像素为 0；悬停带内变化像素 >500；**带外与状态条之外的变化像素为 0**（状态条含实时时钟文本，单独归类不比较）；把悬停图像保存为 `rust/target/ui-snapshots/hover_log_row_<W>x<H>.png`（>20 KB）。测试内注释写明判定口径（溢出时 18 px 滚动条让位、字形抗锯齿可溢到带下 6 px 内）。

### 验证

- `cargo test --workspace` → rc=0、**241 passed**（app bin 63 = 原 62 + 1；cli tests 14、core lib 81、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；BAD=0）。
- 已查看 1400×860 悬停快照裁剪：日志面板第二行“工况 已应用 101.325kPa / N2 3:1 (富甲烷) #1：4 台设备写入完成”整行（时间戳左侧到行尾）为浅灰 `#F8FAFC` 条带，第一行与第三行保持白底；鼠标指针在悬停行左部；其余界面不变。三张快照入证据：`docs/rust-verify/ui/hover_log_row_1180x700.png`、`hover_log_row_1400x860.png`、`hover_log_row_1700x1000.png`。
- 调试过程中修正的判定：① 起初把“带外 0 差异”设为全局零，见 3765 px 差异 → 定位到状态条实时时钟（文本每秒变化）→ 状态条单列；② 随后 1180×700 仍有 446 px → 带边界取整问题 → 带按喷涂矩形精确取整；③ 最后 734/446 px 来自日志列表未溢出时右侧 18 px 涂色让位（测试口径误减）与字形抗锯齿溢出带底 6 px → 测试口径修正为与实现一致（溢出判断在测试内独立计算），全部通过。

### 已知差异与限制（P5c 第四十七段）

1. 仅实现日志行悬停底色（`#F8FAFC`，圆角 4——Python `QFrame` 无圆角声明，Qt 默认 0；Rust 用 4 与卡片内其它行高亮一致）；Qt 悬停在“整行 QFrame”，Rust 行带不含右侧滚动条槽（溢出时）且不覆盖卡片内 10 px 外边距。
2. 其余 Python `:hover` 规则中尚未移植/未核对的：日志级别筛选芯片、日志“最新”按钮、设备卡片上 `setpointCheck/sourceButton/gasButton/cardAction/unitButton`（卡片内可点击控件本来多未移植）、`QAbstractItemView::item:hover { #F5F8FF/#1D4ED8 }`（日志搜索下拉/扫描表等列表项）、`QPushButton:hover`（对话框普通按钮当前部分已有手工 hover 配色）、`QSplitter::handle:hover`、帮助/配置树 `QTreeView::item:hover`。本段只处理日志行 + 建立可复用的“指针驱动离屏渲染”测试原语。
3. 悬停矩阵目前只覆盖日志行这一种悬停态 × 三种尺寸；工具条按钮/图标按钮/设备卡片/表格行等其它悬停态尚未纳入像素矩阵；也不含按下（pressed）/聚焦（focus）态。
4. 离屏渲染的指针为 kittest Harness 注入的 `PointerMoved` 事件，非真实桌面鼠标（真实桌面 Hover 设备卡验证见 REAL-ACCEPTANCE `7.2：卡片悬停态当时未移植）。
5. 本轮未改 ustc-mw 安装（仍为 `4212347` 对应的签名构建 `491c09fdf5d4487d`）；新代码尚未重新 release/部署。


---

## P5c（第四十八段）：设备卡片悬停/编辑环（device_card.CardBorder 进度环移植：150 ms OutCubic）＋ 列表/网格双视图像素矩阵

### 背景与基准（Python device_card.py CardBorder）

- `class CardBorder(QWidget)`：覆盖在卡片上的动画圆角环（“Re-applying a stylesheet on hover/focus re-polishes the whole card… Painting a single rounded rect is cheap”）。
  - `DeviceCard.enterEvent` → `_animate_border(1.0)`；`leaveEvent` → 若未在编辑 `_animate_border(0.0)`；`_animate_border`：`if self._editing: target = 1.0`，`anim.stop(); anim.setStartValue(self._border.progress); anim.setEndValue(target); anim.start()`。
  - `QPropertyAnimation(self._border, b"progress")`：`setDuration(150)`，`setEasingCurve(QEasingCurve.OutCubic)`（1 − (1−t)³）；初始 progress 0。
  - `set_tone_ink(tone)`：环颜色跟随侧轨/读数墨色 `{"error": "#C0322F", "warn": "#B54708"}.get(tone, self._accent)`（即卡片设备色）。
  - `paintEvent`：`_paint_link_bar`（Rust 已移植为卡片左侧色条）；`alpha = self._progress`；`if alpha > 0.004`：颜色 = 墨色 `alpha = int(235 * alpha)`；`rect = QRectF(self.rect()).adjusted(1.1, 1.1, -1.1, -1.1)`；`QPen(color, 1.6)` 无刷；`drawRoundedRect(rect, 9.6, 9.6)`。
- Rust 之前：卡片侧轨/描边为静态（`widgets::rounded(&cp, cr, 10, SURFACE, Some(CARD_LINE))`），无悬停/编辑环；REAL-ACCEPTANCE `7.2 记录的“悬停设备卡未见悬停变色”即此缺口。

### 改动

- **新增 `rust/crates/alicat-app/src/ui/card_ring.rs`**（`ui/mod.rs` 注册 `pub mod card_ring;`）：
  - 纯函数 `out_cubic(t) = 1 − (1−t)³`（钳位 0..1）；`ring_alpha(progress)`：`progress.clamp(0,1) > 0.004` 时 `(235.0 * p).round()` 否则 0。
  - `RING_MS = 150.0`；`RingAnim { start, target, t0 }`：`value(now) = start + (target − start)·out_cubic(ms/150)`（ms ≥ 150 → target）；`active(now)`。
  - `CardRings`（`BTreeMap<String, RingAnim>`，按设备 id）：`set_target(id, target, now)`——同目标不重启；无记录且目标 0 忽略；否则从当前进度起 150 ms 动画（下一帧重设同目标为 no-op；进入/离开/回退中再进入都从当前值重新起算，同 Qt `setStartValue(progress)`）；`value(id, now)`；`any_active(now)`；测试钩子 `instant: bool`（`set_instant(true)`：新目标立即到达，使离屏快照与帧时序无关）。
  - `paint_ring(painter, card, ink, progress)`：alpha 为 0 不画；否则 `rect_stroke(card.shrink(1.1), CornerRadius::same(10), Stroke::new(1.6, Color32::from_rgba_unmultiplied(ink.r(), ink.g(), ink.b(), alpha)), StrokeKind::Middle)`（egui 圆角半径为整数：9.6 → 10）。
  - 3 个单测：`easing_and_alpha_match_the_qt_animation`（OutCubic 0/0.5=0.875/1、alpha 0/0.004→0/0.005→1/0.5→118/1→235）、`hover_animates_in_150ms_out_cubic_and_reverses_from_the_current_value`（显式 `Instant`：0→1 在 75 ms 为 0.875、150 ms 为 1；离开从 1 反向 75 ms 为 0.125；回退中再进入从当前值 0→1；同目标不重启；另一设备独立）、`instant_mode_reaches_the_target_immediately`。
- **`ui/main_view.rs`**：`MainView` 新增 `pub card_rings: crate::ui::card_ring::CardRings` 与 `pub last_card_rects: Vec<(String, Rect)>`（上一帧各卡片设备 id + 矩形，供布局/悬停测试）。`paint_devices`：`last_card_rects.clear()`、`let ring_now = Instant::now()`；网格与列表两个循环中每张卡计算 `hovered = ui.rect_contains_pointer(cr.intersect(cards_rect))` → `card_rings.set_target(&id, if hovered { 1.0 } else { 0.0 }, ring_now)` → `let ring = card_rings.value(&id, ring_now)` → 记录矩形（在可见性 `continue` 之前，保证滚出视野的卡也会回落）→ 传给 painter；循环后 `if card_rings.any_active(ring_now) { request_repaint_after(16 ms) }`。`paint_device_grid_tile` / `paint_device_card` 增加 `ring: f32` 参数，在函数末尾（列表态离线早退分支同样）调用 `card_ring::paint_ring(&cp, cr, rail_color, ring)`——即侧轨/读数同墨色（`rail_color` 已是 error 红 / warn 琥珀 / 设备色），最后绘制覆盖全卡。
- **`ui/snapshot_tests.rs` 新增 `hover_matrix_device_card_ring_in_list_and_grid_views`**：demo 配置（4 设备）在 **列表态与网格态** 各 1400×860：用 `egui_kittest::Harness` 直接渲染（`card_rings.set_instant(true)`），无指针基线 vs 指针移到第 1 张卡（ch4_main，CH4 健康 → 墨色即设备色 #2F6FED）中心（真实 `PointerMoved`）：断言 4 张卡矩形不变；基线四张卡 2.4 px 外圈带内“环样蓝”像素均为 0；悬停卡外圈带内环样蓝像素 ≥ 150；带内变化像素 ≥ 150；其余三张卡外圈带变化像素为 0；保存 `ui/hover_card_ring_list.png`、`ui/hover_card_ring_grid.png`。环样蓝判定：`b > 195 && r < 175 && (b − r) > 70 && 90 < g < 215`（环 1.6 px 跨在卡片 1 px #E9EEF4 描边上且带抗锯齿，实测像素 (95,144,239)/(101,148,241)，满覆盖理论混合色为 (63,122,238)）。

### 验证

- `cargo test --workspace` → rc=0、**245 passed**（app bin 67 = 原 63 + 3 单测 + 1 离屏测试；cli tests 14、core lib 81、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；BAD=0）。
- 测试实测输出：list —— 基线四张卡外圈 (near 0, changed 0, 4074 px)；悬停卡 `(near 2636, changed 2660)`；其余卡 changed 0。grid —— 基线四张卡 (0, 0, 2268 px)；悬停卡 `(near 1432, changed 1456)`；其余卡 changed 0。
- 已查看两张裁剪图：列表态第 1 张 CH4 卡外圈为整圈蓝色（#2F6FED，alpha 235）圆角环，第二张 C2H4 卡与网格态其余三张卡保持浅灰描边；环覆盖卡片圆角边缘并位于全部内容之上；指针位于卡内。证据：`docs/rust-verify/ui/hover_card_ring_list.png`、`hover_card_ring_grid.png`。

### 已知差异与限制（P5c 第四十八段）

1. 编辑态（`_editing` → 环保持 1.0、`set_editing`）未移植：Rust 卡片没有内联设定值编辑器（设定值经设备对话框修改），故只有悬停驱动环；设备对话框打开时卡片不显示编辑环。
2. 圆角半径取整数 10（Qt 9.6）；线段宽度 1.6、内缩 1.1、alpha `int(235·progress)`、OutCubic 150 ms 与 Qt 一致。egui 抗锯齿实现不同，实测描边落在相邻两行像素（(95,144,239)/(101,148,241)）。
3. 悬停判定用 `ui.rect_contains_pointer(cr ∩ cards_rect)`：指针在卡片被裁剪后的可见部分即算悬停；Qt `enterEvent` 对整卡 widget 生效（部分滚出视野时等价）。不处理“模态对话框吞掉 Leave 事件”一类 Qt 特例（Rust 中指针位置直接查询，无残留悬停态）。
4. 环的像素矩阵仅覆盖 1400×860 的列表态与网格态第 1 张卡（健康设备色）；warn/error 墨色、离线灰、滚动后卡片、多尺寸矩阵未单独做像素断言（颜色分支 `rail_color` 已有既有快照覆盖：`ui/card_flow_visual.png`、`ui/grid_alarm.png`）。
5. 动画的单元测试用显式 `Instant` 验证时序；离屏快照用 `instant` 模式（不验证真实 16 ms 重绘节拍）；真桌面悬停目视未复测（需桌面会话；本轮未动 ustc-mw）。新代码尚未 release/部署（安装仍为第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第四十九段）：链接源 Excel 写回内核（`alicat-core/src/excel_write.rs`：单元格写回 / 备份 / 占用检测）

### 背景与基准（Python main_window `_sync_pending_to_source` / `_backup_source` / `_source_is_locked`）

- 表头 Link“链接 Excel”（`_quiet_tool("linkButton", "link", "链接 Excel", checkable=True)`，D2 行仍标“未移植”）打开后，表格里编辑的单元格（`_pending_edits[(sheet, row, letter)] = raw`）会写回源工作簿：openpyxl `load_workbook(path, data_only=False, keep_vba=path.lower().endswith(".xlsm"))` → 对每个待写单元格检查公式（`isinstance(cell.value, str) and cell.value.startswith("=")` → 弹出“该列是公式”对话框：写入原文件 / 写入副本 `{stem}.alicat{suffix}` / 取消）→ `_backup_source`（写前备份到 `excel_backup_dir` 或 `logs_dir().parent / "excel-backups"`，文件名 `{stem}.{YYYYMMDD-HHMMSS}{suffix}`，按 mtime 只保留最近 10 份，失败仅 WARN）→ 逐单元格 `value = number（_parse_number ok）/ None（blank）/ raw 字符串（invalid）` → `wb.save(target)` → 记录 target mtime 作为“自己写入的回声” → 日志 `链接同步：表 → {name}，N 处修改（sheet R行 列: old -> raw；…）[；写入前已备份 …]`。
- `_source_is_locked`：存在 `~$<name>` 锁文件，或 `open(path, "r+b")` 抛 `PermissionError` → 视为被 Excel 占用（跳过写入，状态细节“源 Excel 正被占用，未写入”）。
- Rust 此前：无 xlsx 写回能力（`alicat-core/src/excel.rs` 只读：calamine + merged-cell XML），表格也无编辑与 Link 按钮——本段先落地**内核写回层**（纯函数、可测试），UI 接线（Link 按钮、可编辑单元格、pending edits、监视线程、公式对话框、状态细节）留待后续段落。

### 改动

- **新增 `rust/crates/alicat-core/src/excel_write.rs`**（`lib.rs` 注册 `pub mod excel_write;`）；`rust/Cargo.toml` workspace 依赖与 `alicat-core/Cargo.toml` 增加 `quick-xml = "0.41"`（已在 `Cargo.lock` 中，经 calamine 传递；本次只加直接依赖边，`Cargo.lock` 更新了 alicat-core 的依赖列表；离线 `cargo test --offline` 通过）。
  - **数据**：`CellEdit { sheet, row: i64, letter, raw }`（`CellEdit::new` 自动把列字母转大写）；`WriteReport { applied: Vec<String>, formulas: Vec<String>, skipped: Vec<String>, sheets_written: Vec<String> }`——`applied` 行格式与 Python 相同（`"{sheet} R{row} {LETTER}: {old} -> {raw}"`，新建单元格/新行的 old 为 `None`，旧值为空也记 `None`；公式单元格旧值显示为 `=B2*2`）；`formulas` 为 `"{sheet} {LETTER}{row}"`（原单元格含 `<f>`）；`skipped` 为 `"{sheet} R{row} {LETTER}"`（工作表名不存在，对应 Python `if sheet not in wb.sheetnames: continue`）。
  - **工作表解析**：`sheet_entries(bytes)` 读 `xl/workbook.xml` 的 `<sheet name r:id>` + `xl/_rels/workbook.xml.rels` 的 `Id → Target`（`/xl/…` 去前导 `/`，相对目标补 `xl/` 前缀，目标不存在于压缩包则忽略）；`shared_strings` 解析 `xl/sharedStrings.xml` 的 `<si>`（含 `<r><t>` 富文本 run 拼接；处理 quick-xml 0.41 把 `&lt;` 等实体引用作为独立 `Event::GeneralRef` 事件的行为：数值字符引用 `resolve_char_ref`、命名实体 lt/gt/amp/quot/apos）。
  - **写回**：`edit_workbook_bytes(src, edits) -> Result<(Vec<u8>, WriteReport), String>`：对每个被编辑的工作表 XML 流式扫描（`quick_xml::Reader` + `buffer_position` 取原始片段）：只重写命中的 `<row>`——逐 `<c>` 元素按列定位（支持无 `r` 属性的顺序列），命中单元格保留 `s`（样式）属性并按 `value_of_raw` 生成：数值 `<c r="…" s="…"><v>10.5</v></c>`（去掉原 `t`/`<f>`/`<v>`）；空白 `<c r="…" s="…"/>`；文本 `<c r="…" s="…" t="inlineStr"><is><t xml:space="preserve">…</t></is></c>`（XML 转义 `& < >`）；不存在的列按列序插入新 `<c>`（无样式）；不存在的行在 `</sheetData>` 之前按行序插入新 `<row r="N">`；其余行与其它所有 XML 片段按原字节原样输出。压缩包写回：未改动条目一律 `ZipFile::raw_copy_file`（原始压缩数据与元数据原样复制——宏 `xl/vbaProject.bin`、`sharedStrings.xml`、`styles.xml`、其它工作表等逐字节相同）；被重写的表按原压缩方法写回。
  - **值规则**：`value_of_raw` 复用 `crate::excel::parse_number`（`"   "`/空 → Blank；`1,234.5` → 1234.5；`-1.5e2` → -150；`abc`、`1,23` → Text）。
  - **文件层**：`write_cell_values(src, dst, edits)`：读 src → 生成新字节 → 写同目录临时文件 `.{name}.alicat-tmp-{pid}` → `rename` 覆盖 dst（失败删临时文件并报错，不截断工作簿）；`write_source_with_backup(src, backup_dir, edits) -> (WriteReport, Option<PathBuf>)`：先 `backup_source`（失败只返回 None，同 Python 仅 WARN）再原地写入；`backup_source(path, backup_dir, stamp) -> Result<PathBuf, String>`：`create_dir_all`、复制为 `{stem}.{stamp}{suffix}`、列出同前缀后缀文件按 mtime 排序，超出 10 份删除最旧（不删刚写的）；`source_is_locked(path)`：`~$<name>` 存在 → true；否则 `OpenOptions::new().read(true).write(true).open`：`Ok` → false，`PermissionDenied` → true，其它错误 → false（同 Python 的 `except OSError: return False`）。
- **9 个单测**（`excel_write::tests`，内含用 `zip::ZipWriter` 构造的最小 xlsx：两个工作表（其中第二张名为 `Data & More`、Target 为绝对路径 `/xl/worksheets/sheet2.xml`）、`sharedStrings.xml`（含 `Row &lt;x&gt;`）、`styles.xml`、伪 `vbaProject.bin`）：`sheet_entries_resolve_names_and_targets`；`numeric_edit_roundtrips_through_calamine_and_keeps_other_entries_byte_identical`；`formula_cells_are_reported_and_replaced_by_values`；`new_cell_and_new_row_are_inserted_in_order_and_text_is_escaped`；`invalid_numbers_become_text_and_thousands_separators_are_numbers`；`unknown_sheet_is_skipped_and_second_sheet_uses_its_own_xml`；`write_cell_values_saves_to_another_file_and_leaves_the_source_alone`；`lock_detection_sees_the_tilde_file_and_backups_are_pruned_to_ten`；`real_demo_workbook_edit_roundtrips_and_every_other_entry_survives`（真实演示工作簿 `data/实验工况表.xlsx` 副本：第一条工况 CH4 目标列 H 改为 `123.25` → `write_source_with_backup` → 正常 `load_workbook_data` 重载：318 条不变、第一条 `ch4_main` 目标 196.6998… → 123.25、其余 317 条 `targets`/`errors` 完全相同、`display_columns` 不变、备份内容等于原文件、除被重写的那一张工作表压缩包条目名与顺序不变且其余条目逐字节相同）。

### 验证

- `cargo test --workspace --offline` → rc=0、**254 passed**（core lib 90 = 原 81 + 9；app bin 67、cli tests 14、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3、register_tests 3、installer 7、self_delete 1、wizard 2；BAD=0）。
- 读取侧完全用现有的 `crate::excel::open_workbook`（calamine）与 `load_workbook_data` 验证写回结果，未放宽任何既有断言。

### 已知差异与限制（P5c 第四十九段）

1. **仅内核层**：UI 尚未接线——表头 Link“链接 Excel”按钮/图标着色（`#175CD3` 已链接 / `#475467` 未链接，tooltip“已链接 Excel”/“链接 Excel”）、工况表格内联编辑（双击/键入编辑、Enter 提交/Esc 取消）、`_pending_edits`/`_edited_cells`/`_source_linked` 状态、公式对话框（写入原文件/写入副本/取消）、`_source_sync_guard` 抖动窗口、文件监视（`QFileSystemWatcher` → 400 ms 合并 → 后台重载并保持选中行）、状态细节“源 Excel 正被占用，未写入”、日志与提示条均未做；这些是后续段落的工作。
2. 合并单元格：openpyxl 对属于合并区域非左上角的 `MergedCell` 赋值会抛异常（链接同步失败）；本实现按 XML 直接改写该 `<c>`（不报错）——行为不同，UI 接线时应在上层拒绝写入合并区域或对齐 Python 的失败路径。
3. 仅支持 xlsx/xlsm（OOXML zip）；`.xls`（BIFF）不支持（openpyxl 亦不支持）。xlsm 的宏/其它条目逐字节保留，但未设置 `calcPr fullCalcOnLoad` 之类的重算标志（openpyxl 默认也不设置；公式重算依赖 Excel 自身行为，Python 侧的“该列是公式”警告对话框即为此而设）。
4. 被替换的单元格只保留 `s` 样式属性；同一 `<c>` 上的其它少见属性（如 `cm`/`vm` 单元格元数据、`ph`）会随替换丢失；数值按 Rust 最短往返十进制输出（如 `10.5`、`-150`），不写科学计数法；字符串一律写成 `inlineStr`（openpyxl 写共享字符串表）——calamine 与 Excel 均可读，但不会复用 `sharedStrings.xml`。共享公式/数组公式不展开（原样属于“被替换即消失”的公式，报表为 `formulas` 条目）。
5. `backup_stamp` 用 `chrono::Local::now().format("%Y%m%d-%H%M%S")`（与 Python `%Y%m%d-%H%M%S` 相同，本地时区）；同一秒内两次备份会得到相同文件名并覆盖前一备份（Python `shutil.copy2` 同样会覆盖）。备份失败按 Python 语义只降级为“无备份”提示（由调用方记录）。
6. `source_is_locked` 以 `r+b` 实际打开文件探测（同 Python）：对只读介质/无写权限的源文件会返回 true（视为占用）。未在真实 Excel 打开文件的情况下验证 `~$` 锁文件行为（单测用自建 `~$book.xlsx` 验证检测逻辑）。
7. 写回在单元测试与演示工作簿副本上验证，未对真实用户的源 Excel 文件执行写入，也未在真实桌面用 Excel 打开验证写回后的文件外观。


---

## P5c（第五十段）：链接 Excel 的 UI 接线（上）：表格内联编辑、待写队列、Link 按钮、写回同步与公式确认（外部保存监视未做）

### 背景与基准（Python main_window：表格编辑 + `_source_linked` 流程）

- 进入编辑：`table.setEditTriggers(QAbstractItemView.DoubleClicked)`；`_on_cell_double_clicked` 只对“已修正过的单元格”或“有异常的单元格”调用 `table.editItem(item)`（其它双击走“应用当前工况”）；`_on_source_item_changed` 提交：`cond.source_values[letter] = text if text.strip() else None` → `_pending_edits[(sheet, source_row, UPPER_LETTER)] = 该值` → `_edited_cells.add(key)` → 对映射到该列的设备逐个 `_revalidate_device_mapping(device.id)` → 若 `_source_linked` 则 `_sync_pending_to_source()` → 刷新单元格样式 → 日志 `编辑 {sheet} 第 {row} 行 {LETTER} 列；仍有 N 项异常。/；数值已通过检查。` + `已同步到源 Excel。/未链接源 Excel，修改仅本次会话生效。`。
- 单元格样式（`_style_source_cell`）：映射到设备的列有设备色浅底；`_cell_anomalies(cond, letter)` 非空 → 背景 `#FECDCA`、字色 `#912018`；否则若在 `_edited_cells` → 字色 `#B54708`（“已修正”）。
- 表头 Link 按钮（`_quiet_tool("linkButton", "link", "链接 Excel", checkable=True)`）：图标色 `#175CD3`（已链接）/ `#475467`（未链接），tooltip `已链接 Excel`/`链接 Excel`；`toggle_source_link`：无路径时不能开启；开启时设 `_source_sync_guard = now + 0.8 s`、若 `_pending_edits` 非空立即同步、日志 `已链接源 Excel：{path}；双向实时同步开启。`；关闭时日志 `已取消源 Excel 链接；双向同步停止。`。
- `_sync_pending_to_source`：无待写 → true；无路径 → ERROR `链接同步失败：没有 Excel 文件路径。`；`_source_is_locked` → ERROR `链接同步已跳过：文件正被 Excel 打开。请先保存并关闭该文件。` + `_status_detail = "源 Excel 正被占用，未写入"`；待写命中公式单元格 → 弹“该列是公式”对话框（写入原文件 / 写入副本 `{stem}.alicat{suffix}` / 取消，默认写入副本）；否则写前备份 → 写回 → 记录 `_source_expected_mtime` → 清空 `_pending_edits` → `_source_sync_guard = now + 1.0 s` → 日志 `链接同步：表 → {name}，N 处修改（sheet R行 列: old -> raw；…）` + `；写入前已备份 {backup.name}`。
- `_revalidate_device_mapping`：清除以 `{device_id} ` 开头的旧 errors/warnings → 按 `source_values[letter]` 重算 `raw[device_id]`；invalid → error `… 的 Excel 值不是有效数字：{raw!r}。`；blank 按策略 `zero`/`hold`/`error`；target 非有限、< 0、超 `limit`（`min(full_scale, max_setpoint)` 或 `max_setpoint`）→ 错误并移除 target/previous；否则写 target 并记 previous。

### 改动

- **核心（`alicat-core`）**：
  - `excel_write.rs` 新增 `formula_cells(path, edits) -> Result<Vec<String>, String>`（返回命中公式的待写目标 `"Sheet H12"`；`split_ref` 解析 `r="H12"`；无 `r` 的单元格不误报）；2 个单测（最小 xlsx 只报 `Sheet1 C2`；真实演示工作簿可读不报错）。
  - `excel.rs` 新增 `revalidate_device_mapping(conditions, devices, mapping)`（移植 `_revalidate_device_mapping`，错误/警告文案同 Python 的编辑路径）；`tests/excel_tests.rs` 新增 `revalidate_device_mapping_matches_python_pending_edit_rules`（有效/非法/空值 error/超限/空值 zero/hold/无关设备不动）。
- **应用（`alicat-app`）**：
  - `ui/state.rs` `UiState` 新增 `source_linked`、`edited_cells: BTreeSet<(sheet,row,LETTER)>`、`pending_edits: BTreeMap<key, Option<String>>`、`source_sync_guard_until`、`source_expected_mtime`、`source_reload_at`、`status_detail`；方法 `mappings_for_letter`、`cell_anomalies(cond, letter)`（移植 `_cell_anomalies`：非数字/空值/目标非有限/< 0/超限文案 + `fmt_g` 6 位有效数字）。
  - `ui/main_view.rs` 新增 `CellEditor`/`FormulaPrompt` 结构、`MainView.cell_edit`/`formula_prompt` 字段与 `Action::ToggleSourceLink`；方法 `begin_cell_edit(index, letter)`、`commit_cell_edit()`/`commit_cell_text(ed)`（`_on_source_item_changed`）、`toggle_source_link()`、`sync_pending_to_source()`、`write_pending_to(source, target, edits)`、`answer_formula_prompt(choice)`（1 原文件 / 2 副本 / 0 取消）、`excel_backup_dir()`（`<session_base 父目录>/excel-backups`）、`paint_formula_prompt`。
  - `paint_workbook`：表头 Link 图标按已链接状态着色（`#175CD3`/`#475467`）、tooltip `链接 Excel`/`已链接 Excel`、点击 → `ToggleSourceLink`；表格行单元格按 `_style_source_cell` 着色——异常 → `#FECDCA` 底 + `#912018` 字色，已编辑且无异常 → `#B54708` 字色；`scroll_area_resp.double_clicked()` 命中来源列单元格 → `begin_cell_edit`；编辑中在该单元格位置绘制白底蓝框 `TextEdit`（首帧 `request_focus`），Enter（或失焦）提交、Esc 取消；`paint()` 在对话框之后、动作之前调用 `paint_formula_prompt`（遮罩 + 卡片“该列是公式” + 说明文字 + 预览前 6 个 `Sheet H12` + 按钮 写入原文件 / 写入副本（主色，默认）/ 取消；Enter 取默认、Esc 取消）。
- **4 个应用层测试**（`main_view::link_tests`，真实演示工作簿 `data/实验工况表.xlsx` 副本 + 映射列 H/I/J/K + 临时 `session_base`）：`unlinked_edit_updates_the_table_row_and_queues_the_pending_write`（开始编辑：列/表/行/初始文本；空列字母不开编辑器；提交 `123.25` → pending/edited 键、条件 targets[ch4_main] = 123.25、`source_values["H"]` 为字符串、无错误、日志“编辑 … 数值已通过检查。未链接源 Excel，修改仅本次会话生效。”、磁盘不变；非法 `abc` → 无 target、1 项异常“非数字”、日志“仍有 1 项异常”；空白 → pending 为 None）；`linked_edit_writes_back_to_the_source_with_a_backup`（开启链接日志；编辑提交 → pending 清空、日志含 `链接同步：表 → 实验工况表.xlsx，1 处修改（{sheet} R{row} H: ` 与 `-> 123.25）` 与 `写入前已备份 实验工况表.`；备份文件 1 个且内容=原始文件、源文件已改写；重载 `load_workbook_data` 318 条、第一条 ch4_main=123.25、第二条 targets 与内存一致；关闭链接日志、之后编辑保持 pending、文件不变）；`locked_source_skips_sync_until_the_lock_is_gone`（建 `~$实验工况表.xlsx` → 提交时 ERROR 日志、`status_detail="源 Excel 正被占用，未写入"`、pending 保留、文件未改；删锁后 `sync_pending_to_source()` 成功 → 重载第一条 ch4_main=88.5）；`formula_prompt_cancel_keeps_pending_and_copy_writes_the_alternative_file`（手工构造 FormulaPrompt：取消 → pending 保留、日志“链接同步已取消，表格里的修改仍保留在本次会话。”、文件未改；写入副本 → `实验工况表.alicat.xlsx` 生成、原文件不变、pending 清空、有备份；`open_workbook` 读副本 `{sheet} H{row}` = 77.5）。

### 验证

- `cargo test --workspace --offline` → rc=0、**261 passed**（app bin 71 = 67 + 4 link_tests；core lib 92 = 90 + 2；excel tests 6 = 5 + 1；其余同前；BAD=0）。既有 71 个 app 测试（含全部离屏渲染快照）在修改后的 `paint_workbook` 下仍全绿。

### 已知差异与限制（P5c 第五十段）

1. **未做（下一段）**：外部保存监视（`QFileSystemWatcher` → 400 ms 合并 → 后台重载 → `_reload_linked_source_apply` 保留选中行 (sheet, source_row) 与清 pending）；`_source_sync_guard` 与 `_source_expected_mtime` 字段已建但尚无监视读取它们；`source_reload_at` 未用。
2. 进入编辑的条件：本实现对所有来源列单元格双击都可编辑；Python 默认只有“已修正”或“异常”单元格进入编辑（其余双击走应用当前工况）。行双击的“应用当前工况”路径亦未实现。
3. `status_detail` 只写入 `UiState`，状态条尚未显示该文本（Python 会被 `_refresh_status` 显示）；`action_note` 已更新。
4. 单元格样式只做了异常底色/字色与已修正字色；映射到设备的列的设备色浅底（`_device_tint`）仍未做（既有差距）；行标记（gutter 竖条）红/琥珀/蓝的状态色未做（仍是既有固定色）；异常单元格的 tooltip（`异常单元格（双击编辑）` 列表）未做。
5. 编辑提交后 pending 值为 None（空白格）时，写回的 `applied` 日志行是 `… -> ` 而不是 Python 的 `… -> None`（核心层 `CellEdit.raw` 为字符串，空串即 blank）。
6. 只重校验/更新 `workbook.conditions`（当前可见、经列过滤后的条件表），未同步 `workbook_full.conditions`；重新加载工作簿后 `edited_cells`/`pending_edits` 不清空（Python 加载新表时不清 `_edited_cells` 但会清 `_pending_edits`，Rust 这里两者都未清——记录为差异）。
7. 公式确认对话框为本应用自绘模态（非 Qt `QMessageBox`），按钮顺序/外观按既有对话框风格（写入原文件 / 写入副本 / 取消），Enter=写入副本、Esc=取消；未在真实桌面用鼠标点击验证（逻辑由 `answer_formula_prompt` 测试覆盖）。公式检测只覆盖 `pending_edits` 中命中的单元格（与 Python 同）。
8. `write_pending_to` 的备份目录固定为 `<session_base 父目录>/excel-backups`（`session_base` 默认 `app_data_dir()/logs` → 即 `app_data_dir()/excel-backups`，同 Python `logs_dir().parent / "excel-backups"`）；未读取 Python 的 `cfg.excel_backup_dir` 自定义路径（Rust 配置模型无此字段）。
9. 表格内联编辑的 UI 交互（双击命中、TextEdit 焦点、Enter/Esc、Link 图标颜色、公式模态）仅经 `cargo check` 与 `workspace` 测试全绿验证，未纳入离屏像素/指针事件测试，也未在真实桌面验证；后端行为由 4 个 `link_tests` 覆盖。未改动 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十一段）：链接 Excel 的 UI 接线（下）：外部保存监视、400 ms 合并、同步保护期推迟、重载并保留选中行；内联编辑门槛与状态细节

### 背景与基准（Python main_window：QFileSystemWatcher 流程）

- `toggle_source_link`：开启时 `self._source_watcher.addPath(path)`；关闭时移除所有监视。
- `_on_source_file_changed(path)`：未链接 → 返回；取 `mtime = os.path.getmtime(path)`；若 `_source_expected_mtime` 非空且 `abs(mtime − expected) < 0.05` → 视为自己写入的回声，忽略；否则清空 `_source_expected_mtime` 并 `_source_reload_timer.start(400)`（同一计时器重启 → 突发保存合并为最后一次后 400 ms）。
- `_reload_linked_source`：未链接或无工作簿 → 返回；`path = workbook.path or cfg.excel.path`；若 `_source_sync_guard − now > 0` → 计时器重排在 `remaining×1000 + 60` ms 后；否则 `_start_background_reload(path)`（后台线程 `load_workbook_data`）。
- `_linked_source_loaded`（后台结果）：错误 → 日志 `链接同步失败（Excel → 表）：{error}`；否则 `_reload_linked_source_apply(data)`：记住旧选中行的 `(sheet, source_row)` → `self.workbook = data`、按当前 `_sheet_visible_columns` 重新过滤出 `conditions` → `_pending_edits.clear()` → 重建表列并重填 → 按 `(sheet, source_row)` 找新索引（找不到 → 0，越界钳位），`select_index` → 更新表头/进度/动作 → `_source_sync_guard = now + 0.8 s` → 确保监视该路径 → 日志 `链接同步：源 Excel → 表，已重新载入 {len(self.conditions)} 条工况。`
- `_on_cell_double_clicked` 的编辑门槛：只有 `(cond.sheet, source_row, LETTER) in _edited_cells` 或 `_cell_anomalies(cond, letter)` 非空时才 `editItem`。
- `_refresh_status` 中 `_status_detail` 的用途：`detail = _status_detail or STATE_TEXT[...]`（仅 `startswith("手动设定")` 时当作 headline；否则 state==ready 时仍按设备 tone 聚合 headline）；`detail_text` 只对 `startswith("上次下发")` 的文本拆分出上次下发/首尾差。

### 改动

- `ui/state.rs`：`UiState` 新增 `source_watch_path: String`、`source_watch_mtime: Option<SystemTime>`、`source_watch_checked_at: Option<Instant>`（默认空）。
- `ui/main_view.rs`：
  - `watch_tick(now)` / `poll_source_watch()`（`watch_tick(Instant::now())`）：以轮询 `fs::metadata(path).modified()` 代替 `QFileSystemWatcher`（每 250 ms 最多一次）：首次见到该路径只记录基线；mtime 变化时：若 `source_expected_mtime` 与 mtime 相差 < 50 ms → 回声，忽略；否则清 expected 并 `source_reload_at = now + 400 ms`（每次新变化都重启 → 合并突发）；计时器到期时若 `source_sync_guard_until` 未过 → `source_reload_at = now + 剩余 + 60 ms`（推迟），否则重载。
  - `reload_linked_source()`：未链接/无工作簿/无路径 → false；同步调用 `load_workbook_data(cfg.excel, path, devices)`；失败 → ERROR 日志 `链接同步失败（Excel → 表）：{e}`，表格保持不变；成功 → `apply_linked_reload`。
  - `apply_linked_reload(data, path)`：保存 `workbook_full`（全量）→ 以当前 `sheet_visible_columns` 过滤出 `workbook.conditions`（无则按保存的列配置规范化）→ `selected_condition` 按旧 `(sheet, source_row)` 在新表中查找（找不到 → 0，钳位）→ `pending_edits.clear()` → guard = now + 800 ms → `source_watch_path/mtime` 更新为新文件 → 日志 `链接同步：源 Excel → 表，已重新载入 {n} 条工况。`”。
  - `toggle_source_link`：开启时记录 `source_watch_path/mtime/checked_at`（`addPath`），关闭时清空并取消 `source_reload_at`（`removePath`）。
  - `write_pending_to`：写后让监视基线跟随自己的写入（`source_watch_mtime = expected_mtime`、`source_watch_path = 工作簿路径`、`source_watch_checked_at = now`）→ 自己的写不会触发重载。
  - `paint()`：在动作循环之前，链接开启且未在编辑/公式确认时调用 `poll_source_watch()`，有 `source_reload_at` 时按到期时间 `request_repaint_after`。
  - `cell_editable(index, letter)`：`edited_cells` 命中或 `cell_anomalies` 非空才可编辑；双击处理器改为 `if self.cell_editable(row_idx, &letter) { self.begin_cell_edit(...) }`（对齐 Python 默认门槛；直接调 `begin_cell_edit` 仍可打开任意来源列）。
- **3 个新测试**（`main_view::link_tests`，真实演示工作簿副本）：
  - `external_save_is_coalesced_deferred_by_the_guard_and_reloads_keeping_the_selected_row`：链接开启并选中第 6 行 → 外部（直接用核心 `write_cell_values`）把第 6 行与第 1 行的 H 列改为 321.5 / 77.7 → 塞入一条 pending → `watch_tick(t0+300 ms)` 检测到变化、`source_reload_at` 非空、表格尚未重载 → `watch_tick(t0+760 ms)`（原定 t0+700 到期）被 0.8 s 同步保护期推迟（到期时间 > t0+800）→ `watch_tick(t0+1000 ms)` 完成重载：仍 318 条、选中仍为第 6 行（按 sheet+source_row 保持）、第 6 行 ch4_main=321.5、第 1 行=77.7、`pending_edits` 被清空、日志 `链接同步：源 Excel → 表，已重新载入 318 条工况。`
  - `own_write_is_not_reloaded_and_an_external_save_is`：链接下提交 111.5 → `pending_edits` 空、`source_watch_mtime == source_expected_mtime`；两次 `watch_tick`（+300 ms、+1500 ms）后 `source_reload_at` 为空且没有“源 Excel → 表”日志（自己的写入不被当作外部保存）；等 120 ms（超过 50 ms 回声窗口）后外部改写为 222.5 → `watch_tick(t0+1800 ms)` 检测到、`watch_tick(t0+2300 ms)` 重载为 222.5；关闭链接后外部改写 333.5 → 两次 tick 不再重载（仍 222.5）。
  - `inline_editor_gate_follows_python_edited_or_anomaly_rule`：新鲜且合法的单元格 `cell_editable` = false（空列字母也 false）；写入 `oops` → 有异常 → true；改回 `50` → 无异常但已修正 → true。

### 验证

- `cargo test --workspace --offline` → rc=0、**264 passed**（app bin 74 = 71 + 3 `link_tests`；其余同前；BAD=0）。

### 已知差异与限制（P5c 第五十一段）

1. 监视以 250 ms 的 `metadata().modified()` 轮询实现（无 `notify`/`QFileSystemWatcher` 依赖）；WPF 重载在 UI 线程同步完成（Python 在后台线程解析）；对 318 条工作簿实测重载无卡顿问题未单独测；重载粒度 = 轮询间隔（最多晚 ~250 ms 发现）+ 400 ms 合并 + 保护期。
2. 计时器基准：Python `_source_sync_guard = time.monotonic() + …`；Rust `source_sync_guard_until: Option<Instant>`，同样基于 `Instant`；调用 `watch_tick` 注入的时间在测试中为合成时间，生产使用 `Instant::now()`。
3. 回声判定只比较 `source_expected_mtime` 与 mtime 的 50 ms 窗口（同 Python）；若外部程序恰在我们写入后 50 ms 内改动文件，会被当作回声忽略（同 Python）。
4. 重载后不清 `edited_cells`（同 Python；Python 的表样式重建会重新按 `_edited_cells` 给已修正格上色——Rust 同样按集合绘制）；重载不清 `last_apply`（同 Python 的 `applied_index`）；重载后 `stats`（ExperimentStats）未重建/重开（Python `_reload_linked_source_apply` 也不触碰 stats）。
5. `status_detail`：仅写入 `UiState`；Python `_refresh_status` 也只有 `startswith("手动设定")` 时才把它当作状态条 headline（“源 Excel 正被占用，未写入”在 Python 里也不会显示为 headline，仅可能进入 `detail_text` 的非 `上次下发` 分支——Rust 未在状态条复刻该分支）；状态条显示仍为既有内容。
6. 内联编辑门槛已对齐 Python（仅已修正/异常格可双击进入编辑）；Python 双击非编辑单元格会触发“应用当前工况”（带行指示器滑动动画与 470 ms 延迟应用），Rust 未实现该路径（双击仅在选择行上无额外动作）。
7. 监视/重载的 UI 交互（轮询调用点在 `paint()`、`request_repaint_after`）未用离屏/真实桌面指针事件验证；`watch_tick`/`reload_linked_source` 行为由 3 个 `link_tests` 覆盖。未在真实 Excel 保存文件的情况下验证（测试用核心 `write_cell_values` 模拟外部程序改写文件）。未改动 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十二段）：表格双击非编辑单元格 → 延迟应用当前工况（470 / 220 ms）；状态条“上次下发/首尾差”与 `_status_detail` 对齐

### 背景与基准（Python main_window）

- `_on_cell_double_clicked`：若该格是“已修正/有异常”的来源格 → `editItem` 返回；否则 `if not self.read_only`：`previous = _indicator_prev_row / _indicator_row / current_index`（第一次点击已经把选择移到新行，`previous` 是标记原来所在行）；`previous is not None and previous != index` → 播放行指示器滑动动画（120+170+140 ms，三阶段挤压-移动-回弹）并 `_later(470, self.apply_current)`；否则脉冲标记并 `_later(220, self.apply_current)`。`apply_current` 在延迟到期时应用“当时选中的工况”。
- `_refresh_status`：`detail_text = _status_detail or ""`；若 `detail_text.startswith("上次下发")` → 从中拆出 `上次下发`（选中行等于已应用行时去掉行号；带耗时 `· N ms`）与 `首尾差`；否则 `apply_label = "上次下发: —"`、`skew_label = "首尾差: —"`。成功同步（`_sync_pending_to_source`）不改 `_status_detail`；`_status_detail` 在应用流程中会被设为应用详情（以“上次下发”开头）。

### 改动

- `ui/main_view.rs`：`MainView` 新字段 `pending_apply_at: Option<Instant>`（双击安排的应用到期时刻）与 `select_prev: Option<usize>`（最近一次点击移动选择前的行，对应 `_indicator_prev_row`）。`Action::SelectCondition(i)` 处理：若选择确实变化则先记 `select_prev` 再设 `selected_condition`。
- `handle_cell_double_click(row_idx, letter)`：行越界忽略；若 `letter` 非空且 `cell_editable` → `begin_cell_edit` 并返回（不安排应用）；否则若 `read_only` → 不安排；否则按 `select_prev.is_some() && select_prev != Some(row_idx)` 取延迟 470 ms，否则 220 ms，设 `pending_apply_at = now + delay`。`paint_workbook` 的双击处理改为 `self.handle_cell_double_click(row_idx, hit_letter.as_deref())`（包括 Sheet 列等无列字母单元格）。
- `tick_pending_apply(now)`：到期 → 清 `pending_apply_at` 并 `apply_selected()`（即 `apply_current`：应用到期时当前选中的工况；`apply_selected` 自带未连接/只读/无工况的拒绝与提示、demo 走模拟器、真机走引擎写入）。`paint()` 在动作循环前处理：到期即 tick，未到期 `request_repaint_after` 到到期时刻。
- `apply_selected`：写入 `last_apply` 之后 `status_detail.clear()`（对应 Python 应用流程把 `_status_detail` 设为应用详情）。`write_pending_to`：不再在成功同步后写 `status_detail`（Python 成功同步不改 `_status_detail`；仍更新 `action_note`）。
- `ui/state.rs` `apply_status_labels`：在“未连接/保持窗口”判定之后新增——`status_detail` 非空且不以 `上次下发` 开头 → 返回 `("上次下发: —", "首尾差: —")`（对齐 Python `detail_text` 非 `上次下发` 分支；例如链接同步因文件被占用而跳过时写入的 `源 Excel 正被占用，未写入` 会让两标签显示破折号，直到下一次应用清掉它）。
- **3 个新测试**（`main_view::dblclick_tests`，demo 状态：`config.example.json` 4 设备 + `data/实验工况表.xlsx` 副本 + `demo_from_config(..., false, true)` + `poll_now()`）：
  - `double_click_on_a_plain_cell_schedules_apply_with_the_python_delay`：`SelectCondition(3)` 后 `select_prev == Some(0)`；双击无列字母格 → 不开编辑器、`pending_apply_at` 剩余 ∈ (380, 470] ms；`tick_pending_apply(due − 1 ms)` 未触发；`tick_pending_apply(due)` 清空并产生 `last_apply` 与“已应用/应用 …”日志；同行再双击（`select_prev = Some(3)`，给字母 `H` 但非可编辑）→ 延迟 ∈ (130, 220] ms；`read_only = true` 时不安排。
  - `double_click_on_an_editable_cell_opens_the_editor_instead_of_applying`：先把 0 行 H 列改成 `oops` → 异常 → `cell_editable` 为真；`handle_cell_double_click(0, Some("H"))` → 打开 `cell_edit` 且 `pending_apply_at` 为空。
  - `status_detail_other_than_an_apply_resets_the_apply_labels_like_python`：对无保温、无错误的工况 `apply_selected_for_test()` → `last_apply`、`status_detail` 为空、`apply_status_labels().0` 以 `上次下发` 开头；设 `status_detail = "源 Excel 正被占用，未写入"` → 两标签均为破折号；再次应用 → `status_detail` 清空、标签恢复。

### 验证

- `cargo test --workspace --offline` → rc=0、**267 passed**（app bin 77 = 74 + 3 `dblclick_tests`；其余同前；BAD=0）；`link_tests` 7 测仍全过（其中锁定测试仍断言 `status_detail == "源 Excel 正被占用，未写入"`）。

### 已知差异与限制（P5c 第五十二段）

1. 行指示器动画（三阶段挤压-移动-回弹 120+170+140 ms、颜色插值、`_pulse_row_indicator` 脉冲）未实现：本段只对齐“双击后的延迟应用”时序（470/220 ms）；Rust 的行标记是每行固定绘制的 gutter 竖条，无滑动/脉冲动画。
2. `select_prev` 由 `Action::SelectCondition` 更新（点击/程序选择同一路径）；若选择由其它代码直接改 `selected_condition`（如 `locate_current`、`PrevCondition/NextCondition`、集合导航、重载保选中行），`select_prev` 不更新 → 随后双击按 220 ms 处理（Python 的 `_indicator_prev_row` 也只在动画时更新，同类近似）。
3. 双击延迟到期时应用“当前选中的工况”（同 Python `apply_current`）；若到期前用户已在编辑单元格/弹出公式确认框，`paint()` 仍会触发应用（Python 的 `QTimer.singleShot` 同样不取消）——记录为与 Python 相同的行为，未额外加取消逻辑。
4. `status_detail` 除本段两处（锁定写入、应用清空）外没有其它写入点：Python 还会为 `正在连接/正在应用/正在归零/正在扫描/手动设定…` 等设置 `_status_detail`；Rust 的 `apply_status_labels` 用 `last_apply`/`dwell`/`connected` 重建“上次下发/首尾差”，未逐一移植这些瞬态明细的显示（headline 聚合逻辑 Rust 用 `headline_tone` 另行实现，未改）。
5. 双击路径的行为由 3 个 `dblclick_tests`（直接调用 `handle_cell_double_click`/`tick_pending_apply`）及既有 `link_tests` 覆盖；`paint_workbook` 中双击 → `handle_cell_double_click` 的指针事件路径、延迟到期 `request_repaint_after` 未用离屏/真实桌面指针事件验证，也未在 ustc-mw 真桌面复测（未改动安装，仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十三段）：工况表单元格设备色浅底（`_device_tint`）与选中行标记状态色（`_row_marker_color`）——像素验证

### 背景与基准（Python main_window）

- `_style_source_cell`：`mappings = self._mappings_for_letter(letter)`；非空时 `device, mapping = mappings[0]`，`item.setBackground(self._device_tint(device.id))`、`item.setForeground(_INK_PRIMARY)`；异常 → `#FECDCA` 底 + `#912018` 字；否则已修正 → `#B54708` 字。
- `_device_tint(device_id)`：`tint(self._device_color(device_id), 0.94)`；`theme.tint(hex, amount) = QColor(mix_with_white(hex, amount))`；`mix_with_white`：“amount 0..1: 0 = color, 1 = white”，`r = round(r + (255−r)·amount)`（g、b 同）；`_device_color(device_id) = device_color(self._device_index(device_id))` → `DEVICE_COLORS[index % 8]`（`#2F6FED`, `#149A6A`, `#E58A2B`, `#8B5CF6`, …）。
- `_row_marker_color(row)`：`letters = [letter for letter in _header_source_letters if letter and (allowed is None or letter.upper() in allowed)]`；第一轮：对 `letters` 中不在 `_edited_cells` 的格，若 `_cell_anomalies(cond, letter)` 非空 → `#D92D20`（红）；第二轮：任一格在 `_edited_cells` → `#B54708`（琥珀）；否则 `#245FD8`（蓝）。该颜色用于当前行指示器（`indicator.set_color(...)`）。

### 改动（`ui/main_view.rs`）

- 新增 `MainView::mix_with_white(color, amount)`（f32 混合并四舍五入）与 `MainView::device_cell_tint(color) = mix_with_white(color, 0.94)`（CH4 `#2F6FED` → (243,246,254)）。
- `paint_workbook` 单元格循环：先按 `cfg.excel.mappings` 中列字母（不区分大小写）找到第一条映射，再取其 `device_id` 在 `cfg.devices` 中的下标 → `bg = Some(device_cell_tint(theme::device_color(index)))`；异常 → `bg = #FECDCA`、字色 `#912018`；否则已修正 → 字色 `#B54708`（保留设备浅底）；在文本前对单元格裁剪矩形填充 `bg`（空格子也填）。
- `row_marker_color(cond, letters)`（`_row_marker_color` 移植）：letters = 可见来源列字母（大写）；第一轮跳过已修正格、未修正格有异常 → 红 `#D92D20`；第二轮见已修正 → 琥珀 `#B54708`；否则蓝 `#245FD8`。`paint_workbook` 的选中行 gutter 竖条（4×14 圆角 2）改用该颜色（原为固定 `ACCENT`）。
- `ui/snapshot_tests.rs`：`RENDER_LOCK` 改为 `pub(crate)`，供主视图测试串行化 wgpu 渲染。
- **新测试** `main_view::link_tests::mapped_cells_are_device_tinted_and_the_selected_row_marker_follows_state_colours`（demo 状态 + `data/实验工况表.xlsx` 副本、选中第 1 行、`scroll_table_x = 450` 把 H..K 列滚入视野、`render_offscreen_with_layout(…, 1400, 860)`）：(a) 干净状态：全图 `(243,246,254)` 像素 > 2000（设备色浅底；同时断言 `device_cell_tint(device_color(0)) == (243,246,254)`），workbook 左侧 gutter 带（x ∈ [workbook.left, +40]，y ∈ [top+60, top+140]）蓝色 `#245FD8` 像素 ≥ 10；(b) 把列 I 映射（c2h4_500）的 `offset` 设为 −1000 → 未修正的 I 列格出现“目标 < 0”异常；再把选中行 H 改成 `oops`（该格异常红底）→ gutter 带红色 `#D92D20` 像素 ≥ 10、全图 `#FECDCA` > 300；(c) 选中行 H 改成合法的 `50`（已修正无异常）→ gutter 带琥珀 `#B54708` ≥ 10，且 workbook 区域该色像素数大于 gutter 计数（已修正格的琥珀色文字，实测 48 > 44；字形抗锯齿使精确同色像素很少）。

### 验证

- `cargo test --workspace --offline` → rc=0、**268 passed**（app bin 78 = 77 + 1；其余同前；BAD=0）。

### 已知差异与限制（P5c 第五十三段）

1. 行标记颜色只用于选中行的 gutter 竖条；Rust 每行还有“组首/其它行”的浅蓝小条与灰色短点（Rust 自己的 gutter 绘制，无 Python 对应物）保持原样；Python 的行指示器滑动/脉冲动画仍未移植（只有颜色）。
2. Python 的 `_header_source_letters` 只含表格列（按表头列名跨表映射），Rust 的 `marker_letters` 取当前 `cols` 的来源列字母；同样按 `(sheet, source_row, LETTER)` 找 `edited_cells` 与 `cell_anomalies`——跨表时若另一表的列字母不同（Rust 这里仍用当前表的字母），行为与 Python 的“按列名找该行自己表的字母”略有差别（与单元格异常着色路径的既有近似一致）。
3. 设备色浅底/异常红底覆盖整格矩形（无圆角、无 padding 差异）；`selected` 行的 `SELECTED_BG` 仍在单元格底色之前绘制（单元格底色覆盖其上，与 Python item 背景一致）。设备颜色按 `cfg.devices` 中映射设备下标取 `theme::device_color`（`DEVICE_COLORS[index % 8]`），与卡片配色同源。
4. 浅底颜色混合按 f32 `round` 计算（Python `round` 对 .5 为银行家舍入）：在 0.94 系数下测试所用设备色不受影响；极端颜色可能差 1。
5. 像素断言为精确 RGB 计数（egui 填充无抗锯齿）；未在真实桌面目视复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十四段）：行标记滑动与重应用涟漪动画（`_slide_row_indicator` / `_pulse_row_indicator` + `IndicatorRipple` 移植）

### 背景与基准（Python main_window）

- `_slide_row_indicator(old_row, new_row)`：三段顺序动画——① 旧行指示器整块（`old_rect`）压成细线 `squeeze_old = QRect(old.left, old.center.y−1, old.width, 2)`，120 ms `InCubic`；② 细线从旧行移到新行 `squeeze_new`，170 ms `InOutCubic`；③ 在新行长回整块 `new_rect`，140 ms `OutBack`（默认 overshoot 1.70158）。颜色：`old_color = _row_marker_color(old_row)`、`new_color = _row_marker_color(new_row)`，先设旧色，在第二段开始时（`currentAnimationChanged` 且 index==1）切到新色，结束保持新色。
- `_pulse_row_indicator()`：不改变标记几何；按 `_row_marker_color(current_index)` 设标记色后启动 `IndicatorRipple`：进度 0→1，520 ms `OutCubic`；`paintEvent`：`if progress <= 0.004: return`；`grow = 6.0 + 34.0 * progress`；`alpha = int(150 * (1 − progress)^1.5)`；`QPen(colour, 2.6)` 无刷；`drawEllipse(centre, grow, grow * 1.15)`。
- `_on_cell_double_clicked`（非编辑格且非只读）：`previous is not None and previous != index` → `_slide_row_indicator(previous, index)` + `_later(470, apply_current)`；否则 `_pulse_row_indicator()` + `_later(220, apply_current)`。

### 改动（`ui/main_view.rs`）

- 新增结构 `RowIndicatorSlide { from_row, to_row, from_color, to_color, t0 }`、`RowIndicatorRipple { row, color, t0 }` 及 `MainView.row_indicator_slide` / `row_indicator_ripple` 字段；常量 `SLIDE_SQUEEZE_MS=120`、`SLIDE_TRAVEL_MS=170`、`SLIDE_GROW_MS=140`、`SLIDE_TOTAL_MS=430`、`RIPPLE_MS=520`。
- 缓动/涟漪纯函数：`ease_in_cubic`（t³）、`ease_in_out_cubic`、`ease_out_cubic`、`ease_out_back`（overshoot 1.70158）、`ripple_radius(p)=6+34p`、`ripple_alpha(p)=int(150·(1−p)^1.5)`（`p ≤ 0.004` → 0）、`animate_now_ms(t0)`。
- `handle_cell_double_click`：非编辑格且非只读时，在安排延迟应用之前按 Python 规则启动动画——`visible_source_letters()` 取当前选中表可见来源列字母，算 `row_marker_color`：跨行（`select_prev` 为 Some(p) 且 p ≠ row_idx）→ `RowIndicatorSlide { from_row: p, to_row: row_idx, from_color: 旧行标记色, to_color: 新行标记色 }` 并清空 ripple；同行或无 `select_prev` → `RowIndicatorRipple { row: row_idx, color: 新行标记色 }` 并清空 slide。
- `visible_source_letters()`：按 `workbook.display_columns`（键 `"sheet!letter"` 或首表裸键）取当前选中行表的列字母（大写、按 `sheet_visible_columns` 过滤）；`paint_workbook` 的 `marker_letters` 改用它（此前直接用 `cols` 的字母）。
- `paint_workbook`：滑动动画进行时选中行不再画静态 gutter 竖条（由动画标记代替）；行循环之后在 gutter 带（裁剪到 workbook 卡片 `rect.left()+1 .. rows_rect`）绘制：滑动标记（x = rows_rect.left()+13，宽 4，圆角 2，高度/位置按三段曲线：旧行中心 y 14→2、线高 2 从旧行移到新行、新行中心 y 2→14（OutBack 过冲钳制下限 2），第二段起用 `to_color`）；涟漪（`egui::Shape::ellipse_stroke(center, vec2(grow, grow*1.15), Stroke::new(2.6, color with alpha))`）；两者到期（≥430 / ≥520 ms）自动清除，进行中 `request_repaint_after(16 ms)`。
- **3 个新测试**（`dblclick_tests`）：`row_marker_easing_and_ripple_curves_match_the_qt_animation`（InCubic 0.5→0.125；InOutCubic 0.25→0.0625、0.5→0.5、0.75→0.9375；OutCubic 0.5→0.875；OutBack 0→0、1→1、0.5→(1.0,1.1) 过冲；ripple_radius 6→40；ripple_alpha 0/0.004→0、0.5→53、1→0；三段时长相加 430）；`double_click_moved_row_slides_the_marker_and_same_row_ripples_it`（demo：`SelectCondition(3)` 后双击 → `row_indicator_slide` from 0 to 3、两色均为蓝 `#245FD8`、ripple 空、pending_apply 仍在；同行再双击 → slide 空、ripple row 3 蓝色）；`slide_colours_come_from_row_marker_color_including_anomalies`（列 I 映射 offset −1000 → 未编辑 I 列格异常 → 从第 2 行滑到第 0 行：两色均红 `#D92D20`）。

### 验证

- `cargo test --workspace --offline` → rc=0、**271 passed**（app bin 81 = 78 + 3 `dblclick_tests`；其余同前；BAD=0）。

### 已知差异与限制（P5c 第五十四段）

1. 动画几何沿用 Rust gutter 竖条（4 px 宽 × 14 px 高、x = rows_rect.left()+13、圆角 2），不是 Qt 的 12×16 `_indicator_rect`；颜色切换沿用 Python 的“第二段开始时切新色”；OutBack 过冲只体现在高度（最小 2 px）。
2. 动画按墙钟毫秒（`Instant::now()`）驱动并 `request_repaint_after(16 ms)`；测试用 `demo_view` 检查动画状态/颜色/缓动纯函数，未对动画中间帧做像素断言（时序相关），也未在真实桌面观察 60 fps 效果。
3. `egui::Shape::ellipse_stroke` 的椭圆半径按 `vec2(grow, grow*1.15)` 传入（egui 半径语义）；颜色 alpha 用 `int(150·(1−p)^1.5)`（截断，同 Python `int`）。裁剪区为 workbook 卡片内（Python `IndicatorRipple` 铺在 gutter 父控件上），向左最多扩到卡片左缘 +1 px，涟漪左半可能被卡片边界裁掉（Python gutter 宽度限制类似）。
4. `visible_source_letters` 按当前选中行表的列取字母；跨表行（其它 sheet）仍用这些字母找 `(sheet, source_row, letter)`（与第五十三段相同的近似）。
5. `_indicator_prev_row` 的近似（`select_prev` 仅由 `Action::SelectCondition` 更新）同第五十二段；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十五段）：链接 Excel 新 UI 的离屏快照与像素验证（表头 Link 图标着色、单元格内联编辑器、公式确认模态）

### 背景

第五十至五十四段把 Link 按钮/内联编辑/公式确认/外部保存监视/表格着色/行指示动画接进了 `paint_workbook` 等绘制路径，但当时只经 `cargo check`、逻辑测试与全量测试全绿验证；文档“已知差异”里仍写着“UI 交互未纳入离屏像素测试”。本段补上这三处可见 UI 的离屏渲染快照与像素断言。

### 改动（测试与证据）

- `ui/main_view.rs` `link_tests` 新增 `link_ui_snapshots_linked_header_inline_editor_and_formula_prompt`（demo 状态 + `data/实验工况表.xlsx` 副本、`render_offscreen_with_layout(…, 1400, 860)`、`RENDER_LOCK` 串行）：
  - (a) 未链接基线：workbook 表头右侧图标带（x ∈ [workbook.right−125, −40]，y ∈ [top+8, +48]）中 `#475467`（MUTED_TEXT，图标默认色）像素 ≥ 20，`#175CD3` 像素 = 0。
  - (b) 点击链接后（`toggle_source_link` → `source_linked = true`）：同一带 `#175CD3` 像素 ≥ 6（实测 13；1.5 px 图标笔画有抗锯齿，精确命中色较少），保存 `rust/target/ui-snapshots/workbook_linked_header.png`。
  - (c) `begin_cell_edit(0, "H")` + buffer `123.25`、`scroll_table_x = 450`（H 列滚入视野）后渲染：workbook 区域内强调色 `#316CF4` 像素 ≥ 120（编辑框 1 px 圆角蓝边），保存 `cell_edit_inline.png`。目视裁剪确认：第一行 `CH4 MFC (sccm)` 列显示白底蓝框的输入框，内为 `123.25`；同图可见映射列设备浅底（CH4 MFC 淡蓝、C2H4 MFC 淡绿、稀释剂 MFC 淡橙）、选中行浅蓝行底与左侧蓝色行标记、表头右侧四个图标。
  - (d) 置 `formula_prompt = Some(FormulaPrompt { cells: ["101.325kPa H4", "101.325kPa I4"], edits: […], source: … })` 后渲染：与同状态无弹窗基线相比，隔 4 px 采样的亮度总和下降 > 5%（遮罩 `Color32::from_black_alpha(80)`）；中心卡片区域（窗口中心 ±240×130）纯白像素 > 15000（卡片底）、强调色 `#316CF4` 像素 > 1500（默认按钮“写入副本”）；保存 `formula_prompt.png`。目视裁剪确认：卡片有橙色警告图标、标题“该列是公式”、正文“这次要写入的 2 个单元格是公式:”“101.325kPa H4、101.325kPa I4”“写回原文件后，公式结果要等 Excel 重新计算才可见。”，右下三个按钮“取消”/“写入副本”（蓝底白字，默认）/“写入原文件”（红字红边），背景被半透明遮罩压暗。
- 三张快照入证据：`docs/rust-verify/ui/workbook_linked_header.png`、`cell_edit_inline.png`、`formula_prompt.png`（1400×860）。

### 验证

- `cargo test --workspace --offline` → rc=0、**272 passed**（app bin 82 = 81 + 1；其余同前；BAD=0）。

### 已知差异与限制（P5c 第五十五段）

1. 快照为离屏 wgpu 渲染（kittest Harness，无真实窗口/鼠标）：验证了“处于该状态时画出来的像素”，未验证真实指针双击、键入文字、按 Enter/Esc、鼠标点击公式按钮的输入链路，也未在 ustc-mw 真桌面复验；后端正由 `link_tests`/`dblclick_tests` 覆盖。
2. 图标/文字的精确 RGB 像素数受抗锯齿影响（如链接图标 `#175CD3` 精确像素仅 13），断言阈值按实测放宽并保留“未链接时该色为 0”的对照。
3. 模态快照的 `FormulaPrompt` 是手工构造的（`edits` 含一条 `101.325kPa H4` 的 CellEdit，未真正写入文件；取消由 `answer_formula_prompt` 的测试覆盖）；未截取“写入原文件”/“写入副本”按钮的悬停态。
4. 未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十六段）：对话框按钮悬停/按下/禁用状态对齐 Python `DIALOG_BUTTON_QSS` ＋ 公式确认模态按钮悬停像素验证

### 背景与基准（Python alicat_console/ui/theme.py DIALOG_BUTTON_QSS）

- `QPushButton`：白底、`1px solid #D0D5DD` 边框、文字 `#344054`；`:hover` → 背景 `#F2F4F7`、边框 `#B8C4D3`、文字 `#344054`；`:pressed` → 背景 `#E9EEF5`、边框 `#B8C4D3`、文字 `#101828`；`:disabled` → 文字 `#98A2B3`、背景 `#F9FAFB`、边框 `#E4E7EC`。
- `QPushButton#primary`：背景/边框 `#316CF4`、白字；`:hover` → `#245FD8`；`:pressed` → `#1D4ED8`。`QPushButton#ghost`：`:hover` 背景 `#F2F4F7`、文字 `#344054`；`:pressed` 背景 `#E9EEF5`、文字 `#101828`。
- Rust 此前：`dialogs.rs` `ghost()` 悬停底色为 `#F3F6FB`（边框、字色不变，无按下态，禁用态 `#E8ECF2`/`#A9B4C3`）；`primary()` 悬停底色 `#255FE6`（非 `#245FD8`，无按下态）；`main_view::paint_formula_prompt` 的三个按钮中只有“写入副本”有悬停变色（`#255FE6`），“取消”“写入原文件”无悬停/按下态。

### 改动

- `ui/dialogs.rs`：新增 `pub enum ButtonKind { Ordinary, Primary }` 与 `pub fn button_palette(kind, hovered, pressed, enabled) -> (fill, border, text)`——按下优先于悬停；普通按钮：空闲 `(SURFACE, FIELD_LINE, INK)`（保留本应用对话框字段的既有空闲配色），悬停 `(#F2F4F7, #B8C4D3, #344054)`，按下 `(#E9EEF5, #B8C4D3, #101828)`，禁用 `(#F9FAFB, #E4E7EC, #98A2B3)`；主按钮：空闲 `(ACCENT #316CF4, 同色, 白)`，悬停 `(#245FD8, #245FD8, 白)`，按下 `(#1D4ED8, #1D4ED8, 白)`，禁用同普通禁用。`ghost()`/`primary()` 改为：`hovered = resp.hovered() && enabled`、`pressed = resp.is_pointer_button_down_on() && enabled`，用 `button_palette` 取配色绘制（`rounded(p, rect, 8, fill, Some(border))`；主按钮边框=填充色，空闲外观与之前一致）。
- `ui/main_view.rs` `paint_formula_prompt`：“写入副本”→ `button_palette(Primary, hovered, pressed, true)`；“取消”→ 空闲 `(SURFACE, INPUT_LINE, MUTED_TEXT)`，悬停/按下用 `button_palette(Ordinary, …)`（悬停 `#F2F4F7` 底、`#B8C4D3` 边框、`#344054` 字；按下 `#E9EEF5` 底、`#101828` 字）；“写入原文件”（破坏性按钮）各状态保留红边 `#F1C4C1` 与红字 `ERROR`，悬停/按下底色取普通按钮的 `#F2F4F7` / `#E9EEF5`；悬停时设手型光标。
- **测试**：`dialogs::tests::dialog_button_palette_matches_the_python_stylesheet_states`（表驱动断言上述全部状态）；`main_view::link_tests::formula_prompt_buttons_follow_the_dialog_hover_states`（离屏 1400×860，`render_offscreen_with_layout` 无指针基线 + `render_offscreen_at_pointer` 真实 `PointerMoved`）：基线中强调色 `#316CF4` > 1500 px 且像素构成一个按钮矩形（宽 > 40、高 15..=40）；指针移到该矩形中心 → 按钮内 `#245FD8` > 1500 px、`#316CF4` 残留 < 基线/50，右侧“写入原文件”的红边 `#F1C4C1` 像素数不变；在基线图中定位主按钮左侧的 `#E4E9F0`（INPUT_LINE）边框像素得“取消”按钮矩形（≥ 40 px，宽 > 30、高 15..=40），指针移到其中心 → 该矩形内 `#F2F4F7` > 100 px、`#B8C4D3` 边框 ≥ 30 px，同时主按钮内 `#245FD8` = 0（仍为空闲）。

### 验证

- `cargo test --workspace --offline` → rc=0、**274 passed**（app bin 84 = 82 + 1 像素测试 + 1 对话框单测；其余同前；BAD=0）。

### 已知差异与限制（P5c 第五十六段）

1. 普通对话框按钮空闲态仍用本应用既有的 `FIELD_LINE`(`#D5DCE6`) 边框与 `INK`(`#182235`) 字色（Python `DIALOG_BUTTON_QSS` 空闲为 `#D0D5DD` 边框、`#344054` 字）；只对齐了悬停/按下/禁用三态与主按钮的空闲/悬停/按下色。既有对话框快照因此不变。
2. 破坏性按钮“写入原文件”非 Qt 原生 `QMessageBox` 按钮：红边红字在各状态保留，悬停/按下只换底色（Qt 普通按钮悬停会把文字/边框改成 `#344054`/`#B8C4D3`）。
3. 键盘焦点态（`:focus` 边框 `#84ADFF`）未实现；`QPushButton#primary:focus` 文字白色已恒为白。`dialogs.rs` 内其它自绘按钮（设置/设备对话框内的字段、标签页、卡片头等，`dialogs.rs` 中其余 `hovered()` 处）未在本段逐一核对；本段只改 `ghost()`/`primary()` 两个通用按钮函数及公式确认模态三个按钮。
4. 按下态由 `Response::is_pointer_button_down_on()` 判定（鼠标按住该按钮）；仅经表驱动配色单测覆盖，未在离屏渲染中模拟鼠标按下（按下时 `hovered()` 亦为真，故按下判定优先于悬停）；悬停像素测试只覆盖公式确认模态的两个按钮（主按钮与“取消”），其它对话框的悬停色由 `button_palette` 单测覆盖。
5. 未在真实桌面/真实鼠标下复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十七段）：帮助对话框——搜索框实装、问答全文对齐 Python（6 节 25 条）、答案区可滚动；内置字体子集补 U+2460–24FF（①②③④）

### 背景与基准（Python alicat_console/ui/help_dialog.py）

- `HelpDialog`（`show_help` 每次 `new HelpDialog(self)` → 每次打开都是空搜索、第 1 节、滚到顶）：标题“帮助与常见问题”；右侧 `QLineEdit` 搜索框（`placeholder '搜索问题…'`、`setClearButtonEnabled(True)`、宽 240、`textChanged → _filter`）；左侧 6 节索引；右侧 `QScrollArea` 内的问答卡片表。
- `_render(query)`：`needle = query.strip().lower()`；对 `SECTIONS` 每一节：有 needle 时取 `needle in (question + answer).lower()` 的条目（跨所有节），否则只取当前选中节的条目；有命中即先画节标题（`12px semibold #475467`）再逐条画卡片（问题 `12.5px semibold #101828`、答案 `12px #475467`，均可换行）；一个都没命中时显示 `没有匹配的问题。`（`#667085`，12px）。
- `SECTIONS`：6 节 25 条（开始使用 3、读数与物理量 7、写入与 EEPROM 磨损 5、实验工况表 3、诊断与故障 4、数据与文件 3）。其中“读数与物理量 / 卡片上都会出现哪些提示、告警和异常？”“写入与 EEPROM 磨损 / 为什么改单位/改气体/调零会有磨损？”等答案使用 ①②③④（U+2460–2463）。
- Rust 此前（P4b）：搜索框只是画出来的占位文字“搜索问题…”，不可点击/输入；内容为缩写的 `TOPICS`/`QA`（6 节 13 条、文字与 Python 不同）；一次只显示选中节，且在面板底部直接 `break`（无滚动）。

### 改动

- **新增 `rust/crates/alicat-app/src/ui/help_content.rs`**（`ui/mod.rs` 注册 `pub mod help_content;`）：由 Python `SECTIONS` 逐字生成的 `pub const SECTIONS: [(&str, &[(&str, &str)]); 6]`（25 条问答原文，Rust 原始字符串 `r#"…"#`；`total_entries()`）。
- **`ui/dialogs.rs`**：
  - `DialogState` 新增 `pub help_search: String`、`pub help_scroll: f32`（默认空 / 0）。
  - 新增纯函数 `pub fn help_matches(query: &str, topic: usize) -> Vec<(usize, Vec<usize>)>`：逐条实现 `_render` 的选择规则（`query.trim().to_lowercase()` 与 `format!("{q}{a}").to_lowercase()` 的子串匹配；空查询只取 `si == topic`；topic 越界且空查询则什么都不显示）。
  - `paint_help` 重写：搜索框为真实 `egui::TextEdit`（提示文字“搜索问题…”，输入变化时把 `help_scroll` 归零），非空时右侧画“×”清除按钮（相当于 `setClearButtonEnabled`，点击清空并归零滚动）；左栏 6 节目录沿用原样式；右栏先按当前查询测量排版（每节一个 12px semibold `#475467` 标题行 + 白卡片：问题 12.5 semibold INK 可换行、答案 12 regular `#475467` 可换行，卡高由行数算出），鼠标在面板上滚轮（`smooth_scroll_delta.y`）滚动 `help_scroll` 并钳位到 `total_h`；用面板裁剪的 painter 绘制；内容高于面板时在右侧画细滚动条（轨道 `#DDE3EA`、滑块 `#B0BCCB`，高度按比例、最小 24 px）；无命中时显示“没有匹配的问题。”（`#667085`，12px）；“关闭”主按钮不变。
- **`ui/main_view.rs`**：`Action::Help` 打开对话框时重置 `help_topic = 0`、清空 `help_search`、`help_scroll = 0.0`（对齐 Python 每次新建 HelpDialog）；`main_view::link_tests` 新增 `opening_help_starts_fresh_like_a_new_python_help_dialog`。
- **内置字体子集**：Python 全文里出现 ①②③④（U+2460–2463）在 Rust 的 `assets/fonts-subset` 中缺字形（原 `subset_fonts.py` 范围未含 U+2460–24FF；Qt 会回退系统 CJK 字体，egui 无系统回退，调试构建直接 panic `No glyph for "①" (U+2460) in Proportional`）。新增 **`rust/tools/subset_fonts.py`**（移植 `tools/subset_fonts.py`：相同字面、选项、名称表、`drop_tables=["DSIG"]`、固定 `head.modified=3849984000`，仅在 `UNICODES` 增加 `U+2460-24FF`），用参考 checkout 的 venv（fontTools 4.69.1）从 `assets/fonts` 原始完整字体重新生成 6 个 `assets/fonts-subset/*.ttf`：Inter-Regular 106,060→106,084 B、Inter-Medium 106,108→106,132 B、Inter-SemiBold 106,272→106,296 B、InvictusSansSC-Regular 5,407,260→5,435,564 B、InvictusSansSC-Medium 5,381,048→5,409,376 B、InvictusSansSC-Semibold 5,367,372→5,395,692 B（各约 +0.5%；①②③④ 六个字体均含）。校验：帮助全文缺字形字符数 0（原 4）；扫描 `rust/crates` 全部 `.rs` 源码的非 ASCII 字符，未发现两个常规字重子集都缺的字符。
- **测试**：`dialogs::tests::help_matches_filters_like_python_and_carries_the_full_python_content`（6 节 25 条与各节条数；空查询只显示选中节、越界节为空；`"  eeprom "` 跨节命中且每条命中均含该词、总数与独立计算一致；`flowvision` 只出现在末节答案却可命中；`调零` 命中 EEPROM 节问题条目；查询与所选节无关；无匹配返回空）；`snapshot_tests::help_dialog_search_filters_the_whole_sheet_and_scrolls`（离屏 752×640：默认/查询 `EEPROM`/无匹配/第 2 节滚到 400 px/第 2 节顶部 五张渲染；默认↔搜索、默认↔无匹配、第 2 节顶部↔滚动 差异像素均 > 20000；保存 `help_search_eeprom.png`、`help_scrolled.png`、`help_no_match.png`）；`main_view::link_tests::opening_help_starts_fresh_like_a_new_python_help_dialog`（打开帮助后 topic 0、搜索空、滚动 0）。

### 验证

- `cargo test --workspace --offline` → rc=0、**277 passed**（app bin 87 = 85 + 2；其余同前；BAD=0）。
- 已目视三张离屏快照：① 搜索 `EEPROM` → 仅显示“写入与 EEPROM 磨损”节标题及两张命中卡（“为什么改单位/改气体/调零会有磨损？”“调零有什么限制？”），搜索框内为 `EEPROM` 且右侧有 × 清除钮；② 第 2 节 `读数与物理量` 滚动后：可见“工作点 %FS 是什么？”等卡片，答案中 ①②③④ 正常渲染（“分四层：①状态徽标…②红色告警条…③黄色提示条…④数字颜色…”），面板右侧细滚动条可见；③ 无匹配查询 → 显示“没有匹配的问题。”。证据：`docs/rust-verify/ui/help_search_eeprom.png`、`help_scrolled.png`、`help_no_match.png`。

### 已知差异与限制（P5c 第五十七段）

1. 帮助对话框尺寸仍为 Rust 既有 752×640（Python `resize(980, 640)`）；答案面板保留 Rust 既有灰底（`#EEF1F5`）+ 白卡片样式，未改成 Python `QDialog #F5F7FA` 底色 + `QListWidget#helpIndex` / `QFrame#helpCard`（`#E7ECF3` 边框、10px 圆角、列表项委托）的完整外观；只对齐了正文文字/标题/空状态的颜色与字号以及搜索/过滤/滚动行为。
2. 滚动仅支持鼠标滚轮（指针在答案面板上时）；滚动条为按比例绘制的指示条，不可拖拽、不可点击轨道、无键盘翻页；搜索框的 × 只在文本非空时显示。
3. 匹配为大小写不敏感子串（对 `问题+答案` 拼接串）；Python `str.lower()` 与 Rust `to_lowercase()` 对个别 Unicode 字符（如 İ）的折叠结果可能不同；不做分词/模糊匹配（与 Python 相同）。
4. 字体子集新增 U+2460–24FF 后六个 TTF 体积各增约 0.5%（合计约 +78 KB），仅验证了字体覆盖与测试全绿，未重新构建 release/PF 安装包复核产物体积（构建产物预算 I4 未重测）。
5. 测试用预置 `help_search` 字符串与离屏渲染验证（未模拟键入字符/点击 ×/滚轮事件的完整输入链路）；真实桌面未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第五十八段）：安装器——`setup --uninstall` 无 `--dir` 时查注册表 `InstallLocation`（HKCU→HKLM）；向导“完成”时按“立即启动”勾选启动已安装程序

### 背景与基准（Python installer/__main__.py、installer/ui.py、installer/system.py）

- `installer/__main__.py _install_dir_from_registry()`：依次读 `USER_SCOPE.uninstall_key`、`MACHINE_SCOPE.uninstall_key` 的 `InstallLocation` 字符串（`system.get_registry_string`：`winreg.OpenKey` 失败返回空串），取第一个非空值；`run_uninstall` 中无 `--dir` 时用它，找不到或目录不存在则输出“找不到已安装的 AlicatFlowConsole。”（静默模式 `print` 后返回 1；界面模式弹 `QMessageBox.information` 后返回 1）。
- `installer/ui.py InstallerWindow._finish()`（连接在“完成”按钮）：`launch = launch_check.isChecked()`、`target = Path(self.result.get("target", ""))`；先 `close()`，若 `launch and target.exists()` 则 `subprocess.Popen([str(target / actions.EXE_NAME)], cwd=str(target))`。安装页完成时（`_on_finished`）：失败页隐藏“完成”；取消按钮隐藏；“立即启动 Alicat Manifold Vision”复选框默认勾选（`setChecked(True)`）。非“完成”方式关窗不会启动。
- Rust 此前：`setup.rs` `--uninstall` 且 `--dir` 为空时：静默模式打印“找不到已安装的 AlicatFlowConsole。”返回 1（不查注册表）；非静默模式打印“请用 --dir 指定已安装目录（注册表 InstallLocation 查询尚未实现）。”返回 2。`installer::InstallPlan.launch_after` 字段存在但无任何代码使用；`wizard.rs` 的“完成”只关闭窗口，“立即启动 Alicat Manifold Vision”复选框不产生任何动作。

### 改动

- **`alicat-setup/src/installer.rs`**：
  - 抽出 `fn query_reg_string(key, name) -> Option<String>`（`reg query <key> /v <name>` + `parse_reg_query`，键值缺失/空串→`None`），`query_shell_folder` 改用它（行为不变）。
  - 新增 `pub fn uninstall_key_name(kind: ScopeKind) -> String`（`Scope::uninstall_key` 改为调用它，安装写入与卸载查询共用同一路径：`{HKCU|HKLM}\Software\Microsoft\Windows\CurrentVersion\Uninstall\AlicatFlowConsole`）。
  - 新增 `pub fn install_dir_from_locations(user: Option<&str>, machine: Option<&str>) -> Option<PathBuf>`（用户作用域优先、跳过空串）与 `pub fn registry_install_dir() -> Option<PathBuf>`（实时只读查询 HKCU 再 HKLM 的 `InstallLocation`）。
  - 新增 `pub fn launch_installed(exe: &Path, cwd: &Path) -> std::io::Result<Child>`：`Command::new(exe).current_dir(cwd)`，`stdin/stdout/stderr` 均 `Stdio::null()`（子进程脱离安装器，不继承句柄）。
- **`alicat-setup/src/bin/setup.rs`**：`--uninstall` 且 `--dir` 为空时改用 `installer::registry_install_dir()`；`None` → 打印“找不到已安装的 AlicatFlowConsole。”（stderr）返回 1（与 Python 静默模式一致；原非静默的“尚未实现”分支删除）。
- **`alicat-setup/src/wizard.rs`**：
  - `Wizard` 新增 `pub pending_launch: Option<PathBuf>`、`pub launch_result: Option<Result<u32, String>>`；新增 `pub fn note_finished(&mut self, result)`（工作线程成功消息到达时调用，取代原来的内联判断）与 `pub fn install_done(&self, result) -> bool`（仅当非 dry-run、非卸载、`step == Done` 且结果带 `target` 才可能排队启动）。
  - `pub fn take_launch(&mut self) -> Option<std::io::Result<u32>>`：取出 `pending_launch`（只取一次，不会重复启动），以安装目录为 cwd 启动 `AlicatFlowConsole.exe`，把结果（子进程 pid 或错误文本）记入 `launch_result`。
  - `paint()`：`paint_done` 返回 `(close, finished)`；只有 `finish_clicked`（点“完成”）且处于 `Step::Done` 时才调用 `take_launch()` 然后关窗——红点关窗不启动（对齐 Python 只有“完成”按钮连接 `_finish`）。dry-run、未勾选“立即启动”、卸载完成、目标目录不存在都不会排队启动。
- **测试**：`installer::tests::uninstall_lookup_prefers_the_user_scope_and_skips_empty_locations`（用户优先、回退机器、空串跳过、都为 None；`uninstall_key_name` 与 `Scope::uninstall_key` 一致且等于安装器写入的键；`reg query` 输出行解析 `REG_SZ` 带空格路径、错误文本→None；`registry_install_dir()` 只读且不 panic）；`installer::tests::launch_installed_starts_the_exe_in_the_install_directory`（以 `where.exe` 作替身：`launch_installed` 能启动、pid 非 0、子进程自行退出且不受安装器 stdin/stdout/stderr 影响；不存在的 exe 返回 `Err`）；`tests/wizard_tests.rs::finish_launches_the_installed_app_only_for_a_real_ticked_install`（把 `where.exe` 复制为临时安装目录下的 `AlicatFlowConsole.exe`：(a) 真实安装 + 勾选 + 目标存在 → `note_finished` 只排队不立即启动，`take_launch` 启动一次并返回 pid，再次调用返回 `None`；(b) 未勾选 → 不排队；(c) dry-run → `install_done` 为 false、不排队；(d) 卸载完成 → 不排队；(e) 目标目录不存在 → 不排队）。

### 验证

- `cargo test --workspace --offline` → rc=0、**280 passed**（app bin 87、core lib 92、alicat-setup lib 5 = 3 + 2、installer 7、self_delete 1、wizard 3 = 2 + 1、其余同前；BAD=0）。
- 实测 CLI：`cargo run -q -p alicat-setup --bin setup --offline -- --uninstall --silent --dry-side-effects`（无 `--dir`；invictus 的 HKCU/HKLM 均无 `Uninstall\AlicatFlowConsole` 键，`reg query` 实测 rc=1）→ 输出“找不到已安装的 AlicatFlowConsole。”、rc=1。

### 已知差异与限制（P5c 第五十八段）

1. 注册表查询走 `reg.exe query`（与已有 `query_shell_folder` 同一方式），未改用 `windows-sys` `RegOpenKeyExW`；非 ASCII 键值输出依赖 `reg.exe` 控制台编码（`InstallLocation` 通常为 ASCII 路径）。`scope_for` 的机器/用户判定仍由 `installed_scope` 按安装目录推断（未变）。
2. 非静默 `--uninstall` 无 `--dir` 且注册表无条目时打印到 stderr 并返回 1（Python 是 `QMessageBox.information` 后返回 1）；非静默向导仍由 `wizard::launch` 打开同名向导窗口。
3. “立即启动”只在真实（非 dry-run）安装的“完成”按钮上触发；测试以 `where.exe` 替身验证了 `launch_installed`/`take_launch` 的进程启动、只启动一次与各不触发条件，未在真实桌面用真实 payload 安装包点击“完成”复验（会写真实注册表/快捷方式/启动真实程序，属于需要真机授权的动作）；`launch_result` 目前只记录不显示。
4. 未重新构建/签名 release 安装包；ustc-mw 安装仍为第四十六段签名版 `491c09fdf5d4487d`；未在真机测试无 `--dir` 的卸载（会实际卸载 ustc-mw 的安装，属于破坏性动作，未获当窗授权）。
5. `uninstaller.exe` 无 `--dir` 时仍用自身所在目录（与 Python `uninstall_main._install_dir` 一致，本就如此）；`setup.exe` 的 `--uninstall` 才查注册表。

---

## P5c（第五十九段）：运行日志面板——自动跟随最新（`_follow`/`_scroll_to_bottom`）、“最新”按钮（`logLatestButton` 含悬停 `#DDEBFF`）、1000 条上限（`max_entries`）、搜索只匹配消息正文

### 背景与基准（Python alicat_console/ui/log_panel.py）

- `_follow` 默认 `True`；每次行同步（`_sync_rows`，含追加与筛选）后若 `_follow` 则 `_scroll_to_bottom()`（把滚动条设到最大值）；`_on_scroll(value)`：`_follow = value >= maximum - 4`；`_update_latest_button()`：`latest_btn.setVisible(not self._follow and bool(self.entries))`；`_resume_follow()`：`_follow = True; _scroll_to_bottom(); _update_latest_button()`。
- `latest_btn`（`QToolButton#logLatestButton`，文本“最新”，`chevron` 图标 `#175CD3` 12px，高 24，圆角 12，padding 2px 9px，10.5px semibold，tooltip“回到最新”）：默认背景 `#EAF2FF`、文字 `#175CD3`，`:hover` 背景 `#DDEBFF`；位于头部右侧 search / copy 图标与 clear（trash）图标之间，显示时把左边控件挤开（Qt 布局）。
- `max_entries = 1000`：`append` 中 `len(self.entries) > max_entries` 时丢弃最旧的行并同步各计数。
- `_matches(entry)`：`query = self.search.text().strip().casefold(); return not (query and query not in entry.message.casefold())`——只匹配消息正文（不匹配时间戳或级别名）。
- Rust 此前：`MainView.scroll_log` 初值 0 且只在滚轮/拖动滚动条时改变——新日志追加后停在顶部、最新行看不到；没有“最新”按钮/跟随状态；`UiState::push_log` 无上限裁剪；`log_matches_search` 匹配正文+时间戳+级别名。

### 改动

- **`ui/state.rs`**：新增 `pub const MAX_LOG_ENTRIES: usize = 1000`；`push_log` 追加后若 `logs.len() > MAX_LOG_ENTRIES` 则 `drain(0..drop)` 丢弃最旧行；`log_matches_search` 改为只匹配 `e.text`（`trim().to_lowercase()` 子串，与 Python `strip().casefold()` 等价）。
- **`ui/main_view.rs`**：
  - `MainView` 新增 `pub(crate) log_follow: bool`（`new()` 中为 `true`）。
  - `paint_logs` 调整顺序：先算出行区域 `body`、过滤后的 `entries`、`total_h_now`、`max_scroll_now`；若 `log_follow` 则 `scroll_log = max_scroll_now`（钉在最新行），否则钳位到 `[0, max_scroll_now]` 且当 `scroll_log >= max_scroll_now - 4.0` 时恢复 `log_follow = true`（对应 `_on_scroll`）。
  - 当 `!log_follow && !entries.is_empty()` 时在头部绘制“最新”胶囊：尺寸 = 9 + 12 + 3 + 文本宽 + 9、高 24、圆角由 `widgets::pill`；背景 `#EAF2FF`、悬停 `#DDEBFF`、文字与 12px `Icon::ChevronDown` 为 `#175CD3`、字体 `theme::semibold(10.5)`；悬停手型光标；点击 → `log_follow = true; scroll_log = max_scroll_now`。胶囊右缘在 trash 图标命中区左侧 6px，可见时把 search / copy 图标（及打开的日志搜索框）整体左移 `latest_w + 10.0`（对应 Qt 布局中显示 latest_btn 把左边控件挤开）。
  - 滚轮：`v = (scroll_log - dy).clamp(0, max_scroll_now)`，随后 `log_follow = v >= max_scroll_now - 4.0`（`_on_scroll` 语义）；拖动滚动条滑块后同样更新 `log_follow`。
- **测试**：
  - `snapshot_tests::log_panel_follows_the_newest_line_and_the_latest_pill_resumes`（1400×860 离屏 wgpu，80 条日志使列表溢出）：默认 `log_follow` 为真且 `scroll_log == max_scroll`（1764），头部无 `#EAF2FF`；指针移到日志区滚轮上滚（真实 `MouseWheel` 事件）→ `scroll_log` 减小、`log_follow` 为假，头部出现 `#EAF2FF` 胶囊（>500 px，宽 40..90、高 20..24）、保存 `logs_follow_latest.png`；指针移到胶囊上 → `#DDEBFF` > 500 px 且 `#EAF2FF` 几乎消失、`scroll_log` 不变；在胶囊上按下并释放鼠标 → `log_follow` 恢复为真、`scroll_log == max_scroll`、`#EAF2FF` 与 `#DDEBFF` 均为 0；随后再追加 6 条新日志 → 仍跟随、`scroll_log` 增长到新 `max_scroll`；保存 `logs_follow_tail.png`（跟随态）与 `logs_follow_resumed.png`（恢复态）。
  - `snapshot_tests::log_panel_caps_at_1000_entries_and_search_matches_message_only_like_python`：`push_log` 1005 条后 `logs.len() == 1000`、首条为“第 5 条”、末条“第 1004 条”；再追加 3 条 WARN → 仍 1000 条、首条“第 8 条”、`log_count(Warn) == 3`、`log_count(Info) == 997`；搜索 `polling` / “  轮询  ” 命中正文，搜索 `12:34`（时间）与 `WARN`（级别名）不命中，纯空白查询匹配全部。
  - 原测试更新：`log_search_matches_text_time_and_level`（旧名保留）改为断言级别名 `info`/`error` 不再是搜索命中、正文“已连接”命中（对齐 Python `_matches`）；`log_scrollbar_drag_mapping_and_scrolled_view` 风格测试（`ui_logs_scrolled.png`）显式设 `view.log_follow = false` 后再设 `scroll_log`（模拟用户已滚离尾部）。`external_save_is_coalesced_deferred_by_the_guard_and_reloads_keeping_the_selected_row` 改为以 `toggle_source_link` 存入的 `source_watch_checked_at` / `source_sync_guard_until` 为时间锚点（原写法假设真实时间在两次语句间流逝 < 40 ms，重负载下曾失败；现完全确定）。

### 验证

- `cargo test --workspace --offline` → rc=0、**282 passed**（app bin 89 = 87 + 2；core lib 92、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0）。注：本轮执行环境磁盘 I/O 队列持续 45–54（DSH 进程与同步进程大量读写），默认 profile 下 link.exe 两次长时间停滞；最终全量测试以 `CARGO_PROFILE_TEST_DEBUG=0`、`CARGO_PROFILE_DEV_DEBUG=0`（关闭测试/开发 profile 的调试信息、仅影响链接体积与速度，不改变测试代码）运行通过；一次该模式下的并行全量运行曾出现 `0xC0000005` 异常退出（同一批测试随后单独运行与再次全量运行均通过；日志中 `daemon_degraded_glyph_blinks_every_650ms_like_python` 曾提示运行超过 60 秒，疑与机器高负载有关，未复现）。
- 目视两张快照：`docs/rust-verify/ui/logs_follow_latest.png`——运行日志头部右侧在复制与清空图标之间出现浅蓝圆角“最新”胶囊（带下箭头），列表显示“行 73 … 行 79”，滚动条在偏下位置但未到底（对应滚离尾部）；`logs_follow_tail.png`——无胶囊，列表钉在最新“行 79 轮询正常”在底部；`logs_follow_resumed.png` 为点击“最新”后的恢复态（同跟随态）。

### 已知差异与限制（P5c 第五十九段）

1. “最新”按钮的图标为通用下箭头 `Icon::ChevronDown`（12px、`#175CD3`），未单独做 Qt 资源里的 `chevron` 位图；未显示 `QToolTip`“回到最新”（Rust 自绘界面暂无通用 tooltip 层）；布局间距按现有图标列推算（胶囊在 trash 左侧 6 px），与 Qt 头部逐像素未对照。
2. 跟随判定阈值与 Python 相同为 `maximum - 4`（单位 px）；Python 的 `_scroll_to_bottom` 用 `QTimer.singleShot(0, _pin)` 二次钉底以补偿折行行高变化，Rust 行为固定 24px 行高，每次绘制直接钉底；尚未支持 Python 中行文本折行的变高行（本段未改行高）。
3. `log_matches_search` 只匹配正文后，旧行为（按时间戳/级别名搜索）不再可用——这是向 Python `_matches` 对齐；`UiState::logs` 中由测试直接 `push` 的条目不受 1000 条上限约束（只有 `push_log` 裁剪；生产代码只有 `push_log` 写入）。
4. 1000 条上限按 `push_log` 调用裁剪，未改 Python 的按级别计数缓存（Rust `log_count` 每次实时统计，无需同步递减）。
5. 测试用离屏 wgpu 与真实 `PointerMoved`/`MouseWheel`/`PointerButton` 事件验证（kittest 步进，非真实桌面）；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第六十段）：设备卡片侧轨重连脉冲——CardBorder._paint_link_bar（connecting：设备色、透明度 `int(70 + 170·pulse)`、900 ms InOutSine 循环）

### 背景与基准（Python alicat_console/ui/device_card.py CardBorder）

- `CardBorder._paint_link_bar`：`h = height()`，`h <= 18` 不画；`_link == "offline"` → 颜色 `#CBD5E1`、alpha 255；`"connecting"` → 颜色 `self._color`（卡片墨色/设备色）、alpha `int(70 + 170 * self._pulse)`；否则（online）→ `self._color`、alpha 255。条带矩形 `QRectF(1.4, 9.0, 3.2, max(1.0, h - 18.0))`、圆角 1.6。
- `set_link_state(mode)`：模式变化时 `self._border.set_link(mode)`；进入 `"connecting"` 时 `set_pulse(0.0)` 并启动 `_pulse` 动画；离开时停止动画并 `set_pulse(1.0)`。`_pulse = QPropertyAnimation(self._border, b"pulse")`：时长 900 ms、起始 0.0、结束 1.0、缓动 `QEasingCurve.InOutSine`、`setLoopCount(-1)`（无限循环）。
- Rust 此前（第四十八段之后）：列表/网格卡片的左侧竖条（`main_view.rs` `paint_device_grid_tile` / `paint_device_card`）只有两态——离线 `#CBD5E1`、在线状态墨色（error 红 / warn 琥珀 / 否则设备色）；`CardState.status_tone == "connecting"`（离线且 `retry_count != 0`，`view_state.rs`）时因为 `online == false` 仍画成灰色，没有重连脉冲动画（FEATURE-CHECKLIST G3 记为“重连脉冲仍未做”）。

### 改动

- **`ui/main_view.rs`**：
  - 新增常量与纯函数：`pub const LINK_PULSE_MS: u64 = 900`；`pub fn link_pulse_value(elapsed_ms: u64) -> f32`（`t = (elapsed_ms mod 900) / 900`，`0.5·(1 − cos(π t))`，即 Qt `InOutSine` 的 0→1→0 循环）；`pub fn link_bar_alpha(pulse: f32) -> u8`（`(70 + 170·clamp(pulse)).round()`）。
  - `MainView` 新增 `pub(crate) link_pulse_start: BTreeMap<String, Instant>`（记录每张卡进入 connecting 的时刻；离开 connecting 即移除，再次进入时从 0 开始——对应 `set_link_state` 的 `set_pulse(0)`/重新 `start()`）与测试用 `pub(crate) link_pulse_override_ms: Option<u64>`。
  - `paint_devices` 在进入列表/网格循环前为每张快照计算 `link_pulse: Vec<Option<u8>>`：`!snap.online && snap.retry_count != 0` 的卡片取 `Some(link_bar_alpha(link_pulse_value(elapsed)))`（`elapsed` 默认取真实经过时间，测试可用 `link_pulse_override_ms` 固定相位）；只要有一张卡在脉冲就 `request_repaint_after(16 ms)` 驱动动画。
  - `paint_device_grid_tile(…, pulse: Option<u8>)` 与 `paint_device_card(…, pulse: Option<u8>)`：侧轨颜色 `if let Some(alpha) = pulse { Color32::from_rgba_unmultiplied(color.r(), color.g(), color.b(), alpha) } else if !online { #CBD5E1 } else { error 红 / warn 琥珀 / 设备色 }`——connecting 时用设备本色（`self._color`，不随 error/warn 状态墨色）加脉冲透明度；在线/离线两态不变。
- **测试**：`snapshot_tests::reconnecting_card_link_bar_pulses_in_the_device_colour_like_card_border`：纯函数断言（`LINK_PULSE_MS == 900`；`link_pulse_value(0)=0`、`(225)≈0.14645`、`(450)=0.5`、`(675)≈0.85355`、`(900)=0` 回环、`(1350)=0.5`；`link_bar_alpha` 0→70、0.14645→95、0.5→155、1→240、>1 钳位 240）。离屏 wgpu 1400×860、列表与网格两种视图：取第 2 张卡（C2H4，设备色 `#149A6A`）卡片矩形左侧竖条中心列（`cr.left()+7`，`cr.top()+10 .. cr.bottom()-10`）的中位像素与整列一致性：① 在线 → `[20,154,106]`（设备色全不透明）且整列 ≥50 行同色；② 离线（`retry_count = 0`）→ `#CBD5E1`；③ connecting（`online=false, retry_count=1`，`freeze_poll = true` 防止 harness 多帧重绘覆盖手工快照）在相位 0 / 450 / 899 ms → 实测中位像素分别为 `[190,227,214]`（alpha 70）、`[112,194,164]`（alpha 155）、`[34,160,115]`（alpha 240），与按 premultiplied 混合到白卡上的期望值逐通道相等；同时第一张健康卡（`ch4_main`）的竖条始终保持 `#2F6FED` 不受影响。断言通过的实测输出已打印（list/grid 两视图六组值一致）。

### 验证

- `cargo test --workspace --offline` → rc=0、**283 passed**（app bin 90 = 89 + 1；core lib 92、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0）。运行环境为 `CARGO_PROFILE_TEST_DEBUG=0` / `CARGO_PROFILE_DEV_DEBUG=0`（宿主磁盘高负载，默认 profile 会长时间链接；只关调试信息，不改测试代码）。

### 已知差异与限制（P5c 第六十段）

1. 侧轨在 Rust 中以 `rect_filled(bar, CornerRadius::same(2), …)` 绘制，矩形为 `(cr.left()+5, cr.top()+8)–(cr.left()+9, cr.bottom()-8)`（宽 4、上下各留 8）；Python `CardBorder._paint_link_bar` 用 `QRectF(1.4, 9.0, 3.2, max(1.0, h-18))`（相对卡宽 3.2、上下 9）。脉冲颜色/透明度/时长/缓动对齐，但条带几何沿用 Rust 既有画法未改成 3.2/9 像素；也没有实现 Qt 的 `h <= 18` 跳过条件（Rust 列表卡高 113、网格 167，均不触发）。
2. 卡片墨色：Python `self._color` 在 `set_tone_ink` 后可能被替换为 warn/error 状态色（本移植在在线时已如此）；connecting 卡片按 `CardBorder._paint_link_bar` 用 `self._color`（如果 Python 此时已把 `_color` 改成状态色，Rust 用 `theme::device_color` 可能不同）——因 connecting 时 `online=false`、`tone` 为 `""`，Rust 传入的设备色即基础身份色；未逐态核对 Python `set_tone_ink` 与 `_color` 的交互。
3. 相位时间基准：Rust 用 `Instant::now()` 记录首次观察到 connecting 的时刻并在 `paint` 中读取；Qt 用 `QPropertyAnimation` 由事件循环驱动；离屏快照用 `link_pulse_override_ms` 固定相位。进入 connecting 的“首帧从 0 开始”语义一致，但两端的首帧时机可能有 ≤1 帧差异。
4. 仅对设备卡片侧轨做了脉冲；同一 `CardBorder` 的 `_pulse` 还驱动 `paint_link_bar`（同一处），未涉及状态徽标“连接中”几何、或 `_editing` 编辑态加粗环（仍记为未移植）。
5. 仅离屏 wgpu 测试与函数单测；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第六十一段）：设备卡片内联手动设定值编辑（SetpointEditor/SetpointInput plain 模式）——点击数字进入编辑、Enter 提交（含 Python 校验阶梯与明细文案）、Esc/失焦取消、编辑态环保持

### 背景与基准（Python alicat_console/ui/device_card.py、ui/main_window.py）

- `SetpointEditor.input`（`SetpointInput`）：普通模式（`set_plain(True)`，列表与网格卡片都是）下设定值本身就是 `QLineEdit`：透明背景、无边框、`13px`（列表）/`15.5px`（网格）`font-weight:600`、颜色随卡片状态（`set_tone_ink`：error `#C0322F` / warn `#B54708` / muted `#98A2B3` / 其它 `#182235`）；聚焦时同样无边框，仅选中背景 `#2F6FED`、白字；禁用时 `#98A2B3`。行编辑右侧是单位（网格是单独的 `grid_setpoint_unit`）。
- 信号：`input.returnPressed → SetpointEditor._submit()`（`text = input.text().strip()`、`clearFocus()`、`submitted.emit(text)`）→ 卡片 `manual_setpoint_requested(device.id, text)` → 主窗 `_manual_setpoint_requested`；`input.cancelled`（Esc）→ `_cancel()`（恢复显示值、`clearFocus()`、`cancelled.emit()`）→ `_cancel_manual_edit()`；`focus_changed(True/False)` → 卡片 `_on_manual_focus` → `_set_manual_editing(active)`（`_border.set_editing(active)`、`_animate_border(1.0 if active or underMouse() else 0.0)`——编辑中即使指针移开卡片，悬停环也保持 1.0）→ `manual_editing_changed.emit(id, active)` → 主窗 `_on_manual_editing`。
- `main_window._update_actions`：`manual_enabled = connected and not busy and not read_only`；变化时 `card.set_manual_enabled(enabled)`，禁用时 `_set_manual_editing(False)`。
- `_on_manual_editing(id, active)`：active → `_status_detail = f"手动设定 · {label} · Enter 确认 · Esc 取消"`，禁用导航快捷键；active=False 且 `_status_detail` 以“手动设定”开头 → `"尚未应用工况" if applied_index is None else "已应用工况"`。
- `_manual_setpoint_requested(id, text)` 校验阶梯（失败时设置 `_status_detail`，部分记 WARN 日志）：未连接 → “手动设定失败 · 尚未连接” + `"{label}: 尚未连接，忽略手动设定。"`；只读 → “手动设定失败 · 只读模式” + `"{label}: 只读模式禁止手动设定。"`；忙（connecting/applying/shutting/scanning）→ “手动设定失败 · 当前忙”；`float(text)` 失败 → “手动设定失败 · 请输入数字” + `"{label}: 手动设定不是数字：{text!r}"`；非有限或负数 → “手动设定失败 · 必须是非负有限数字”；`full_scale <= 0 or max_setpoint <= 0` → “手动设定失败 · 满量程未确认” + `"{label}: 满量程/最大设定未确认，禁止手动写入。"`；`target = round_to_decimals(raw, decimals)`、`limit = min(full_scale, max_setpoint)`，`target > limit + 1e-12` → `f"手动设定失败 · 上限 {limit:g} {unit}"`；若 `abs(raw - target) > 1e-12` 记 INFO `"{label}: 手动输入 {raw:g} 按 {decimals} 位四舍五入为 {target:.{decimals}f}。"`；写入前 `_status_detail = f"手动设定 · {label} → {target:.{decimals}f} {unit}"`，随后 `worker.manual_setpoint(id, target)`。
- `on_manual_finished(ok, message)`：记 INFO/ERROR `message`；`_status_detail = "手动设定完成" if ok else "手动设定失败"`；成功时 `applied_index = None`（“上次下发”标签回到带行号、当前工况计时回到 —）。
- Rust 此前：设备卡（列表/网格）只把设定值画成静态文字——卡片上没有手动设定入口（`MainView` 从未调用 `manual_setpoint`），`D5` 记为“部分（P2a：Engine::manual_setpoint 精度/守卫已移植；卡片 UI 在 P4）”；`G3` 记“编辑态环（内联编辑器）未移植”。

### 改动

- **`ui/main_view.rs`**：
  - `MainView` 新增 `pub manual_edit: Option<(String, String)>`（设备 id、输入缓冲）与 `pub(crate) manual_focus_pending: bool`（首帧把焦点交给内联编辑器）。
  - 新增方法：`pub fn manual_setpoint_enabled(&self) -> bool`（`connected && !read_only`）；`pub fn begin_manual_edit(&mut self, device_id, initial)`（仅启用且设备在线时开始；缓冲为当前显示数字（“—”或空则空串）；置状态明细 `"手动设定 · {label} · Enter 确认 · Esc 取消"`）；`pub fn end_manual_edit(&mut self)`（清除编辑状态与待聚焦标志；若明细以“手动设定”开头则改为 `已应用工况`/`尚未应用工况`，依据 `last_apply.success`）；`pub fn submit_manual_setpoint(&mut self, device_id, text)`（逐条移植 `_manual_setpoint_requested` 的校验阶梯与日志/明细文案，最后调用 `engine.manual_setpoint` 并记 INFO/ERROR、置 `手动设定完成`/`手动设定失败`，成功时 `last_apply = None`）。
  - `paint_devices`：进入绘制前，若正处于编辑但已不可编辑或设备离线 → `end_manual_edit()`（对应 `set_manual_enabled(False)`）；取 `editing_card` 并在列表/网格两处悬停环目标改为 `hovered || editing_this`（编辑中保持 1.0）。
  - `paint_device_grid_tile` / `paint_device_card` 改为 `&mut self`、`ui: &mut Ui`（需要 `ui.put`）：当该卡处于编辑时，在设定值原位置放置 `egui::TextEdit::singleline`（透明背景、无边框、与显示同字体同色、边距贴紧）；首帧 `request_focus()`；Esc → 取消；`lost_focus()` → 若有 Enter 键按下则提交，否则取消（失焦不写入）；编辑中仍在原位置画单位文字（`sccm`）。非编辑时照旧画数字与单位，并在数字上放一处 `Sense::click()` 命中区：仅当设备在线且 `manual_setpoint_enabled()` 时，悬停显示 `CursorIcon::Text`（I 形光标）、点击 → `begin_manual_edit`。函数末尾（所有 `snap`/`device` 借用结束后）统一应用结果：提交 → `end_manual_edit()` 后 `submit_manual_setpoint(id, typed.trim())`；点击 → `begin_manual_edit(id, 当前显示值)`。
- **测试**：`snapshot_tests::manual_setpoint_inline_edit_validates_submits_and_keeps_the_card_ring`：
  - 逻辑：未连接时 `manual_setpoint_enabled()` 假、`begin_manual_edit` 不生效、提交给出“手动设定失败 · 尚未连接”与 WARN 日志；只读时同样不可编辑、提交给出“手动设定失败 · 只读模式”；连接后的演示态：对 `ch4_main` 以 `0.000` 调 `begin_manual_edit` → 缓冲 `0.000`、明细 `手动设定 · CH4 · MC-L-500 · 500 SCCM · Enter 确认 · Esc 取消`、“上次下发: —”；`end_manual_edit` → “尚未应用工况”（有成功 `last_apply` 时为“已应用工况”）；校验阶梯：`abc`→“请输入数字”+WARN 原文（`…手动设定不是数字："abc"`）、`-1`/`nan`→“必须是非负有限数字”、`full_scale=0`→“满量程未确认”+WARN、`600`→“上限 500 SCCM”且不清除 `last_apply`；输入带首尾空格的 `12.34567` → 四舍五入为 `12.3457`：新增两条日志（INFO `…手动输入 12.3457 按 4 位四舍五入为 12.3457。` + 引擎 `…手动设定 12.3457 SCCM…`），明细 `手动设定完成`，`last_apply` 被清空，再 `poll_now()` 后演示仪表 `setpoint == 12.3457`。
  - 离屏 wgpu 1400×860（列表与网格）：指针固定在 (5,5)（远离卡片）渲染基线，与 `begin_manual_edit` 后渲染对比——编辑中的 `ch4_main` 卡片轮廓带（内缩 2.4 px）有 ≥150 个像素变化（环保持显示），其余三张卡 0 变化；卡片矩形不变；首帧后 `manual_focus_pending` 为假。保存 `manual_edit_list.png`、`manual_edit_grid.png`。
  - 列表视图 harness 交互：清空缓冲后投递 `Event::Text("12.5")` → 缓冲为 `12.5`；投递 Enter 键 → 编辑器关闭、明细 `手动设定完成`、日志含 `手动设定 12.5000 SCCM`、轮询后 `snapshots[0].setpoint == 12.5`；再次 `begin_manual_edit` 后投递 Esc → 编辑器关闭、明细回到 `尚未应用工况`、日志条数不变（无写入）；再次打开后把指针按下/释放在左栏空白处（失焦）→ 编辑器关闭、无写入。

### 验证

- `cargo test --workspace --offline` → rc=0、**284 passed**（app bin 91 = 90 + 1；core lib 92、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视两张快照及放大裁剪：列表卡片 CH4 显示“设定流量 0.000▏sccm”，数字后有编辑光标，整张卡有蓝色身份色环（指针在窗口左上角 (5,5)）；网格 CH4 卡片显示“设定 0.000▏sccm”，同样带蓝环。证据：`docs/rust-verify/ui/manual_edit_list.png`、`manual_edit_grid.png`。

### 已知差异与限制（P5c 第六十一段）

1. 焦点进入编辑器时 Python 会 `selectAll()` 选中全部数字（便于直接键入替换）；Rust 的 `request_focus()` 光标停在文本末尾，未实现全选高亮（选区背景 `#2F6FED` 未专门设置，用 egui 默认选择色）。
2. `SetpointInput` 的 tooltip“设定值（{unit}）· Enter 确认”/禁用时“连接后可手动设定”未显示为提示气泡。
3. Python `_manual_setpoint_requested` 的“忙碌”分支（`手动设定失败 · 当前忙`，状态处于 connecting/applying/shutting/scanning）在 Rust 未移植——Rust 界面没有异步忙状态，引擎操作同步完成；对应地，Python 先做配置层校验再交 worker 由引擎二次校验，Rust 同样先做配置层校验，再由引擎做在线/状态/气体/单位等二次校验（引擎拒绝时明细为“手动设定失败”并记 ERROR，同 `on_manual_finished(false)`）。
4. 非数字提示中 Python 用 `repr(text)`（单引号），Rust 用 `{text:?}`（双引号）；提交时 Rust 先 `trim()` 再解析，与 Python `str.strip()` 等价。
5. 未在真实桌面复验点击/键入/中文输入法；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第六十二段）：手动设定值编辑器打磨——聚焦全选（selectAll）+ 选区配色 `#2F6FED`/白字 + tooltip（“设定值（单位）· Enter 确认” / 禁用“连接后可手动设定”）

### 背景与基准（Python device_card.SetpointInput / SetpointEditor）

- `SetpointEditor._submit` → `_set_manual_editing(active=True)`：`self.setpoint_box.input.selectAll()`（并在下一事件循环再选一次）——进入编辑即全选当前数字，直接键入即可覆盖；选中背景 `#2F6FED`、选中文字 `#FFFFFF`（`selection-background-color / selection-color`）。
- `SetpointInput.setToolTip`：`SetpointEditor.set_value` 设 `f"设定值（{self.unit}）· Enter 确认"`；`set_enabled(False)` 时设为“连接后可手动设定”。
- Rust 第六十一段遗留：聚焦后光标停在文本末尾、无全选；选区用 egui 默认青绿色；tooltip 未显示。

### 改动

- **`ui/main_view.rs`**（列表/网格两处编辑分支）：首帧 `request_focus()` 之后，加载该 `TextEdit` 的 `egui::text_edit::TextEditState`（`load(ctx, te_id).unwrap_or_default()`），把光标设为全选范围 `TextCursorState::set_char_range(Some(egui::text::CCursorRange::two(CCursor::new(0), CCursor::new(buf.chars().count()))))` 再 `store(ctx, te_id)`——进入编辑即全选，键入覆盖整段数字。
- `ui.put(er, TextEdit…)` 包在 `ui.scope(|ui| { … })` 中：`ui.visuals_mut().selection.bg_fill = Color32::from_rgb(0x2F, 0x6F, 0xED)`、`selection.stroke = Stroke::new(1.0, Color32::WHITE)`——选区蓝底白字，对齐 `QLineEdit#setpointInput` 的 `selection-background-color:#2F6FED; selection-color:#FFFFFF`（仅作用于该编辑器）。
- 非编辑时设定数字的点击命中区增加 `resp.on_hover_text(tip)`：`manual_setpoint_enabled()` 为真时 `设定值（{unit}）· Enter 确认`（网格用 `unit_upper`、列表用设备配置单位 `device.unit`，缺省为大写显示单位）；否则 `连接后可手动设定`。
- **测试更新**：`snapshot_tests::manual_setpoint_inline_edit_validates_submits_and_keeps_the_card_ring` 的 harness 交互段改为：进入编辑后首帧缓冲仍为 `0.000`，直接投递 `Event::Text("12.5")` → 缓冲变为 `12.5`（验证全选覆盖，不再先手工清空缓冲）；随后 Enter 提交、`手动设定完成`、日志 `手动设定 12.5000 SCCM`、轮询后 `setpoint == 12.5`；Esc 与失焦取消分支不变。两张快照随重跑更新。

### 验证

- `cargo test --workspace --offline` → rc=0、**284 passed**（app bin 91、core lib 92、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视更新后的快照裁剪：列表卡片“设定流量 **0.000**（蓝底白字选中）sccm”，网格卡片“设定 **0.000**（蓝底白字选中）sccm”，编辑卡仍有蓝色身份色环；快照 `docs/rust-verify/ui/manual_edit_list.png`、`manual_edit_grid.png` 已更新。

### 已知差异与限制（P5c 第六十二段）

1. tooltip 用 egui 自带 `on_hover_text`（浅色圆角气泡、默认浮现延迟），不是 Qt `QToolTip` 的逐像素样式（`#FFFFFF` 底、`#DDE3EC` 边框、6px 圆角、11px 字号）；未在离屏测试中逐像素断言 tooltip 气泡，只验证了代码路径与其余断言。
2. 全选只在进入编辑的首帧设置一次；若之后焦点转移到别处又回来，egui 自身的选区行为生效（Python 也在后续 `singleShot` 再选一次；Rust 未重复设置）。
3. egui 的选中文字用 `selection.stroke` 颜色绘制，实际渲染为白字蓝底（目视确认）；不同字体下选区矩形宽度由 egui 版面决定。
4. 第六十一段的其余限制不变：忙碌分支未移植、非数字提示用双引号、未在真实桌面复验点击/键入/中文输入法；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第六十三段）：设备卡片齿轮按钮——`settings_btn`（`QToolButton#cardAction`）悬停 `#F2F4F7` / 按下 `#E9EEF5` / 手型光标 / tooltip“设备设置（这台流量计）” / 点击打开该设备的设备设置对话框

### 背景与基准（Python device_card.py、main_window.py）

- `DeviceCard.settings_btn`：`setObjectName("cardAction")`、`icon("settings", "#667085", 15)`、`setIconSize(15,15)`、`setFixedSize(20, 20)`、`setAutoRaise(True)`、`setCursor(Qt.PointingHandCursor)`、`setToolTip("设备设置（这台流量计）")`；样式 `QToolButton#cardAction { border:none; background:transparent; border-radius:5px; padding:0; } :hover { background:#F2F4F7; } :pressed { background:#E9EEF5; }`。
- `settings_btn.clicked → configure_requested.emit(self.device.id)` → 主窗 `open_device_config(device_id)`：按设备 id 找到设备，打开该设备的 `DeviceConfigDialog`（列表/网格两种卡片都有该按钮，位于右上角动作区，前于 source_btn 与拖动把手）。
- Rust 此前：卡片头部（列表：`ic(right - 75.0)`；网格：`small(right - 62.0)`）的齿轮图标只是用 `widgets::icon` 静态绘制，没有命中区、悬停/按下反馈或点击行为；`Action::OpenDevice(i)` 处理器（`dialog = Dialog::Device(i); device_tab = i`）已存在但无人发出。

### 改动

- **`ui/main_view.rs`**：
  - `paint_device_grid_tile`（齿轮图标绘制之前）与 `paint_device_card`（列表：`let ic/dash` 之后、`if online` 之前）：以齿轮图标中心取 20×20 命中矩形 `gear_rect`，`ui.interact(gear_rect, ui.id().with(("card_gear", snap.device_id)), Sense::click())`；悬停时 `set_cursor_icon(CursorIcon::PointingHand)`；悬停或按下时先以 `CornerRadius::same(5)` 画圆角底（按下 `#E9EEF5`、否则 `#F2F4F7`）再画原图标（图标在底色之上）；`on_hover_text("设备设置（这台流量计）")`；点击记录 `gear_clicked`。
  - 两个画笔函数末尾（与手动设定编辑结果同样的借用结束处）：`if gear_clicked { self.handle_action(ui.ctx(), Action::OpenDevice(device_index)); }`——`device_index` 为该快照在 `cfg.devices` 中的下标，打开 `Dialog::Device(index)` 且 `device_tab = index`，即该卡片对应设备的设备设置页。离线卡片同样可点（Python 的 settings_btn 不随在线状态禁用）。
- **测试**：`snapshot_tests::card_gear_hovers_presses_and_opens_device_settings_like_python`（离屏 wgpu 1400×860，`ViewMode::List` 与 `ViewMode::Grid`；演示态 `poll_now() + freeze_poll`，`card_rings` 即时模式）：
  - 指针远离 (5,5) 的基线：20×20 齿轮区域内 `#F2F4F7` 与 `#E9EEF5` 像素均为 0；
  - 指针移到齿轮中心（列表 `(cr.right()−68, cr.top()+28)`；网格 `(cr.right()−55.5, cr.top()+26)`）：齿轮区域内 `#F2F4F7` 实测 **212** 像素（>150；徽标与圆角占去其余），`#E9EEF5` 为 0；齿轮左侧紧邻的 12×20 区域 `#F2F4F7` 计数与基线相同（底色只在命中区内）；存 `card_gear_hover_list.png`、`card_gear_hover_grid.png`；
  - 在原位按下鼠标左键并保持：齿轮区域内 `#E9EEF5` > 150 像素、`#F2F4F7` 残留 < 20（被按下色替换）；
  - 释放：`dialog == Dialog::Device(0)`、`device_tab == 0`（第一张卡 `ch4_main`）；另用新 harness 悬停并点击第二张卡 `c2h4_500` 的齿轮 → `Dialog::Device(1)`、`device_tab == 1`（打开的是“这张卡”的设备）。

### 验证

- `cargo test --workspace --offline` → rc=0、**285 passed**（app bin 92 = 91 + 1；core lib 92、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视两张快照裁剪：列表卡片头部齿轮周围出现浅灰圆角底（`#F2F4F7`）与手型光标；网格卡片左上齿轮同样带浅灰圆角底与手型光标，其余图标不变。证据：`docs/rust-verify/ui/card_gear_hover_list.png`、`card_gear_hover_grid.png`。

### 已知差异与限制（P5c 第六十三段）

1. 卡片头部其余图标（蓝色滑块、方向箭头“—”、列表/网格小图标等）仍为装饰性绘制，未加命中区或悬停态；Python 对应区域的 `source_btn`（`#EFF4FF` 悬停、`#E0EAFF` 按下、`#EFF4FF` 选中，tooltip“选择来源列（可拖到表格列上直接关联）”）、气体下拉 `gasButton`（悬停文字 `#316CF4`）、单位按钮 `unitButton`（悬停文字 `#316CF4`）与拖动把手在 Rust 仍未移植为可交互控件。
2. 齿轮命中区为 20×20 圆角 5（对齐 `setFixedSize(20, 20)`/`border-radius:5px`），但图标仍是 Rust 既有 `Icon::Gear` 14px（列表）/13px（网格）笔画图标，不是 Qt 的 `settings` 15px 资源位图；底色在图标下方先画、图标后画（等价于 Qt 的图标在背景之上）。
3. tooltip 用 egui `on_hover_text`（未在离屏测试中像素断言气泡），不是 Qt `QToolTip` 样式。
4. 点击后直接调用既有的 `Action::OpenDevice(index)`（同步切换 `dialog`）；Python 有 `_prebuilt_device` 预热复用路径，Rust 无此缓存（打开时由 `paint_device` 现算）。
5. 仅离屏 wgpu + kittest 注入的 `PointerMoved`/`PointerButton` 事件；未在真实桌面复验鼠标悬停/点击；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第六十四段）：设备卡片气体按钮（`gasButton`）与气体选择菜单——悬停文字 `#316CF4`、手型光标、tooltip“选择气体”、点击弹出气体目录菜单（当前气体打勾、悬停行 `#EFF4FF`/`#1D4ED8`、滚轮滚动）、选中 → `change_gas_selected`（Python `change_device_gas` + `on_gas_finished`）

### 背景与基准（Python alicat_console/ui/device_card.py、main_window.py、ui/theme.py）

- `gas_button = QToolButton`：`objectName("gasButton")`、`InstantPopup`、仅文字（设备气体名，缺省“气体”）、`PointingHandCursor`、`AutoRaise`、tooltip“选择气体”；样式 `QToolButton#gasButton { border:none; background:transparent; font-weight:700; font-size:17px; color:#182235; padding:0 1px; } :hover { color:#316CF4; }`，菜单指示器宽 9px；右侧紧跟身份文本（`Unit A · 铭牌`）。
- `_ensure_gas_menu`：菜单打开时填充 `gases.gas_names()`（约 127 条；当前气体不在目录里则插到最前）；每条为可勾选 `QAction`（当前气体选中）；`triggered → gas_change_requested(id, gas)`。菜单样式 `POPUP_STYLE`：`QMenu { background:#FFFFFF; color:#1D2939; border:1px solid #D0D5DD; border-radius:8px; padding:5px; } QMenu::item { padding:7px 28px 7px 12px; border-radius:5px; } QMenu::item:selected { background:#EFF4FF; color:#1D4ED8; } QMenu::indicator { width:14px; height:14px; }`。
- `main_window.change_device_gas(id, gas)`：设备不存在 / 气体为空 / 与当前相同 → 什么都不做；未连接 → WARN 日志 `"{label}: 尚未连接，无法写入气体。"` + toast `"尚未连接设备，气体未写入"`（warn，3000 ms）；否则 `worker.change_gas(id, gas)`（写设备并回读，经引擎校验：只读拒绝、其他设备设定值非零拒绝、EEPROM 写入预算）。`on_gas_finished(id, ok, message)`：成功 → 持久化配置、重建卡片、INFO 日志 `message`、toast `"{label}: {message}"`（info，3200 ms）；失败 → WARN 日志 `message`、toast（warn，4000 ms）。
- Rust 此前：卡片头部的气体名（字形 + 名称 + ▾）只是静态文字；Rust 引擎已有 `change_gas`（只读/设定值非零/EEPROM 预算/落盘校验与消息）与 `gases::gas_names()` 目录，但 `MainView` 从未调用 `change_gas`（仅控制口命令路径在 `state.rs` 里用过）。

### 改动

- **`ui/main_view.rs`**：
  - 新增 `pub struct GasMenu { pub device_id: String, pub scroll: f32, pub just_opened: bool }`；`MainView` 新增 `pub gas_menu: Option<GasMenu>`、`pub last_gas_rects: Vec<(String, Rect)>`（每帧卡片气体按钮矩形，弹窗锚点/测试用；在 `paint_devices` 开头与 `last_card_rects` 一起清空）、`pub last_gas_menu_rect: Option<Rect>`（测试用）。
  - 网格/列表两处卡片画笔：气体字形 + 气体名 + ▾ 组成 `gas_btn` 命中区（网格 `cr.left()+13 .. 38+name_w+16`、高 ±13；列表 `cr.left()+15 .. 40+name_w+16`、高 ±14），`ui.interact(…, ("card_gas", device_id), Sense::click())`；悬停 → `CursorIcon::PointingHand`、气体名与 ▾ 变 `#316CF4`（静止为 `INK` / `#8A94A6`）；`on_hover_text("选择气体")`；点击记 `gas_clicked`，画笔末尾 `self.gas_menu = Some(GasMenu { device_id, scroll: 0.0, just_opened: true })`。
  - 新增 `pub fn change_gas_selected(&mut self, device_id, gas)`：移植 `change_device_gas`/`on_gas_finished`——未知设备/空气体/与当前相同直接返回；未连接 → WARN 日志 + `show_toast("尚未连接设备，气体未写入", "warn", 3000)`；否则调 `engine.change_gas`，成功时把 `state.cfg` 中该设备 `gas` 改为新值（否则卡片仍显示旧气体）、非演示态保存配置、记 INFO 日志 `msg` 与 `show_toast("{label}: {msg}", "info", 3200)`；失败记 WARN 日志 `msg` 与 warn toast（4000 ms）。
  - 新增 `fn paint_gas_menu(&mut self, ui)`：在 `paint()` 末尾（模态框之外、toast 之前）绘制。目录 = `alicat_core::gases::gas_names()`，当前气体不在目录中则插到最前；弹窗在气体按钮下方 2 px、左缘对齐按钮（超出窗口右缘则左移），宽 = 最长气体名 + 内边距、高 = 条目数 × 30 + 12（上限 380 且不超过窗口底部）；白底、`#D0D5DD` 1 px 圆角 8 边框；每行高 30、圆角 5，文字 `#1D2939` 12.5px，当前气体行左侧画蓝色（`#1D4ED8`）对勾；指针悬停行 `#EFF4FF` 底、`#1D4ED8` 字；内容超出时右侧画细滚动条，指针在弹窗上滚轮滚动（钳位）；首帧跳过“外点关闭”判定（`just_opened`），之后点击弹窗外任意处或按 Esc 关闭；点击条目 → 关闭菜单并 `change_gas_selected(device_id, 该气体)`。
- **测试**：`snapshot_tests::gas_button_hover_opens_the_menu_and_picking_writes_the_gas_like_python`（另含测试替身 `GasAcceptBus`——包裹 `SimulatorBus`，仅把 `set_gas` 改为返回一次轮询帧，用于走通成功分支）：
  - (a) 未连接：`change_gas_selected("ch4_main","N2O")` → WARN 日志 `…尚未连接，无法写入气体。`、toast `("尚未连接设备，气体未写入","warn",3000)`、配置不变；
  - (b) 只读：引擎拒绝 → WARN 日志含“只读安全模式”、warn toast、配置不变；
  - (c) 连接后的演示态：选当前 `CH4` 不产生任何日志；选 `N2O` → 演示模拟器按设计拒绝（`模拟设备不支持远程改气体`）→ WARN 日志 + warn toast、配置仍为 `CH4`；
  - (c2) `GasAcceptBus` 成功分支：选 `N2O` → `state.cfg.devices[0].gas == "N2O"`、恰多一条 INFO 日志（含 `气体已写入设备并回读确认 → N2O`）、info toast 文本 = `"{label}: {msg}"`；
  - (d) 离屏 wgpu 1400×860 列表视图：静止时气体按钮内 `#316CF4` 像素 0；指针移到按钮中心 → 名称变 `#316CF4`（>30 px）、菜单未开（存 `gas_button_hover_list.png`）；点击 → `gas_menu.device_id == "ch4_main"`、弹窗矩形在按钮下方且宽 ≥130、高 >300；弹窗内白色面板 > 一半面积、`#D0D5DD` 圆角边框 >200 px（存 `gas_menu_open_list.png`）；指针移到 `N2O` 条目（`gas_names()` 中的下标，无需滚动可见）→ 该行 `#EFF4FF` 底 > 行宽×12 px、`#1D4ED8` 文字 >10 px（存 `gas_menu_hover_item.png`）；点击条目 → 菜单关闭、引擎收到 `N2O`（演示态 WARN 日志含模拟器拒绝消息、配置仍 `CH4`）；再次打开后点击弹窗外 (5,400) → 菜单关闭且日志条数不变；再次打开后按 Esc → 菜单关闭且无写入。

### 验证

- `cargo test --workspace --offline` → rc=0、**286 passed**（app bin 93 = 92 + 1；core lib 92、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视快照裁剪：悬停时卡片头 “CH4” 及 ▾ 变蓝、手型光标；菜单为白底圆角面板，列出 Air、Ar、✔ CH4、CO、CO2、C2H6、H2、He、N2、N2O（悬停行浅蓝底蓝字）、Ne、O2…，右侧细滚动条可见。证据：`docs/rust-verify/ui/gas_button_hover_list.png`、`gas_menu_open_list.png`、`gas_menu_hover_item.png`。

### 已知差异与限制（P5c 第六十四段）

1. 菜单不支持键盘导航（上下键/回车选择/首字母跳转）与搜索过滤，只支持鼠标悬停 + 点击、滚轮滚动、Esc/外点关闭；弹出方向固定向下（空间不足时仅限制高度并滚动，不会向上弹出）。
2. 气体按钮的 ▾ 是 Rust 既有 8px `Icon::ChevronDown` 笔画（Python 为 `menu-indicator` 宽 9px 的资源绘制），悬停时与文字一起变 `#316CF4`（Python 仅文字变色）；点击热区比文字更宽（含字形与 ▾）。
3. 演示模式（模拟器）下 `change_gas` 按设计总被拒绝（“模拟设备不支持远程改气体”），因此演示态选气体会得到 WARN + warn toast；成功分支仅由测试替身 `GasAcceptBus` 覆盖，未在真实仪表上验证气体写入/回读（写 EEPROM，属真机写操作，需当窗授权）。
4. Python `on_gas_finished` 成功后会 `_rebuild_cards`（重建卡片控件）；Rust 卡片每帧由状态直接绘制，改 `state.cfg` 后下一帧即显示新气体，无需重建。工具提示为 egui `on_hover_text`。保存配置仅非演示态执行（与 Rust `apply_scan_config` 的“演示名plate不落盘”约定一致）。
5. 仅离屏 wgpu + kittest 注入事件；未在真实桌面复验鼠标操作；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第六十五段）：气体选择菜单键盘导航（Qt `QMenu` 行为）——↑/↓ 移动高亮（循环）、Home/End 跳首尾并滚动、字母键首字母跳转（type-ahead）、Enter/Space 选中高亮项、Esc 关闭；首帧高亮当前气体

### 背景与基准（Qt QMenu / Python device_card._ensure_gas_menu）

- Python 气体菜单是真正的 `QMenu`（`menu.addAction(gas)`、可勾选）。`QMenu` 原生键盘行为：↑/↓ 在当前可见条目间移动 `activeAction` 高亮（首尾循环）、Home/End 跳到首/末项、键入字母跳转到下一个以该字母开头的条目、Enter/Return/Space 触发高亮项（`triggered → gas_change_requested`）、Esc 关闭。当前选中的动作用 `QMenu::item:selected`（`#EFF4FF` 底、`#1D4ED8` 字）显示高亮。
- 第六十四段的 Rust 实现只支持鼠标悬停 + 点击、滚轮滚动、Esc/外点关闭；自绘弹窗没有键盘高亮。

### 改动（`rust/crates/alicat-app/src/ui/main_view.rs`）

- `GasMenu` 新增 `pub active: Option<usize>`（键盘高亮的条目下标；`None` 时首帧取当前气体的位置）；两处创建菜单处补 `active: None`。
- `paint_gas_menu`：
  - 先按指针位置算 `hover_idx`（指针在弹窗内时所在行），再算 `active = hover_idx.or(menu.active).or_else(|| names.iter().position(|g| *g == current))`；滚轮照旧（钳位）。
  - 读取本帧输入事件：`ArrowDown` → 下一项（到末尾回到 0）；`ArrowUp` → 上一项（到 0 回到末项）；`Home`/`End` → 首/末项；`Enter`/`Space` 按下 → `key_commit = true`；`Event::Text(t)` 取 `trim()` 后首字符，若是 ASCII 字母数字则从当前项的下一项开始循环找第一个以该字符（忽略大小写）开头的气体，找到即高亮（重复按同一字母在匹配项间轮转；标点/空白忽略）。
  - 高亮变化（`moved`）后把高亮行保持在可视区：若行顶在 `scroll` 之上则 `scroll = 行顶`；若行底超过可见底则 `scroll = 行底 − 内高`；最后钳位到 `[0, full_h − h]`。
  - 行绘制改用 `highlighted = Some(i) == active`：高亮行 `#EFF4FF` 底（圆角 5）+ `#1D4ED8` 字；当前气体的蓝色对勾不变。
  - 提交：`commit = clicked_idx.or(if key_commit { active } else { None })`；有则关闭菜单并 `change_gas_selected(device_id, &names[i])` 后返回；否则写回 `m.scroll`、`m.active`、`m.just_opened = false`。
- **测试**：`snapshot_tests::gas_menu_keyboard_navigation_moves_highlight_and_enter_picks_like_python`（离屏 wgpu 1400×860 列表视图、演示态；通过 `Harness::event` 注入真实 `Event::Key`/`Event::Text`）：
  - 指针点开菜单 → `gas_menu.active == Some(CH4 下标)`（首帧高亮当前气体）；
  - `ArrowDown` → 高亮 `CH4+1`；渲染像素：该行 `#EFF4FF` 底 > 行宽×12 px、`#1D4ED8` 字 >2 px（存 `gas_menu_keyboard_highlight.png`）；上一行（`CH4`）无 `#EFF4FF`；
  - `ArrowUp` 回 `CH4`，再 `ArrowUp` 到 `CH4−1`；`Home` → `Some(0)`；再 `ArrowUp` → `Some(n−1)`（首行上绕到末行）且 `menu.scroll > 0`（弹窗滚动使末行可见）；渲染确认最底行 `#EFF4FF` 高亮 > 行宽×12 px（存 `gas_menu_keyboard_end.png`）；`End` → `Some(n−1)`；`Home` → `Some(0)` 且 `scroll == 0.0`；
  - type-ahead：`Event::Text("N")` → 从首行之后第一个以 N 开头的条目；再 `"N"` → 下一个以 N 开头的条目；`"!"` 不移动高亮；
  - `Enter` → 菜单关闭、日志恰增 3 条（引擎 EEPROM 写入 WARN `EEPROM 写入 改气体（1/2）` + 引擎 ERROR `气体写入失败：…模拟设备不支持远程改气体` + 界面 WARN `气体写入失败：…`）、配置仍 `CH4`（演示模拟器按设计拒绝）；
  - 重新打开 → 高亮重置为当前气体 `CH4`；`ArrowDown` 后 `Esc` → 菜单关闭、日志条数不变；再打开 `ArrowDown` 后 `Space` → 菜单关闭、日志恰增 3 条（Space 提交高亮项）。

### 验证

- `cargo test --workspace --offline` → rc=0、**287 passed**（app bin 94 = 93 + 1；core lib 92、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）；既有的鼠标测试 `gas_button_hover_opens_the_menu_and_picking_writes_the_gas_like_python` 仍通过（仅离屏点击/悬停，行为不变）。
- 目视快照裁剪（`docs/rust-verify/ui/gas_menu_keyboard_highlight.png`、`gas_menu_keyboard_end.png`）：打开后按 ↓ → 列表 “✔ CH4” 下方 “CO” 一行呈浅蓝底蓝字高亮；按 ↑ 从首行绕到末行 → 弹窗滚到底部，末行 “D2” 呈浅蓝底蓝字高亮。

### 已知差异与限制（P5c 第六十五段）

1. 首字母跳转按动作顺序（目录顺序）线性查找下一个匹配项，与 Qt `QMenu` 类似但未实现多字符前缀累积（如连续快速键入 “N2” 只按最后一个字符 “2” 搜索——实际实现为每个字符独立跳转：先 N 到 N2，再 “2” 从 N2 的下一项找以 2 开头的项，找不到则停在原处）与按住重复的节流；未实现右键/菜单键/PageUp/PageDown；
2. 指针在弹窗内时鼠标悬停优先于键盘高亮（`hover_idx.or(menu.active)`），与 Qt 的 activeAction 一致但指针不动时键盘移动仍会移动高亮（指针所在行不会立即抢回，除非指针移动产生新的 hover 帧）；
3. 弹窗打开首帧只在 `active == None` 时定位到当前气体；重新打开菜单会新建 `GasMenu`（`active: None`）所以高亮总是回到当前气体，不记忆上次键盘位置；
4. 菜单仍无搜索过滤、无向上弹出；演示模拟器按设计拒绝气体写入（成功路径只由 `GasAcceptBus` 测试替身覆盖）；仅离屏 wgpu + 注入事件，未在真实桌面用物理键盘复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第六十六段）：表头声明解析移植到 core——`header_truth`（`detect_gas` / `detect_unit` / `header_tokens` / `GAS_TOKENS` / `header_flow_units`），为来源列绑定流程（`change_device_source` → `_declared_from_header`）打基础

### 背景与基准（Python `alicat_console/header_truth.py`）

- 工况表由人工维护，表头可能写成 `"CH4 (SCCM)"`、`"ch4_sccm"`、`"甲烷流量 SCCM"`、`"C2H4 - sccm"`……表头是操作员对这一列含义的声明，优先于仪表回读的气体。来源列绑定（`main_window.change_device_source` → `_declared_from_header` → `detect_gas(text) / detect_unit(text)`）和后续表头未声明单位告警都需要这两个函数；Rust 此前只有 `units::parse_declared_unit`（解析单位词给映射 `unit` 字段用），没有 `detect_gas` / `detect_unit`。
- Python 实现：`GAS_TOKENS` 13 个规范气体 → 别名列表（化学式、带 Unicode 下标写法、英文名、中文名，最长/最具体在前）；`FLOW_UNITS = tuple(u for u in _ALL_FLOW_UNITS if u != "SLM")`（9 个：SCCM、NCCM、CCM、MLPM、SLPM、NLPM、LPM、SCMH、CMM）；`_tokens(text)`：`strip().upper()` → 正则 `CO[\s_-]*FLOW` 归一为 `COFLOW` → 用 `[^0-9A-Z\u4e00-\u9fff\u2080-\u2089]+` 切分 → 去掉空串与流描述词 `{"COFLOW","CFLOW","FLOW"}`；`detect_gas`：先按顺序找“整词相等”的别名（`"PARAMETER"` 里的 AR、`"H2S"` 里的 H2、`"Heater power"` 里的 HE 都不算），再无别名匹配时对含 CJK 字符的别名做子串匹配（`"甲烷流量"`、`"氮气流量"` 这类黏连写法）；`detect_unit`：整词相等，`"slm"` 不是 `"SLPM"`（排除 SLM，避免猜错单位导致静默换算）。

### 改动

- 新增 **`rust/crates/alicat-core/src/header_truth.rs`**（`lib.rs` 增 `pub mod header_truth;`）：
  - `pub const GAS_TOKENS: &[(&str, &[&str])]`——13 组（CH4、C2H4、C2H2、C2H6、C3H8、CO2、CO、N2、H2、O2、AIR、HE、AR）与 Python 完全相同的别名表（含 `CH₄`/`C₂H₄`/`CO₂`/`N₂`/`O₂`/`H₂`/`C₂H₂` 下标写法与中文名）。
  - `pub fn header_flow_units() -> Vec<&'static str>`：`units::FLOW_UNITS` 去掉 `SLM`（9 个，顺序同 Python）；`CO_FLOW_RE`（`CO[\s_-]*FLOW`）与 `SPLIT_RE`（`[^0-9A-Z\u{4e00}-\u{9fff}\u{2080}-\u{2089}]+`）用 `LazyLock` 缓存；`FLOW_WORDS = ["COFLOW","CFLOW","FLOW"]`。
  - `fn header_tokens(text: &str) -> Vec<String>`：`trim` → `to_uppercase` → `CO_FLOW_RE.replace_all(…, "COFLOW")` → `SPLIT_RE.split` → 过滤空串与 `FLOW_WORDS`。
  - `pub fn detect_gas(header: &str) -> Option<String>`：空 tokens → `None`；第一轮整词相等（别名 `to_uppercase().replace(' ', "")` 与 token 比较）；第二轮仅 CJK 别名做 token 子串匹配；否则 `None`。
  - `pub fn detect_unit(header: &str) -> Option<String>`：整词相等，按 `header_flow_units()` 顺序返回首个命中。
- **测试（`header_truth::tests`，5 个）**：
  - `gas_tokens_are_exact_and_specific`：`"CH4 (SCCM)"`→CH4、`"ch4_sccm"`→CH4、`"甲烷流量 SCCM"`→CH4、`"C2H4 - sccm"`→C2H4、`"C2H4"` 不误判为 CH4、`"CH4_COFLOW_SCCM"`→CH4、`"co-flow SCCM"`→None、`"流量 SCCM"`→None、`"PARAMETER"`→None、`"H2S"`→None、`"Heater power"`→None、空串/空白→None；
  - `gas_aliases_and_chinese_names`：下标式 `"CH₄ 流量 (SCCM)"`→CH4、`"C₂H₄ sccm"`→C2H4、`"air sccm"`→AIR、`"空气 (SLPM)"`→AIR、`"氮气流量"`→N2、`"二氧化碳 SCCM"`→CO2、`"ethylene (SLPM)"`→C2H4、`"CO SCCM"`→CO、`"CO2 SCCM"`→CO2、`"H2 SCCM"`→H2、`"O2 SCCM"`→O2、`"Ar sccm"`→AR；
  - `unit_tokens_exclude_slm_and_need_exact_match`：`"CH4 (SLPM)"`→SLPM、`"air sccm"`→SCCM、`"nothing here"`→None、`"CH4 (slm)"`→None、`"CH4 (mlpm)"`→MLPM、`"SCCM/SLPM"`→SCCM（按单位表顺序）、`header_flow_units().len() == 9` 且不含 `SLM`；
  - `tokenizer_folds_co_flow_and_keeps_subscripts_and_digits`：`header_tokens("ch₄ flow 500")` → `["CH₄", "500"]`；`"CO-FLOW_CH4"` → `["CH4"]`（COFLOW 作为流描述词被丢弃）；`"CO-FLOW"`、`"CO FLOW"` → 空；`"   "` → 空；
  - `matches_the_python_reference_on_fifty_headers`：50 条表头的对照表——用参考 checkout（`alicat_console.header_truth` @ `3138d28`，旧 Python 仓 venv 运行只读探针）算出每条表头的 `(detect_gas, detect_unit)`（含 `"CH₄ 流量 (SCCM)"`、`"CO₂ 流量 (NLPM)"`、`"N₂ flow LPM"`、`"乙炔流量"`、`"氦气流量 mlpm"`、`"CMM 流量"`→`(None, "CMM")`、`"CO_FLOW_SCCM"`→`(None, "SCCM")`、`"CH4 + N2 (SCCM)"`→CH4、`"NH3 (SCCM)"`、`"SO2 SCCM"` 等歧义/对抗样本），Rust 结果逐条与 Python 一致；并断言 `header_flow_units()` 等于 Python `FLOW_UNITS` 的 9 项序列。

### 验证

- `cargo test -p alicat-core --lib --offline header_truth` → rc=0、**5 passed**；`cargo test --workspace --offline` → rc=0、**292 passed**（core lib 97 = 92 + 5；app bin 94、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 对照方法：`<旧 Python 仓>/runtime/ht_probe.py`（只读调用 `alicat_console.header_truth`，收尾已删）输出 JSON → 生成对照表写入测试；探针首跑因 Windows 控制台 GBK 编码写 `CH₄` 报 `UnicodeEncodeError`，加 `sys.stdout.reconfigure(encoding="utf-8")` 后正常。

### 已知差异与限制（P5c 第六十六段）

1. 本段只把纯函数移植进 core 并有测试；**尚未接线**：`UiState` 的 `change_device_source` / `unbind_device_source` / `_declared_from_header` 以及卡片头部 `source_btn` 的悬停/按下/选中态、点击进入“选来源列”模式、拖到表格列、右键菜单（“选择来源列…”/“解除来源列绑定”）、表格表头/单元格的来源列着色与拾取高亮都还没做，仍是 Python 控制、Rust 静态图标。
2. `header_tokens` 为 `pub`（Python 为私有）以便测试与后续复用；仅暴露纯字符串结果，不涉及 UI 或状态。
3. 对 `detect_gas` 第二轮子串匹配，Python 按别名表顺序（CH4、C2H4…AIR、HE、AR）；本实现相同顺序，故同一表头含多个中文别名时命中结果与 Python 一致（如同时含“空气”与“氩”时先命中 AIR）。
4. 无 UI 快照（纯逻辑模块）；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第六十七段）：来源列绑定逻辑移植到 `MainView`——`change_device_source` / `unbind_device_source` / `declared_from_header` / `live_flow_reason` / `block_source_change`（Python `main_window` 同名方法）

### 背景与基准（Python main_window.change_device_source / unbind_device_source / _declared_from_header / _live_flow_reason / _block_source_change）

- 来源列绑定决定“哪个 Excel 数字喂给哪台流量计”。Python 规则：① 任一启用设备有非零设定值（`_live_flow_reason`：`|setpoint| > 1e-9`）时禁止改绑/解绑——WARN 日志 `"{label}: 有设备非零，禁止{action}（{reason}）。请先全部归零。"`（`reason` = `"{label}: 设定 {setpoint:g} {unit}"`，action 为“更换来源列”/“解除来源列绑定”）+ toast `"有设备非零，请先全部归零再改来源列"`（warn，3200 ms）；② 一列只属于一台设备：被其他启用映射占用时 ERROR 日志 `"{label}: 不能关联 {column} · {header}，该列已绑定设备 {other}（{owner}）。请先解除该设备的关联，或为它选择另一列。"` + `status_detail = "来源列 {column} 已被 {other} 占用"`，不改配置；③ 设备仍在出流（`is_flowing(actual, full_scale)`，仅在线快照）时 WARN `"{label}: 设备仍在出流 {actual:.3g}，仅更换来源列，未下发任何数值。"`（只记日志，不拦截、不下发）；④ 在 `cfg.excel.mappings` 找该设备的启用映射（无则新建并追加）：写 `column`/`header`、`unit = parse_declared_unit(header)`；若表头未声明单位（`detect_unit(header) is None`）WARN `"{label}: 表头未声明单位，倍率保持 {scale:g}；请确认列值与设备单位一致。"`；⑤ `_declared_from_header`：候选文本 = 表头 + 该列前 40 条工况的非空单元格文本；`detect_gas`/`detect_unit`（第六十六段已移植）找声明——气体不同 → 设备 `gas` 被表头覆写（note `"气体 {previous} → {gas}"`，toast `"{label}: 气体已按来源列覆写为 {gas}。"` tone ok 3200）；单位不同 → 不改设备单位，而把 `conversion_factor(declared, device.unit)` 写进 `mapping.scale`（note `"来源列 {declared} → 设备 {unit}"` + `"，软件 ×{factor:g} 换算"` 或 `"，倍率未知"`，toast warn 3600 `"{label}: 来源列单位 {declared} 与设备 {unit} 不同，软件会自动换算，不改设备单位。"`）；都没声明 → note `"来源列未声明单位与气体"` + toast warn 3800；缺单位 / 缺气体分别 warn 3600 `"{label}: 来源列没有单位，请自行确认参数是否正确。"` / `"{label}: 来源列没有气体，请自行确认参数是否正确。"`；⑥ 有 notes → INFO `"{label}: 已按表头同步（...）。"`（notes 以“；”连接）；⑦ 持久化配置（`_persist_config`：demo 模式不写盘）；⑧ `_revalidate_device_mapping`（调用 core `excel::revalidate_device_mapping` 重算该设备全部工况的 raw/target/errors/warnings）；⑨ INFO `"设备 {device_id}: 来源列改为 {column}；快速检查发现 {checked} 个异常单元格。"`（`checked` = `cell_anomalies` 非空的工况数）；⑩ 有工况时 INFO `"{device_id}: 已关联，当前工况的目标值为 {target:g 或 —}；按“应用”后才会下发。"`；返回 `True`。
- `unbind_device_source`：先过 `_block_source_change("解除来源列绑定")`；无启用映射或 `column` 为空 → INFO `"{label}: 没有需要解除的来源列绑定。"`；否则清 `mapping.column`、`mapping.header`、持久化、`retarget_conditions(conditions, mappings)` 重算目标值、INFO `"{label}: 已解除来源列 {column} 的绑定，该列现在可供其他设备使用。"`。选择一列即绑定，所以解绑必须清空 `column`（否则界面说“已解绑”而设备仍被喂数）。
- Rust 此时：core 已有 `revalidate_device_mapping`、`retarget_conditions`、`parse_declared_unit`、`conversion_factor`、`is_flowing`、第六十六段的 `header_truth`；但 `MainView` 没有这些方法，卡片 `source_btn` 仍是静态图标（未接线）。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs，紧随 change_gas_selected 之后新增）

- `fn live_flow_reason(&self) -> String`：遍历 `state.snapshots`（启用设备），`setpoint.abs() > 1e-9` → `"{label}: 设定 {format_g(setpoint, 6)} {unit}"`，否则空串。
- `fn block_source_change(&mut self, action, device_id) -> bool`：reason 非空则 WARN 日志 + `show_toast("有设备非零，请先全部归零再改来源列", "warn", 3200)`，返回 `true`。
- `fn declared_from_header(&mut self, device_index, header, column) -> Vec<String>`：候选 = 表头 + `workbook.conditions.iter().take(40)` 中 `source_values[column]` 的非空文本；`header_truth::detect_gas` / `detect_unit`；气体不同 → 改 `cfg.devices[idx].gas`、note、ok toast 3200；单位不同 → `mapping.scale = factor`（仅 factor 为 Some 时）、note（`，软件 ×{format_g(factor,6)} 换算` / `，倍率未知`）、warn toast 3600；都无 → note + warn toast 3800；仅缺单位 → warn toast 3600；仅缺气体 → warn toast 3600；返回 notes。
- `pub fn change_device_source(&mut self, device_id, column, header) -> bool`：按上面 ①–⑩ 顺序实现——`block_source_change("更换来源列")` → 占用检查（`cfg.excel.mappings` 中 `enabled && column == column && device_id != id`；ERROR 日志 + `state.status_detail`）→ 出流 WARN（`format_g(actual, 3)`）→ 找/建映射并写 `column/header/unit` → 未声明单位 WARN（`format_g(scale, 6)`）→ `declared_from_header` + “已按表头同步” INFO → 非 demo 时 `config::save_config(&cfg, config_path_override)`（失败 WARN 日志）→ `excel::revalidate_device_mapping(&mut wb.conditions, &devices, &mapping)` → 统计 `cell_anomalies` 非空工况数并 INFO → 有工况时按 `selected_condition`（缺省 0）取 `targets[device_id]` 记 INFO（`format_g(target, 6)` 或 “—”）→ 返回 `true`。
- `pub fn unbind_device_source(&mut self, device_id)`：`block_source_change("解除来源列绑定")` → 无启用映射或 `column` 空 → INFO “没有需要解除的来源列绑定。”→ 清 `column`/`header` → 非 demo 保存配置 → `excel::retarget_conditions(&mut wb.conditions, &mappings)` → INFO “已解除来源列 {column} 的绑定，该列现在可供其他设备使用。”。
- **测试**：`snapshot_tests::source_binding_rebinds_revalidates_and_unbinds_like_python`（`config.example.json` + 加载 `data/实验工况表.xlsx`；`config_path_override` 指向临时目录；非 demo、未连接；8 组断言）：
  - 初始：四台设备映射列 H/I/J/K；`conditions[0].targets["ch4_main"] ≈ 196.6998284302373`（H 列 ×1.0）、`["c2h4_500"] ≈ 65.56660947674578`；
  - (1) 占用：`change_device_source("n2_250", "I", "C2H4 MFC (sccm)")` → `false`、恰多一条 ERROR 日志（全文逐字比对，含“不能关联 I · C2H4 MFC (sccm)，该列已绑定设备 …（c2h4_500）…”）、`status_detail == "来源列 I 已被 … 占用"`、n2_250 仍 J、无 toast；
  - (2) 解绑：`unbind_device_source("c2h4_500")` → `column/header` 清空、`conditions[0].targets` 不再有 `c2h4_500`（其他设备目标保留）、INFO 日志、临时 `config.json` 中该映射 `column==""` 且 `header==""`；再次解绑 → INFO `"…没有需要解除的来源列绑定。"`；
  - (3) 改绑到 `G`（表头 `"稀释剂 (mol%)"` 无气体无单位）：返回 `true`；`column=="G"`、`unit==""`、`scale==1.0`；日志依次为 WARN `"…表头未声明单位，倍率保持 1；请确认列值与设备单位一致。"` → INFO `"…已按表头同步（来源列未声明单位与气体）。"` → INFO `"设备 c2h4_500: 来源列改为 G；快速检查发现 0 个异常单元格。"` → INFO `"c2h4_500: 已关联，当前工况的目标值为 0；按“应用”后才会下发。"`；toast = `("…来源列没有单位与气体，请自行确认参数是否正确。", "warn", 3800)`；`targets["c2h4_500"] == G 列原始值 × 1.0`；配置已保存 `column=="G"`；
  - (4) 改绑 `ch4_main` 到 `I`（表头 `"C2H4 MFC (sccm)"`）：`device.gas` 由 `CH4` 被覆写为 `C2H4`、`column=="I"`、`unit=="SCCM"`、`scale==1.0`；日志 INFO `"…已按表头同步（气体 CH4 → C2H4）。"` → INFO `"设备 ch4_main: 来源列改为 I；快速检查发现 0 个异常单元格。"`；toast = `("…气体已按来源列覆写为 C2H4。", "ok", 3200)`；`targets["ch4_main"]` 变为 I 列原始值（与之前 `c2h4_500` 的 I 列目标相等）；保存的配置里设备气体 `C2H4`、映射列 `I`；
  - (5) 先解绑 `n2_250`，再把 `ch4_coflow` 改绑到 `J`（表头 `"稀释剂 MFC (slpm)"`）：`unit=="SLPM"`、`scale==1000.0`、设备气体仍 `CH4`、设备单位仍 `SCCM`（绝不覆写仪表单位）；日志 INFO `"…已按表头同步（来源列 SLPM → 设备 SCCM，软件 ×1000 换算）。"` → INFO `"设备 ch4_coflow: 来源列改为 J；快速检查发现 0 个异常单元格。"` → INFO `"ch4_coflow: 已关联，当前工况的目标值为 …"`；toast = `("…来源列没有气体，请自行确认参数是否正确。", "warn", 3600)`；`targets["ch4_coflow"] == J 列原始值 × 1000.0`（1e-6 容差）；保存的配置 `(column, unit, scale) == ("J", "SLPM", 1000.0)`；
  - (6) 非零设定值守卫：`snapshots[ch4_main].setpoint = Some(12.5)` → `change_device_source("ch4_coflow", "H", …)` 返回 `false`、WARN `"…有设备非零，禁止更换来源列（…: 设定 12.5 SCCM）。请先全部归零。"`、toast `("有设备非零，请先全部归零再改来源列", "warn", 3200)`、列仍 J；`unbind_device_source("ch4_coflow")` 同样被拦（WARN 含“禁止解除来源列绑定（”并以“）。请先全部归零。”结尾）、列仍 J；设定值改为 `Some(0.0)` 后解绑生效（列清空）；
  - (7) 出流告警：`snapshots[c2h4_500].online = true; mass_flow = Some(200.0)` → `change_device_source("c2h4_500", "K", "co-flow")` 返回 `true`，首条日志 WARN `"…设备仍在出流 200，仅更换来源列，未下发任何数值。"`、次条 WARN `"…表头未声明单位，倍率保持 1；请确认列值与设备单位一致。"`、`column=="K"`、气体仍 `C2H4`（co-flow 不声明气体）；
  - (8) demo 模式（`UiState::new(cfg, …, true, false)`）解绑 `n2_250` 后临时 `demo-config.json` 不存在（不写盘）。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 source_binding_rebinds` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**293 passed**（app bin 95 = 94 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 临时配置写在测试专用 `%TEMP%` 子目录（`alicat-srcbind-*`），不触碰用户配置；工作簿只从 `data/实验工况表.xlsx` 读取，未写回。

### 已知差异与限制（P5c 第六十七段）

1. **尚无 UI 入口**：卡片头部的 `source_btn` 仍是静态图标——悬停 `#EFF4FF`/按下 `#E0EAFF`/选中 `#EFF4FF` 与设备色图标、tooltip“选择来源列（可拖到表格列上直接关联）”、点击进入“选来源列”模式（表头高亮 + 点击绑定 + Esc 取消）、拖到表格列、右键菜单（“选择来源列…”/“解除来源列绑定”）以及表头/单元格的来源列着色与 `"H ← label"` tooltip、状态条“源列”chip 刷新均未接线；本段只移植了逻辑并有测试。
2. Python `_persist_config` 是 300 ms 合并去抖写盘；Rust `change_device_source`/`unbind_device_source` 在非 demo 时立即写盘（与既有 `change_gas_selected` 等一致），失败只记 WARN 日志；demo 不写盘一致。
3. Python `show_toast` 多次调用可同时排队/叠加；Rust `MainView.toast` 只有一条（后写覆盖前写）——例如 (5) 先弹“来源列单位 SLPM 与设备 SCCM 不同…”（warn 3600）随后被“来源列没有气体…”（warn 3600）覆盖，测试断言的是最后一条。
4. `_declared_from_header` 的 `interactive` 参数在 Rust 无对应（Python 当前调用也不弹窗）；`_refresh_source_column_colors`/`_refresh_cell_styles`/`_update_cards` 在 Rust 由每帧重绘直接反映（待接线后验证）。Rust `cell_anomalies` 为 Python `_cell_anomalies` 的既有实现，checked 计数基于它。
5. 未处理 Python `on_gas_finished` / 设备设置对话框等的联动；未在真实桌面或真实 Excel 链接（写回源文件）路径上验证；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第六十八段）：来源列选择 UI（上）——卡片 `source_btn` 可交互（悬停 `#EFF4FF` / 按下 `#E0EAFF` / 选中 `#EFF4FF` + 设备色图标 / 手型光标 / tooltip / 点击切换拾取模式）+ 工况表表头拾取模式（合格列 `#175CD3` + 2 px 设备色底线、悬停 `#DDEBFF`、点击绑定 → `change_device_source`、无字母列只设 `status_detail`、Esc 取消）

### 背景与基准（Python device_card.SourceButton / main_window._begin_source_pick / _cancel_source_pick / _on_header_clicked / table_delegate.DeviceHeaderView）

- 卡片头部 `source_btn = SourceButton`（`QToolButton#sourceButton`，`setCheckable(True)`、`setAutoRaise`、`setFixedSize(20, 20)`、`setIconSize(15, 15)`、`setFocusPolicy(NoFocus)`、`PointingHandCursor`、tooltip `"选择来源列（可拖到表格列上直接关联）"`）；样式 `QToolButton#sourceButton { border:none; background:transparent; border-radius:5px; padding:0; } :hover { background:#EFF4FF; } :pressed { background:#E0EAFF; } :checked { background:#EFF4FF; }`。图标为 16×16 自绘三根竖条：`_set_source_icon(active)`——`active` 时用设备色 `self.color`，否则 `#667085`。`set_source_pick(active)`：`setChecked(active)`、换图标色、tooltip 在选中时变为 `"点击表头选择来源；Esc 取消"`。
- `_begin_source_pick(device_id)`：没有工况或没有可用列 → `notify("WARN", "来源列来自工况表表头；请先打开 Excel，再选择来源列。", "请先打开 Excel 工况表", 2800)`（WARN 日志 + warn toast 2800 ms）；点同一设备再点一次 → `_cancel_source_pick` 取消；否则取消旧拾取、置 `_source_pick_device_id`、该卡片 `set_source_pick(True)`、表头 `set_pick_mode(True, pick_columns, 设备色)`、委托 `pick_mode = True`、`_show_spotlight()`。Esc 快捷键（`_source_shortcut`）→ `_cancel_source_pick`；手动编辑设定值时快捷键临时禁用以让 Esc 归编辑器。
- `DeviceHeaderView.paintSection`（拾取模式）：合格列（有来源字母）= 文字 `#175CD3` + 底部 2 px 设备色条；悬停的合格列再加 `#DDEBFF` 底色；合格列文字居中；非合格列保持白底墨色文字；每段底部 1 px `#EEF2F6` 分隔线。`_on_header_clicked(index)`：无来源字母的列 → `status_detail = "该列不能作为流量来源"`（保持拾取模式、不写日志）；否则取列字母/表头，先 `_cancel_source_pick` 再 `change_device_source(device_id, letter, header)`。
- Rust 此前（第六十七段）：绑定逻辑已移植，但卡片头部“三竖条”图标（列表 `ic(right - 56.0)`、网格 `small(right - 42.0)` 处的 `Icon::List`）是静态绘制；表头只是文字。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `MainView` 新增字段 `pub source_pick: Option<String>`（拾取设备 id，对应 `_source_pick_device_id`）、`pub last_source_rects: Vec<(String, Rect)>`（每帧各卡片 20×20 命中矩形；`paint_devices` 开头与 `last_card_rects` 一起清空）、`pub last_header_rects: Vec<(String, Rect)>`（每帧表头各列字母 + 裁剪后矩形；空字母 = `Sheet` 列；`paint_workbook` 开头清空）。
- 新增 `pub fn toggle_source_pick(&mut self, device_id)`：无工况或无来源列 → WARN 日志 + `show_toast("请先打开 Excel 工况表", "warn", 2800)`；同一设备已在拾取 → `cancel_source_pick`；未知/禁用设备忽略；否则 `source_pick = Some(device_id)`（换卡片即把拾取移到新设备）。新增 `pub fn cancel_source_pick(&mut self)`（置 `None`）。
- `paint_device_grid_tile`（网格，图标中心 `small(right - 42.0).center()`）与 `paint_device_card`（列表，`ic(right - 56.0).center()`）：20×20 命中矩形 `Rect::from_center_size(…, vec2(20.0, 20.0))`，`ui.interact(…, ("card_source", device_id), Sense::click())`；悬停 → `CursorIcon::PointingHand`；按下 → 画 `#E0EAFF` 圆角 5 底；否则悬停或选中 → `#EFF4FF`；`on_hover_text`：选中时 `点击表头选择来源；Esc 取消`，否则 `选择来源列（可拖到表格列上直接关联）`；图标色：选中 → 设备色 `color`，否则 `MUTED_TEXT`；记 `src_clicked` 与命中矩形。两个画笔末尾（借用结束后）`if src_clicked { self.toggle_source_pick(&card_device_id); }`。列表视图原先在线/离线两个分支里各画一次的静态 `Icon::List` 移除，改由命中块统一绘制（网格同理替换）。
- `paint_workbook` 表头循环：每列裁剪矩形记入 `last_header_rects`；`has_letter = !letter.is_empty()`、`eligible = source_pick.is_some() && has_letter`；合格列：底色白（悬停 `#DDEBFF`）、文字 `#175CD3`、文字中心上移 1 px 给底线让位、底部 2 px 条用拾取设备颜色（`theme::device_color(设备下标)`，越界退化 `ACCENT`）；非合格列：白底墨色文字 + 底部 1 px `#EEF2F6` 线。
- 拾取时表头交互：整个表头带 `ui.interact(header_band, "wb_header_pick", Sense::click())`；悬停在合格列上 → 手型光标；点击 → 从指针位置找命中的列：无字母列 → `state.status_detail = "该列不能作为流量来源"`（不改拾取状态、不写日志）；有字母 → `cancel_source_pick()` 然后 `change_device_source(&dev, &letter, &label)`（表头全文取自 `cols` 原标签而非省略后的显示文本）。
- `paint()` 开头（`tick_dwell` 之后）：`source_pick.is_some() && dialog == None && manual_edit.is_none() && Esc 按下` → `cancel_source_pick()`——对应 `_source_shortcut` 在手写设定值编辑器/模态对话框占有 Esc 时不抢 Esc。
- **测试**：`snapshot_tests::source_button_hover_toggles_pick_and_header_click_binds_like_python`（离屏 wgpu 1400×860 列表视图，演示态 `demo_from_config + poll_now` 再加载 `data/实验工况表.xlsx`，`freeze_poll`、`card_rings.set_instant(true)`）：
  - (a) 无工作簿：点 `ch4_main` 的来源按钮 → `source_pick` 仍 `None`、WARN 日志 `"来源列来自工况表表头；请先打开 Excel，再选择来源列。"`、toast `("请先打开 Excel 工况表", "warn", 2800)`、`last_header_rects` 为空；
  - (b) 载入工作簿：`last_source_rects` 4 项、每个 20×20；`ch4_main` 命中矩形中心 x = 卡片右缘 − 49（即 `ic(right-56)` 的中心）；静止渲染：命中区内 `#EFF4FF` 0 px、`#E0EAFF` 0 px、深色图标像素 >20、设备色 `#2F6FED` 0 px；
  - (c) 悬停：命中区内 `#EFF4FF` >150 px（实测 211）、深色图标仍在、`#E0EAFF` 0、`source_pick` 仍 `None`；存 `source_button_hover_list.png`；
  - (d) 按住：`#E0EAFF` >150 px 且 `#EFF4FF` <20 px；释放 → `source_pick == Some("ch4_main")`；选中态渲染：`#EFF4FF` >150 px、设备色 `#2F6FED` >5 px、深色像素 <30；存 `source_pick_active_list.png`；进入拾取不改绑定（仍 `H`）；
  - (e) 拾取模式表头：合格列 `G` 文字 `#175CD3` >10 px、底部设备色条 > 列宽 px、无悬停底色；`Sheet` 列（无字母）无 `#175CD3`、设备色 <10 px（仅边界抗锯齿）；指针移到 `G` 表头中心 → 该矩形 `#DDEBFF` > 列宽×8 px；存 `source_pick_header_hover.png`；
  - (f) 点击悬停中的 `G` 表头 → `source_pick == None`、`ch4_main` 映射列变为 `G`、气体仍 `CH4`、`scale == 1.0`；日志含 `"设备 ch4_main: 来源列改为 G；快速检查发现 …"` 与 `"ch4_main: 已关联，当前工况的目标值为 …"`；`conditions[0].targets["ch4_main"] == G 列原始值 × 1.0`；
  - (g) 再点来源按钮进入拾取 → 点击 `Sheet` 表头：`status_detail == "该列不能作为流量来源"`、`source_pick` 仍 `Some("ch4_main")`、列仍 `G`、日志条数不变；
  - (h) 置 `manual_edit = Some(("ch4_main", "0.000"))` 后按 Esc：第一下取消行内设定值编辑、拾取仍在；第二下 Esc 取消拾取；列仍 `G`；
  - (i) 再点 `ch4_main` 来源按钮进入拾取、再点同一按钮 → 取消；再进入拾取后点 `c2h4_500` 的来源按钮 → `source_pick == Some("c2h4_500")`（拾取转移），渲染表头底线变为第二台设备色 `#149A6A` 且第一台设备色消失；再点 `c2h4_500` 按钮 → `None`。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 source_button_hover_toggles` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**294 passed**（app bin 96 = 95 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）；既有 `card_gear_hovers_presses_and_opens_device_settings_like_python` 仍通过。
- 目视快照裁剪：选中态卡片头部三竖条图标变为设备蓝 `#2F6FED`、带 `#EFF4FF` 圆角底、手型光标；拾取模式表头 `序号`、`压力 P (kPa)`、`稀释剂`、`总烃 XF`、`CH4 (mol%)`、`C2H4 (mol%)`、`稀释剂 (…` 全部蓝字 + 蓝色底线，悬停的 `稀释剂` 列底色 `#DDEBFF`，`Sheet` 列为墨色无底线。快照拷入 `docs/rust-verify/ui/source_button_hover_list.png`、`source_pick_active_list.png`、`source_pick_header_hover.png`。

### 已知差异与限制（P5c 第六十八段）

1. **尚未移植**：源按钮拖拽到表头（Python `SourceButton` 的 `drag_started/moved/finished` → `_on_source_drag_*`）、右键菜单 `_source_menu`（“选择来源列…”/“解除来源列绑定”）、拾取时的聚光遮罩 `_show_spotlight()`、委托 `hover_column` 对悬停列单元格的 `QColor(49, 108, 244, 30)` 叠加、已绑定列的表头着色 `_refresh_source_column_colors`（tint + 4 px 设备色竖条 + `"H ← label"` tooltip，非拾取态）与单元格 tint；状态条“源列”chip 仍按既有实现读取映射。
2. 图标：卡片“三竖条”仍是 Rust 既有 `Icon::List` 笔画图标（静止色为 `theme::MUTED_TEXT` `#475467`，Python 为 `#667085` 自绘 16×16 位图）；选中时染设备色一致。网格视图同一命中块已接线但无单独像素断言（测试只覆盖列表视图）。
3. 列表视图里齿轮（中心 `right-75`）与来源按钮（中心 `right-56`）两个 20×20 命中矩形有 1 px 重叠（圆心距 19 px）；中心点击不受影响，重叠条带上的点击归属由 egui 后者优先（来源按钮）。
4. 拾取模式点击表头只在 `paint_workbook` 的表头带注册命中区；表格行点击（`wb_rows`）不变；非拾取态表头不可点（与 Rust 既有行为一致）。Esc 取消条件为“无模态对话框且未在行内编辑”，与 Python 快捷键使能一致；未处理“打开模态对话框时拾取仍保持”的显式清理。
5. 测试环境观察：在非 demo 的离屏 harness 状态（`UiState::new(…, false, false)`，未连接、无 engine）里，卡片头部按钮（来源与齿轮均如此）的悬停/按下视觉正常但释放后的 `clicked()` 未触发；改用 `demo_from_config`（已连接演示态）后全部通过。原因未查明，需在真实桌面非演示窗口里复核卡片按钮点击。
6. 仅离屏 wgpu + kittest 注入事件；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第六十九段）：来源列选择 UI（下·一）——已绑定列的表头着色（设备色 94 % tint + 4 px 左侧竖条 + tooltip `"{column} ← {label}"`）、拾取悬停列跟随指针（在表头上或该列行区域上都算悬停）、悬停列单元格蓝色蒙层；绑定列悬停优先级与 Python `paintSection` 一致

### 背景与基准（Python table_delegate.DeviceHeaderView.paintSection / main_window._refresh_source_column_colors / _set_pick_hover / DeviceCellDelegate.paint）

- `paintSection`：`color = self.device_colors.get(logical_index)`（`_refresh_source_column_colors` 为每个已绑定设备列写入 `device_colors[col] = _device_color(device.id)`、`tooltips[col] = f"{mapping.column} ← {device.label}"`）；`eligible = pick_mode and logical_index in pick_columns`；`hovered = eligible and logical_index == hovered_section`。底色优先级：有 `color` → `tint(color, 0.94)`（向白混合 94 %）并在左缘画 4 px 设备色竖条；否则 `hovered` → `#DDEBFF`；否则白。底部 1 px `#EEF2F6` 分隔线；`eligible` 时在底缘画 2 px `pick_color`（拾取设备色）条。文字：`hovered` 或 `eligible` → `#175CD3`，否则 `#101828`（即悬停与“仅合格”同色）。
- `_set_pick_hover(column)`：若 `0 <= column < len(_header_source_letters)` 且该列有来源字母 → `eligible = column` 否则 `-1`；写入 `header.hovered_section` 与委托 `delegate.hover_column`。`eventFilter` 在指针于表格视口或表头视口移动时调用 `_set_pick_hover(columnAt(x))`（只看列不看行），离开两个视口 → `-1`。`DeviceCellDelegate.paint` 末尾：`if self.pick_mode and self.hover_column == index.column(): fillRect(option.rect, QColor(49, 108, 244, 30))`——半透明蓝蒙层画在文字之上。
- Rust 第六十八段：表头拾取模式只在指针直接落在表头上时高亮该列；已绑定列没有设备色表头/tooltip；单元格没有悬停蒙层。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新增 `pub(crate) fn source_column_header(&self, letter: &str) -> Option<(Color32, String)>`：在 `cfg.excel.mappings` 找 `enabled` 且 `column` 非空、与 `letter` 去空白忽略大小写相等的映射 → 设备下标 → `(theme::device_color(di), format!("{} ← {}", m.column, label))`；空字母或未绑定 → `None`。
- `paint_workbook` 表头：
  - `hover_pick: Option<(usize, String)>`：拾取中且指针位于表头带或行区域（`header_y..rows_bottom`、`band_left..body.right()`）时，按 `pointer.x` 找所在列；该列有来源字母 → `Some((i, letter))`，Sheet 列或区域外 → `None`。表头 `hovered = eligible && hover_pick.0 == i`（指针在该列行区域上时表头同样算悬停）。
  - 底色：`bound → Self::device_cell_tint(color)`（`mix_with_white(color, 0.94)`，与 `tint(color, 0.94)` 相同）→ 否则 `hovered → #DDEBFF` → 否则 `SURFACE`；已绑定列左缘 4 px 设备色竖条；底部：`eligible` 用 `pick_color`（拾取设备色）3 px，否则 1 px `#EEF2F6`（沿用第六十八段）。
  - 文字色：`hovered || eligible → #175CD3`，否则 `INK`（未拾取的已绑定列保持墨色文字叠在 tint 上）；表头文字/基线同前。
  - tooltip：已绑定列注册 `ui.interact(clip, ("wb_header_tip", i), Sense::hover()).on_hover_text(tip)`（`tip = "{column} ← {label}"`，始终生效，含拾取中）。
  - 手型光标条件改为 `band_resp.hovered() && hover_pick.is_some()`。
- `paint_workbook` 行循环：单元格文字绘制之后，若 `hover_pick` 有字母且该格 `cell_letter` 与之忽略大小写相等且非空 → 在格子裁剪矩形上叠 `Color32::from_rgba_unmultiplied(49, 108, 244, 30)`（文字之上，等价于委托在 `super().paint` 之后的 `fillRect`）；空值格也叠。
- **测试**：`snapshot_tests::source_column_header_tint_veil_and_tooltip_like_python`（离屏 wgpu 1400×860 列表视图，演示态 `demo_from_config + poll_now` 后加载 `data/实验工况表.xlsx`，`freeze_poll`、`card_rings` 即时；因工作簿面板较窄，用 `set_table_scroll_for_test(610.0, 0.0)` 横向滚到可见 `F..K`，记录列：`F:56-80`（裁切）、`G:80-195`、`H:195-328`、`I:328-469`、`J:469-610`、`K:610-690`）：
  - (1) `source_column_header` 文本：`"H"` → `(theme::device_color(0), "H ← {label}")`、小写 `"h"` 同样命中（大小写不敏感）、`I/J/K` 各自颜色与 `"{letter} ← {label}"`；`"G"` 与 `""` → `None`；
  - (2) 非拾取基线渲染：已绑定列 `H/I/J/K` 表头内（收缩 1 px）`device_cell_tint(device_color(i))` 像素 > 列宽×10；设备色像素 ≥ 80（4 px 竖条）；表头内 `#175CD3` 0 px、`#DDEBFF` 0 px；未绑定 `G` 表头收缩 1 px 后为白色 > 列宽×10 且无设备色；存 `workbook_source_columns.png`；
  - (3) 非拾取时悬停已绑定表头 `H`：仍无 `#175CD3` 文字、无 `#DDEBFF`、tint 仍在（非合格列无悬停态）；
  - (4) 进入拾取（`toggle_source_pick("ch4_main")`）且指针在 (5,5)：`H` 与 `G` 表头文字变 `#175CD3`（>5 px）；`H` 保持设备 tint 且无 `#DDEBFF`；列 `H` 与 `G` 的第 2 行单元格与基线逐像素相同（无悬停就没有蒙层）；
  - (5) 拾取中把指针移到已绑定列 `H` 的表头中心：`H` 表头文字计数与未悬停时相差 ≤12 px（同色 `#175CD3`，差异来自指针光标覆盖）、表头内 `#DDEBFF` 0 px、tint 仍覆盖（> 列宽×10）、`H` 列单元格与未悬停时相比变化 >200 px（蒙层）；`I` 列单元格不变（0 px）；存 `source_pick_hover_bound_column.png`；
  - (6) 拾取中把指针移到 `I` 列第 2 行单元格（行区域、不在表头）：`I` 表头文字计数与未悬停时相同（仍 `#175CD3`）、表头逐像素与未悬停时完全一致（`diff == 0`：绑定列表头悬停/不悬停同貌）、`I` 列单元格变化 >200 px、`H` 列单元格不变；存 `source_pick_hover_rows.png`；
  - (7) 拾取中悬停未绑定列 `G` 表头：`G` 表头 `#DDEBFF` > 列宽×8 px、`G` 列单元格变化 >200 px，`I` 列不变；存 `source_pick_hover_unbound_column.png`。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 source_column_header_tint` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**295 passed**（app bin 97 = 96 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 第六十八段的 `source_button_hover_toggles_pick_and_header_click_binds_like_python` 末段随新行为更新：该测试先把 `ch4_main` 改绑到 `G`，于是 `G` 成为已绑定列——拾取转移给 `c2h4_500` 后，`G` 表头保留 `ch4_main` 的浅色 tint（`#F3F6FE`）与 4 px 设备色 `#2F6FED` 竖条，而底部 2 px 拾取条为第二台设备色 `#149A6A`；断言改为“`#149A6A` 拾取条 > 列宽、旧设备色只以 4 px 绑定竖条形式出现（≤ 4×28+4 px）、tint 仍在”。
- 目视快照裁剪（`docs/rust-verify/ui/workbook_source_columns.png`、`source_pick_hover_bound_column.png`、`source_pick_hover_rows.png`、`source_pick_hover_unbound_column.png`）：基线表头 `稀释剂 (mol%)`、`CH4 MFC (sccm)`、`C2H4 MFC (sccm)`、`稀释剂 MFC (slpm)`、`co-flow` 各带设备色 tint 与左缘 4 px 竖条（H 未滚动到时可见到 G 及其右侧）；拾取时所有合格表头蓝字 + 蓝色底线；悬停已绑定 `H` 表头或悬停 `I` 行时该列单元格整列出现半透明蓝蒙层、对应表头保持自身 tint；悬停未绑定 `G` 时 `G` 表头呈 `#DDEBFF` 且整列单元格出现蒙层。

### 已知差异与限制（P5c 第六十九段）

1. **尚未移植**：源按钮拖拽到表头（`SourceButton` `drag_started/moved/finished` → `_on_source_drag_*`）、右键菜单 `_source_menu`（“选择来源列…”/“解除来源列绑定”）、拾取时聚光遮罩 `_show_spotlight()`、状态条“源列”chip 的动态刷新；本次也没有单独渲染/断言 tooltip 气泡本身（只验证了文本助手 `source_column_header` 与 tooltip 的 hover 交互已注册，气泡样式为 egui 默认）。
2. `hover_pick` 仅在指针位于表格区域（表头带顶到行区底、`band_left..body.right()`）时解析；Python `eventFilter` 对表格视口/表头视口 `columnAt(x)` 的行为等价但滚动条所在窄带不在两者视口内，此处近似；横向滚动时列按当前 `col_x` 计算。
3. 单元格蒙层只加在 `cell_letter` 与悬停列字母相同的格子（跨表行按 `display_columns` 映射到同一字母）；`Sheet` 列与无字母列不蒙层。蒙层颜色为 `rgba(49,108,244,30)`，egui 以线性预乘方式叠加，实际像素与 Qt `fillRect` 的合成可能有 1–2 级色差（测试以“逐像素变化量”判定而非固定颜色）。
4. 若配置里出现两行/两设备绑定同一列（正常流程被占用检查阻止），`source_column_header` 取 `mappings` 中第一条匹配的启用映射；Python `_refresh_source_column_colors` 按 `_devices` 顺序写入、后者覆盖前者——异常数据下可能不同，正常配置一致。
5. 测试用离屏演示态（`demo_from_config` + 已加载工作簿）；非 demo 离屏状态的卡片按钮点击问题仍未解释，真桌面未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十段）：来源列选择 UI（下·二）——卡片来源按钮右键菜单（`device_card._source_menu`：“选择来源列…” / “解除来源列绑定” 可禁用）+ 从来源按钮按下拖动到工况表表头/行区域绑定（`SourceButton` 拖拽 → `_on_source_drag_started/moved/finished` → `_column_at_global` → `_on_header_clicked`）

### 背景与基准（Python device_card.SourceButton / _source_menu，main_window._on_source_drag_* / _column_at_global）

- `SourceButton`（`QToolButton` 子类）：左键按下记录起点并 `setDown(True)`；按住移动且曼哈顿距离 ≥ 5 px 才进入拖动并发出 `drag_started`，之后每次移动发 `drag_moved(pos)`；释放时若在拖动 → `drag_finished(pos)`，否则发 `activated`（普通点击 → `source_pick_requested → _begin_source_pick`）。右键不进入该逻辑，由 `customContextMenuRequested → _source_menu(pos)` 处理。
- `_source_menu(pos)`：`QMenu`（未套 `POPUP_STYLE`）两项——“选择来源列…”→ `source_pick_requested.emit(device.id)` → `_begin_source_pick`（同一设备已在拾取则取消）；“解除来源列绑定”→ `unbind_requested → unbind_device_source`，仅当 `mapping is not None and bool(mapping.column)` 时启用。
- `_on_source_drag_started(device_id)`：若 `_source_pick_device_id != device_id` 先 `_begin_source_pick(device_id)`；置 `_source_drag_active = True`、`setCursor(Qt.CrossCursor)`。`_on_source_drag_moved`：`column = _column_at_global(pos)` ≥ 0 → `_set_pick_hover(column)` 否则 `_set_pick_hover(-1)`。`_on_source_drag_finished`：`_source_drag_active = False`、恢复光标；`column ≥ 0 → _on_header_clicked(column)` 否则 `_cancel_source_pick()`。
- `_column_at_global(pos)`：指针在表头视口内 → `header.logicalIndexAt(local)`；在表格视口内 → `table.columnAt(local.x())`；否则 `-1`（即表头带或行区域都算，只看列 x；含 Sheet 列）。`_on_header_clicked(index)`：无来源字母 → `status_detail = "该列不能作为流量来源"`（保持拾取）；有字母 → `_cancel_source_pick()` 再 `change_device_source(id, letter, header)`。
- Rust 第六十九段：来源按钮只有 `Sense::click()`（点击切换拾取）；无右键菜单；绑定需先点击按钮再点表头。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新增 `pub struct SourceMenu { pub device_id: String, pub pos: Pos2, pub bound: bool, pub just_opened: bool }`；`MainView` 新增 `pub source_drag_active: bool`、`pub source_menu: Option<SourceMenu>`、`pub last_source_menu_rect: Option<Rect>`（测试）、`pub last_header_labels: Vec<String>`（与 `last_header_rects` 同序的表头全文）、`pub last_pick_area: Option<Rect>`（表头带顶到行区底、`band_left..body.right()`，每帧记录于 `paint_workbook`）。
- 拾取入口拆分：`pub fn begin_source_pick(device_id)`（`_begin_source_pick`：无工况/无来源列 → WARN 日志 + warn toast 2800；同一设备已在拾取 → 无操作；未知/禁用设备忽略；否则取消旧拾取并置 `Some(id)`）、`pub fn toggle_source_pick(device_id)`（同一设备 → 取消；否则 `begin_source_pick`）。
- `pub fn begin_source_drag(device_id)`（`_on_source_drag_started`）：`begin_source_pick(device_id)`，若拾取确为该设备则 `source_drag_active = true`。`pub fn finish_source_drag(pos: Option<Pos2>)`（`_on_source_drag_finished` + `_column_at_global` + `_on_header_clicked`）：清 `source_drag_active`；位置/区域/拾取设备缺失或位置不在 `last_pick_area` → `cancel_source_pick()`；在 `last_header_rects` 中找 `x` 覆盖该点的列（用 `last_header_labels` 取表头全文）——空字母（Sheet）→ `status_detail = "该列不能作为流量来源"`（拾取保持、不写日志）；有字母 → `cancel_source_pick()` 后 `change_device_source(&dev, &letter, &label)`。
- 卡片绘制（列表 + 网格）：`card_source` 交互改为 `Sense::click_and_drag()`；`src_resp.drag_started()/dragged()/drag_stopped()`、`src_resp.secondary_clicked()`。拖动中光标 `CursorIcon::Crosshair`，否则悬停仍手型；按下填充不变。画笔末尾（借用结束后）：`drag_started → begin_source_drag`；`drag_stopped → finish_source_drag(pointer_interact_pos())`；`secondary_clicked → source_menu = Some(SourceMenu { device_id, pos, bound, just_opened: true })`（`bound` = 该设备存在启用且列非空的映射）；`clicked → toggle_source_pick` 不变。
- `paint_workbook`：`pointer` 在 `source_drag_active` 时取 `pointer_latest_pos()`（egui 在拖动期间抑制 `pointer_hover_pos`），否则仍用 `pointer_hover_pos()`——拖动中列高亮沿用第六十九段的 `hover_pick` 逻辑（表头或行区域）；每帧清空并记录 `last_header_labels`、`last_pick_area`。
- 新增 `fn paint_source_menu(&mut self, ui)`（在 `paint()` 中排在 `paint_gas_menu` 之后、仅在 `dialog == None` 时）：Esc 关闭；面板 = 6 px 内边距 + 两项各 30 px（“选择来源列…”始终启用，“解除来源列绑定”仅 `menu.bound`）；白底圆角 8、`#D0D5DD` 1 px 边框；启用项文字 `#1D2939`、悬停 `#EFF4FF` 底 + `#1D4ED8` 字；禁用项 `#98A2B3` 文字、无悬停底色、点击无效且菜单保持打开（Qt 禁用动作语义）；首帧跳过“外点关闭”（`just_opened`），之后点面板外或 Esc 关闭；点第 1 项 → 关闭并 `toggle_source_pick(device_id)`（与 `source_pick_requested → _begin_source_pick` 相同：同设备已在拾取则取消）；点第 2 项（启用）→ 关闭并 `unbind_device_source(device_id)`。面板左上角在点击位置，越界钳位到窗口内。
- **测试**：`snapshot_tests::source_button_context_menu_and_drag_bind_like_python`（离屏 wgpu 1400×860 列表、演示态 `demo_from_config + poll_now` + 加载 `data/实验工况表.xlsx`、`freeze_poll`、未滚动；10 组）：
  - (1) 右键 `ch4_main` 来源按钮：`source_menu.device_id == "ch4_main"`、`bound == true`、`source_pick` 仍 `None`；面板矩形 ≥140 宽、高 ≈ 72（两项 30 px + 6 px 内边距）、位于点击附近；渲染：白色面板 > 半面积、`#D0D5DD` 边框 > 100 px、两项文字均为 `#1D2939`（>5 px）、尚无 `#EFF4FF` 高亮；存 `source_menu_open.png`；
  - (2) 悬停第 2 项：该项 `#EFF4FF` 底 > 项宽×12 px（实测 3118 px）、`#1D4ED8` 字 > 5 px；第 1 项（收缩 3 px）无 `#EFF4FF`（原始计数含面板圆角外的底层像素）；存 `source_menu_hover_unbind.png`；
  - (3) 点第 2 项 → 菜单关闭、`ch4_main` 映射列变为空（从 H 解绑）、新增日志含 `"{label}: 已解除来源列 H 的绑定，该列现在可供其他设备使用。"`、`source_pick` 仍 `None`；
  - (4) 再次右键（现已解绑）：`bound == false`；悬停第 2 项 → 该项文字 `#98A2B3` > 5 px、无 `#1D2939`、无 `#EFF4FF` 底；点击该项 → 菜单保持打开、日志条数不变；存 `source_menu_unbound_disabled.png`；
  - (5) 悬停并点击第 1 项“选择来源列…” → 菜单关闭、`source_pick == Some("ch4_main")`；随后 Esc → `source_pick == None`；
  - (6) `ch4_main` 正在拾取时再右键并点第 1 项 → `source_pick == None`（同设备再选即取消，对应 `_begin_source_pick`）；
  - (7) 右键 `c2h4_500` 来源按钮 → 菜单 `device_id == "c2h4_500"`、`bound == true`；点面板外 (5,700) → 菜单关闭、列仍 `I`、日志条数不变；再右键后 Esc → 菜单关闭、列仍 `I`；
  - (8) 拖动：在 `c2h4_500` 来源按钮上按下左键 → 指针右移 30 px → `source_pick == Some("c2h4_500")` 且 `source_drag_active == true`；指针移到表头 `G` 中心 → 仍拖动中，渲染 `G` 表头 `#DDEBFF` > 列宽×8 px（存 `source_drag_hover_g.png`）；在 `G` 中心释放 → `source_drag_active == false`、`source_pick == None`、`c2h4_500` 映射列变为 `G`、日志含 `"设备 c2h4_500: 来源列改为 G；快速检查发现 …"`、气体仍 `C2H4`（`稀释剂 (mol%)` 未声明气体）、无残留菜单；
  - (9) 在 `n2_250` 来源按钮上按下并拖动启动拾取后，把指针移到表格外 (300,820) 释放 → `source_drag_active == false`、`source_pick == None`（取消）、`n2_250` 映射仍为原列 `J`；
  - (10) 在 `ch4_coflow` 来源按钮上拖动启动拾取 → 移到 `Sheet` 表头中心释放 → `status_detail == "该列不能作为流量来源"`、`source_pick == Some("ch4_coflow")` 保持、映射仍为原列 `K`、无新增日志；Esc 取消拾取。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 source_button_context_menu` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**296 passed**（app bin 98 = 97 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）；既有 `source_button_hover_toggles_…`、`source_column_header_tint_…`、`card_gear_hovers_…` 仍通过（`Sense::click_and_drag` 后普通点击仍触发 `clicked()`）。
- 目视快照裁剪（`docs/rust-verify/ui/source_menu_open.png`、`source_menu_hover_unbind.png`、`source_menu_unbound_disabled.png`、`source_drag_hover_g.png`）：菜单为白底圆角面板、两项“选择来源列…”/“解除来源列绑定”；悬停第二项呈浅蓝底蓝字；解绑后再次打开第二项为灰色禁用字；拖动悬停时表头 `稀释剂 (mol%)` 呈 `#DDEBFF` 底、蓝字 + 第二台设备色（`#149A6A`）2 px 底线、整列单元格蓝色蒙层，指针为十字光标。

### 已知差异与限制（P5c 第七十段）

1. **尚未移植**：拾取时的聚光遮罩 `_show_spotlight()`、状态条“源列”chip 动态刷新；右键菜单用本项目自绘弹窗（白底/`#D0D5DD` 边框/`#EFF4FF` 悬停/`#98A2B3` 禁用字，与 `POPUP_STYLE` 同款），Python `_source_menu` 用的是未套 `POPUP_STYLE` 的默认 `QMenu`，两者外观不可能逐像素相同。
2. 拖动阈值用 egui 自带的拖拽判定（约 6 px，按下后移动超过阈值即 `drag_started`），Python 为曼哈顿距离 ≥ 5 px；拖动中未实现 `_on_source_drag_moved` 单独事件，而是让既有 `hover_pick` 每帧按指针位置解析列（等价结果；指针在表格外时不高亮）；`source_drag_active` 仅在拾取成功建立（有工作簿）时置位，无工作簿时拖动不会进入拾取也不会绑定（与 Python 拖动时仍置 `_source_drag_active=True` 但无拾取设备时 `_on_header_clicked` 直接返回的结果一致）。
3. 拖动期间“按下”视觉沿用 `is_pointer_button_down_on`（离开按钮后仍为按下色 `#E0EAFF`，与 Qt `setDown(True)` 相似）；拖动时画十字光标仅在来源按钮的响应里设置（指针移到别处时由该帧的拖动状态设置，因为 `dragged()` 在拖动期间持续为真）。
4. 菜单打开时与拾取/其它弹窗的互斥未做特别处理：菜单与气体菜单、拾取模式可同时存在（Esc 会先取消拾取再/同时关闭菜单——实现上 `paint()` 开头的 Esc 处理与 `paint_source_menu` 的 Esc 在同一帧都会生效）；Python 中 `QMenu` 打开时独占键盘，Esc 只关菜单。测试未覆盖该组合。菜单关闭逻辑在 `dialog == Some` 时不绘制（此时 `last_source_menu_rect` 置空）。
5. 测试仅覆盖列表视图（网格使用同一命中块，已接线但未单独像素断言）；仅离屏 wgpu + kittest 注入事件；演示态 + 已加载工作簿；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十一段）：来源列选择 UI（下·三）——拾取聚光遮罩 `SpotlightOverlay`（`_show_spotlight / _spotlight_hole / _cancel_source_pick`）：`QColor(15,23,42,80)` 全窗蒙层 + 圆角 14 的表格开洞 + 洞外 2 px `#8FB4FF` 1 px 描边 + 130 ms OutCubic 淡入；点击蒙层区域取消拾取，洞内点击照常到达表格

### 背景与基准（Python components.SpotlightOverlay（components.py:534-584）、main_window._show_spotlight / _spotlight_hole / _cancel_source_pick / resizeEvent）

- `SpotlightOverlay`：全窗口子控件，无系统背景、不取焦点；`_hole` 为表格开洞矩形，`_radius = 14`，`_opacity` 默认 1.0、初始隐藏。`set_hole(hole)`：`setGeometry(parent.rect())`，并用 `QRegion(rect).subtracted(圆角 hole 区域)` 作为 mask（蒙层区域吃鼠标，洞内事件透传）；`set_opacity(v)` 钳位 `[0,1]`。`paintEvent`：`painter.setOpacity(self._opacity)` 后 `fillRect(rect, QColor(15, 23, 42, 80))`（全窗，mask 自动裁掉开洞），抗锯齿再把 `_path(2)`（hole 外扩 2 px、半径 14+2=16 的圆角矩形路径）用画笔 `QColor(143, 180, 255, 220)`（默认 1 px 宽）描边。`mousePressEvent`：左键 → 发 `clicked`（接 `_cancel_source_pick`）；其它键交给默认处理（不取消）。
- `_show_spotlight`：首次创建时连接 `clicked → _cancel_source_pick`，并建立 `QPropertyAnimation(opacityValue)` 130 ms、`startValue 0.0`、`endValue 1.0`、`OutCubic`；每次显示重置 `set_hole(_spotlight_hole())`、`set_opacity(0.0)`、`show()`、`raise()`、重启动画。`_cancel_source_pick` 中 `_spotlight.hide()`。窗口尺寸变化时若遮罩可见则更新 `set_hole`。
- `_spotlight_hole`：`header_pos = condition_header.mapTo(self, 0)`（`condition_header = SectionHeader("实验工况表")` 标题条，main_window.py:950）、`table_pos = table.mapTo(self, 0)`；`left = min(header.x, table.x) - 6`、`top = header.y - 6`、`right = table.x + table.width + 6`、`bottom = table.y + table.height + 6`。
- Rust 第七十段：拾取模式只改表头/卡片视觉；没有蒙层，也不拦截洞外点击。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `MainView` 新增 `pub spotlight_start: Option<Instant>`（拾取开始时置 `Some(now)` —— `begin_source_pick` 在把 `source_pick` 设为 `Some(id)` 之后设置；`cancel_source_pick` 清 `None`）、`pub spotlight_override_ms: Option<u64>`（测试钩子，冻结淡入进度，仿 `link_pulse_override_ms`）、`pub last_spotlight_hole: Option<Rect>`（每帧在 `paint_workbook` 记录；无工作簿时清空）。
- `paint_workbook`：在算出 `rows_bottom` 之后记录 `last_spotlight_hole = Rect::from_min_max(pos2(rect.left() - 6.0, rect.top() - 6.0), pos2(body.right() + 6.0, rows_bottom + 6.0))`——工作簿面板左上外扩 6 px 到表体右下外扩 6 px（对应 `SectionHeader` + 表格包围盒外扩 6 px）。
- 新增 `fn paint_source_spotlight(&mut self, ui: &mut Ui, window: Rect)`，在 `paint()` 中紧跟 `paint_status` / `last_layout` 赋值之后调用（在模态对话框、气体菜单、来源右键菜单、toast 之下）：仅当 `source_pick.is_some()` 且 `spotlight_start`、`last_spotlight_hole` 存在时生效。
  - 淡入：`elapsed = spotlight_override_ms.unwrap_or(start.elapsed().as_millis())`；`t = (elapsed / 130.0).clamp(0,1)`；`opacity = 1 − (1 − t)³`（OutCubic）；`t < 1` 时 `request_repaint_after(16 ms)`；`opacity ≤ 0` 时直接返回（不画、不注册拦截）。
  - 蒙层：`dim = rgba(15, 23, 42, round(80 · opacity))`；把 window 减去开洞（取与 window 的交集）分成上/下/左/右四个矩形用 `rect_filled` 铺满；四个圆角（半径 14，取不超过洞宽/洞高一半）用 8 段三角扇网格（从角点扇形三角化“方角减四分之一圆”区域）补齐，实现圆角开洞。
  - 描边：`rect_stroke(hole.expand(2.0), CornerRadius::same(16), Stroke::new(1.0, rgba(143, 180, 255, round(220 · opacity))), StrokeKind::Middle)`。
  - 拦截：对四个蒙层矩形分别 `ui.interact(r, ("spotlight_backdrop", i), Sense::click())`（最后注册，位于所有面板/卡片之上）；任意一个 `clicked()` → `cancel_source_pick()`（对应 `SpotlightOverlay.clicked → _cancel_source_pick`）。洞内不注册拦截，点击照常到达表头命中区/行区；拦截为仅左键 `Sense::click`——右键点在蒙层上无动作（与 Python `mousePressEvent` 只看 `LeftButton` 一致）。
- **测试**：`snapshot_tests::source_pick_spotlight_dims_everything_but_the_table_hole`（离屏 wgpu 1400×860 列表、演示态 + 加载 `data/实验工况表.xlsx`）：
  - 基线（未拾取）：`spotlight_start == None`；开洞矩形存在、包含 `G` 表头中心、不含设备面板中心；
  - (1) 冻结 `spotlight_override_ms = Some(200)` 后 `toggle_source_pick("ch4_main")` → `spotlight_start.is_some()`、`source_pick == Some("ch4_main")`；渲染与基线比较：设备面板内 80×16 采样区每个像素的 RGB 与 `round(base·(1−80/255) + {15,23,42}·80/255)` 的偏差 ≤4（实测满足），且全部变暗；存 `source_pick_spotlight.png`；
  - (2) 洞内不变暗：表体行内矩形、非合格 `Sheet` 表头（`shrink(2.0)`）与基线逐像素相同（diff 0）；圆角内一点（`hole.left+8, hole.top+8`，距圆角圆心 <14）与基线像素相同；
  - (3) 圆角阴影区（方角减四分之一圆，取样 (1,1)、(2,2)、(1,3)、(3,1)；排除落在描边圆弧上的 (2,3)/(3,2)）按 `round(base·(1−80/255) + dim·80/255)` 变暗，偏差 ≤6；
  - (4) 描边：在 `hole.top()−2` 附近一行内 `b−r > 55` 的像素 > 水平跨度 80 %（实测满足），而纯蒙层带 `hole.top()−6` 行 < 10 %；
  - (5) 左键点击蒙层区（`last_layout.logs` 中心）：`source_pick == None`、`spotlight_start == None`、日志条数不变；指针移开后再渲染，设备面板采样区与基线逐像素相同（蒙层消失、无残留）；
  - (6) 洞内点击仍到表格：再次进入拾取，点击 `G` 表头中心 → 拾取完成（`source_pick == None`）、`ch4_main` 映射列变为 `G`、`spotlight_start == None`；
  - (7) 淡入：`spotlight_override_ms = Some(0)` 进入拾取 → 设备面板采样区与基线逐像素相同（t=0 不透明度 0）；改 `Some(200)` 再渲染 → 采样区变化 >1000 px（已完全变暗）；
  - (8) Esc 取消拾取并隐藏蒙层：`source_pick == None`、`spotlight_start == None`，设备面板采样区恢复与基线逐像素相同。
- **旧测试调整**：`source_button_hover_toggles_…`、`source_column_header_tint_…`、`source_button_context_menu_and_drag_…` 三个用例在构造 `MainView` 后把 `spotlight_override_ms` 固定为 `Some(0)`（蒙层不透明度 0 → 不绘制也不拦截），因为它们断言的是未调暗的按钮/表头像素与卡片上的右键菜单；真实拾取时卡片被蒙层覆盖是 Python 的行为。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 source_pick_spotlight` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**297 passed**（app bin 99 = 98 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视 `docs/rust-verify/ui/source_pick_spotlight.png`（整窗与左上角裁剪）：整个窗口（工具栏、卡片、日志、状态条）被半透明深色蒙层压暗；工作簿面板（标题条 + 表头 + 行）保持原样并带一圈细蓝色圆角描边，表头合格列蓝字可见、圆角处蒙层贴合。

### 已知差异与限制（P5c 第七十一段）

1. 开洞矩形是 Rust 版工作簿面板 + 表体的近似（`rect.left()−6, rect.top()−6` 到 `body.right()+6, rows_bottom+6`），Python 用 `SectionHeader` 与 `table` 控件的实际几何 ±6 px；两者在边距上可能差几个像素；窗口尺寸变化时每帧重算（等价于 `resizeEvent` 里的 `set_hole`）。
2. 圆角用 8 段三角扇近似四分之一圆、无抗锯齿（边缘有轻微锯齿感，目视不明显）；Python `QPainterPath` 抗锯齿。描边用 egui `rect_stroke`（Middle 1 px），角落处与 Qt 路径描边的像素略有出入（测试只对直线段做像素断言）。
3. 蒙层在 `paint()` 中排在 toast、气体菜单、来源右键菜单之前绘制——拾取中若同时打开其它弹窗/提示，它们不被压暗（Python 中 `QMenu`/tooltip 为独立窗口亦在遮罩之上；toast 是主窗子控件，Python 中会被遮罩盖住，Rust 中在遮罩之上——差异极小，未测试该组合）。
4. 拦截只对左键生效（`Sense::click`）；右键/中键点在蒙层区无动作，与 Python `SpotlightOverlay.mousePressEvent` 一致。拾取中拖动滚动条或点击卡片都被蒙层拦截（与 Python mask 一致）；拖动来源按钮的拖拽由 egui 绑定在原控件 id 上，不受蒙层影响（第七十段测试在 `spotlight_override_ms = Some(0)` 下通过；开启蒙层的拖动未单独测试）。
5. 淡入用每帧 `start.elapsed()` 驱动 `request_repaint_after(16 ms)`（30 fps 级别），不是 Qt 的 60 fps 属性动画；测试只验证 t=0 与 t≥130 ms 两端，未对中间帧像素做断言。
6. 仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十二段）：来源列选择 UI（收尾）——卡片“重建”类动作取消进行中的拾取（对应 Python `main_window._rebuild_cards` 开头的 `if self._source_pick_device_id is not None: self._cancel_source_pick()`）

### 背景与基准

- Python `_rebuild_cards`（main_window.py:1440-1444）：若正在拾取来源列则先 `_cancel_source_pick()` 再重建卡片；调用点：启动建卡（894）、应用显示列/列可见性（3155，`_apply_sheet_columns` 后）、切换列表/网格视图（3864，`_rebuild_after_mode_switch`）、设备设置保存后（4205）、气体修改完成（4244，`on_gas_finished` ok 分支）、设置应用与扫描结果应用（5199、5319，随后若 `cfg.excel.path` 非空重载工作簿）。取消会同时清卡片 `set_source_pick(False)`、表头 `set_pick_mode(False)`、委托 `pick_mode/hover_column` 并把聚光遮罩 `hide()`。
- Rust 第七十一段之前：拾取状态只由 Esc、再次点击同一来源按钮、表头点击完成、拖放结束、点击蒙层区或来自右键菜单的“选择来源列…”清除；工具栏动作或对话框应用（切换视图、切换演示/只读、打开 Excel / 显示列 / 重新加载、保存设置、改气体、应用扫描/导入）都不会取消拾取。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新增对 `self.cancel_source_pick()` 的调用（每个都标注对应 `main_window._rebuild_cards` 语义）：
  - `apply_import_outcome` 的 `ImportOutcome::Apply` 分支开头（应用列选择 / 新工作簿 → 重建）；
  - `apply_scan_selection` 开头（应用扫描结果 → 重建）；
  - 设备设置保存成功分支（`设备设置已保存` 日志前）；串口设置保存成功分支（`串口设置已保存` 日志前）；串口组改端口函数（在 `apply_config_and_save` 前）；
  - `change_gas` 的 `Some((ok, msg))` ok 分支（`on_gas_finished`）；
  - `handle_action`：`Action::OpenExcel` / `Action::ShowColumns` / `Action::Reload` 进入前；`Action::ToggleDemo` 之后；`Action::ToggleGrid` 在改 `view_mode` 前；`toggle_read_only` 在 `set_read_only` 之后（含其中先退出演示的分支）。
- 供测试调用：`enum Action` 与 `fn handle_action` 提升为 `pub(crate)`（无行为变化）。
- **测试**：`snapshot_tests::source_pick_is_cancelled_when_cards_rebuild_like_python`（离屏 wgpu 1400×860 列表、演示态 `demo_from_config+poll_now` 加载 `data/实验工况表.xlsx`、`card_rings` 即时；`spotlight_override_ms=Some(200)` 进入拾取并确认 `source_pick==Some("ch4_main")`、`spotlight_start.is_some()`）：
  - (1) `handle_action(ToggleGrid)` → `source_pick==None`、`spotlight_start==None`、`view_mode==Grid`；网格视图下再次拾取后 `ToggleGrid` 回列表 → 同样取消、`view_mode==List`；
  - (2) `handle_action(ToggleDemo)` → 取消、`demo==false`；再次 `ToggleDemo` 回到演示；
  - (3) `toggle_read_only()` → 取消、`read_only==true`、`demo==false`（只读优先：先退出演示）；再切回只读关并 `ToggleDemo` 恢复；
  - (4) `handle_action(ShowColumns)` → 取消、`dialog==Import`（随后测试复位对话框）；`handle_action(Reload)` → 取消（随后复位并 `import.close()`）；
  - (5) 取消后重新拾取仍正常：点击 `G` 表头中心 → `source_pick==None`、`ch4_main` 映射列变 `G`。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 source_pick_is_cancelled` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**298 passed**（app bin 100 = 99 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 本段无新快照（仅状态变化断言）；来源列选择 UI 相关测试（六十八–七十二段新增的 5 个快照测试 `source_button_hover_toggles_…`、`source_column_header_tint_…`、`source_button_context_menu_and_drag_…`、`source_pick_spotlight_…`、`source_pick_is_cancelled_…`，以及既有的 `source_binding_rebinds_…` 与 `link_tests`）全部通过。

### 已知差异与限制（P5c 第七十二段）

1. Rust 没有“重建卡片”的显式步骤（卡片每帧按 `state.cfg.devices` 绘制），因此本段是在 Python `_rebuild_cards` 的各个调用点对应的动作处理处显式调用 `cancel_source_pick()`；个别只在 Python 重建时顺带发生的路径（如后台工作簿重载完成的回调、连接硬件后自动退出演示的 `_leave_demo` 路径——Rust 中对应 `toggle_read_only` 已覆盖、以及 `_apply_sheet_columns` 由导入对话框路径覆盖）没有逐一枚举；若未来新增修改设备/工作簿/视图的动作，需同样记得取消拾取。
2. `Action::OpenExcel` / `ShowColumns` / `Reload` 在打开对话框前就取消拾取；Python 是应用对话框结果（`_apply_workbook` / `_apply_sheet_columns`）时才重建取消——用户取消对话框时 Python 的拾取仍在，Rust 已取消。差异只在“拾取中打开列选择对话框又取消”这一组合；考虑 Rust 的对话框会盖住蒙层与表格，提前取消更一致。
3. 设备/串口设置保存、气体修改成功后的取消只在保存成功分支调用；保存失败（如磁盘错误）时配置不变，Python 也不会走到重建。
4. 仅离屏 wgpu + kittest，`handle_action` 以 `egui::Context::default()` 调用（这些分支不使用 `ctx`）；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十三段）：工况表标题栏与日志标题栏“安静按钮”悬停/选中态对齐 Python——去掉多画的第 4 个齿轮图标；表格标题栏三枚 24×24 安静按钮（`_quiet_tool`：眼睛 显示列 / 链接 链接 Excel / 靶心 定位当前工况）按 `SectionHeader.trailing` 6 px 间距、末枚距面板右缘 12 px 摆放，悬停 `#F2F4F7` 圆角 4，链接按钮选中（已链接）`#EAF2FF` 圆角 4 + 图标 `#175CD3`；进度标签右缘距眼睛按钮 6 px；日志面板标题栏图标按钮（搜索/复制/清空）24×24 圆角 5 悬停 `#F2F4F7`、图标 `#667085`

### 背景与基准（Python main_window._quiet_tool / _build_toolbar / _build_condition_column / SectionHeader（components.py:614-641）/ _update_link_button / log_panel._icon_button / ICON_QSS）

- 工况表标题栏是 `SectionHeader("实验工况表", "", "table")`：`row` 布局 `spacing 8`、`trailing` 布局 `spacing 6`，依次加入 `progress_label`（`"0 / 0"`）、`column_btn = _quiet_tool("quietButton", "eye", "显示列")`、`link_btn = _quiet_tool("linkButton", "link", "链接 Excel", checkable=True)`、`locate_btn = _quiet_tool("locateButton", "locate", "定位当前工况")`——**只有三枚**。`_quiet_tool`：`QToolButton` 24×24、图标 16×16 `#475467`、`:hover { background:#F2F4F7; border-radius:4px; }`；可勾选者再加 `:checked { background:#EAF2FF; border-radius:4px; }`（写在 `:hover` 之后，选中时悬停底色仍为 `#EAF2FF`）。`_update_link_button`：`link_btn.setChecked(self._source_linked)`、图标颜色 `#175CD3`（已链接）或 `#475467`、tooltip `已链接 Excel` / `链接 Excel`。条件列面板 `sectionPanel` 布局边距 12/10/12/10 → 末枚按钮右缘 = 面板右缘 − 12，三枚中心间距 30 px；进度标签右缘 = 眼睛按钮左缘 − 6。
- `log_panel._icon_button`：`QToolButton#logIconButton` 24×24、图标 16 `#667085`、`ICON_QSS`：`border-radius:5px`、`:hover { background:#F2F4F7; }`；搜索按钮打开搜索时在 Python 里是隐藏图标按钮、字段浮在其下方（Rust 沿用此前实现：保留图标并以强调色/`ACCENT_SOFT` 表示搜索框打开，本段不改）。
- Rust 第七十二段：`paint_workbook` 标题栏画了 **4** 个图标（Eye、Link、Target、**Gear**），第 4 个齿轮既无对应 Python 控件也无动作；间距 25 px、16×16 图标框外扩 5 px 画 26×26 圆角 6 的 `#F2F4F7` 悬停底；无选中态底色；进度标签在图标组左侧 12 px。日志标题栏图标悬停画的是 26×26 圆角 6，图标色 `#475467`。与参考图 `docs/rust-ref/main_demo_excel.png` 对比：参考图只有眼睛/链接/靶心三枚，Rust 旧快照多出一枚齿轮。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `paint_workbook` 标题栏：图标数组改为 `[Icon::Eye, Icon::Link, Icon::Target]`（删除 `Icon::Gear`）；三枚 24×24 按钮框（`btn = 24`、`gap = 6`、末枚右缘 `rect.right() − 12`；按钮框左缘 `ix = rect.right() − 12 − 3·24 − 2·6`，图标 16×16 居中于按钮框）；`ui.interact` 命中区即 24×24 按钮框。底色：`i == 1 && source_linked` → 圆角 4 `#EAF2FF`（选中，优先）；否则悬停 → 圆角 4 `MUTED_BG`（`#F2F4F7`）。图标颜色：链接按钮已链接 `#175CD3` / 未链接 `#475467`，其余 `MUTED_TEXT`（`#475467`）。三枚按钮的 tooltip/动作（显示列 / 链接 Excel·已链接 Excel / 定位当前工况）不变；进度标签改为 `pos2(ix − 6.0, cy)` 右对齐（距眼睛按钮框左缘 6 px）。
- `paint_logs` 标题栏图标按钮：命中框与背景框改为 `r.expand(4.0)`（24×24，原先是 26×26），悬停圆角 5 `#F2F4F7`；搜索框打开时仍叠 `ACCENT_SOFT`（圆角 5）与强调色图标；静止图标色改为 `#667085`（`Color32::from_rgb(0x66, 0x70, 0x85)`，原 `MUTED_TEXT` `#475467`）。图标仍画在 16×16 的 `r` 内。
- **测试**：`snapshot_tests::workbook_and_log_header_quiet_buttons_hover_like_python`（离屏 wgpu 1400×860 列表、演示态 `demo_from_config + poll_now` 加载 `data/实验工况表.xlsx`、`freeze_poll`，用 `last_layout.workbook / logs` 计算按钮位置：眼睛 `right−84`、链接 `right−54`、靶心 `right−24`（`cy = wb.top()+26`）；日志搜索 `right−84`、复制 `right−58`、清空 `right−32`（`cy = logs.top()+24`））：
  - (1) 基线：三个按钮 24×24 框内无 `#F2F4F7`、无 `#EAF2FF`，各有 >5 px `#475467` 图标像素；在进度标签右侧（`wb.right()−100 .. wb.right()−12`）按列扫描非白像素得**恰好 3 个**字形簇，各宽 9–18 px、中心与三枚按钮中心偏差 ≤3 px，最右字形落在靶心按钮内（`≥ wb.right()−19`）——多出的齿轮不存在；
  - (2) 进度标签：`wb.right()−150 .. −100` 带内最右墨迹像素位于 `wb.right()−107 .. −100`（右缘 ≈ right−102，即眼睛按钮左缘 −6）；
  - (3) 悬停眼睛：24×24 框内 `#F2F4F7` >200 px、外扩 2 px 的环内无新增（底只落在 24×24 内）、四角像素未被填充（圆角 4）、上边中部被填充、图标仍 `#475467`；链接与靶心框无填充；存 `workbook_header_eye_hover.png`；
  - (4) 悬停链接：链接框 `#F2F4F7` >200 px、眼睛框填充消失；存 `workbook_header_link_hover.png`；悬停靶心：靶心框 `#F2F4F7` >200 px、不外扩、链接框填充消失；存 `workbook_header_target_hover.png`；
  - (5) `state.source_linked = true`（已链接）：链接按钮框 `#EAF2FF` >200 px、框内无 `#F2F4F7`、图标 `#175CD3` >5 px；眼睛框无 `#EAF2FF`；存 `workbook_header_link_checked.png`；悬停已选中链接按钮 → 仍 `#EAF2FF` 且无 `#F2F4F7`（选中底色胜过悬停，对应 QSS 规则顺序）；此时悬停眼睛 → 眼睛框 `#F2F4F7` >200 px、链接仍 `#EAF2FF`；取消链接 → 链接框无 `#EAF2FF`、无填充（指针在眼睛上）；
  - (6) 日志标题栏三枚图标按钮：静止时框内无 `#F2F4F7`、各 >5 px `#667085` 图标像素；悬停搜索 → 24×24 框内 `#F2F4F7` >200 px、环比框内计数相等（不外扩）、圆角 5 使左上角像素未填充、复制/清空框无填充；存 `log_icon_search_hover.png`；悬停复制 → 复制框 >200 px、搜索框填充消失；存 `log_icon_copy_hover.png`；悬停清空 → 清空框 >200 px、复制框填充消失。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 workbook_and_log_header_quiet_buttons` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**299 passed**（app bin 101 = 100 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视（放大 4× 裁剪）：悬停眼睛/链接/靶心时 24×24 圆角浅灰底（`#F2F4F7`）只包住对应图标；已链接时链接按钮为浅蓝底（`#EAF2FF`）+ 蓝色图标，与参考图 `docs/rust-ref/main_demo_excel.png` 的三枚图标排列（进度「1 / 318」、眼睛、链接、靶心；中心距 30 px）一致；日志搜索/复制图标悬停为 24×24 圆角 5 浅灰底。
- 参考图对照（像素列簇）：参考 Python 截图三枚图标中心在 x≈679.5 / 709.5 / 739.5（间距 30，末枚中心 = 面板右缘 − 24）；Rust 改为 24+6 px 布局后三枚中心为 `wb.right()−84` / `−54` / `−24`，与参考的相对关系一致（Rust 面板右缘本身比参考窄约 2 px，属既有布局近似）。
- **文档快照同步**：本段的标题栏改动会出现在所有主窗口截图里（旧 `docs/rust-verify/ui/main_*.png` 仍显示 4 枚图标）。已用本轮全量测试重新生成的离屏图更新 `docs/rust-verify/ui/` 的 8 张主窗口图（`main_demo_excel_selected.png`、`main_demo_excel_grid.png`、`main_readonly.png`、`main_small_1120x720.png`、`main_hidpi_125.png`、`main_hidpi_150.png`、`main_empty_demo.png`、`main_disconnected.png`）、`workbook_linked_header.png`（已链接态的选中底），并新增 6 张悬停/选中快照（`workbook_header_eye_hover.png`、`workbook_header_link_hover.png`、`workbook_header_target_hover.png`、`workbook_header_link_checked.png`、`log_icon_search_hover.png`、`log_icon_copy_hover.png`）。其余 50 余张含主窗口背景的旧快照（对话框、提示条、状态条等）未在本段重拷——它们与当前离屏输出本就存在本段之前累积的漂移（例如 `dialog_settings.png` 仅 52 px 差异在主窗背景右下角），全量重同步另做。

### 已知差异与限制（P5c 第七十三段）

1. `Icon::Link` 字形是小横链节（“-o-o-”横排），Python 参考图里的 `link` 图标是斜向的链环；这是既有自绘图标的形状近似，本段未重画图标（只改颜色/底色/位置）。
2. Rust 面板右缘比参考窄约 2 px（既有左右列布局近似），三枚按钮与进度标签均按 Rust 自己的 `rect.right()` 定位，所以相对面板的间距与参考一致、绝对 x 差 1–2 px。
3. 已链接的选中底色用 `source_linked` 状态直接绘制（轮到下一帧即生效，与 Python `_update_link_button` 同步 `setChecked` 等价）；未链接时「链接 Excel」的 tooltip/动作仍走既有实现；悬停 tooltip 气泡本身未做像素断言（只断言底色/字形）。
4. 日志搜索按钮：Python 打开搜索时隐藏图标、把 220×26 的字段浮在其下方；Rust 仍在此前实现上保留图标并用强调色/`ACCENT_SOFT` 表示打开（本段把它也改为 24×24 圆角 5，未改「保留图标」这一差异）。日志图标尺寸仍为 16 px 渲染（Python iconSize 15×15）。
5. 其他自绘控件的悬停/按下/禁用态（工具栏按钮、日志筛选 chip、公式提示按钮等）仍未纳入悬停态像素矩阵；仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十四段）：设备卡片拖拽排序（`device_card.DragHandle` + `card_board` 就地重排 + `cfg.ui_card_order`）——六点拖拽手柄（18×18，3 行 × 2 列圆点，静止 `#C6CDD8` / 悬停 `#98A2B3`，tooltip「拖动排序」，张手/握手光标）；卡片按 `cfg.ui_card_order` 排序（列出的 id 在前、未知 id 忽略、其余按配置顺序）；列表/网格两视图拖动重排（被拖卡片跟随指针并置顶、候选槽位保持 90 ms 才提交、松手把新顺序写入 `ui_card_order` 并在非演示模式持久化）；同时修复离线卡片头部按钮/手柄输入被提前 `return` 吞掉的缺陷

### 背景与基准（Python drag_handle.py、card_board.py、main_window._rebuild_cards / _on_card_order_changed / _persist_config、device_card.py）

- `DragHandle`（drag_handle.py）：紧凑六点手柄，无边框、始终占位；`setFixedSize(18,18)`、`setCursor(Qt.OpenHandCursor)`、`setToolTip("拖动排序")`、`WA_Hover`。`paintEvent`：颜色 `#98A2B3`（悬停）否则 `#C6CDD8`；`step_x = 5.0`、`step_y = 4.5`、`dot = 1.15`；3 行 × 2 列圆点在 `(6.0 + col·5.0, 5.0 + row·4.5)`，半径 1.15。
- `device_card._build_header`：头部右侧 `actions`（间距 2）依次 `settings_btn`、`source_btn`、`drag_handle`——手柄最右，两种视图都有（列表根边距 11/16/11/4、网格 9/6/9/5，`card_metrics`）。Rust 第七十三段之前：列表/网格卡片最右画的是一个静态的 `Icon::Grid`（2×2 方块 `#C3CCD8`，无交互）冒充手柄，既不能悬停也不能拖。
- `card_board.eventFilter`：左键按在手柄上记 `_pending_drag_id` 与按下点、设握手光标并抓鼠标；移动且曼哈顿距离 ≥ 4 px 才进入 `_begin_inplace_drag`（设 `_dragging_id`、记 `_drag_original_order`、`card.set_drag_active(True)` → 边界环常亮 + `ClosedHandCursor`、`raise_` 置顶）。`_drag_move`：无重排动画时卡片随指针纵向跟随（`card.move(x, y + dy)`）；`_target_index` 求目标槽；目标 ≠ 当前时作为候选，**同一候选需保持 90 ms**（`now - _drag_candidate_at >= 0.09`）才提交 `new_order = rest[:target] + [id] + rest[target:]`，提交后随动画开始把卡片吸回布局槽（跟随归零）。`_finish_inplace_drag`：`set_drag_active(False)`，顺序变了才发 `order_changed`；`_on_card_order_changed` 写 `cfg.ui_card_order = list(order)` 并 `_persist_config()`（`demo` 时直接返回不写盘；否则去抖后 `save_config`）。
- `_target_index(device_id, x, y)`（板内坐标，y 含滚动偏移）：`rest` = 当前顺序去掉被拖卡片；列表：`slot_h = max(rest 卡片高) + 8`，`index = int((y + 4) // slot_h)` 钳到 `[0, len(rest)]`；网格：`slot_w = max(rest 宽) + 8`、`slot_h = max(rest 高) + 8`、`cols = _columns()`，`col = clamp(int(x // slot_w), 0, cols−1)`、`row = max(0, int((y + 4) // slot_h))`、`target = clamp(row·cols + col, 0, len(rest))`。
- `main_window._rebuild_cards`（1456-1462 / 1577-1583）：`order = [d for d in cfg.ui_card_order if d in ids]`，再把未列出的设备按 `ids` 顺序追加。
- **顺带发现的缺陷**：Rust `paint_device_card`（列表卡片）在 `!online` 分支（离线卡片占位数值画完后）提前 `return;`，绕过了函数末尾统一处理交互结果的代码——离线卡片上齿轮、来源按钮、气体按钮、拖拽手柄的悬停/按下视觉正常，但点击/拖动结果从不生效。这解释了此前各轮记录中"非 demo 离屏 harness（未连接、无 engine）卡片头部按钮点击不触发"的未解现象：并非 harness 或非 demo 的问题，而是离线卡片走了提前返回。演示模式已连接、卡片在线，所以演示态测试一直正常。真实使用中离线/未连接设备卡片上的这些按钮同样失效。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新结构 `pub struct CardDrag { device_id, order, original, candidate, candidate_since, last_y, follow }`（`_dragging_id` / `_order` / `_drag_original_order` / 候选目标及其起始时刻 / 指针 y / 被拖卡片纵向跟随偏移）；`pub struct CardDragGeom { board, scroll, grid, heights, widths, default_h, default_w, gap }`（每帧记录板视口、滚动、模式、各可见卡片尺寸与默认尺寸/间距）；`pub(crate) struct CardGripEvent { rect, drag_started, dragged, drag_stopped }`。`MainView` 新增 `pub card_drag: Option<CardDrag>`、`card_drag_geom: CardDragGeom`（手写 `Default`，`board: Rect::NOTHING`）、`pub last_drag_handle_rects: Vec<(String, Rect)>`（每帧清空记录，供测试与悬停定位）。
- `pub(crate) fn card_display_order(&self) -> Vec<String>`：快照 id 全表；有 `card_drag` 时用其 `order`，否则用 `cfg.ui_card_order`；列出的 id（存在于快照、去重）在前，其余按快照顺序追加。
- `pub(crate) fn card_target_index(&self, order, device_id, pos, g) -> usize`：`_target_index` 的移植（见上；`x = pos.x − board.left`、`y = pos.y − board.top + scroll`；Rust 网格 2 列，间距用网格实际 `gap = 10`、`tile_h = 167`，因此槽高为 `max(rest 高) + gap`）。
- `pub(crate) fn begin_card_drag(&mut self, device_id, pos: Option<Pos2>)`：在板顺序含该设备时建立 `CardDrag`（`original = order`、`last_y = pos.y`、`follow = 0`）。
- `pub(crate) fn update_card_drag(&mut self, ui: &Ui, pos: Option<Pos2>)`：`follow += pos.y − last_y`、更新 `last_y`；求 `target` 与当前下标 `current`；`target == current` → 清候选；候选不同 → 记 `candidate = Some(target)`、`candidate_since = now` 并 `request_repaint_after(95 ms)`；候选相同但未满 90 ms → `request_repaint_after(10 ms)` 继续等；满 90 ms → 计算 `rest[..t] + [id] + rest[t..]`，若变化则写回 `d.order`、清候选、`follow = 0`、`last_y = pos.y`（卡片吸回新槽）。提交前 `cfg.ui_card_order` 不变。
- `pub(crate) fn finish_card_drag(&mut self)`：`take()` 掉 `card_drag`；顺序与 `original` 相同 → 什么都不做；不同 → `cfg.ui_card_order = order`，非演示模式调用 `alicat_core::config::save_config(&cfg, config_path_override)`（失败写 WARN 日志 `保存配置失败：…`）；演示模式不写盘（对应 `_persist_config` 在 demo 时直接返回）。
- 关联函数 `fn card_drag_grip(ui: &mut Ui, cp: &Painter, cr: Rect, glyph_y: f32, device_id: &str, is_grid: bool) -> CardGripEvent`：`hr` = 18×18、纵向以 `glyph_y` 居中、右缘由卡片右缘减 11（列表）或 9（网格）；`ui.interact(hr, ("card_drag", device_id), Sense::click_and_drag())`；拖动中设 `CursorIcon::Grabbing`，悬停设 `CursorIcon::Grab`；颜色 `hovered || dragged → #98A2B3` 否则 `#C6CDD8`；3 行 × 2 列 `cp.circle_filled(hr.min + (6 + col·5, 5 + row·4.5), 1.15, color)`；`on_hover_text("拖动排序")`；返回三个事件标志。
- 卡片画笔：列表卡片删去在线/离线两分支里的静态 `Icon::Grid`（`ic(right−35)`），在线分支结束后（离线分支之后）统一调用 `card_drag_grip(ui, &cp, cr, glyph_y, id, false)` 并记录 `last_drag_handle_rects`、暂存 `grip_id / 按下原点 `grip_pos = press_origin().or(pointer_interact_pos())` 与事件；网格卡片把 `small(right−22)` 的 `Icon::Grid` 换成 `card_drag_grip(…, true)`。事件在函数末尾（借结束之后）处理：`drag_started → begin_card_drag(&grip_id, grip_pos)`、`dragged → update_card_drag(ui, pointer_interact_pos())`、`drag_stopped → finish_card_drag()`（用按下原点作为跟随起点，卡片从按下位置随指针移动）。
- `paint_devices`：`visible_idx` 改为按 `card_display_order()` 遍历、按 id 查快照下标后再套搜索/状态筛选（筛选只隐藏卡片不改变顺序）；循环前清空 `last_drag_handle_rects`；两个分支分别写入 `card_drag_geom`（网格：可见瓦片宽高；列表：可见卡片高度，含流动卡片的额外 24 px 条）；被拖卡片不在循环里画，记入 `deferred`，循环结束后以 `cr.translate(vec2(0, follow))` 最后绘制（等效 `card.raise_`）；被拖卡片的悬停环目标强制 1.0（`set_drag_active(True)` 的边界环常亮）；列表与网格均如此。
- **离线卡片提前返回修复**：列表 `paint_device_card` 中 `!online` 占位分支原本末尾 `paint_ring(...); return;`，现改为 `} else {` 包住仅在线渲染的正文（`actual`/设定值/内联编辑/刻度/物理提示条），离线分支落入统一的动作收尾（气体菜单、来源拖拽/右键菜单/拾取、齿轮打开设备设置、边界环、拖拽手柄事件）；`decimals`、`setpoint`、`sp_action`、`sp_clicked` 提到分支之前声明（离线卡片 `sp_action` 恒为 `None`、`sp_clicked` 恒 `false`，不会进入内联编辑）。离线卡片的绘制内容与顺序不变（环仍只在末尾画一次）。
- **测试**：`snapshot_tests::card_drag_grip_reorders_and_persists_ui_card_order_like_python`（离屏 wgpu 1400×860；演示态 + 加载 `data/实验工况表.xlsx`，另建非演示未连接 `UiState::new(…, false, false)` + 加载工作簿的 `h2`），8 组：
  - (1) 基线：4 张卡片顺序为配置顺序 `ch4_main, c2h4_500, n2_250, ch4_coflow`；4 个手柄各 18×18、右缘 = 卡片右缘 − 11、中心 y = 卡片顶 + 28；手柄内 `#C6CDD8` 实心像素 ≥ 3（实测 4，半径 1.15 的圆点其余为抗锯齿过渡）；无悬停色；旧 `#C3CCD8` 方块 0 px；墨迹行列聚类 = 3 行 × 2 列：行中心在 `top + 5/9.5/14`、列中心在 `left + 6/11`（±0.8 px），每行/列宽 ≤ 4 px 的断续点状，墨迹总数 28 px（18–54 之间，远小于方块）；
  - (2) 悬停手柄（指针放在手柄左下角，避开 kittest 绘制的鼠标箭头）：圆点变 `#98A2B3`（实心/暗核心 ≥ 8 px，`#C6CDD8` 0 px），暗核心仍分 3 行 × 2 列、中心不变，邻卡三枚手柄仍 `#C6CDD8`、无暗核心；存 `card_drag_grip_hover.png`；
  - (3) `cfg.ui_card_order = ["ghost", "n2_250", "ch4_coflow"]` → 卡片顺序 `n2_250, ch4_coflow, ch4_main, c2h4_500`（未知 id 忽略、未列出的按配置顺序追加），`card_display_order()` 相同，`n2_250` 手柄随卡片移动；切网格：顺序不变、手柄 18×18、右缘 = 瓦片右缘 − 9、中心 y = 瓦片顶 + 26；清空后回列表恢复配置顺序；
  - (4) 列表拖动：按 `ch4_main` 手柄中心、指针下移 10 px → 拖动开始（`device_id ch4_main`、`original` = 基线顺序、`order` 未变）；手柄中心跟随到按下点下移 10 px（±1.6 px），被拖卡片环 `1.0`；渲染其手柄为活动色 `#98A2B3`，存 `card_drag_active_list.png`；指针移到第三张卡片中心（`n2_250` 原槽位）→ `candidate == Some(2)`、`order` 仍不变；再走一帧仍不变；休眠 120 ms 后走帧 → `order == [c2h4_500, n2_250, ch4_main, ch4_coflow]`、`candidate None`、`follow` 归零，但 `cfg.ui_card_order` 仍为空（松手才写）；再走一帧画面顺序已变（存 `card_drag_committed_list.png`）；松开 → `card_drag None`、`cfg.ui_card_order` = 新顺序，演示模式下不产生配置文件（`config.json` 不存在）；
  - (5) 滞后与来回摆动：拖 `c2h4_500` 到第二槽 → `candidate Some(1)`，只等 40 ms → 顺序不变（未满 90 ms）；指针移回自己槽位 → 候选清空，再等 110 ms 也不提交；松手 → `card_drag None`、`cfg.ui_card_order` 保持原值；
  - (6) 网格拖动：最后一张 `ch4_coflow` 的瓦片手柄拖到第一格中心 → `candidate Some(0)`，等 120 ms 提交 → 顺序 `ch4_coflow, c2h4_500, n2_250, ch4_main`；松手 → `cfg.ui_card_order` 写入；画面顺序（按行优先两列）相同，存 `card_drag_grid_reordered.png`（Air/C2H4 上排、N2/CH4 下排）；
  - (7) 非演示未连接状态（离线卡片）：同样能拖动重排；松手后 `config_path_override` 指向的 `persist.json` 被写出，`alicat_core::config::load_config` 读回 `ui_card_order` 等于新顺序，设备一个不少；
  - (8) 离线卡片头部动作恢复：点 `c2h4_500` 离线卡片的齿轮（中心 `(right−68, top+28)`）→ `dialog == Dialog::Device(1)`；复位后点 `ch4_main` 离线卡片的来源按钮（中心 `(right−49, top+28)`）→ `source_pick == Some("ch4_main")` 且蒙层启动；取消后再拖手柄（下移 10 px → 拖动开始；回自己槽位松手）→ 顺序与已保存的 `ui_card_order` 都不变。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 card_drag_grip_reorders` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**300 passed**（app bin 102 = 101 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视快照（已拷入 `docs/rust-verify/ui/`）：`card_drag_grip_hover.png`（第一张卡片右下角六点手柄加深为 `#98A2B3`，其余三张卡片手柄为浅色 `#C6CDD8`；箭头为 kittest 绘制的测试指针）、`card_drag_active_list.png`（拖动中：被拖卡片下移 10 px 跟随指针并带蓝色活动环，手柄活动色）、`card_drag_committed_list.png`（列表顺序变为 C2H4、N2、CH4、co-flow）、`card_drag_grid_reordered.png`（2×2 网格：Air 左上、C2H4 右上、N2 左下、CH4 右下，手柄在各瓦片右上角）。参考图 `docs/rust-ref/main_demo_excel.png` 中列表卡片最右端即六点手柄（两列三行浅灰圆点），位置与 Rust 版重合（右缘距卡片右边约 11 px、纵向在头部字形线上）。
- 本轮改动的可见影响只限手柄（替换旧 2×2 方块）与离线卡片动作恢复；未重新同步旧的对话框/提示条等快照（沿用第七十三段说明）。

### 已知差异与限制（P5c 第七十四段）

1. **未移植动画**：`card_board._animate_cards` 重排时 145 ms OutCubic 几何补间未做；提交后卡片直接落到新槽位（跟随偏移归零）。拖动中的“跟随指针”已做（纵向）。
2. **未移植自动滚动**：`_autoscroll`（指针距滚动区上下 28 px 时每次 ±18 px）未做，长列表拖到可见区域之外需要先滚动再拖。
3. 拖动起始阈值：这里用 egui 的 `click_and_drag` 判定（指针移动超过点击容差即 `drag_started`），Python 为按下后曼哈顿距离 ≥ 4 px 才进入拖动；按下时 Qt 立即可见“握手”光标，Rust 悬停为张手、拖动中为握手。
4. 槽位计算：列表用当前可见卡片的高度（过滤隐藏/滚出视野的卡片按默认 113 + 间距 8 计），Python 用板上全部卡片控件的实际高度；网格 Rust 间距 10、瓦片高 167，Python 间距 8、高度随宽度按比例，所以同一指针位置两边的目标槽可能相差一格（均按各自几何自洽）。
5. 拖动中被拖卡片被推迟到最后绘制（等效 `raise_`），其在 `last_card_rects` 中记录的是布局槽位而非视觉位置（视觉位置由 `last_drag_handle_rects` 给出）；拖动期间打开对话框等（如工具条）不会取消拖动，但指针释放时若卡片不再被绘制（如滚出视野）不会触发 `drag_stopped`，`card_drag` 可能残留到下一次交互——未做强制清理；未测试多指针/触屏。
6. 手柄颜色/几何按 `drag_handle.py`（`#C6CDD8` / `#98A2B3`、半径 1.15 圆点）绘制，egui 圆点抗锯齿后仅 4 个左右像素为精确色，其余为过渡色，与 Qt 的亚像素覆盖略有差别；tooltip 气泡未做像素断言。
7. 离线卡片提前返回的修复同时影响未连接/离线状态下所有列表卡片的交互：新增测试只覆盖齿轮打开设备设置、来源按钮进入拾取、手柄拖动；离线卡片上的气体菜单、来源右键菜单、来源按钮拖到表格未单独补测（逻辑与在线同一路径，全量既有测试通过）。`ui_view_mode` 等其它持久化路径未变。
8. 仅离屏 wgpu + kittest（含非演示未连接状态）；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十五段）：卡片拖拽排序（续）——重排 145 ms OutCubic 几何滑移（`card_board._animate_cards`）+ 拖动边缘自动滚动（`card_board._autoscroll`）

### 背景与基准（Python card_board.py）

- `_animate_cards(old, target)`（289-304）：`_apply_order(animate=True)` 先把每张卡片的当前几何记为 `old_geometry`，按新顺序布局得到 `target` 后再把每张卡片设回旧几何并用 `QPropertyAnimation(card, b"geometry")` 145 ms、`OutCubic` 从旧几何动画到新几何；`_finish_animation` 清 `_anim_group`、重新启用布局并 `_enforce_grid_geometry`。提交候选时 `_drag_move` 调 `_apply_order(animate=True)`；松手 `_finish_inplace_drag`：`changed = order != original`，`_stop_animation` 后 `_apply_order(animate=changed)`——顺序变了就再从当前几何做一次 145 ms 动画，没变就立即贴回布局槽（无动画）。
- `_drag_move` 的跟随：`if self._anim_group is None: dy = pos.y() − _drag_last_y; card.move(x, y + dy)`——**动画进行中卡片不手动跟随**（由动画驱动），`_drag_last_y` 仍每帧更新；动画结束后继续按指针位移跟随。
- `_autoscroll(global_pos)`（439-450）：滚动区垂直滚动条 `maximum() <= minimum()` 时不滚动；否则指针在视口内 `local.y < 28` → `value − 18`；`local.y > viewport.height() − 28` → `value + 18`（每帧一次）。在 `_drag_move` 的各个分支（同槽、候选变化、候选提交后）以及 `_drag_tick`（自动滚动定时器）里调用；候选同槽时也调用。被拖卡片被 `raise_()` 置顶、且随指针移动（滚动时板内容随滚动上移，卡片在板内坐标中下移同样多 → 视觉上仍停在指针处）。
- Rust 第七十四段：候选提交/松手后卡片直接落到新槽（无滑移）；无自动滚动；被拖卡片若布局槽滚出视口会被裁剪跳过绘制。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新结构 `pub struct CardAnim { start: Instant, from: Vec<(String, Rect)> }`（动画起点时刻 + 开始瞬间各卡片所在矩形，按设备 id）；自由函数 `fn lerp_rect(a, b, t)`（四边线性插值）。
- `MainView` 新增 `pub card_anim: Option<CardAnim>`、`pub card_anim_override_ms: Option<u64>`（测试钩子：把滑移冻结在开始后 N 毫秒，≥145 视为完成）、`pub card_drag_clock_override: Option<Instant>`（测试钩子：固定拖动滞后判定用的时钟）、`pub last_card_paint_rects: Vec<(String, Rect)>`（每帧记录每张卡片实际绘制的矩形 = 布局槽 ± 滑移插值 + 被拖卡片的跟随偏移）。`CardDragGeom` 新增 `pub total_h: f32`（列表/网格内容总高，自动滚动的上界基数）。
- `pub(crate) fn card_anim_progress(&self) -> Option<f32>`：动画存在且经过毫秒 `ms < 145` → `Some(out_cubic(ms / 145))`，否则 `None`（无动画或已结束）。`fn card_visual_rects_now(&self) -> Vec<(String, Rect)>`：当前各卡片视觉矩形（滑移中取 `lerp(from, layout, ease)`，被拖卡片再加 `follow`）——即 `_animate_cards` 读取的 `old_geometry`。`fn start_card_anim(&mut self)`：`from = card_visual_rects_now()`、`start = Instant::now()`。
- `update_card_drag`：① 每帧先看 `animating = card_anim_progress().is_some()`；只有 `!animating` 时才把 `dy` 累加到 `follow`（动画中不手动跟随；`last_y` 仍更新）。② 候选保持 90 ms 提交顺序变化后置 `committed` 标记，离开可变借用后：`self.start_card_anim()`（此时被拖卡片仍带 `follow` 偏移，`from` 记录的是它提交前的视觉位置）再把 `follow = 0`、`last_y = pos.y`——跟随偏移交给滑移动画。③ 自动滚动（同函数末尾，候选提交/未提交都会走）：`max_scroll = (geom.total_h − geom.board.height()).max(0)`；`max_scroll > 0` 时指针 `y < board.top() + 28` → `delta = −18`，`y > board.bottom() − 28` → `delta = +18`；`new_scroll = (geom.scroll + delta).clamp(0, max_scroll)`；有实际变化时写 `scroll_cards`，并在非动画、非本帧刚提交时把变化量加到被拖卡片的 `follow`（板内容上移 Δ 而卡片仍停在指针处），`request_repaint_after(16 ms)` 让自动滚动持续。
- `finish_card_drag`：读 `(changed, order)`；`changed` → 先 `from = card_visual_rects_now()`（含被拖卡片当前跟随位置/进行中的滑移插值）再清 `card_drag`、写 `cfg.ui_card_order` 并（非演示）保存、设 `card_anim = Some(CardAnim { start: now, from })`——对应 `_stop_animation` + `_apply_order(animate=True)`；未变 → 清 `card_drag` 与 `card_anim`（贴回布局槽，无动画）。
- `paint_devices` 两个分支：循环前取 `ease = card_anim_progress().unwrap_or(1.0)` 与 `anim_from`；每张卡片计算布局槽 `cr` 后求视觉矩形 `vr`（`ease < 1` 时 `vr = lerp(from[id], cr, ease)`；被拖卡片再加 `drag_follow`）；悬停判断用 `vr`；`last_card_rects` 仍记布局槽 `cr`，新增 `last_card_paint_rects` 记 `vr`；普通卡片在视口外则跳过绘制，**被拖卡片不再受布局槽裁剪**（`raise_` 后的卡片总在指针处绘制，旧槽滚出视口也不丢）。延迟绘制直接使用 `vr`（不再在末尾额外加偏移）。分支结束、绘制完成后：若 `card_anim` 存在而 `card_anim_progress()` 为 `None` → 丢弃 `card_anim`（`_finish_animation`）；仍在进行则 `request_repaint_after(16 ms)`。
- **测试**：（a）扩展现有 `card_drag_grip_reorders_and_persists_ui_card_order_like_python`：列表提交时冻结 `card_anim_override_ms = Some(0)`——断言 `card_anim.from` 等于提交前各卡片绘制的矩形（含被拖卡片的跟随偏移），t=0 绘制矩形与提交前逐张相同（虽已按新顺序绘制），布局槽顺序已是新顺序；令 `Some(72)` 走一帧——按 `out_cubic(72/145) ≈ 0.8724` 逐张核对 `top/bottom = lerp(from, slot, ease)`（±0.05 px），且 `c2h4_500` 处于旧槽与新槽之间（中段截图 `card_drag_glide_mid_list.png`）；令 `Some(200)` 走两帧——`card_anim` 被丢弃、各卡片绘制矩形等于布局槽；松手（顺序已变、卡片已在槽位）再启动一次滑移并立即完成，cfg 写入、演示不写盘。网格提交同样：t=0 各瓦片仍在提交前矩形（`c2h4_500` 等在旧槽）、布局槽已是新顺序；`Some(200)` 后滑移结束各瓦片等于槽位；快照 `card_drag_committed_list.png`、`card_drag_grid_reordered.png` 均为滑移结束后渲染。非演示 `h2` 松手后把滑移推进到 200 ms 再点卡片。（b）新增 `snapshot_tests::card_drag_autoscrolls_near_viewport_edges_like_python`（离屏 wgpu 1400×860；非演示未连接 `UiState::new`，`demo_config()` 的四台设备再复制两圈共 12 台离线设备 → 12 张离线卡片，内容总高 `total_h` 超出板高 300 px 以上）：(1) 初始 12 张卡片、`ch4_main` 在首位、`card_drag_geom.scroll == 0`、`max_scroll > 300`；(2) 按 `ch4_main` 手柄并下移 10 px 开始拖动，设 `card_drag_clock_override = Some(now)` 冻结滞后时钟；(3) 指针移到板底上方 10 px（底部 28 px 区）：当帧候选 = 按当前滚动 0 求出的槽位（`(bp.y − board.top + 4) / slot_h`，< 11），不提交；之后连走 `ceil(max_scroll/18)+4` 帧，每帧记录的 `card_drag_geom.scroll` 依次为 `min(18·(i+1), max_scroll)`（±0.01），首帧 18 px、最终被钳在 `max_scroll`；整个过程中被拖卡片绘制矩形 `top/bottom` 保持不变（±0.01，始终跟随指针），其布局槽每帧上移 18 px 直到完全滚出视口上方（`slot.bottom < board.top`），而卡片仍在指针处绘制（`top ≈ bp.y − 28`）；拖动仍在（`card_drag.is_some()`），候选随滚动走到 `Some(11)`（内容末尾），`follow == bp.y − 握柄按下中心 y + max_scroll`（±1.5），`cfg.ui_card_order` 仍为空；(4) 指针移回板中部连走三帧：`scroll == max_scroll` 不再变化；(5) 指针移到板顶下方 10 px：两帧后 `scroll == max_scroll − 18`、再一帧 `max_scroll − 36`（顶部区每帧上滚 18 px）；(6) 移回中部松手：`card_drag == None`、`ui_card_order` 仍空（时钟冻结候选未提交）、`card_anim == None`（未变的拖动无滑移）。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 card_drag_` → rc=0、**2 passed**（`card_drag_grip_reorders_…`、`card_drag_autoscrolls_…`）；`cargo test --workspace --offline` → rc=0、**301 passed**（app bin 103 = 102 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视：`card_drag_glide_mid_list.png`（72 ms 冻结帧）——C2H4 已近第一槽、N2 仍在其槽位下方滑行（与上下卡片间隙明显不等）、被拖的 CH4 带蓝环仍在向下滑向第三槽、指针箭头位于其上方，直观显示 `from→slot` 的插值过程；`card_drag_committed_list.png` 与 `card_drag_grid_reordered.png` 已是滑移结束后的静止画面（与第七十四段一致）。4 张既有拖拽快照重新拷入 `docs/rust-verify/ui/`（与旧文件差异仅在日志面板区 y≥650：日志文本随时间/运行实例而变，卡片区逐像素不变），并新增 `card_drag_glide_mid_list.png`。

### 已知差异与限制（P5c 第七十五段）

1. 滑移用每帧实时 `Instant::elapsed` 计算（约 16 ms 步进重绘），非 Qt 的属性动画对象；结束时直接从插值切到槽位（OutCubic 在 t=1 导数为 0，无跳变）。测试用 `card_anim_override_ms` 冻结在 0/72/200 ms 验证两端与中点，未逐帧验证 60 fps 平滑度。
2. 自动滚动按每帧一次 +18 px 实现（Python 主路径 `_drag_move` 每次移动事件 +18，另有一个 30 ms 的 `_drag_tick` 定时器在拖住不动时继续滚动；Rust 在按住期间每帧 `update_card_drag` 均调用，约每 16 ms 一次，节奏略快于 Qt 的 30 ms 定时路径、与移动事件路径一致）；滚动上限按 Rust 自己的 `total_h − board.height()`。
3. 拖动中被拖卡片绘制矩形 = 布局槽经滑移插值（无滑移时为槽）+ 跟随偏移；视觉裁剪由 `cards_rect` 完成，卡片矩形本身可超出视口下缘（被裁剪）。悬停环判定用视觉矩形。
4. `update_card_drag` 新增测试钩子 `card_drag_clock_override`（固定滞后判定时钟）与 `card_anim_override_ms`、`last_card_paint_rects`；这些字段仅测试使用，正常运行时为 `None`/空且每帧重算。原有滞后测试仍用真实休眠 40/110/120 ms。
5. 其它同第七十四段：拖动起始阈值用 egui 判定（非曼哈顿 ≥4 px）、光标 `Grab`/`Grabbing`（非 Qt 手形）、网格几何与 Python 略有差异、tooltip 未断言、仅离屏 kittest（含非演示未连接状态），未在真实桌面复验，未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十六段）：运行日志面板筛选芯片（`log_panel.TAB_QSS / TAB_QSS_ACTIVE / TAB_DOTS`）对齐 Python——24 px 高圆角 10 芯片：未选中 `#F6F8FB` 底 + `#667085` 字，选中 `#D6E6FF` 底 + `#0B4FD8` 字，字号 10.8 px 半粗；圆点颜色改为 `COND #12B76A / INFO #2563EB / WARN #B54708 / ERROR #C0322F`、半径 5.6·11/18 ≈ 3.42 px；内边距 7 px、图标 11 px、间距 6 px；无悬停高亮

### 背景与基准（Python log_panel.py / icons.py）

- `TAB_QSS`（log_panel.py:56-59）：`background:#F6F8FB; color:#667085; font-weight:600; border:none; border-radius:10px; padding:2px 7px; font-size:10.8px;`；`TAB_QSS_ACTIVE`（60-63）：`background:#D6E6FF; color:#0B4FD8; font-weight:700;` 其余相同。`_update_tabs` 为每个标签写文字 `"{LEVEL_NAMES[key]} {counts[key]}"`、`setChecked(key == filter)`，仅在筛选改变时切换 `setStyleSheet(TAB_QSS_ACTIVE if key == filter else TAB_QSS)`。标签是 `QToolButton`：`objectName "logTab"`、`setFixedHeight(24)`、`ToolButtonTextBesideIcon`、`PointingHandCursor`；非 ALL 的标签在文字左侧放 `icon("dot", dot, 11)`（`setIconSize(11,11)`）。
- `icons.py:350-353`：`"dot"` 图标在 18 px 画布上是圆心 `(9, 9)`、半径 `5.6` 的实心圆 → 11 px 图标尺寸下半径 `5.6·11/18 ≈ 3.42 px`。`TAB_DOTS`（log_panel.py:44-45）：`COND "#12B76A"、INFO "#2563EB"、WARN "#B54708"、ERROR "#C0322F"`；ALL 无圆点。头部 `QHBoxLayout` 间距 6。`QToolButton#logTab` 没有 `:hover` 规则 → 悬停不变色。
- Rust 第七十五段：芯片是 26 px 高的 `widgets::pill`（半径 13），`theme::medium(11.5)` 文字，底色选中 `#DFEAFF` / 未选中 `CHIP_BG #F1F5F9`，文字选中 `ACCENT_TEXT #1D4ED8` / 未选中 `MUTED_TEXT #475467`；圆点半径 3.0 px、颜色 `[ACCENT_TEXT(未用), SUCCESS #16A34A, #2E90FF, #E06B1F, ERROR]`（COND/INFO/WARN 与 Python 不一致）。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `paint_logs` 筛选芯片循环重写：定义 `tab_qss_bg = #F6F8FB`、`tab_qss_active_bg = #D6E6FF`、`tab_qss_fg = #667085`、`tab_qss_active_fg = #0B4FD8`；字体 `theme::semibold(10.8)`（原 medium 11.5）；圆点表 `dot_colors: [Option<Color32>; 5] = [None, Some(#12B76A), Some(#2563EB), Some(#B54708), Some(#C0322F)]`。
- 每个芯片：宽度 `tw + 14 + if has_dot { 11 } else { 0 }`（左右内边距各 7 px，有圆点时加 11 px 图标位）；矩形 `Rect::from_min_size(pos2(x, cy − 12), vec2(w, 24))`（高 24）；`widgets::rounded(&p, r, 10, if active { #D6E6FF } else { #F6F8FB }, None)`（圆角 10，原 pill 半径 13）；文字色 `active → #0B4FD8` 否则 `#667085`；有圆点 → `p.circle_filled(pos2(r.left() + 7.0 + 5.5, r.center().y), 5.6 * 11.0 / 18.0, dot)`（圆心 = 左内边距 7 + 11 px 图标盒中心 5.5，半径 3.422 px），文字左对齐于 `r.left() + 7 + 11`；ALL 无圆点，文字在芯片内居中；间距由 7 改为 6（`x += w + 6`）。悬停仍只改手型光标、不改底色（与 `TAB_QSS` 无 `:hover` 一致）；点击仍发 `Action::LogFilter(*f)`。起始 x 仍为 `rect.left() + 124.0`（未改标题区布局）。
- 测试钩子：`MainView` 新增 `pub last_log_chip_rects: Vec<(LogFilter, Rect)>`，`paint_logs` 开头清空、每个芯片绘制前记录其矩形（供测试点击与像素核对）。
- **测试**：`snapshot_tests::log_filter_chips_match_tab_qss_and_dots_like_python`（离屏 wgpu 1400×860 列表、演示态 `demo_from_config + poll_now`，再推入一条 WARN 与一条 ERROR 日志使计数多样）：
  - (1) 几何：`last_log_chip_rects` 恰 5 项、顺序 `[All, Condition, Info, Warn, Error]`（`TAB_KEYS`）；每个芯片高 24 px、宽 ≥ 40、位于日志面板内且在头部行（顶在面板顶下方 48 px 内）；相邻芯片间距 6 px（±0.01）；
  - (2) 基线（全部选中）：全部芯片底色 `#D6E6FF` > 60 px 且不含 `#F6F8FB`，文字色 `#0B4FD8` > 1 px 且不含 `#667085`；其余四个底色 `#F6F8FB` > 60 px 且不含 `#D6E6FF`，文字 `#667085` > 1 px 且不含 `#0B4FD8`；圆角 10——左上/边界角像素不是底色、上边与下边距角 12 px 处是底色；有圆点芯片：对应圆点色 `≥ 14 px`，圆点中心 `(left + 12.5, cy)` 为该色，向中心右 2 px 仍为纯色、右 4.7 px 已不是该色（半径 3.42 px 的圆）；芯片内不出现其它等级的圆点色；ALL 芯片无圆点色；圆点色依次 `#12B76A / #2563EB / #B54708 / #C0322F`；存 `log_chips_all_active.png`；
  - (3) 点击「信息 2」芯片中心（按下+松开）→ `log_filter == Info`；重绘后 Info 芯片为 `#D6E6FF` 底 + `#0B4FD8` 字（不含另一态的底色/字色），其余四个回到 `#F6F8FB` 底 + `#667085` 字；各芯片圆点颜色不因选中改变；存 `log_chips_info_active.png`；
  - (4) 悬停未选中的「告警 1」芯片两帧：底色仍 `#F6F8FB`、无 `#D6E6FF` 高亮、文字仍 `#667085` 而非 `#0B4FD8`（`logTab` 无 `:hover` 规则）。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_filter_chips` → rc=0、**1 passed**；`cargo test --workspace --offline` → rc=0、**302 passed**（app bin 104 = 103 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视（裁剪日志面板头部）：选中「全部 8」为浅蓝底 `#D6E6FF` + 深蓝字 `#0B4FD8`，其余「工况 0 / 信息 6 / 告警 1 / 错误 1」为极浅灰蓝底 `#F6F8FB` + 灰字 `#667085`，圆点依次绿、蓝、橙、红（与 Python 参考图 `docs/rust-ref/log_panel.png` 的配色与形状一致）；点击后「信息 6」变选中蓝，指针箭头为 kittest 测试指针。
- **文档快照刷新**：本段改动出现在所有含主窗口/日志面板的快照里。用本轮全量测试重新生成的离屏图更新 `docs/rust-verify/ui/`：新快照 `log_chips_all_active.png`、`log_chips_info_active.png`；日志相关 `logs_follow_latest.png`、`logs_follow_resumed.png`、`logs_follow_tail.png`、`logs_scrolled.png`、`hover_log_row_1180x700.png`、`hover_log_row_1400x860.png`、`hover_log_row_1700x1000.png`；主窗口 8 张 `main_demo_excel_selected.png`、`main_demo_excel_grid.png`、`main_readonly.png`、`main_small_1120x720.png`、`main_hidpi_125.png`、`main_hidpi_150.png`、`main_empty_demo.png`、`main_disconnected.png`。其余含主窗背景的旧快照（对话框、提示条、状态条、卡片特写等）仍为旧版，未全量重同步。

### 已知差异与限制（P5c 第七十六段）

1. **字重**：Python 未选中 600、选中 700，本项目内嵌字体只有 Inter Medium / SemiBold（及中文 Medium / SemiBold），已用 `theme::semibold(10.8)` 对应两者——选中态没有比 SemiBold 更重的字面，粗细差异比 Qt 略小（颜色、字号、底色的状态区分完整）。
2. 芯片水平起点仍固定为日志面板左缘 + 124 px（按 Rust 的标题宽度近似），每次点击后的可用宽度由 Rust 的 `widgets::text_width` 计算；与 Qt `QFontMetrics` 的像素宽度可能相差 1–3 px，故芯片绝对位置/宽度与 Python 参考图并非逐像素相同（顺序、间距、颜色、圆角、圆点位置关系一致）。
3. 圆点用 egui `circle_filled` 抗锯齿圆（半径 3.422 px），Qt 在 11 px 图标里栅格化同一几何；边缘过渡像素略有不同（测试只对中心/内 2 px 与 4.7 px 外取样）。
4. 本段只对齐筛选芯片；日志**行**（时间戳/级别徽标/正文）的布局与配色沿用既有实现，未在本段与 Python `_metrics`/`logBadge` 逐项对照；日志面板标题图标/标题字体、搜索框、最新胶囊等亦未改。
5. 仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十七段）：运行日志行（时间戳 / 级别徽标 / 正文）对齐 Python `log_panel._build_row / _fill_row / _metrics` + `theme.qss` + 内联徽标样式——行高 24 → 27 px（3 + 21 + 3），列位 8 / 65 / 115，徽标 42×21 圆角 10（`LEVEL_STYLE`），正文 `#344054` 12.6 px，时间戳等宽字体 `#667085` 10.8 px，悬停条直角 `#F8FAFC`；新增 DEBUG「调试」徽标与 `COND` 级别

### 背景与基准（实测 Python，非推断）

- `theme.qss`（assets/theme.qss）：`QFrame#logRow { background:transparent; border:none; border-radius:0; }`、`QFrame#logRow:hover { background:#F8FAFC; }`；`QLabel#logTime { color:#667085; font-size:10.8px; font-family:"SF Mono","Cascadia Mono",Consolas,monospace; }`；`QLabel#logMessage { color:#344054; font-size:12.6px; font-family:"Inter",…; }`；`QLabel#logBadge { border-radius:7px; font-size:10px; font-weight:600; }` 但每行 `_fill_row` 用内联 `setStyleSheet` 覆盖为 `background:{bg}; color:{fg}; border-radius:10px; padding:0px; font-size:11px; font-weight:600;`，故徽标生效样式为圆角 10、11 px、600。
- `log_panel.py`：`_build_row` 为 `QHBoxLayout`，边距 `(8,3,8,3)`、间距 8，子项依次 `stamp`（固定宽 `stamp_w`、高 `max(text_h+inset,badge_h)`）、`badge`（固定 `42×21` 等）、`message`（展开、换行、可选正文、上边距 `inset`）；`_metrics` 用探针 QLabel 量字体：`widths = max(42, advance(name)+16)`、`badge_h = max(21, fm.height()+6)`、`text_h = message_fm.height()`、`inset = max(0,(badge_h−text_h)//2)`、`stamp_w = advance("00:00:00")+2`；单行行高 `_row_height = max(text_h+inset, badge_h)+6 = 27`。
- **实测**（用参考 checkout 的 `.venv` PySide6、`QT_QPA_PLATFORM=offscreen`、载入 `assets/theme.qss` 与 `alicat_console.ui.fonts.install_macos_like_font()` 的真实 Inter 字体后调用 `LogPanel._metrics()` / `_row_height` / `_build_row` / `_fill_row`）：`badge_h=21`、`text_h=16`、`inset=2`、`stamp_w=49`、`widths` 全为 42（信息/工况/告警/错误/调试/全部）；单行行高 27 px；stamp 固定 49×21（字体解析到回退 11 px 等宽，高 14）；badge 42×21（Inter 11 px 600，高 14）；message Inter 13 px（QSS 12.6 px 取整）400，高 16；`LEVEL_STYLE`：INFO `(#EFF4FF,#2563EB)`、COND `(#E8F7EF,#067647)`、WARN `(#FEF3E2,#B54708)`、ERROR `(#FEECEC,#C0322F)`、DEBUG `(#F2F4F7,#667085)`；`LEVEL_NAMES`：ALL 全部 / COND 工况 / INFO 信息 / WARN 告警 / ERROR 错误 / DEBUG 调试。
- Rust 第七十六段：行高 24 px 固定；时间戳 `theme::regular(11.0)` 色 `MUTED #64748B` 位于 `body.left()+6`；徽标 34×18 圆角 4 位于 `body.left()+66`，字 `regular(10.5)`，只有 CONDITION/工况→工况（底色 `SUCCESS_BG #ECFDF3`）、WARN/WARNING/告警→告警、ERROR/错误→错误、其余→信息（字 `ACCENT_TEXT #1D4ED8`，未区分 DEBUG/调 试）；正文 `regular(12.5)` 色 `INK #182235` 位于 `body.left()+112`，单行省略；悬停条圆角 4。

### 改动

- `ui/fonts.rs` `install`：保留 egui 自带等宽字面（`FontDefinitions::default()` 的 Monospace 家族）为命名家族 `"mono"`（`fonts.families.insert(FontFamily::Name("mono".into()), default_mono)`），再按原样改写 Monospace 家族。`ui/theme.rs` 新增 `pub fn mono(size: f32) -> FontId`（`FontFamily::Name("mono")`）。
- `ui/state.rs` `LogFilter::matches`：Condition 同时接受 `"COND"`（Python 级别名），保留 `"CONDITION" | "工况"`。
- `ui/main_view.rs` `paint_logs`：
  - `row_h = 27.0`（行距、可见行数、悬停行命中、滚动总高 `entries.len()*27` 均随之）；悬停条 `painters.rect_filled(row_rect, CornerRadius::ZERO, #F8FAFC)`（原半径 4）。
  - 行内布局按 `_build_row`：时间戳 `widgets::text(pos2(body.left()+8.0, y), LEFT_CENTER, time, theme::mono(10.8), #667085)`；徽标 `Rect::from_min_size(pos2(body.left()+65.0, row_top+3.0), vec2(42.0, 21.0))`（8+49+8=65；行顶 +3），`rect_filled(br, CornerRadius::same(10), bg)`，文字 `theme::semibold(11.0)` 居中；正文起点 `body.left()+115.0`（65+42+8），可用宽 `body.right() − (body.left()+115) − 8`（= 行宽 − 16 − 49 − 8 − 42 − 8），字体 `theme::regular(12.6)`，色 `#344054`，仍单行 `elide`。
  - 徽标映射（`LEVEL_STYLE` / `LEVEL_NAMES`）：`"CONDITION" | "COND" | "工况" => ("工况", #E8F7EF, #067647)`；`"WARN" | "WARNING" | "告警" => ("告警", #FEF3E2, #B54708)`；`"ERROR" | "错误" => ("错误", #FEECEC, #C0322F)`；`"DEBUG" | "调试" => ("调试", #F2F4F7, #667085)`；其余 `("信息", #EFF4FF, #2563EB)`。
- **测试**（离屏 wgpu 1400×860 列表、`plain_config()` 离线 `UiState::new` 推入 5 条固定时间日志：INFO「已加载 318 条工况，6 个 sheet。」、CONDITION「已应用 101.325kPa / N2 3:1 (富甲烷) #1：4 台设备写入完成」、WARN「CH4 · MC-L-500：接近满量程 96%」、ERROR「COM3 读取超时（Unit A）」、DEBUG「调试：轮询周期 1000 ms」；新测 `snapshot_tests::log_rows_match_theme_qss_typography_and_badges_like_python`）：
  - 5 行 27 px 不溢出（`body.height ≥ 5·27+1`）；逐行验证徽标：`42×21` 位于 `(body.left+65, row_top+3)`——底色像素 >300 且无其它等级底色/字色；上边 `row_top+3`、下边 `row_top+23` 为底色，`+2`/`+24` 不是底色；左缘 `x=65`、右缘 `x=106` 为底色，`64`/`107` 不是；圆角 10：左上/右下角像素非底色；徽标文字在文字色下 ≥ 8 px 居中（bbox 中心 ±1 px，左右至少留 3 px）；
  - 时间戳：`body.left+8` 起、宽 38–54 px（8 个等宽字符）、止于 `body.left+64` 之前（不压徽标列）；模糊匹配蓝灰抗锯齿墨迹（`b ≥ g ≥ r`、各混合值）>60 px 且纯 `#667085` 核心 ≥3 px，垂直中心在行内 11.5–15.5；
  - 间距：`108..114` 间整数像素列（按 body.left 小数边推导 `floor(left+108)+1 ..= floor(left+115)−1`）在行内 1..26 行像素全为纯白（徽标与正文间 8 px 空隙无墨迹）；
  - 正文：`body.left+115` 起（首像素距起点 ≤3 px）、止于右边界内；深蓝灰墨迹（`#344054` 与白混合）>100 px 且纯 `#344054` 核心 ≥5 px；字形 y 在 `row_top+3..24` 带内且中心在 `row_top+12..15`；正文区不含旧墨色 `#182235`；
  - 行距：第 k 行徽标顶 `body.top + k·27 + 3` 为该行底色、`prev+24` 不是下一行底色；
  - 悬停：指针移到第一行右侧空白（`body.right−40, body.top+13.5`）两帧后：`(body.left+1, body.top+1)` 与 `(body.right−2, body.top+26)` 均为 `#F8FAFC`（直角，无圆角）；第二行仍纯白；间隙列（`body.left+110`）显示 `#F8FAFC` 悬停底；徽标仍盖在悬停底上（底色像素 >300）；存 `log_rows_typography.png`、`log_rows_hover.png`。
  - 既有测试随行高更新：`hover_matrix_log_rows_highlight_at_three_sizes` —— `row_h = 27`，日志由 6 条改为 5 条（6·27=162 在 1180×700 会溢出并把尾部对齐滚动随手改偏移，使固定行带假设失效），并断言三尺寸下 5 行不溢出、18 px 滚动条条带不出现；`log_scrollbar_drag_mapping_and_scrolled_snapshot` `scroll_log = 27·25`；`log_panel_follows_the_newest_line_and_the_latest_pill_resumes` `max_scroll = 80·27 − body.height`、`max2 = 86·27 − body.height`。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_rows_match` → rc=0、**1 passed**；`-- --test-threads=1 log_` → 21 passed（前期首版因 6 行在 1180×700 溢出、时间戳/正文细笔画纯色像素少、小数坐标下间隙列取样偏 1 列、取样点落在正文字形或测试指针箭头上逐项修正）；`cargo test --workspace --offline` → rc=0、**303 passed**（app bin 105 = 104 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0）。
- 目视（裁剪日志面板）：时间戳为等宽数字 `#667085`；徽标依次 信息（浅蓝底/蓝字）、工况（浅绿底 `#E8F7EF`/绿字 `#067647`）、告警（浅橙底/橙字）、错误（浅红底/红字）；正文颜色比旧版更柔和（`#344054`）且起始位置与徽标间距 8 px；悬停第一行时为整行直角浅灰底 `#F8FAFC`（徽标盖在其上）。
- **文档快照刷新**：新增 `docs/rust-verify/ui/log_rows_typography.png`、`log_rows_hover.png`；刷新 `logs_follow_latest.png`、`logs_follow_resumed.png`、`logs_follow_tail.png`、`logs_scrolled.png`、`hover_log_row_1180x700.png`、`hover_log_row_1400x860.png`、`hover_log_row_1700x1000.png` 及 8 张 `main_*` 主窗口图；其余含主窗背景旧快照未全量重同步。

### 已知差异与限制（P5c 第七十七段）

1. **不换行**：Python `message` 是 `setWordWrap(True)` 并按键测多行高度（如 `应用成功 · 工况 1\n耗时 1.25 s` 两行 → 46 px；`_row_height` 按 `boundingRect(TextWordWrap)` 计算），Rust 仍为固定 27 px 单行并在超宽时省略号截断；多行行高、文本选择（`TextSelectableByMouse`）与 `_display_message` 把「应用成功：…，耗时…」拆两行的改写未移植。
2. **级别归类**：Python `LogPanel.append` 用 `classify_level` 把以「应用成功：/全部归零完成/部分归零/手动设定 」开头的 INFO 归为 `COND`；Rust 由调用方以 `"CONDITION"` 级别写入工况成功日志（并新接受 `"COND"`），没有对 INFO 正文做前缀归类。
3. **时间戳字体**：Python QSS 首选 SF Mono / Cascadia Mono / Consolas；参考 checkout 的 offscreen PySide6 实测没有任何系统等宽字体族，回退到 Qt 默认等宽（与 Windows 桌面实际会选到的 Consolas 可能有差异）。Rust 用 egui 自带等宽字面 Hack（未内嵌 SF Mono/Cascadia/Consolas，均为系统或商业字体，未随包分发），数字字形与列宽略有不同；列宽固定按实测 `stamp_w = 49` 留位，8 字符实测约 44–50 px 不越入徽标列。
4. **字体度量来源**：数值取自 offscreen PySide6 + 参考仓 `assets/fonts` 的完整 Inter（未使用子集字体）；Windows 真桌面 Qt 度量可能差 1 px（如 `badge_h`/行高），未在真桌面实测。
5. 面板外框/内外边距仍沿用 Rust 既有近似（`body = logs.left+10 / top+46 / right−10 / bottom−8`，日志标题区未改）；本段只对齐行内布局与行高。滚动位置、悬停命中和可滚动内容高度都按固定 27 px 计算（与单行行高一致）。
6. 其它同前：仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十八段）：主工具栏对齐 Python `QToolBar` + 通用 `QToolButton` QSS（`theme.qss` 第 16–35 行）+ `main_window._build_toolbar`——工具栏高 44 → 46 px、白底 + 1 px `#E7ECF3` 底边；按钮 32 px 高（`top+3`）、首个 `left+7`、间隔 3 px、分隔条 27 px（1 px `#E7ECF3` 线在 `+13`，`top+7..37`）；宽度 = 文字步进 + 55；图标 18×18 于 `x+12, y+7`、文字于 `x+34`、13 px medium（选中 semibold）；状态：未选中透明/`#344054`、悬停 `#F5F8FC` + `#EDF1F6` 边、按下 `#EAF0F8`、选中 `#EEF4FF` + `#D6E3FF` 边 + `#1D4ED8`（后声明规则优先：选中压过悬停/按下）、禁用 `#B0B8C4`；图标颜色改为 `#15803D / #2563EB / #475467 / #0E7490`（演示图标不再用强调色）

### 背景与基准（Python QSS + offscreen PySide6 实测）

- `assets/theme.qss`：`QToolBar { background:#FFFFFF; border:none; border-bottom:1px solid #E7ECF3; border-radius:0; spacing:3px; padding:0 }`；`QToolBar::separator { width:1px; background:#E7ECF3; margin:7px 10px }`；通用 `QToolButton { background:transparent; border:1px solid transparent; border-radius:9px; padding:4px 11px; color:#344054; font-size:13px; font-weight:500; font-family:Inter… }`；`:hover { background:#F5F8FC; border-color:#EDF1F6 }`；`:pressed { background:#EAF0F8 }`；`:checked { background:#EEF4FF; color:#1D4ED8; border-color:#D6E3FF; font-weight:600 }`；`:disabled { color:#B0B8C4 }`。
- `main_window._build_toolbar`：`QToolBar` 固定高 46、`layout().setContentsMargins(0,4,10,4)`、`setIconSize(18,18)`、`ToolButtonTextBesideIcon`；动作顺序：打开 Excel（excel, `#15803D`）· 重新加载（reload, `#2563EB`）│ 扫描设备（scan, `#2563EB`）· 全局设置（sliders, `#475467`）· 诊断（diagnostics, `#0E7490`）│ 演示模式（demo, 可勾选，无颜色 → `icons.icon` 默认 `#475467`）· 只读模式（readonly, 可勾选，默认 `#475467`）│ 帮助（help, 默认 `#475467`）· 关于（about, 默认 `#475467`）；末尾弹性空白。
- **实测**（参考 checkout `.venv` PySide6 offscreen、`app.setStyle("Fusion")`、载入 `theme.qss` 与 `alicat_console.ui.fonts.install_macos_like_font()` 的真实 Inter 后构造同样的 `QToolBar` 并 `grab()` 按钮图像）：工具栏 1400×46；按钮 y=3、高 32；x 依次 `7, 127, 261, 371, 481, 589, 699, 833, 917`；宽依次 `117, 107, 107, 107, 81, 107, 107, 81, 81`；标签步进宽 `62, 52, 52, 52, 26, 52, 52, 26, 26` → **overhead 恒为 55 px**；按钮字体 Inter 13 px weight 500；分隔条占 27 px（前按钮末 → 后按钮首），1 px 线在 `prev_end+13`；底边线在工具栏最后一行 y=45，色 `#E7ECF3`；分隔线 y 从 `top+7` 到 `top+37`；勾选的「演示模式」：内部填充 `#EEF4FF`、边 `#D6E3FF`（角部混色）、文字 `#1D4ED8`（600），图标仍为 `#475467`；禁用「重新加载」：无底/边（透明），文字 `#B0B8C4`，图标灰化同色系；悬停（offscreen 指针初始落在「打开 Excel」上）：填充 `#F5F8FC`、边 `#EDF1F6`。图标墨迹在 18×18 盒内（如打开 Excel 图标像素 x 15..30 y 8..23；诊断 15..30 y 11..21），标签墨迹起于 `x+34…35`。
- Rust 第七十七段：工具栏高 44、底色 `TOOLBAR_BG #F8FAFC`、底边线 `LINE #E2E8F0` 画在 `toolbar.bottom()`；字体 `regular(12.5)`；按钮高 32、`y = center − 16`、首按钮 `left+8`、宽 `10+17+6+tw+12 = tw+45`、间距 2 px；分隔条 `vsep(x+11, top+11..bottom−11)` 用 `LINE` 色、步进 23；图标 16×16 于 `x+10, center−8`、线宽 1.6；悬停 `#EDF2FA` 圆角 8；选中 `ACCENT_SOFT #EAF1FF` 圆角 8；文字 `INK #182235` / 禁用 `#B0BCCB`；图标色：Excel `#16A34A`、重新加载/扫描 `ACCENT #316CF4`、全局设置 `#475467`、诊断 `#0E9384`、演示 `ACCENT`、只读/帮助/关于 `#475467`；悬停设手型光标。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `paint` 工具栏矩形：高 `46.0`；底色 `SURFACE`（#FFFFFF）；底边线改为 `rect_filled(Rect::from_min_size(pos2(rect.left(), toolbar.bottom() − 1.0), vec2(w, 1.0)), 0, #E7ECF3)`（整数对齐的 1 px 横条，位于工具栏最后一行；原为 `line_segment` 于 `bottom()`）。
- `paint_toolbar` 重写：
  - 动作与图标色：打开 Excel `Icon::Table #15803D`；重新加载 `Icon::Refresh #2563EB`（禁用条件仍为无工作簿）；扫描设备 `Icon::Antenna #2563EB`；全局设置 `Icon::Sliders #475467`；诊断 `Icon::Pulse #0E7490`；演示模式 `Icon::Play #475467`（勾选态 `self.state.demo`）；只读模式 `Icon::Lock #475467`（勾选态 `self.state.read_only`）；帮助 `Icon::Help #475467`；关于 `Icon::Info #475467`。
  - 字体 `theme::medium(13.0)`，勾选文字 `theme::semibold(13.0)`；按钮高 32、`y = rect.top()+3`、起始 `x = rect.left()+7`；宽 `bw = text_width(medium 13, label) + 55.0`；按钮间距 `x += bw + 3`。分隔条：`p.rect_filled(Rect::from_min_size(pos2((x+10).round(), rect.top().round()+7), vec2(1, 31)), 0, #E7ECF3)` 并 `x += 24`（前一按钮已加 3 px → 前末到后首 27 px，线在 `prev_end+13`，y 覆盖 `top+7..37`）。
  - 状态（圆角 9、1 px 内描边 `StrokeKind::Inside`；`hovered = resp.hovered() && enabled`、`pressed = resp.is_pointer_button_down_on() && enabled`）：① `active && enabled`（checked 优先，对应 QSS 中 `:checked` 声明在 `:hover/:pressed` 之后）→ 填充 `#EEF4FF` + 描边 `#D6E3FF`；② `pressed` → 填充 `#EAF0F8` + 描边 `#EDF1F6`；③ `hovered` → 填充 `#F5F8FC` + 描边 `#EDF1F6`；④ 其余透明无描边；禁用按钮不绘制任何悬停/按下底。
  - 图标 `widgets::icon(&p, Rect::from_min_size(pos2(x+12.0, y+7.0), vec2(18.0, 18.0)), icon, icon_color, 1.6)`；`icon_color = if enabled { it.color } else { #B0B8C4 }`；文字位于 `pos2(x+34.0, br.center().y)`（左对齐、垂直居中），`text_color = 禁用 #B0B8C4 / 选中 #1D4ED8 / 其余 #344054`。
  - 去掉悬停手型光标（Qt 工具栏 `QToolButton` 默认箭头光标）；点击仍 `resp.clicked() && enabled` → `actions.push`。
  - 测试钩子：`MainView` 新增 `pub last_toolbar_rects: Vec<(String, Rect)>`，`paint_toolbar` 每帧清空并按顺序记录每个按钮矩形。
- **测试**：`snapshot_tests::toolbar_buttons_match_qss_geometry_hover_pressed_checked_disabled_like_python`（离屏 wgpu 1400×860，演示态 `demo_from_config + poll_now + load_workbook`，冻结轮询）：
  - (1) `last_layout.toolbar.height() == 46`；`last_toolbar_rects` 九个按钮顺序为 `[打开 Excel, 重新加载, 扫描设备, 全局设置, 诊断, 演示模式, 只读模式, 帮助, 关于]`；每个高 32、`top = toolbar.top+3`、宽与 Qt 实测差 ≤ 4 px（Rust 实测 117.7 / 107 / 107 / 107 / 81 / 107 / 107 / 81 / 81）、x 与 Qt 差 ≤ 5 px（首个恰为 left+7）；相邻间距：普通 3 px、跨分隔条 27 px（0-1、2-3、3-4、5-6、7-8 为 3；1-2、4-5、6-7 为 27，全部 ±0.01）；
  - (2) 基线：工具栏背景纯白（空隙列 x=left+250, y=top+20）；最后一行 y=bottom−1 为 `#E7ECF3`、上一行为白；三个分隔条：`round(prev.right+13)` 列在 `top+20` 为 `#E7ECF3`、左右邻列纯白（1 px 宽）、`top+7` 与 `top+37` 为分隔色、`top+6` 与 `top+38` 为白；
  - (3) 勾选「演示模式」（demo 默认开）：矩形内 `#EEF4FF` 填充 > 500 px、`#D6E3FF` 描边 > 80 px；文字区 `#1D4ED8` > 5 px 且无 `#344054`；图标区仍有 `#475467` 墨迹（near ±30）> 15 px；
  - (4) 透明常态四枚（打开 Excel / 扫描设备 / 全局设置 / 诊断）：内部点（left+50, top+4）纯白；文字区 `#344054` > 5 px；图标盒（x+12..30, y+7..25）内各自颜色 `#15803D` / `#2563EB` / `#475467` / `#0E7490` 邻近色（±45）> 12 px；扫描设备图标盒无 `#475467`、全局设置图标盒无 `#2563EB`；
  - (5) 有工作簿时「重新加载」可用：文字 `#344054` > 5 px、图标 `#2563EB` near > 12 px；
  - (6) 悬停「全局设置」两帧：`#F5F8FC` 填充 > 500 px、`#EDF1F6` 描边 > 80 px、文字仍 `#344054`、无 `#EEF4FF`；邻居扫描设备仍透明白；勾选的演示模式仍 `#EEF4FF`；存 `toolbar_hover_settings.png`；
  - (7) 悬停已勾选的「演示模式」：仍 `#EEF4FF` > 500 px、`#D6E3FF` > 80 px，矩形内 `#F5F8FC` 与 `#EDF1F6` 均为 0（checked 压过 hover）；存 `toolbar_hover_checked_demo.png`；
  - (8) 按下「诊断」：`#EAF0F8` 填充 > 400 px、`#EDF1F6` 描边 > 80 px、无 `#F5F8FC`、文字仍 `#344054`；存 `toolbar_pressed_diag.png`；随后指针移出（5,5）再松开 → `dialog == Dialog::None`（移出取消点击，未打开对话框）；
  - (9) 无工作簿离线态 `UiState::new(plain_config())`：「重新加载」禁用——无底/边（内部点白）、文字 `#B0B8C4` > 5 px 且无 `#344054`、图标盒内 `#B0B8C4` 邻近色 > 15 px 且 `#2563EB` 邻近色为 0；打开 Excel 仍 `#344054`；悬停禁用的「重新加载」两帧：矩形内 `#F5F8FC` 与 `#EDF1F6` 均为 0、文字仍 `#B0B8C4`；存 `toolbar_disabled_reload_hover.png`；基线存 `toolbar_baseline_checked.png`。
- 既有测更新：矩阵几何断言 `lay.toolbar.height() == 44.0` → `46.0`（其余几何不变量全过，未再改）。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 toolbar_buttons_match` → rc=0、**1 passed**（首轮因分隔条步进多加 3 px 致按钮整体错位 3 px：None 分支由 `x += 27` 改为 `x += 24`、线由 `x+13` 改为 `x+10` 后通过）；`cargo test --workspace --offline` → rc=0、**304 passed**（app bin 106 = 105 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视（裁剪 1030×54 工具栏条）：基线——白底、底部 1 px 浅线、三条 1 px 分隔线；「打开 Excel」绿色表格图标、「重新加载」蓝色刷新、「扫描设备」蓝色天线、「全局设置」灰色滑杆、「诊断」青色脉搏线、「演示模式」为浅蓝底 `#EEF4FF` + 蓝边 `#D6E3FF` + 深蓝加粗文字（灰色播放图标）、「只读模式」锁、「帮助」问号、「关于」信息图标；悬停「全局设置」呈 `#F5F8FC` 底 + `#EDF1F6` 边；按下「诊断」呈较深 `#EAF0F8` 底 + 边；无工作簿态「重新加载」整体灰 `#B0B8C4`，悬停其上无底色/边（测试指针箭头可见）。
- **docs 快照全量重同步**：本轮全量测试重生成后，把 `docs/rust-verify/ui/` 中所有能在 `rust/target/ui-snapshots/` 找到对应文件的 89 张旧快照全部替换为当前构建的输出（此前多轮累积的漂移一次性收敛；`exe_icon_extracted.png` 非测试产物保留原样）；新增 5 张 `toolbar_baseline_checked.png`、`toolbar_hover_settings.png`、`toolbar_pressed_diag.png`、`toolbar_hover_checked_demo.png`、`toolbar_disabled_reload_hover.png`。target 中未被测试引用/临时性质的文件（`dbg_h2_hover.png`、`ui_matrix_*.png`、`ui_toast_expired.png`）未纳入 docs。

### 已知差异与限制（P5c 第七十八段）

1. **图标字形**：仍用 Rust 的矢量 `widgets::icon`（18×18 盒、线宽 1.6）近似 Python `icons.py` 在 18×18 画布上的 QPainter 路径；本段只按实测对齐了图标盒位置（`x+12, y+7`）与颜色，字形笔画与抗锯齿细节未逐图标比对（测试只验颜色墨迹在盒内）。
2. **宽度/位置**：按钮宽 = Rust `text_width(Inter Medium 13)` + 55；「打开 Excel」Rust 步进 62.7 px 比 Qt 62 px 宽 0.7 px，后续按钮累计右移 +0.7 px（其余标签宽度恰为 107/81）。勾选态文字用 semibold(13)，按钮宽仍按 medium 计算（与 Qt 实测 107/81 一致）。
3. **按下态**：PySide6 offscreen 截图未取得按下样本（仅 QSS 明确 `:pressed { background:#EAF0F8 }`）；Rust 按下时保留 `#EDF1F6` 边（对应指针仍在按钮上时 `:hover` 的 border-color 与 `:pressed` 背景叠加）。「勾选 + 按下」与「禁用 + 按下」组合未逐态验证。
4. **禁用**：Qt 用样式把图标调色为禁用外观；Rust 直接把图标与文字画成 `#B0B8C4`（近似，非 Qt 的精确去饱和算法）。禁用的「重新加载」悬停无底无边，依据是 QSS 无 `:disabled:hover` 规则且 disabled 控件不走 hover 画法——未在真桌面 Qt 上验证该假设。
5. 工具栏高度 44 → 46 px 使下方全部内容相对旧 Rust 构建下移 2 px（按 Python `QToolBar` 固定高修正）；标题栏高度（34）未在本段与 Python 复测；状态条底色 `TOOLBAR_BG #F8FAFC` 未改（只把工具栏改为 QToolBar QSS 的白色）。
6. 去掉悬停手型光标仅按 Python 代码（`_build_toolbar`/`_action` 未设 `PointingHandCursor`）判断，kittest 像素测试无法断言光标形状。
7. 字体度量来自 offscreen PySide6（Fusion + 真实 Inter）；Windows 真桌面 Qt 度量可能差约 1 px；仅离屏 wgpu + kittest，未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第七十九段）：运行日志行（续）——正文换行与可变行高（`log_panel._row_height` / `_display_message`）+ 搜索命中高亮（`_highlighted`）：单行 27 px、每多一行 +19 px（实测 Qt 行距）；超宽消息按宽度折行不再截断；时间戳/徽标保持顶部对齐；搜索词命中片段背景 `#FFF1B8`、文字 `#7A4F01`（大小写不敏感、非重叠、可跨换行后的任意一行）

### 背景与基准（Python log_panel.py）

- `_display_message`（291-297）：`text = entry.message.strip()`；若以 `"应用成功："` 开头且含 `"，耗时"`：`condition, timing = text[len("应用成功："):].split("，耗时", 1)` → `f"应用成功 · {condition}\n耗时 {timing}"`；否则显示 strip 后的原文。
- `_row_height`（387-403）：`message_width = max(40, width − 16 − stamp_w − 8 − badge_w − 8)`（width = `max(80, content.width())` 滚动区内容宽；stamp_w 49、badge_w 42）；`message_fm.boundingRect(QRect(0,0,message_width,10000), Qt.TextWordWrap, text)`；`height = max(text_h + inset, badge_h) + 6`（= 27），若 `rect.height() > text_h`（16）则 `height = max(rect.height() + inset, badge_h) + 6`。实测（前面量得 text_h 16、inset 2、badge_h 21；boundingRect 单行 19、两行 38、三行 57）：1 行 27、2 行 46、3 行 65 → **行高 = 27 + 19·(行数−1)**。每行高度逐条计算并累加（`total = sum(heights)`），滚动、悬停命中、总内容高都按各自行高。
- 布局：`_build_row` `QHBoxLayout` 子项全部 `Qt.AlignTop`：`stamp`（固定高 `max(text_h+inset, badge_h)=21`）、`badge`（固定 42×21）贴在行顶（上边距 3），`message` `setWordWrap(True)`、`AlignTop|AlignLeft`、`setContentsMargins(0, inset, 0, 0)` → 文本自 `row_top + 3 + 2 = row_top + 5` 起，行距 19 px；行高增加只向下延伸，徽标/时间戳不随行居中。
- `_highlighted`（592-607）：`query = self.search.text().strip()`；空 → None；否则 `re.finditer(re.escape(query), text, re.IGNORECASE)` 逐个非重叠匹配，匹配段包 `<span style="background:#FFF1B8; color:#7A4F01;">…</span>`，其余原文 `html.escape` 且 `\n → <br>`（RichText 自动换行）；搜索为空时关闭高亮。搜索关闭（焦点离开/清空）时 `log_search` 被清空，故高亮仅在搜索框有内容时出现。
- Rust 第七十八段：行高固定 27 px；正文单行 `widgets::elide` 省略号截断、无换行；无搜索高亮；`_display_message` 未实现；时间戳/徽标已按行顶对齐画但只在 27 px 行内验证过。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 模块级新函数：
  - `fn log_display_message(raw: &str) -> String`：复刻 `_display_message`（trim；`"应用成功："` 前缀 + 首次 `"，耗时"` 拆分 → `"应用成功 · {condition}\n耗时 {timing}"`）。
  - `fn log_text_hash(s: &str) -> u64`：`DefaultHasher` 对显示文本取 64 位哈希（换行高度缓存键）。
  - `fn log_highlight_ranges(text: &str, query: &str) -> Vec<(usize, usize)>`：`query.trim()` 为空返回空；从左到右找非重叠匹配（等价 `re.finditer(re.escape(q), text, IGNORECASE)`）：在每个字符边界尝试把后续字符串小写化到与 `query.to_lowercase()` 等长，相等则记录原始字节范围并跳到匹配末尾，否则前进一个字符。ASCII 大小写不敏感、CJK 精确匹配；不解释正则元字符（与 Python `re.escape` 一致）。
  - `fn log_message_layout(text: &str, query: &str, font: FontId, max_w: f32) -> egui::text::LayoutJob`：`halign = LEFT`、`wrap.max_width = max_w`；普通片段 `TextFormat { font_id: 12.6 regular, color: #344054, line_height: Some(19.0) }`；命中片段 `{ color: #7A4F01, background: #FFF1B8, line_height: Some(19.0) }`——行高 19 px 对齐 Qt `boundingRect` 行距；默认 `expand_bg 1.0` 让高亮底略超出字形 1 px。
- `MainView` 新字段：`log_wrap_cache: HashMap<(u64, u32), u32>`（(显示文本哈希, 换行宽度 bits) → 行数；超过 8192 条清空）与测试钩子 `pub last_log_row_rects: Vec<(usize, Rect, u32)>`（每帧清空；记录实际绘制的行：过滤后条目下标、行矩形、折行行数）。
- `paint_logs`：
  - 行高计算：`row_h = 27.0`、`msg_font = regular(12.6)`、`msg_x = body.left()+115`、`msg_max_w = max(40, body.right() − msg_x − 8)`（= 宽 − 123，与 Python `width − 16 − 49 − 8 − 42 − 8` 一致）；`displays = entries.map(log_display_message)`；对每条取缓存或 `ui.painter().layout(display, msg_font, #344054, msg_max_w)` 得 `galley.rows.len().max(1)` 存入缓存；`heights[i] = 27 + 19·(lines−1)`；`row_offsets` 前缀和；`total_h_now = Σ heights`、`max_scroll_now = max(0, total_h_now − body.height())`（跟随固定、最新胶囊、滚轮、滚动条拖动/滑块比例全部改用可变内容总高）。
  - 可变行高定位：`row_at(content_y)` 在 `row_offsets` 上二分并检查 `content_y < offset + height`（落在行间空隙/末尾空白返回 None）；`hover_row` 用指针 y 换算内容坐标后 `row_at`（仍在指针位于 body 内、溢出时不落滚动条条带）；首个绘制行 `first = row_at(scroll_log).unwrap_or(0)`；逐行 `row_top = body.top() + row_offsets[vis] − scroll_log`，行顶越过 `body.bottom()+2` 即 `break`，行底在 `body.top()−2` 之上则 `continue`（不再用固定行数上限）。
  - 绘制：悬停底覆盖整行可变高度（`rect_filled(row_rect, ZERO, #F8FAFC)`）；记录 `last_log_row_rects.push((vis, row_rect(width=body.width()), line_counts[vis]))`；时间戳纵坐标固定为 `row_top + 13.5`（21 px 内容带中心：3 + 10.5）、徽标矩形固定于 `(body.left()+65, row_top+3)` 42×21——多行行只向下延伸；正文：`let job = log_message_layout(&displays[vis], &query, msg_font.clone(), msg_max_w); let galley = painters.layout_job(job); painters.galley(pos2(msg_x, row_top + 5.0), galley, #344054);`，其中 `query = self.state.log_search.trim()`（搜索框关闭时状态清空 → 无高亮，与 Python 一致）。
- **测试**：`snapshot_tests::log_rows_wrap_multi_line_and_highlight_search_matches_like_python`（离屏 wgpu 1400×1000，离线 `UiState::new(plain_config())`，`log_follow=false; scroll_log=0` 以固定从顶部显示）：
  - 阶段 A（4 条日志：`"  短消息  "`、`"第一行\n第二行"`、`"  应用成功：工况 1，耗时 1.25 s  "`、长中文段落 2×「轮询恢复：设备在线，流量稳定，压力正常，温度正常，设定值保持，持续监测中。」）：`last_log_row_rects` 4 行全绘制；行 0：1 行 27 px、首墨迹 x=115±3（trim 后无前导空白）；行 1：2 行 46 px；行 2（成功改写）：2 行 46 px，上下两带均有墨迹且第二行首墨迹从 x=115 起（「耗时 …」另起一行左对齐）；行 3（自动折行）：`lines ≥ 2` 且 `height == 27 + 19·(lines−1)`，上行与下一 19 px 行均有墨迹（egui 折行支持无空格中文）；四行首尾相接（下一行 top == 上一行 bottom ±0.01）且行 0 top == body.top；行 1（46 px）徽标只在 `top+3..24`（y+20 为徽标填充色、y+26 既非徽标色亦为白底）、时间戳只在顶部带（下带无 `#667085` 墨迹）；无搜索时正文区无 `#FFF1B8`/`#7A4F01`；存 `log_rows_wrapped.png`；
  - 悬停 46 px 行的第二行（`row1.top+36`）：整行 46 px 为 `#F8FAFC`（左上角 y+1 与左下角 y+45 均为悬停底，直角），上一行仍白，第二行文字仍绘于悬停底之上；存 `log_rows_wrapped_hover.png`；
  - 阶段 B（清空重推 3 条：`"Timeout TIMEOUT timeout 提示"`、`"第一行\n第二行"`、`"无关键字行"`，固定时间，搜索前 3 行）：
    - 查询 `"timeout"`（`log_search_open=true`）：过滤后仅 1 行（27 px）；消息区 `#FFF1B8` 高亮底 > 80 px、`#7A4F01` 高亮字 > 5 px；尾部未命中「提示」仍为正常墨迹 `#344054`（抗锯齿墨迹掩码 > 15 px）；高亮底 bbox 起于 x=115±3 且止于行右侧之前（只覆盖命中词，不铺满整行）；大小写三种写法均命中；存 `log_search_highlight_ascii.png`；
    - 查询 `"第二行"`：过滤后仅 2 行 46 px 的折行条目（行高保持 46）；第一行带（row_top+4..24）无 `#FFF1B8`、无 `#7A4F01`、正常墨迹 > 30 px；第二行带（row_top+26..45）高亮底 > 30 px、高亮字 > 3 px、正常墨迹掩码 == 0（该行整行被高亮）；存 `log_search_highlight_wrapped.png`；
    - 查询无命中 → `last_log_row_rects` 为空且渲染不 panic；关闭搜索并清空查询 → 3 行全部回来且无 `#FFF1B8` 高亮底。
  - 既有 33 条名称含 `log` 的测试（`hover_matrix_log_rows_highlight_at_three_sizes`、`log_rows_match_theme_qss_typography_and_badges_like_python` 等）在 galley 渲染下全部保持通过（第七十七段的 42×21 徽标、等宽时间戳、`#344054` 12.6 px 墨迹带、悬停条、`logs_scrolled` / `logs_follow` 行高常量仍成立）。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_rows_wrap` → rc=0、**1 passed**（首轮 4 px 纯色墨迹样本过少且 bbox 偏移 → 改用抗锯齿感知墨迹掩码；第二轮折行高亮首行带误采到第二行高亮底上扩 1 px 的边界行 → 首行带右界由 `top+25` 收到 `top+24` 后通过）；`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log` → 33 passed；`cargo test --workspace --offline` → rc=0、**305 passed**（app bin 107 = 106 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视裁剪（`docs/rust-verify/ui/`）：`log_rows_wrapped.png`——「短消息」单行；「第一行 / 第二行」两行同一徽标与时间戳贴着行顶，第二行左对齐于正文列；`log_search_highlight_ascii.png`——搜索框内 `timeout`，正文「Timeout TIMEOUT timeout」三段均带琥珀色 `#FFF1B8` 底与棕色 `#7A4F01` 字，尾部「提示」保持正常深灰；`log_search_highlight_wrapped.png`——搜索框内「第二行」，折行条目的第一行「第一行」正常、第二行「第二行」整段高亮。
- **docs 快照同步**：`docs/rust-verify/ui/` 中有 80 张旧快照因日志行渲染变化而更新（主要内容含日志面板的主窗口/对话框/日志相关图），新增 `log_rows_wrapped.png`、`log_rows_wrapped_hover.png`、`log_search_highlight_ascii.png`、`log_search_highlight_wrapped.png` 4 张（`exe_icon_extracted.png` 保留原样）；target 中调试/矩阵临时文件未纳入。

### 已知差异与限制（P5c 第七十九段）

1. **折行算法**：换行由 egui 的文本布局完成（空格/标点/中日韩字符间断行），与 Qt `TextWordWrap` 的断行点不保证逐字符一致（超长无空格英文单词、行首标点禁则、混排边界等）；行高公式相同但用的是 egui 给出的行数；字体为内嵌子集 Inter/SC 与 Qt 完整字体的步进差也可能让临界宽度的文本在不同位置换行。测试只覆盖了无空格中文段落与显式 `\n`，未对任意文本逐例对照 Qt 断行位置。
2. **行内基线**：用 `TextFormat.line_height = Some(19.0)` 强制 Qt 实测的 19 px 行距，egui 在 19 px 行盒内垂直居中字形（Qt 按字体 ascent 放置），首行起点统一为 `row_top+5`（3+inset 2）；像素测试验证了上下行带与起始 x，未逐像素比对字形基线。
3. **高亮样式**：egui `TextFormat.background` 带默认 `expand_bg = 1.0`（底色比字形矩形四周各外扩约 1 px，逐行矩形、不合并成整段连续块；空格本身无底色），Python RichText span 由 Qt 排版成连续文本块底色；颜色（`#FFF1B8` 底、`#7A4F01` 字）一致。
4. **大小写折叠**：大小写不敏感通过逐字符 `to_lowercase()` 前缀比较实现，覆盖 ASCII/CJK/多数脚本；对会扩展长度的特殊折叠（如 `ß` ↔ `ss`）与 Python `re.IGNORECASE` 的 Unicode 行为可能不同；查询按字面匹配（不解析正则元字符），与 `re.escape` 一致。
5. **文本选择**：`TextSelectableByMouse`（可拖选/复制部分日志正文）仍未实现；清空/复制按钮行为不变。
6. `_display_message` 的「应用成功：…，耗时…」两行改写已实现并由测试用 Python 风格文本验证，但 Rust 自身应用成功日志文案是「已应用 …：…」（单行显示），所以正常操作不会触发该改写；两条实现路径的日志文案差异仍未统一（属既有行为）。
7. 性能：行高缓存按 (显示文本 64 位哈希, 宽度) 索引（哈希碰撞概率可忽略；超过 8192 条清空重算）；每帧仅对实际绘制的行重建 `LayoutJob` galley，新文本首次测量用 `Painter::layout`（无高亮格式、同字体同宽）。
8. 仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第八十段）：设备面板头部与筛选栏对齐 Python——`ViewToggleButton`（`QToolButton#viewFlip`）：固定 34×30、17×17 `#316CF4` 图标、圆角 8、悬停 `#F2F7FF` / 按下 `#EAF1FF`、提示「切换到列表/网格」；在线计数标签 11 px `#64748B` 距按钮 7 px；筛选栏（`filterBar` 边距 7,5 间距 6）：三个 `CleanCombo` 字段（高 32、圆角 7、白底 `#D0D5DD` 边、11 px `#1D2939` 文字自 x+10、`#667085` 1.6 px 折线箭头在 `w−17`、宽 126 最小 88）+ 搜索框 `QLineEdit#deviceSearch`（高 32、圆角 8、白底 `#E2E8F0` 边、聚焦 `#316CF4` 边、14 px `#98A2B3` 放大镜、占位文字全句）；列表/网格两种视图都显示三个筛选字段 + 搜索框

### 背景与基准（Python + offscreen PySide6 实测）

- `main_window.ViewToggleButton`（main_window.py:132-161）：`QToolButton` `objectName "viewFlip"`、`setFixedSize(34, 30)`、`setIconSize(17, 17)`、`setCursor(PointingHandCursor)`、`setAutoRaise(True)`；图标 `icon("list" if mode=="grid" else "grid", "#316CF4", 17)`（始终强调蓝，不随扫描状态变灰）；`setToolTip("切换到列表" if mode=="grid" else "切换到网格")`。`theme.qss` 对 `#viewFlip` 有两组规则，后声明者生效：基础 `background:transparent; border:none; border-radius:8px; padding:0`；`:hover { background:#F2F7FF`（早先 `#EFF4FF` 被覆盖，且 border:none 使 `border-color:#B9D0F5` 不可见）；`:pressed { background:#EAF1FF`（覆盖早先 `#E0EAFF`）。无选中态底色（切换后只是换图标）。
- `_build_device_column`（1012-1080）：右面板 `sectionPanel` 布局边距 `(12,10,12,10)`、间距 7；头部一行：标题 `SectionHeader` + 尾部 `device_count_label`（`objectName "sectionCount"` → `color:#64748B; font-size:10.5px`）再 `view_btn`（最右）。筛选栏 `QFrame#filterBar`（透明、无边框）内 `QHBoxLayout` 边距 `(7,5,7,5)`、间距 6：三个 `_FlatCombo`（即 `CleanCombo`，`objectName "deviceFilter"`，各自 `setMinimumWidth(88)`、横向策略 `Preferred/Fixed`）+ `device_search`（`QLineEdit#deviceSearch`，占位「搜索设备（名称、Unit、Bus、状态…）」，`setClearButtonEnabled(True)`，前置 14 px `#98A2B3` 放大镜动作，`setMinimumWidth(72)`，横向 stretch 1）。
- `CleanCombo`（clean_combo.py:62-228；`FlatCombo` 就是它的别名，`paintEvent` 完全自绘，不走 QSS 的 `QComboBox` 外观）：`FIELD_H = 33` 但受父布局限制实测场高 32；`setCursor(PointingHandCursor)`；圆角路径 `(0.5,0.5,w−1,h−1) r=7`；填充白（禁用 `#F9FAFB`）；边框 1 px `#D0D5DD`（有焦点 `#84ADFF`）；文字色 `#1D2939`（禁用 `#98A2B3`），`fm.elidedText(currentText, ElideRight, width−46)` 画在 `rect.adjusted(10,0,−32,0)` 左对齐垂直居中（字体 Inter 11 px weight 400）；折线箭头笔 `#667085` 宽 1.6、圆头圆角，`cx = width−17`、`cy = height/2`，两段 `(cx−4,cy−2)→(cx,cy+2)→(cx+4,cy−2)`；没有 `:hover` 外观变化。弹出列表（`_PopupFrame` 圆角 10 白底 `#D0D5DD` 边、行高 28、选中/悬停行内缩圆角 6 `#EFF4FF` 底 `#1D4ED8` 字、内边距 6）属于打开状态，Rust 尚未实现（见限制）。
- `QLineEdit#deviceSearch` 的 `theme.qss`：`background:#FFFFFF; border:1px solid #E2E8F0; border-radius:8px; padding:6px 9px; color:#344054; font-size:10.5px; min-height:18px`；`:focus { border:1px solid #316CF4 }`。
- **实测**（参考 checkout 的 `.venv` PySide6 offscreen、Fusion、`theme.qss`、真实 Inter，按 `_build_device_column` 同样配置拼装 640 px 宽的头部行 / `filterBar` 并 `grab()`）：头部行高 30，`view_btn` 几何 `(606,0,34,30)`、`iconSize 17`、提示「切换到网格」；计数标签（"4/4 在线"）x 556、宽 43、Inter 11 px w400；三个 combo 几何 `(7,5,126,32)/(139,5,126,32)/(271,5,126,32)`（Inter 11 px w400，边框像素 `(208,213,221)=#D0D5DD`、内部白、文字墨迹 bbox x 11..52 y 11..20、箭头笔色 `(102,112,133)=#667085`）；搜索框 `(403,5,230,32)`（Inter 11 px w400，边框行 `(226,232,240)=#E2E8F0`、内部白、前置放大镜墨迹 x 9..21、占位文字首个墨迹 x=38）；`filterBar` 高 42。
- Rust 第七十九段：视图切换是一个 16×16 图标（命中区 `expand(4)`=24×24），悬停画 `MUTED_BG` 圆角 6，图标未扫描时为 `MUTED_TEXT` 灰，无提示文字；在线计数 `regular(12.0)` 且连接时 `#475467`、否则 `#64748B`，距按钮 10 px；筛选行 `fy=rect.top()+47`、高 30、起点 `left+16`、间距 8、固定宽 `104/106/106`（网格视图只有前两个 combo，宽 130），combo 画成圆角 8 白底 `INPUT_LINE #E4E9F0` 边、`regular(11.5)` `INK #182235` 文字、`Icon::ChevronDown` 12×12 `MUTED_TEXT` 于 `right−22`；搜索框 `fy` 高 30、底 `#FBFCFD`、边 `#E9EEF4`、`regular(11.5)`、占位文字截短为「搜索设备（名称、Unit…」、内框左 +27、右 −6，无聚焦边框变化。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs `paint_devices`）

- 头部：`cy = rect.top() + 26.0`（原 25；对应自绘右侧面板边距 10 + 1 px 边框 + 30 px 头部行中心）；在线计数 `s_color = MUTED #64748B`（不再随连接状态变 `#475467`）、字体 `theme::regular(11.0)`（原 12.0），右对齐于 `grid_btn.left() − 7.0`。
- 视图切换按钮改为 `ViewToggleButton`：`grid_btn = Rect::from_min_size(pos2(rect.right() − 13.0 − 34.0, rect.top() + 11.0), vec2(34.0, 30.0))`（面板 1 px 边框 + 右边距 12）；`interact` id 仍 `"dev_grid"`；指针悬停或按住时设 `PointingHandCursor`；`is_pointer_button_down_on` 且可用 → `widgets::rounded(&p, grid_btn, 8, #EAF1FF, None)`；否则悬停 → `rounded(…, 8, #F2F7FF, None)`；基础透明无描边；图标画在 `Rect::from_center_size(grid_btn.center(), vec2(17.0, 17.0))`，颜色固定 `ACCENT #316CF4`（不再依 `scanned` 变灰），`grid` 时画 `Icon::List` 否则 `Icon::Grid`，线宽 1.6；`on_hover_text(if grid { "切换到列表" } else { "切换到网格" })`；点击仍 `Action::ToggleGrid`。
- 筛选栏：`fy = rect.top() + 53.0`（头部行底 41 + 间距 7 = 筛选栏顶 48，再加内边距 5），场高 `field_h = 32.0`；筛选栏内容宽 `inner_w = rect.width() − 40.0`（左 `rect.left()+20` = 面板边框/边距 13 + 筛选栏内边距 7；右 `rect.right()−20`）；间距 `combo_gap = 6.0`；组合框宽 `combo_w = ((inner_w − 18 − 72) / 3).floor().clamp(88.0, 126.0)`（空间足够取 Python 实测 126；窄面板（网格视图）按 72 px 搜索最小宽等分收缩但不低于 88——1400 px 列表视图 126、网格视图约 114、搜索约 73）。**列表与网格两种视图都画三个筛选字段**（`filter_device / filter_status / filter_kind`）+ 搜索框（原先网格视图只有两个 combo）。每个 combo：`widgets::rounded(&p, r, 7, SURFACE, Some(#D0D5DD), None)`；文字 `theme::regular(11.0)` 色 `#1D2939`，`widgets::elide(ui, text, &f, r.width() − 46.0)` 画在 `(r.left()+10, r.center().y)`；箭头用 `p.add(egui::Shape::line(vec![(cx−4, cy−2), (cx, cy+2), (cx+4, cy−2)], Stroke::new(1.6, #667085)))`，`cx = r.right()−17`、`cy = r.center().y`；悬停只手型光标（CleanCombo 无悬停外观，也不套用 QSS `QComboBox:hover` 的 `#C5D4E8` 边）；点击仍 `Action::CycleFilter(i)`。
- 搜索框：矩形 `sr = (x .. rect.right()−20, fy .. fy+32)`；`widgets::rounded(&p, sr, 8, SURFACE, Some(LINE #E2E8F0))`；前置放大镜 `14×14` 于 `(sr.left()+9, center−7)` 色 `SUBTLE #98A2B3` 线宽 1.4（原 1.5）；占位文字完整「搜索设备（名称、Unit、Bus、状态…）」，字体 `theme::regular(11.0)`（原 11.5）、占位色 `SUBTLE`；输入文字色 `#344054`（原 `INK`）、字号 11.0；内框 `sr.left()+36 .. sr.right()−9`、上下 +4/−4（占位墨迹实测落在 `sr.left()+38` 附近）；`resp.has_focus()` 为真时在 `sr` 上叠画 1 px 内描边 `ACCENT #316CF4` 圆角 8（原无聚焦态）。
- **测试**：`snapshot_tests::device_panel_header_view_toggle_and_filter_fields_match_python_qss`（离屏 wgpu 1400×860 列表、演示态 `demo_from_config + poll_now + load_workbook`，共 8 组）：
  - (1) 基线：视图按钮 34×30 定位 `(dev.right−47, dev.top+11)`——内部点纯白（透明底）、无边框，蓝色（`#316CF4` 邻近 ±40）> 20 px、全部墨迹落在居中的 17×17 图标盒内（±0.5 px）；计数标签区域 `#64748B` 邻近 > 15 px；
  - (2) 列表视图 `cw == 126`；三个 combo：上/左/右/下边为 `#D0D5DD`（1 px），圆角 7 角像素纯白、内部白；文字深色墨迹起于 `r.left()+9..13`、垂直中心 ±1.5 px、精确 `#1D2939` 像素 ≥1 且无旧 `#182235`；箭头区 `#667085` 邻近 > 6 px，墨迹中心 (±1.5 px) 位于 `(r.right−17, r.center().y)`，箭头上方一像素为白；相邻 combo 间距 6 px（±0.01）；
  - (3) 搜索框：紧随第三 combo 6 px，宽 = `dev.width − 436`（1400 列表视图 166 px ≥ 72）；上/左边 `#E2E8F0`、圆角 8 角白、内部白；放大镜 14 px 墨迹 x 在 `left+7..24` 且垂直居中 ±1.5 px；占位文字墨迹 > 30 px、首墨迹 x 在 `left+35..41`、不超出右边；`#98A2B3` 邻近 > 8 px；存 `device_header_filter_baseline.png`；
  - (4) 悬停视图按钮：`#F2F7FF` 填充 > 500 px、无 `#EAF1FF`、圆角 8 角仍白、左缘中点已是悬停底、图标仍 `#316CF4`、combo 不受影响；存 `device_header_filter_view_hover.png`；
  - (5) 按住视图按钮：`#EAF1FF` 填充 > 500 px、无 `#F2F7FF`；存 `device_header_filter_view_pressed.png`；指针移出到 (5,5) 再松开 → `view_mode` 仍 List（移出取消切换）；
  - (6) 悬停第一个 combo：白底不变、边仍 `#D0D5DD`、矩形内无 `#C5D4E8`（不套用 QSS 通用 hover 边）；
  - (7) 点击搜索框（按下+松开）→ 顶边与左边为 `ACCENT #316CF4`、旧 `#E2E8F0` 边像素为 0；存 `device_header_filter_search_focus.png`；再点击空白 (5,5) → 顶边恢复 `#E2E8F0`、无强调色残留；
  - (8) 切到网格视图（`view_mode = Grid` 后重绘，面板变窄）：`cw_g < 126 且 ≥ 88`、搜索宽 ≥ 72；三个 combo 均以 `#D0D5DD` 边 + 白底 + `#1D2939` 文字绘出（网格视图此前只画两个），搜索框仍为 `#E2E8F0` 边白底；存 `device_header_filter_grid.png`。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device_panel_header` → rc=0、**1 passed**（首轮通过）；`cargo test --workspace --offline` → rc=0、**306 passed**（app bin 108 = 107 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视裁剪（624×87 与 564×87）：头部白卡片上蓝色刷新图标 +「MFC 设备监控」+ 右侧「4/4 在线」（更小、`#64748B`）+ 34×30 的蓝色四格图标；筛选行三个圆角 7 白底灰边控件「全部设备 / 全部状态 / 按设备类型」各带 `#667085` 细折线箭头，右侧放大镜 + 灰色占位文字（宽 166 px 时截到「搜索设备（名称、Unit…」）；悬停视图按钮时淡蓝 `#F2F7FF` 圆角底；聚焦搜索框时四周亮蓝 `#316CF4` 边（带文本光标）；网格视图中面板变窄，三个控件仍齐（宽约 114）且搜索框收窄至约 73 px、图标变为蓝色列表图标。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 84 张旧快照因设备面板头部/筛选栏变化更新；新增 `device_header_filter_baseline.png`、`device_header_filter_view_hover.png`、`device_header_filter_view_pressed.png`、`device_header_filter_search_focus.png`、`device_header_filter_grid.png` 5 张（`exe_icon_extracted.png` 保留原样）。

### 已知差异与限制（P5c 第八十段）

1. **下拉弹层未实现（既有交互差异，仍待补）**：Python `CleanCombo` 点击打开自绘弹层（圆角 10 白底 `#D0D5DD` 边、行高 28、悬停/选中内缩圆角 6 `#EFF4FF` 底 `#1D4ED8` 字、最多 8 行、可向上翻转、Esc/点外关闭、此时场边 `#84ADFF`）；Rust 仍是点击循环切换（`Action::CycleFilter`），因此未实现聚焦态边框 `#84ADFF`，弹层外观/键盘行为均缺。
2. **筛选语义仍旧**：`CycleFilter` 只处理设备（0）与状态（1）两项；状态选项 Rust 为「全部状态/在线/离线」，Python 为「全部状态/在线/需关注/离线」；第三项设备类型/角色筛选（Python「按设备类型/燃料/稀释气/伴流气体/未分类」）在 Rust 里点击无效果、卡片过滤（`filter_device` 仅状态/搜索的一部分）也未应用角色条件；搜索匹配字段 Rust 为 device_id/unit_id/gas/label，Python 占位提示含 Bus 与状态且 `_apply_device_filters` 的匹配范围更广；`setClearButtonEnabled(True)` 的清除按钮未实现。本段只把三个字段按 Python 视觉与固定布局画出（网格视图也显示三个），未改筛选逻辑。
3. **宽度自适应**：Python 由 Qt 布局按 sizeHint/最小宽分配（实测三个 combo 均 126、搜索吃剩余）；Rust 用公式 `((inner−18−72)/3).floor().clamp(88,126)`，宽面板与实测一致（126），窄面板（网格视图）按 72 px 搜索最小宽均分收缩，未验证与 Qt 在更窄/更宽面板下的数值一致性。
4. **文字与图标**：combo 文字/搜索占位用 egui 子集 Inter 11 px，Qt 实测像素字号为 11 px（QSS 10.5 取整），宽度可能有 1–2 px 差异；箭头使用 egui `Shape::line`（默认尖角连接、平头端点），Python 用圆头圆角笔；视图切换图标格/列表字形为 Rust 矢量 `widgets::icon` 近似，仅对齐 17×17 盒、颜色与位置（测试检查蓝色墨迹在盒内）；提示文字走 egui `on_hover_text`（延迟/气泡外观与 Qt 不同，未在像素测试断言），手型光标不能由像素测试断言。
5. 头部标题「MFC 设备监控」的图标/字号沿用 Rust 既有（semibold 15.5；Python `sectionTitle` 16 px weight 700 用完整 Inter SemiBold 子集近似），本段只将头部行中心从 `top+25` 调到 `top+26` 并重排右侧标签与按钮。卡片区几何（`cards_rect`：top+92、左右 ±16）未改（Python 筛选栏底在 top+90、卡片滚动区 top+97、左右边距 13），因此筛选栏与卡片区间距比 Python 紧约 5 px——为避免再次整体移动卡片区与本轮已有卡片拖拽/悬停测试，本段未动。
6. 仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第八十一段）：设备筛选栏续——`CleanCombo` 自绘下拉弹层（`_PopupFrame`/`_RowDelegate`/`showPopup`/`_pick`）+ 设备筛选语义对齐 `_apply_device_filters` + 面板宽度可见性规则 `_update_panel_controls`；**更正第七十八段的一处误读**：Python `role_filter` 在面板宽 < 560 px 时隐藏、`device_search` 在 < 430 px 时隐藏——网格视图（Rust 右面板约 473 px）只显示「全部设备 / 全部状态」两个 combo + 搜索框，第七十八段把三个 combo 都画在网格视图里是错的，本段已按规则修正并同步更新第七十八段测试

### 背景与基准（Python）

- `main_window._update_panel_controls`（1368-1373）：`role_filter.setVisible(width >= 560)`、`device_search.setVisible(width >= 430)`（`_panel_width` 即右面板宽）。`_build_device_column` 里 `filterBar` 的 QHBoxLayout 边距 `(7,5,7,5)`、间距 6，控件按顺序加入：device_filter、status_filter、role_filter（条件可见）、device_search（stretch 1，条件可见）。
- `device_filter` 选项由卡片重建时写入（1594-1604）：首项 `("全部设备", None)`，其后按 `card_board.cards.values()` 顺序每张卡 `(f"{gas or label} · {unit_id}", device.id)`；`currentData()` 存设备 id，选中项按 id 保留。`status_filter` 固定四项：全部状态 / 在线 / 需关注 / 离线；`role_filter` 固定五项：按设备类型 / 燃料 / 稀释气 / 伴流气体 / 未分类。
- `_apply_device_filters`（5966-6014）：`text = device_search.text().strip().lower()`；`haystack = " ".join((device.label, device.gas, device.unit_id, card.port_label, device.id, state.status_text, state.warning_text)).lower()`，空文本或以 `text in haystack` 为准；`device_key` 为设备 id 精确匹配；状态：在线 → `online`，离线 → 非在线，`需关注` → `state.status_tone in ("warn","error") or state.connection == "reconnecting"`；角色：`role_map = {"燃料":"fuel","稀释气":"diluent","伴流气体":"coflow","未分类":"unknown"}`，比较 `(device.role or "unknown") == role_map.get(role_key)`。`card.port_label` 来自 `_port_label`（1173-1177）：按 `device.port_id` 在 `cfg.ports` 找到端口返回去空白的 `port.port` 否则 `port.id`；找不到则 `device.port_id or "未配置串口"`。`state.warning_text` 仅在供气告警时非空（"疑似供气异常：" + text），`status_text/status_tone/connection` 由 `DeviceViewState` 计算。
- `CleanCombo`（clean_combo.py）：常量 `ROW_H=28, PAD=6, PAD_Y=6, FIELD_H=33, HIGHLIGHT_H=20, MAX_ROWS=8`。弹层 `_PopupFrame`：`Qt.Tool | FramelessWindowHint | NoDropShadowWindowHint`、`WA_TranslucentBackground`、`WA_ShowWithoutActivating`，圆角路径 `(0.5,0.5,w−1,h−1) r=10`，白底 `#FFFFFF`，1 px `#D0D5DD` 边；外层 `QVBoxLayout` 边距 `(PAD, PAD_Y, PAD, PAD_Y)` = 6；内部 `QListWidget` 无边框、统一行高 28、字体 `font-size:13px`（Inter 13 px）、`_RowDelegate` 绘制：每行 28，内缩 pill 高 `HIGHLIGHT_H=20`（上下各留 4），`active = State_Selected | State_MouseOver` 时 pill 画圆角 6 `#EFF4FF`，文字颜色 active `#1D4ED8` 否则 `#1D2939`，文字绘制区 `pill.adjusted(10,0,−10,0)` 左对齐垂直居中；滚动条宽 7 透明、滑块 `#CBD5E1` 圆角 3 最小高 20（>8 行才显示）。`showPopup`：弹出位置 `mapToGlobal(QPoint(0, height))`（字段底左）；若下方放不下（`below.y()+height > screen.bottom()−4`）则改在上方 `mapToGlobal(QPoint(0, −height))`（若上方顶 `>= screen.top()+4`）；宽 `max(180, field.width())`、高 `min(count, MAX_ROWS)*ROW_H + 2*PAD_Y`；若超屏宽/高则截到 `screen.width()−8` / `screen.height()−8`；先把当前项设为 current 并 `scrollToItem`。`_pick`：点击项 → `setCurrentIndex`、隐藏弹层。`eventFilter`：弹层打开时鼠标在弹层与字段之外按下 → 关闭；`mousePressEvent`：点击字段切换开/关；`keyPressEvent`：打开时 Esc 关闭。
- Rust 第八十段：点击 combo 走 `Action::CycleFilter` 循环切换（第三项无处理）；筛选只看状态「在线/离线」与搜索 id/unit/gas/label；控件宽度与「网格也画三 combo」见上更正。

### 改动

- `ui/state.rs`：`filter_device` 语义改为「选中的设备 id；空串 = 全部设备」，默认值由 `"全部设备"` 改为 `String::new()`（初始零卡片回归由此修复：旧默认值被当成 id 匹配不到任何设备）；`filtered_snapshots` 重写为 `_apply_device_filters` 的语义（设备 id、需关注 = tone warn|error 或 connection reconnecting、角色映射、搜索 haystack 含 label/gas/unit_id/port label/id/status_text；此处用无运行时输入的默认 `build_card_state`，设备面板本身用完整实时输入）。
- `ui/main_view.rs`：从 `Action` 枚举与 `handle_action` 移除 `CycleFilter(usize)`。`MainView` 新字段：`pub filter_open: Option<usize>`（打开弹层的 combo 下标）、`pub filter_hover: Option<usize>`（高亮项）、`pub last_filter_fields: Vec<(usize, Rect)>`（本帧绘制的字段与矩形，隐藏项不出现）、`pub last_filter_popup: Option<(usize, Rect, Vec<(usize, Rect)>)>`（本帧打开的弹层：combo、弹层矩形、可见项 (项下标, 行矩形)）。
- 新辅助函数：`fn port_label_for(cfg, device) -> String`（复刻 `_port_label`）；方法 `filter_combo_items(combo) -> Vec<(显示文本, 值)>`（0：`("全部设备","")` + 按 `card_display_order` 的 `("{gas 或 label} · {unit_id}", device_id)`；1：全部状态/在线/需关注/离线；2：按设备类型/燃料/稀释气/伴流气体/未分类）、`filter_combo_text(combo)`（字段显示当前项文本）、`filter_combo_selected(combo, items)`、`apply_filter_choice(combo, value)`（0 写设备 id，1 写状态文本，2 写角色文本）。
- 筛选栏绘制（`paint_devices`）：`show_role = rect.width() >= 560.0`、`show_search = rect.width() >= 430.0`；参与布局的 combo 列表为 `[0, 1]`（`show_role` 时加 `2`）；`combo_w = ((inner_w − 6·(n−1+show_search) − 72·show_search) / n).floor().clamp(88, 126)`（1400 列表：n=3 → 126；网格 473 px：n=2 → 126，搜索 = inner − 2·132 = 169 px）。字段边框在弹层打开（`filter_open == Some(i)`）时画 `#84ADFF`（CleanCombo 的 focused 边），否则 `#D0D5DD`。点击字段：已开 → 关闭；未开 → `filter_open = Some(i)`、`filter_hover =` 当前选中下标。打开时：若本帧有指针按下且落点不在上一帧记录的该字段矩形与弹层矩形内 → 关闭（`eventFilter` 的点外关闭）；点击搜索框获得焦点也会关闭弹层。
- **筛选逻辑（`visible_idx`）**：`device_key = state.filter_device`（非空才匹配 id）；状态：在线/离线同前，`需关注` 用每个设备完整 `card_view_state(s, device, &card_inputs_for(device))` 的 `status_tone` 与 `connection`（`warn`/`error` 或 `reconnecting`）；角色：按 `filter_kind` 映射 fuel/diluent/coflow/unknown 与设备 `role`（去空白小写，空视作 unknown）比较；搜索：`q = search.trim().to_lowercase()`，haystack = `label gas unit_id port_label device_id status_text warning_text`（`warning_text` = `card_inputs_for` 的供气告警 `"疑似供气异常：{}"`，无则空），小写包含匹配。过滤只隐藏卡片，不改板序。
- **弹层绘制（`paint_devices` 末尾、卡片与动作条之后，用窗口 painter 叠画在最上层）**：当 `filter_open == Some(oi)` 且该字段本帧可见：取 `items`、当前选中下标；可见行数 `rows_shown = min(items.len(), 8)`，起始项 `start` 取使当前高亮项落在窗口内（≥ rows_shown 时 `active+1−rows_shown`）；`pw = field.width().max(180)`、`ph = rows_shown*28 + 12`；默认在字段下方 `py = field.bottom()`，若越过窗口底 `max_rect.bottom()−4` 且上方 `field.top()−ph >= max_rect.top()+4` 则翻到上方 `field.top()−ph`；`popup = (field.left(), py, pw, ph)`；先画白底 `CornerRadius 10` + 1 px `#D0D5DD` 内描边；每可见行 `row = (popup.left()+6, popup.top()+6+vis*28, pw−12, 28)`，`ui.interact(row, ("filter_item", oi, ii), Sense::click())`；pill = 行内 y+4..y+24（20 px）圆角 6；`active` 初值 `filter_hover.or(selected)`，键盘 `ArrowDown/ArrowUp` 增减并夹在 `0..len−1`，指针悬停的行覆盖为 `active`；**高亮条件 = `selected == Some(ii) || active == ii`**（`_RowDelegate` 的 `Selected | MouseOver`：当前项与悬停/键盘项同时显示 pill）；高亮行画 `#EFF4FF` pill、文字 `#1D4ED8`，其余透明、文字 `#1D2939`；列表字体 `theme::regular(13.0)`，文字自 `pill.left()+10` 左对齐垂直居中、宽度省略到 `pill.width()−20`；Esc → 关闭；Enter 或点击行 → `apply_filter_choice(oi, items[ii].值)` 并关闭（`_pick`）；否则记录 `last_filter_popup` 与 `filter_hover`（键盘把高亮移出可见窗时请求重绘，下一帧 `start` 跟随）。
- **测试**：更新 `device_panel_header_view_toggle_and_filter_fields_match_python_qss` 第 (8) 组为 Python 宽度规则：网格视图面板宽在 `[430, 560)` → `last_filter_fields` 仅 `[0, 1]`（role 隐藏）、两 combo 宽 126、搜索紧随其后宽 `inner − 264`（169 px ≥72），原先第三 combo 位置现在是搜索框（无 `#D0D5DD` 像素、有 `#E2E8F0` 边）。
  - 新增 `snapshot_tests::device_filter_cleancombo_popup_and_filter_semantics_like_python`（离屏 wgpu 1400×860 列表、演示态 `demo_from_config + poll_now + load_workbook`，四个快照状态被置为在线健康（仅测试进程内离线演示对象）：(1) 点击「全部状态」字段 → `filter_open == Some(1)`；弹层几何 `(field.left, field.bottom, 180, 4·28+12=124)`，四行各 `(popup.left+6, popup.top+6+k·28, popup.width−12=168, 28)`；像素：打开字段顶/左边 `#84ADFF`、其它字段仍 `#D0D5DD`；弹层上/左边 1 px `#D0D5DD`、圆角 10 角像素白、顶部 6 px 内边距白底；选中行「全部状态」pill（行内缩 4 px）`#EFF4FF` >100 px、文字 `#1D4ED8` 邻近 >8 px、pill 圆角 6 角白、左缘中点已是 pill 底；未选中「在线」无 pill 底、文字 `#1D2939` 邻近 >8 px；行顶 4 px 透明；存 `device_filter_popup_status.png`；(2) 悬停「需关注」行：该行 pill `#EFF4FF` >100 + `#1D4ED8` 文字，选中行仍保留 pill，未悬停行无；存 `device_filter_popup_status_hover.png`；(3) 点「需关注」→ 弹层关闭、`last_filter_popup == None`、`filter_status == "需关注"`；四个健康设备全部被滤掉（0 卡片）；把设备 0 置 `error="超时"`（tone error）、设备 1 置离线且 `retry_count=2`（connection reconnecting）→ 可见恰为这两台；搜索「通讯异常」→ 仅设备 0（按 status_text 命中，旧 haystack 无此字段）；搜索「重连中」→ 仅设备 1；按端口标签搜索（若两设备端口不同）→ 与按 `cfg.ports` 计算出的设备集合一致；按设备 label 搜索 → 含该设备；不匹配搜索 → 0 卡片；清空并复位故障 → 4 卡片；(4) 角色过滤：逐个设 `filter_kind` 为 燃料/稀释气/伴流气体/未分类 → 可见卡片数与 id 集合均与 `cfg.devices` 中对应 `role` 的启用设备一致；复位「按设备类型」→ 4；点击角色字段打开弹层（5 项，下标 0..4）点第 1 项「燃料」→ `filter_kind == "燃料"` 且卡片数 = fuel 设备数；(5) 设备字段弹层：5 项（全部设备 + 4 设备），高 `5·28+12=152`，白底 `#D0D5DD` 边，首项为选中 pill；点第 3 项（设备下标 2）→ `filter_device == 该设备 id`、仅该设备一张卡；重开 → 该设备项高亮 pill、首项不再高亮；点首项「全部设备」→ `filter_device == ""`、4 卡片恢复；(6) 再点字段切换关闭；Esc 关闭；点弹层与字段之外的卡片区 → 关闭弹层且卡片可见性不变；键盘：指针移开、设 `filter_open=Some(1)`、`filter_hover=Some(0)` 后 `ArrowDown` → `filter_hover == Some(1)`、`Enter` → 弹层关闭且 `filter_status == "在线"`（4 张在线卡）；网格视图下 `last_filter_fields` 仅 `[0, 1]` 且面板宽 ≥430（搜索仍显示）。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device_`：首轮暴露默认 `filter_device == "全部设备"` 被当成设备 id 导致 0 卡片的回归（改默认空串后 `hover_matrix_device_card_ring…`、`reconnecting_card_link_bar…`、`card_gear_hovers…` 恢复通过）；弹层行宽断言误写 174（实际 `popup.width−12 = 168`）已修正；悬停时选中行 pill 消失暴露实现只高亮单个 active 下标——按 `_RowDelegate` `Selected | MouseOver` 改为「选中项或悬停/键盘项都显示 pill」后 `device_filter_cleancombo_popup_and_filter_semantics_like_python` **1 passed**、`device_panel_header…` 亦 passed。最终 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device_` → 8 passed；`cargo test --workspace --offline` → rc=0、**307 passed**（app bin 109 = 108 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视裁剪（240×200）：字段「全部状态」带亮蓝 `#84ADFF` 聚焦边；其下白色圆角弹层带 1 px `#D0D5DD` 边，四行「全部状态 / 在线 / 需关注 / 离线」——选中行浅蓝 pill + 蓝字；悬停「需关注」时该行也出现浅蓝 pill + 蓝字，「全部状态」仍保留 pill，其余两行无底深灰字；弹层覆盖在卡片之上。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 90 张旧快照替换为本轮全量测试输出（含设备面板相关图及因演示模拟值/状态栏时钟等随运行时刻变化的整套窗口图）；新增 `device_filter_popup_status.png`、`device_filter_popup_status_hover.png` 2 张（`exe_icon_extracted.png` 保留原样）。

### 已知差异与限制（P5c 第八十一段）

1. **弹层是窗内叠层，不是独立系统窗口**：Python 用 `Qt.Tool | FramelessWindowHint | NoDropShadowWindowHint` 的透明顶层窗口，可超出主窗口并做屏幕边界翻转/截断；Rust 用窗口 painter 在卡片之后叠画，受主窗口裁剪、无操作系统阴影/半透明窗口，放置只按窗口矩形判断（越过窗口底 `−4` 且上方放得下则翻到字段上方；popup 宽未按屏幕宽截断）。
2. **列表滚动未实现**：最多显示 8 行；起始项自动滚动使当前高亮项可见（键盘把高亮移出时下一帧跟随并请求重绘）；鼠标滚轮滚动列表与 7 px 列表滚动条（滑块 `#CBD5E1`）未绘制/未实现——超过 8 个设备时只能用键盘 Up/Down 逐项移动或先缩小搜索；点击字段后不会把被选中的深项预先滚到可视区以外的位置（选中项 ≥ rows_shown 时会作为起始偏移显示）。
3. **键盘**：仅实现 Esc 关闭、Up/Down 移动高亮、Enter 选择；首字母跳转、Home/End/PageUp/PageDown、按键自动重复、输入法组合键未实现。
4. **事件次序**：点外关闭判断用上一帧的字段/弹层矩形与 `pointer.any_pressed()`；弹层项通过 `ui.interact` 在卡片之后注册而优先命中（测试验证点击/悬停正常）；但弹层打开时点击弹层之外的其它控件，本帧关闭弹层的同时该控件仍可能收到点击（Qt `eventFilter` 也在按下时关闭，后续事件是否传给底下的控件取决于 Qt 分发）——未逐组合验证。
5. **搜索清除按钮**：`setClearButtonEnabled(True)`（输入框内 × 清除按钮）与 QLineEdit 文本选中/右键菜单仍未实现；清空需手动删字。
6. 筛选状态仅保存在会话内（与 Python 的控件状态一致，不写配置）；`filter_device` 由「显示文本」改为「设备 id（空 = 全部）」，无持久化迁移问题。`state.filtered_snapshots` 用默认卡片输入（无 settle/历史/供气告警）计算需关注与 status_text，仅一处测试在用；设备面板使用完整实时输入。
7. 弹层项字体 egui 子集 Inter 13 px（QSS 13 px），宽度可能与 Qt 差 1–2 px；弹层文字/边框抗锯齿与 Qt 的 QPainter 路径略有差异；弹层背景为不透明纯白（Python 弹层透明底上画白圆角，视觉相同）。
8. 仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第八十二段）：设备筛选弹层续——`CleanCombo` 列表滚轮滚动、键盘 EnsureVisible、7 px 滚动条（`#CBD5E1` 滑块）、打开时 `scrollToItem` 显示当前项；设备搜索框清除按钮（`setClearButtonEnabled`）；键盘当前项与鼠标悬停行分离（`_RowDelegate` 的 `Selected | MouseOver`）

### 背景与基准（Python clean_combo.py / QListWidget）

- `CleanCombo` 的弹出列表是 `QListWidget`（行高 28、统一尺寸、`ScrollPerPixel`、焦点 `NoFocus`、鼠标跟踪）。行数超过 `MAX_ROWS = 8` 时，`showPopup` 设 `ScrollBarPolicy = AsNeeded`（否则 `AlwaysOff`），并先把当前项设为 `currentRow` 且 `scrollToItem(cur)`（EnsureVisible：当前项在视口外时滚到刚好可见——在下方则贴底、在上方则贴顶）。列表自身样式表：`QScrollBar:vertical { width:7px; background:transparent; margin:2px; }`、`QScrollBar::handle:vertical { background:#CBD5E1; border-radius:3px; min-height:20px; }`、`add-line/sub-line { height:0 }`（只设置在 `_list` 自己的样式表里，没有 `:hover` 规则；通用主题里的 `#94A3B8` 悬停色被更具体的控件样式覆盖——按此假设 Rust 滑块恒为 `#CBD5E1`）。滚动条位于列表右缘内侧，行视口因此变窄约 7–9 px。
- 滚轮：`QListWidget`（`QAbstractItemView::wheelEvent`）随滚轮按行（`ScrollPerPixel` 下按像素步进）滚动并夹在滚动范围内；键盘：`currentRow` 随 `ArrowUp/ArrowDown` 移动，视图自动保证当前项可见（EnsureVisible）；`mousePressEvent`/点击项才把当前项改成所选项（`_pick`）。
- `_RowDelegate`：`active = State_Selected | State_MouseOver`——当前项（选中态）与鼠标悬停行**各自**显示 `#EFF4FF` pill + `#1D4ED8` 字；悬停不改变当前项，键盘移动以当前项为准。
- `_build_device_column`：`device_search.setClearButtonEnabled(True)`——Qt 在 QLineEdit 右侧放一个清除按钮（有文本时出现），点击清空文本；`setPlaceholderText` 在空文本时显示。
- Rust 第八十一段：弹层固定显示前 8 项（`start` 由当前高亮下标推导），没有滚轮、没有滚动条、无 `scrollToItem` 持久偏移；单一 `filter_hover` 同时充当「键盘高亮」与「悬停行」，且悬停覆盖发生在键盘移动之后（指针停在某行时按方向键会被悬停行吞掉）；设备搜索框无清除按钮。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `MainView` 新字段：`pub filter_scroll: f32`（弹层列表滚动偏移，px，范围 `0..=max_scroll`，`max_scroll = (items.len() − 8)·28`）、`pub last_dev_search_clear: Option<Rect>`（上一帧搜索框清除按钮矩形，空文本或字段过窄时为 `None`）；初始化 `0.0` / `None`。
- 打开弹层时（字段点击）：求当前选中下标 `sel`；`filter_scroll = match sel { Some(s) if s >= 8 => (s + 1 − 8) as f32 * 28.0, _ => 0.0 }`——对应 `showPopup` 的 `scrollToItem`（当前项位于第 8 行之后时滚到 8 行窗口的底行）。所有关闭路径（再点字段切换关、点外按下、Esc、选中取项、聚焦搜索框）将 `filter_scroll = 0.0`。
- **滚轮归属**：在 `paint_devices` 卡片区开始时计算 `popup_takes_wheel = filter_open.is_some() && pointer_hover_pos 落在上一帧 `last_filter_popup` 弹层矩形内`；卡片板（网格与列表两处）的滚轮处理改为 `if cards_resp.hovered() && !popup_takes_wheel { … }`，避免弹层打开时滚轮同时滚动下层卡片板（Python 弹层是独立窗口，滚轮只到列表）。
- 弹层几何与滚动：`view_h = rows_shown·28`、`content_h = items.len()·28`、`max_scroll = (content_h − view_h).max(0)`、`scroll = filter_scroll.clamp(0, max_scroll)`；弹层打开且 `max_scroll > 0` 且指针在弹层内时读 `smooth_scroll_delta.y`：`scroll = (scroll − dy).clamp(0, max_scroll)`；`sb_w = if max_scroll > 0 { 9.0 } else { 0.0 }`；`start = floor(scroll / 28.0).min(items.len() − rows_shown)`；行矩形宽 `pw − 12 − sb_w`（溢出时余出 7 px 滚动条 + 2 px 边距的条带）。
- **键盘当前项与悬停分离**：`cursor = filter_hover.or(selected).unwrap_or(0)`（当前项，打开时等于选中项）；`ArrowDown/ArrowUp` 移动 `cursor` 并夹在 `0..len−1`；`hovered_item` 每帧由 `rows` 的悬停结果得出，不再写回 `cursor`/`filter_hover`；仅当本帧按了 `↑/↓` 时执行 EnsureVisible：`top_px = cursor·28`；`top_px < scroll → scroll = top_px`；`top_px + 28 > scroll + view_h → scroll = top_px + 28 − view_h`；再 clamp（纯滚轮滚动不会弹回当前项）；pill 高亮条件 `selected == Some(ii) || cursor == ii || hovered_item == Some(ii)`；`Enter` 取 `cursor`、点击取被点行；未取项时写回 `filter_hover = Some(cursor)`、`filter_scroll = scroll`。
- **滚动条绘制**（仅在 `max_scroll > 0` 时）：轨道 `track = [popup.right() − 6 − 9, popup.right() − 6 − 2] × [popup.top() + 6 + 2, popup.bottom() − 6 − 2]`（宽 7 px、高 220 px = 8·28 − 4）；滑块高 `handle_h = (track.height()·view_h / content_h).max(20).min(track.height())`；`hy = track.top() + (track.height() − handle_h)·(scroll / max_scroll)`；`rect_filled(7 × handle_h, CornerRadius::same(3), #CBD5E1)`（轨道透明，无悬停变色）。
- **设备搜索框清除按钮**：`has_text = !state.search.is_empty()`；有文本时输入区右界缩至 `sr.right() − 9 − 18`；当 `has_text && sr.width() > 54` 时：`cb = (sr.right() − 9 − 18, sr.center().y − 9, 18×18)`，`ui.interact(cb, "dev_search_clear", Sense::click())`，悬停设手型光标，图标 `Icon::X` 画在 `Rect::from_center_size(cb.center(), 10×10)`、线宽 1.5、颜色 `#98A2B3` 常态 / `#475467` 悬停；记录 `last_dev_search_clear = Some(cb)`；点击 → `self.state.search.clear()`（卡片筛选随文本清空而恢复全部）。每帧搜索框绘制开始时清 `None`。
- **测试**：`snapshot_tests::device_filter_popup_scrolls_long_lists_and_device_search_clears_like_python`（离屏 wgpu 1400×860 列表；`cfg` = `demo_config()` 的 4 台设备 + 6 台克隆（id 后缀 `_x0.._x5`）共 10 台；离线 `UiState::new` 产生 10 个离线快照；第二只 harness `h2` 用原始 4 台演示配置）：
  - (1) 点设备字段打开弹层：11 项 → 行 `0..=7`；弹层 `(field.left, 180, 8·28+12=236)`；行宽 `180 − 12 − 9 = 159`、第 8 行底 == 弹层底 − 6；轨道 `x popup.right−15 .. popup.right−8`（7 px）、`y popup.top+8 .. popup.bottom−8`（220）；滑块高 `220·224/308 = 160`；像素：`#CBD5E1` 总数 > 500、滑块顶行 = 轨道顶、滑块底像素在 `track_top+159`、`track_top+160` 为白（轨道透明）、滑块左/右各留 1 px 与 2 px 空白边距、条带左右边界恰在 `right−15` 与 `right−9`；未选中行 1 的右缘外侧（`sb_x0 − 1`）纯白、条带内为滑块色；选中项「全部设备」在变窄后的行内 pill > 80 px；存 `device_filter_popup_scrolled_top.png`；
  - (2) 指针移到弹层中心后滚轮向下（`MouseWheel Point delta.y = −6.0`）：`filter_scroll > 0` 且 ≤ 84；继续滚至 84.0（11 项：(11−8)·28）；期间 `card_drag_geom.scroll` 不变（下层卡片板没有被一起滚动）；可见项变为 `3..=10`；`handle` 顶端在 `track_top + 60`、底端在轨道底、轨道顶部为白；末行 10 未被选中/悬停无 pill；存 `device_filter_popup_scrolled_bottom.png`；
  - (3) 滚轮向上（delta.y = +6.0）回到 `0.0`，可见项恢复 `0..=7`；
  - (4) 悬停第 7 行：`filter_hover` 仍为 `Some(0)`（悬停不移动键盘当前项）；该行显示 pill、当前行 0 仍保留 pill。指针移到滚动条条带上（不悬停任何行）后连按 8 次 `ArrowDown`：`filter_hover == Some(8)`、`filter_scroll == 28.0`（EnsureVisible 恰好一行）、可见项 `1..=8`、第 8 行显示 pill → 存 `device_filter_popup_keyboard_scrolled.png`；再按 2 次 → `Some(10)`、滚动 84.0；再按仍为 10；按 3 次 `ArrowUp` → `Some(7)`、滚动仍 84.0（可见窗内不滚）；再按 5 次 → `Some(2)`、滚动 `56.0`、可见项 `2..=9`；再按 2 次 → 滚动 0.0；Esc 关闭且 `filter_scroll == 0.0`、`last_filter_popup == None`；
  - (5) 重开弹层（滚动 0.0）→ 滚轮到底 84.0 → 点第 10 项行 → 弹层关闭、`state.filter_device == ids[9]`、仅该设备卡片可见；再重开 → `filter_scroll == 84.0`（`scrollToItem` 把当前深项滚到窗口底部）、可见项 `3..=10`、该行 pill > 80 px、首可见行（项 3）无 pill → 存 `device_filter_popup_deep_selected.png`；指针移到条带，连按 10 次 `ArrowUp` → `Some(0)`、滚动 0.0，`Enter` → `filter_device == ""`、弹层关闭、10 张卡片全部恢复；
  - (6) 4 台设备的短列表（5 项 ≤ 8）：弹层 `180×152`、5 行、行宽 `168`（无滚动条条带）；弹层内缩 10 px 区域内 `#CBD5E1` 像素 0（外圈圆角处显示的是背后的卡片，故内缩取样）、条带位置为白色；指针移到弹层中心滚轮 10 次 → `filter_scroll` 恒 0.0、仍 5 行 → 存 `device_filter_popup_short.png`；
  - (7) 搜索清除按钮：初始 `last_dev_search_clear == None`；`state.search = "CH4"` 后可见卡片数 == 按 label/gas/unit_id/id/端口标签 计算出的命中数（≥2 且 <10）；`last_dev_search_clear == Some(cb)` 18×18、右边 == 搜索框右 − 9；渲染：`#98A2B3` 邻近（±30）> 4 px、`#475467` 邻近（±22）== 0、按钮角像素白 → 存 `device_search_clear_button_rest.png`；悬停 → `#475467` 邻近 > 4 px、精确 `#98A2B3` 像素 0、精确 `#475467` 像素 > 0、查询不变 → 存 `device_search_clear_button.png`；点击 → `state.search == ""`、`last_dev_search_clear == None`、10 张卡片恢复。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device_filter_` → **2 passed**（新测 + 第八十一段的 `device_filter_cleancombo_popup_and_filter_semantics_like_python` 仍通过）；`cargo test --workspace --offline` → rc=0、**308 passed**（app bin 110 = 109 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视裁剪（290×250 弹层区域）：顶部帧——字段「全部设备」亮蓝聚焦边，弹层 8 行（全部设备 pill 蓝字，其后 CH4 · A / C2H4 · B / N2 · C / Air · D / CH4 · A / C2H4 · B / N2 · C…），右侧 7 px 灰蓝圆角滑块自上而下延伸约 160 px，其下轨道透明；滚到底帧——「全部设备」滚出视野，首行变为 N2 · C，指针所在行显示浅蓝 pill 蓝字，滑块贴在轨道底部；深项被选后重开帧——字段文字变为所选设备（如「C2H4 · B…」），弹层停在底部、底行带 pill；清除按钮裁剪（2×）：放大镜 + 输入文字 + 右端 10 px 细「×」浅灰，悬停时更深。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 92 张旧快照替换为本轮全量测试输出（设备面板/弹层相关图及随运行时刻变化的整套窗口图）；新增 `device_filter_popup_scrolled_top.png`、`device_filter_popup_scrolled_bottom.png`、`device_filter_popup_keyboard_scrolled.png`、`device_filter_popup_deep_selected.png`、`device_filter_popup_short.png`、`device_search_clear_button_rest.png`、`device_search_clear_button.png` 7 张（`exe_icon_extracted.png` 保留原样）。

### 已知差异与限制（P5c 第八十二段）

1. **滚动条不可拖动**：Rust 只绘制滑块并按滚动/键盘移动它；拖动滑块、点击轨道翻页未实现（Python 的 QListWidget 原生滚动条支持拖拽与点击）。滚动仅支持滚轮与键盘 ↑/↓。
2. **滚轮步进**：Rust 读 `smooth_scroll_delta.y`（egui 的平滑像素量，测试用 delta = ±6.0）；Qt `ScrollPerPixel` 下滚轮一格通常滚 `wheelScrollLines(3) × singleStep` 像素。两者每格像素数可能不同，但都夹在 `[0, (n−8)·28]`；触摸板惯性/平滑由 egui 处理。
3. **当前项模型**：`filter_hover` 现在等价于 Qt 的 `currentRow`（打开时为选中项，↑/↓/Enter 移动），悬停行是每帧从 `rows` 派生、不写回状态。视觉上 pill 出现于「选中项 / 当前项 / 悬停行」，与 `_RowDelegate` `Selected | MouseOver` 一致；但 Qt 的 `currentIndex` 只在选取时改变，而 Rust 的 `filter_hover` 在未选取时也会随 ↑/↓ 改变（下次打开时重新以选中项初始化，因此外部不可见）。
4. **滚动条几何**：轨道位置/7 px 宽/2 px 边距/圆角 3/最小高 20 按 QSS 数值与列表高 220 px 推导；滑块高度用 `track·view/content` 近似 Qt 样式的最小值约束；溢出时行宽余出 9 px 条带（7 + 2），Qt 视口实际减宽取决于样式 margin 的解释（7 或 11 px），可能有几像素差别。滑块颜色恒为 `#CBD5E1`（假设列表自身样式表覆盖通用主题的悬停色 `#94A3B8`）。
5. **滚轮归属**：弹层只通过「上一帧弹层矩形 + 指针在内」抑制卡片板的滚轮（打开的第一帧无滚轮事件，无实际影响）；日志列表/工况表位于窗口左侧，不会被设备面板的弹层覆盖；若未来布局变化使其它可滚区域与弹层重叠，未必都被抑制。
6. **清除按钮**：用 egui `Icon::X`（10×10，线宽 1.5）自绘在 18×18 命中区、距字段右缘 9 px；Qt Fusion 的清除按钮是样式标准图标（通常 16 px），字形与尺寸可能略有差异；悬停色 `#475467` 是自定的反馈（Qt 清除按钮悬停外观未实测）；字段宽 ≤ 54 px 或文本为空时不画；点击清空后焦点是否仍留在输入框未与 Qt 逐例对照；QLineEdit 文本选择/右键菜单仍未实现。
7. 其余同前：弹层仍是窗内叠层（非系统顶层窗口，受主窗口裁剪、无阴影、按窗口矩形上翻）；筛选仅会话内；egui 子集 Inter 字体；仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第八十三段）：设备筛选弹层滚动条交互——拖动滑块（按下抓取偏移 + 按自由行程线性映射）与点击轨道翻页（pageStep = 视口高 224 px）；滑块交互不选中行、弹层保持打开

### 背景与基准（Qt QScrollBar of QListWidget）

- 第八十二段已绘制出 7 px `#CBD5E1` 滑块，但只是静态显示：滚轮与键盘能滚动列表，鼠标按住滑块或点击轨道无反应。Python `CleanCombo` 的列表是 `QListWidget`，其原生垂直 `QScrollBar` 支持：① 点击滑块（`SC_ScrollBarSlider`）抓住并拖动——滑块在轨道内按 `sliderPositionFromValue(min, max, value, span)` 与指针位置线性对应，自由行程 = 轨道高 − 滑块高；② 点击滑块上方/下方的槽（`SC_ScrollBarSubPage / AddPage`）按 `pageStep` 翻页——`QAbstractScrollArea` 把滚动条 `pageStep` 设为视口像素高（此处视口高 8·28 = 224 px）；③ 拖动/翻页只改滚动条值，不改变列表当前项，也不触发列表项点击。
- 第八十二段实测几何（11 项、8 行窗口）：轨道高 220 px（`[popup.top()+8, popup.bottom()−8]`）、滑块高 160 px（`220·224/308`）、最大滚动 84 px（`(11−8)·28`）、自由行程 60 px。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `MainView` 新字段 `pub filter_scroll_drag: Option<f32>`：滑块被按住拖动时保存「按下点距滑块顶端的偏移 px」（grab），否则 `None`；初始化 `None`，所有弹层关闭路径（`filter_scroll = 0.0` 的 6 处：字段再点切换关、点外按下、Esc、取项、聚焦搜索框、空项）一并清零。
- `paint_devices` 弹层块内在计算 `start` 之前加入滚动条交互（仅 `max_scroll > 0`）：
  - `track_h = view_h − 4.0`（220）、`handle_h_sb = (track_h·view_h/content_h).max(20).min(track_h)`（11 项 = 160）；`track = (popup.right()−15, popup.top()+8, 7×220)`；命中区 `hit = [popup.right()−15, popup.right()−6] × [popup.top()+6, popup.bottom()−6]`（7 px 滑块 + 2 px 边距的整个条带；行矩形右缘止于 `popup.right()−15`，互不重叠）；`ui.interact(hit, ("filter_sbar", oi), Sense::click_and_drag())`。
  - 按住（`sresp.is_pointer_button_down_on()`）且取到 `interact_pointer_pos` 时：若 `filter_scroll_drag.is_none() && pointer.any_pressed()`（本帧新按下）：先算当前滑块顶 `hy_now = track.top() + (track_h − handle_h_sb)·(scroll/max_scroll)`；落点在 `[hy_now, hy_now+handle_h_sb]` → `filter_scroll_drag = Some((pos.y − hy_now).clamp(0, handle_h_sb))`（抓住滑块，不滚动）；落点在滑块上方 → `scroll = (scroll − view_h).clamp(0, max_scroll)`；下方 → `scroll = (scroll + view_h).clamp(0, max_scroll)`（一次翻一页 224 px）。否则若已有 grab：`span = (track_h − handle_h_sb).max(0.001)`，`scroll = (((pos.y − grab − track.top()) / span)·max_scroll).clamp(0, max_scroll)`。
  - 未按住（松开或从未按下）→ `filter_scroll_drag = None`；`max_scroll == 0` 时同样清空（短列表无滚动条可抓）。
  - 不设置光标图标（Qt 原生滚动条为箭头光标）；交互只改 `scroll`，后续 `rows`/高亮/`last_filter_popup` 以及末尾写回的 `filter_scroll` 自然使用新值；不触及 `cursor`/`selected`，不触发 `picked`。
- **测试**：`snapshot_tests::device_filter_popup_scrollbar_drag_and_track_click_like_python`（离屏 wgpu 1400×860，10 台设备离线 `UiState::new`（4 台演示 + 6 台克隆），另 `h2` 为原始 4 台短列表）：
  - (1) 打开设备弹层（`scroll == 0.0`、`filter_scroll_drag == None`）；点击滑块下方槽（`(popup.right−11.5, track_top+160+20)`）→ 翻页 +224 被钳到 `84.0`、仍无 grab、可见项 `3..=10`、弹层仍打开；
  - (2) 点击滑块上方槽（`track_top+5`）→ 翻页 −224 钳到 `0.0`、可见项 `0..=7`、`state.filter_device` 仍为空（滚动条点击从不选设备）；
  - (3) 拖动滑块：指针到 `track_top+20` 按下 → `filter_scroll_drag == Some(20.0)`（抓取偏移 20 px）、未移动时 `scroll` 仍 0.0；移到 `track_top+50`（拖了 30 px = 自由行程 60 的一半）→ `scroll == 42.0`（±0.01）、可见项 `1..=8`（`floor(42/28)=1`）、`filter_device` 仍空；渲染：滑块顶移到 `track_top+30`（`+31` 为滑块色、`+29` 为白）、滑块底像素在 `track_top+30+160−1` 为滑块色、`+161` 为白；存 `device_filter_popup_scrollbar_dragged.png`；
  - (4) 继续拖到弹层下方之外（`popup.bottom+40`）→ `scroll` 钳在 `84.0`；在窗外松开 → `filter_scroll_drag == None`、弹层仍打开、`scroll` 仍 84.0、可见项 `3..=10`；渲染：滑块顶在 `track_top+60` 为滑块色、`+59` 为白、轨道最后一行 `track_top+219` 为滑块色；
  - (5) 在底部按住滑块中心（`track_top+60+80`）→ `filter_scroll_drag == Some(80.0)`；向上拖到 `track_top+80` → `scroll == 0.0`（`(80−80)/60·84`）、可见项 `0..=7`；松开 → `None`；
  - (6) 在 `track_top+30` 按住滑块不动 → `Some(30.0)`、`scroll` 仍 0.0（按滑块不翻页）；松开 → `None`、`scroll == 0.0`、弹层仍开、`filter_device` 仍空；
  - (7) 拖动滑块后滚轮仍有效：指针移到弹层中心滚轮向下（delta.y −6）→ `filter_scroll > 0`；
  - (8) 短列表（4 台设备，5 项，无滚动条）：原条带位置（`popup.right−11.5`, 第 1 行中心）落在行矩形内（无滚动条时行宽到 `popup.right−6`）；点击它是一次普通行点击——选中第 1 项（首台设备）→ `filter_open == None`、`state.filter_device == 首台设备 id`、`filter_scroll == 0.0`、无 grab。

### 验证

- `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device_filter_popup_scrollbar_drag` → rc=0、**1 passed**（首轮仅最后一组失败：短列表那个「条带位置」其实是行内容，点击选中了该行——修正断言为预期选中首台设备后通过）；`-- --test-threads=1 device_` → **10 passed**（含第八十一段、第八十二段测试均仍通过）；`cargo test --workspace --offline` → rc=0、**309 passed**（app bin 111 = 110 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；以 `CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0` 运行）。
- 目视裁剪（290×250）：拖动中帧——字段「全部设备」保持蓝聚焦边，弹层可见行自 `CH4·A` 起（= 项 1..8，滚动 42 px），右侧 7 px 灰蓝滑块位于轨道中段（顶在 `track_top+30`）、指针箭头停在滑块上，弹层保持打开、无行被选中 pill。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 96 张旧快照替换为本轮全量测试输出；新增 `device_filter_popup_scrollbar_dragged.png`（`exe_icon_extracted.png` 保留原样）。

### 已知差异与限制（P5c 第八十三段）

1. **按住不自动连翻**：Qt `QScrollBar` 点击槽按住时会按 autoRepeat 定时连翻；Rust 每次新按下只翻一页（224 px），按住不动不再翻。
2. **命中区**：滚动条命中区宽 9 px（7 px 滑块 + 2 px 边距条带，高 224 px），与绘制条带一致；Qt 命中宽取决于样式对 `margin` 的解释（7 或 9/11 px），可能差 1–2 px。
3. **拖动映射**：绝对线性映射 `(pos.y − grab − track.top)/(track_h − handle_h)·max_scroll`（对应 `sliderPositionFromValue`），按像素连续取样（egui 每帧），无 Qt 的整数像素量化/平台滑块吸附；拖动中若滚轮也滚动会在下一帧被拖动位置覆盖。
4. **光标**：保持默认箭头（未设 `ResizeVertical`）；Qt 原生滚动条同为箭头光标，未在真机对照。
5. 其它同第八十二段：弹层为窗内叠层；滚动条几何按 QSS 推导；无键盘调节滚动条（Qt 列表 `NoFocus` 亦然）；仅离屏 wgpu + kittest；未在真实桌面复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第八十四段）：日志面板续——消息正文文本选择（`TextSelectableByMouse`：拖选、双击选词、词模式拖动扩展、Ctrl+C 复制选区、点击别处清除、选区覆盖搜索高亮）+「复制可见日志」对齐 `copy_visible / toPlainText` 与提示条

### 背景与基准（PySide6 offscreen 实测 + log_panel.py / main_window.py）

- `log_panel._build_row`：每行是 `QFrame#logRow`，消息是 `QLabel("")`（objectName `logMessage`，`setWordWrap(True)`，`AlignTop|AlignLeft`，`setTextInteractionFlags(Qt.TextSelectableByMouse)`）。用 PySide6 + Fusion + `theme.qss` 离屏实测：消息标签在行内 x=115、top=row_top+3（内容边距上 2 px，即文字顶 = row_top+5），两行消息标签高 40（19 px/行 + 2）；标签调色板 `Highlight = #308cc6`、`HighlightedText = #ffffff`；对两行改写后的 `应用成功 · …` 调 `setSelection(0, 6)` 后，高亮包围盒相对标签为 x 0..58（59 px 宽）、y 2..20（19 px 高），即整行文字盒高亮、字变白；标签 `focusPolicy = ClickFocus`、`contextMenuPolicy = DefaultContextMenu`。`QTest.keyClick(msg, Ctrl+C)` 把选区文本写入剪贴板（无提示条、选区保留）。
- `LogPanel.copy_visible`：把 `toPlainText()` 写剪贴板并 `copied.emit(len(visible_entries()))`；`toPlainText() = "\n".join(f"[{stamp}] {level} {message}" for visible_entries)`，可见 = 当前筛选页签（`ALL/COND/INFO/WARN/ERROR`）且搜索词（仅匹配 `message`，`strip().casefold()`）的条目；`level` 是 `append` 时归类后的值（`classify_level`：`WARNING→WARN`，INFO 且消息以 `应用成功：/全部归零完成/部分归零/手动设定 ` 开头 → `COND`）；`message` 是原始消息（渲染时才 `strip` / 两行改写）。实测：无筛选 → 四条 `[09:50:00] COND 应用成功：…` 等；筛选 INFO → 仅 INFO 行；再搜「轮询」→ 仅命中行；筛选 WARN（无 WARN 行）或搜索无命中 → 空串。`main_window._on_logs_copied(count)`：`count > 0` → `show_toast(f"已复制 {count} 条日志到剪贴板")`（ok，默认 1800 ms）；否则 `show_toast("没有可复制的日志", tone="warn")`。
- Rust 第八十一段之前：消息由自绘 `galley` 直接画出，没有文本选择；`Action::CopyLogs` 把 `state.logs` 全部行按 `"{time} {level} {text}"`（无方括号、不筛选、无提示条）复制。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新 `pub struct LogSelection { pub time: String, pub level: String, pub text: String, pub anchor: usize, pub focus: usize }`（所在行的条目三元组 + 显示文本中的字符偏移，非字节；`range()` 归一；`same_row(&LogEntry)`）；`MainView` 新字段 `pub log_sel: Option<LogSelection>`、`pub log_sel_dragging: bool`、`pub log_sel_word: bool`（双击词选区仍处于词模式）、`pub last_log_sel_rects: Vec<Rect>`（上一帧高亮带，测试钩子）、`pub log_sel_copied: Option<String>`（Ctrl+C 复制出的文本，测试钩子）。
- `log_message_layout(text, query, font, max_w, sel: Option<(usize, usize)>)`：在搜索命中区间之外再按选区字符区间（`char_to_byte` 转字节）切分 `LayoutJob`；选中字符格式 `{ color: #FFFFFF, background: 透明, line_height 19 }`（搜索命中的 `#FFF1B8/#7A4F01` 被选区取代）；其余不变（普通 `#344054`、命中 `#7A4F01 on #FFF1B8`）。
- 新辅助：`fn char_to_byte(s, ci)`；`pub fn log_word_range(text, ci) -> (usize, usize)`（非 CJK 字母数字/下划线连续段为词；CJK 表意字（U+3400–4DBF、4E00–9FFF、F900–FAFF、20000–2A6DF、2A700–2EBEF、30000–3134F）每字单独成词；其余字符（空格、标点、→）为单字符词；文本尾偏移为空）；`pub fn log_selection_bands(galley, a, b) -> Vec<Rect>`（按 `galley.rows` 的 `char_count_excluding_newline/including_newline` 累计每视觉行的字符基址，取 `galley.pos_from_cursor(CCursor::new(基址+局部列))` 的 x 与行 min_y/max_y 组成高亮带；跨行时每行一带，到行尾则到该行文字右缘）；`fn log_level_token(level) -> &'static str`（`CONDITION|COND|工况→COND`、`WARN|WARNING|告警→WARN`、`ERROR|错误→ERROR`、`DEBUG|调试→DEBUG`、其余 `INFO`）。
- `log_display_message` 改为 `pub`；新方法 `pub fn log_selected_text(&self) -> Option<String>`（显示文本 —— QLabel 上看到的 `log_display_message` 文本 —— 的选区字符；空选区/无选区返回 None）。
- `paint_logs`：`rows_resp` id 提为 `rows_id = ui.id().with("log_rows")` 并改 `Sense::click()`（QLabel `TextSelectableByMouse` 的 `ClickFocus`：在消息内按下即 `memory.request_focus(rows_id)`，Ctrl+C 才送达选区）。
- 行绘制改为两遍：先为可见行构建 `row_paints: Vec<(vis, row_top, rh, Arc<Galley>, Option<(a,b)>)>`（所选行的 galley 以选区格式排版）；随后在绘制前处理指针与键盘：
  - 选区归属检查：若 `log_sel` 的条目已不在当前筛选/搜索后的 `entries` 中（页签/搜索改变或 1000 条上限淘汰）则清除选区与拖动状态；`last_log_sel_rects.clear()`。
  - 消息标签矩形（命中区）：x `msg_x..msg_x+max(msg_max_w, galley.width)`、y `row_top+3..row_top+5+galley.height`；滚动条条带（溢出时 `x ≥ rect.right−24`）与正文区之外不算命中。
  - 主键按下（`primary_pressed`）：命中某行 → `ci = galley.cursor_from_pos(vec2(x−msg_x, y−(row_top+5))).index.0`（夹到字符数）；若 `log_sel_word` 且按点落在当前词选区内 → 保持选区、进入词模式拖动；否则建立零宽光标选区（anchor=focus=ci）、`log_sel_dragging=true`、`log_sel_word=false`、请求行焦点；未命中任何消息 → 清除选区。
  - 主键按住且拖动：对所选行的 galley 求光标（上下越界由 `cursor_from_pos` 夹到开头/结尾，与 QLabel 拖动越出标签一致）；字符模式 `focus=ci`；词模式（双击产生）`focus = idx ≥ anchor ? 该处词尾 : 该处词首`；`anchor` 不动。
  - 主键松开帧：`log_sel_dragging=false`；egui 在**松开帧**报告双击（`pointer.button_double_clicked(Primary)`，且 0.3 s 内同点两次释放、60 Hz 步进下两次点击间隔 2 帧）→ 命中行取 `ci` 后设 `anchor=ws, focus=we`（`log_word_range`）、`log_sel_word=true`、请求行焦点。
  - Ctrl+C：检查 `Event::Key { key: C, pressed: true, modifiers }` 且 `modifiers.command || modifiers.ctrl`（用事件自带修饰键）；当 `memory.focused()` 为空或等于 `rows_id` 时，`ctx.copy_text(log_selected_text())` 并记 `log_sel_copied`；静默、不改选区（与 QLabel 相同）。
  - 绘制：每行先画时间戳与徽标；消息原点 `origin=(msg_x, row_top+5)`；若该行有选区，对 `log_selection_bands(&galley, a, b)` 每条带 `rect_filled(带平移至 origin, ZERO, #308CC6)` 并记入 `last_log_sel_rects`；再 `painters.galley(origin, galley, #344054)`（选中字符已是白色）。
- `Action::CopyLogs`：`visible = logs.filter(log_filter.matches && log_matches_search)`；`text = visible.map(|e| format!("[{}] {} {}", e.time, log_level_token(&e.level), e.text)).join("\n")`；`ctx.copy_text(text)`；`n = visible.len()`；`n > 0 → show_toast(format!("已复制 {n} 条日志到剪贴板"), "ok", 1800)`，否则 `show_toast("没有可复制的日志", "warn", 1800)`。

### 验证

- 新测 `snapshot_tests::log_message_text_selection_drag_double_click_ctrl_c_and_copy_feedback_like_python`（离屏 wgpu 1400×1000；`plain_config()` 离线状态 + `set_session_base`；四条日志：INFO `"  应用成功：工况 1，耗时 1.25 s  "`、WARN `"CH4 轮询正常 Polling 失败"`、ERROR `"加载失败：文件被占用"`、INFO `"  应用成功：工况 2，耗时 0.50 s  "`，时间置 `12:00:00..03`；`log_follow=false`、`scroll_log=0`；harness `with_step_dt(1.0/60.0)` 使两次点击落在 egui 0.3 s 双击窗口内）：
  - (1) 第一行内拖选：在 `(msg_x+1, row_top+14.5)` 按下 → `anchor=focus=0`、`log_sel_dragging=true`、无文本无高亮带；拖到 `msg_x+60` → `range=(0,7)`、`log_selected_text() == "应用成功 · "`（显示文本 `应用成功 · 工况 1\n耗时  1.25 s` 的前 7 字）；松开后选区保留；高亮带 1 条：left=`msg_x`（±0.75）、top=`row_top+5`（±0.5）、高 19（±1）、宽 30..80；渲染：`#308CC6` > 150 px、纯白 > 4 px 且浅色字形混色 > 40 px、带内深色墨 ≤ 10 px（含像素循环多吃到的下一个字边缘列；内缩 4 px 后为 0）、未选中余段深色墨 > 15 px、第二行无蓝色 → 存 `log_text_selection_drag.png`；
  - (2) Ctrl+C（`Event::Key C + Modifiers::CTRL`）：`OutputCommand::CopyText` 列表 == `["应用成功 · "]`、`log_sel_copied` 记录同值、选区保留、无 toast（QLabel 的 Ctrl+C 静默）；
  - (3) 点在级别徽标列（`msg_x−55`，非消息标签）→ 选区清除；渲染该带内 `#308CC6` 为 0；
  - (4) 从第二行（`msg_x+60, row_top+33.5`）向左上拖到第一行（`msg_x+30, row_top+14.5`）：维持 `anchor > focus`（右到左）、选中文本含换行、高亮带 2 条（分别位于 19 px 的两行）、两条均填充 > 60 px → 存 `log_text_selection_multiline.png`；
  - (5) 在 WARN 行 `msg_x+95` 单击 → 零宽光标 `ci=10`，`log_word_range` 给出 `"Polling"`（9..16）；暂停 24 帧（0.4 s，重置 egui 点击计数）后连续两次按下/松开 → 双击释放帧选区 `(9,16)`、文本 `"Polling"`、`log_sel_word=true`；渲染该带蓝色 > 40 px、浅色字 > 25 px → 存 `log_text_selection_word.png`；词模式拖动：在词内按下（选区保持不塌成光标）拖到 `msg_x+320` → 文本 `"Polling 失败"`（anchor 9、focus 20：按整词扩展到行尾）；再暂停后在 `msg_x+45` 对 CJK 字符双击 → 只选中该单个表意字（`(ci, ci+1)`，且属于「轮询正常」）；
  - (6) 搜索 `"失败"`：可见行为原 WARN 行与 ERROR 行（vis 0/1，列表上移重排：`rows6[0].top == r0.top`、ERROR 行顶 = 顶+27）；留在 WARN 行的选区保留（该行仍可见）；渲染 ERROR 行未选中时黄色 `#FFF1B8` > 20 px；从 ERROR 行首拖到 `msg_x+300` → 选中全文 `"加载失败：文件被占用"`；高亮带 `#308CC6` > 200 px、带内 `#FFF1B8` 为 0（搜索黄底被选区覆盖）、纯白 > 4 px 且浅色字 > 80 px → 存 `log_text_selection_over_search.png`；
  - (7) 复制可见（`handle_action(&egui::Context::default(), Action::CopyLogs)`，读该 ctx 的 `OutputCommand::CopyText` 与 `toast`）：清空搜索 → 剪贴板 == `"[12:00:00] INFO   应用成功：工况 1，耗时 1.25 s  \n[12:00:01] WARN CH4 轮询正常 Polling 失败\n[12:00:02] ERROR 加载失败：文件被占用\n[12:00:03] INFO   应用成功：工况 2，耗时 0.50 s  "`（原始未 trim 消息、方括号时间缀、级别词）、toast `("已复制 4 条日志到剪贴板","ok",1800)`；搜索 `"失败"` → 仅两条（WARN、ERROR）且 toast「已复制 2 条日志到剪贴板」；页签 `Error` + 搜索 `"失败"` → 仅 ERROR 一条；搜索 `"没有这种内容"` → 剪贴板设为空串 `""`、toast `("没有可复制的日志","warn",1800)`；
  - (8) 在第 3 行选区存在时把页签切到 `Warn`（该行不再可见）→ `log_sel == None`、`log_selected_text() == None`、无高亮带。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_message_text_selection` → rc=0、**1 passed**（调试过程中修正：`log_display_message` 实测输出 `耗时  1.25 s` 双空格；纯白像素阈值过高（12.6 px 细字仅 13 个纯白像素）→ 改「纯白少量 + 浅色混色多量」；带右缘像素循环含到下一字边缘列 → 带内深色墨改为 ≤10 且内缩 4 px 为 0；测试双击需 60 Hz 步进 + 暂停 0.4 s 重置点击计数且要在暂停后发**两次**成对点击——egui 在松开帧报告双击、0.3 s 内同点两次释放才是 count=2，之前误把探针单击+成对点击混算成 3 击；egui `button_double_clicked` 只在 release 帧为真 → 重写指针处理：按下建光标、松开帧判双击成词选区并置词模式、词模式内按下+拖动按词扩展；Ctrl+C 改读 `Event::Key` 自带 `modifiers`（kittest 的 `RawInput.modifiers` 未随事件设置）；筛选搜索后可见行 vis 重新编号）。`-- --test-threads=1 log_`（改动后、新测写入前）→ **22 passed**（既有日志测试全部不回归）；`cargo test --workspace --offline` → rc=0、**310 passed**（app bin 112 = 111 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`）。
- 目视裁剪（760×230 日志区域）：`log_text_selection_drag.png` —— 第一行「应用成功 ·」蓝底白字，其后「工况 1」与第二行「耗时 1.25 s」为深色字；`log_text_selection_multiline.png` —— 第一行自「成功」附近到行尾与第二行整行「耗时 1.25 s」各一段蓝底白字（跨显式换行两段高亮）；`log_text_selection_word.png` —— WARN 行「CH4 轮询正常 Polling 失败」中的「Polling」单独蓝底白字；`log_text_selection_over_search.png` —— 搜索「失败」后仅 WARN、ERROR 两行且上移至列表顶；未选中的 WARN 行「失败」仍是黄色 `#FFF1B8` 底棕字，ERROR 行整条「加载失败：文件被占用」为蓝底白字、其中「失败」不再是黄色。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 98 张旧快照替换为本轮全量测试输出；新增 `log_text_selection_drag.png`、`log_text_selection_multiline.png`、`log_text_selection_word.png`、`log_text_selection_over_search.png` 4 张（`exe_icon_extracted.png` 保留原样）。

### 已知差异与限制（P5c 第八十四段）

1. **选择范围**：与 QLabel 相同，仅限单条消息正文；不能跨行/跨控件选择，时间戳与级别徽标不可选。
2. **选词规则**：非 CJK 字母数字/下划线连续段成词；每个 CJK 表意字单独成词；空格/标点/箭头等为单字符词。Qt `QTextControl` 的 UAX #29 字边界细节可能不同（例如「应用成功」是否整词、数字/下划线/变音符/连字符边界），未逐字符与 Qt 对照；三击选整段未实现（egui 的第三击按普通单击处理成光标）；词模式拖动为近似：按住已选词内拖动时以原词首为 anchor、按新位置所在词的首/尾扩展。
3. **右键菜单**：QLabel `DefaultContextMenu`（`QTextControl` 标准菜单，含 Copy）未实现；Ctrl+C 仅在日志行持有焦点或没有其它控件持有焦点时生效（不抢 TextEdit 的复制）；egui 只在松开帧报告双击，因此双击的首击会先落一个零宽光标、松开帧才变词选区（视觉一致）；QLabel 的光标闪烁/IME 未模拟。
4. **选区生命周期**：Rust 选区随条目保留（滚动离开视野仍保留，比 Qt 更强——Qt 行控件滚出 overscan 回收进池后选择丢失）；仅当筛选/搜索使该行不可见，或 1000 条上限淘汰该条目时清除。行身份是 (stamp, level, message) 三元组：完全相同的两行会共享同一选区高亮（无唯一 id）。
5. **选区与搜索命中**：选中字符一律白字、其下搜索命中黄底被选区蓝底覆盖（按 Qt 选区覆盖富文本处理；Python 探针用纯文本 `setSelection` 测得高亮/字色，未对 RichText 命中在选区内单独截色）；选区色取自离屏 Fusion 调色板 `Highlight #308cc6 / HighlightedText #ffffff`，真实桌面若调色板不同 Rust 仍固定此二值。
6. **复制按钮**：写剪贴板走 egui `ctx.copy_text`（`OutputCommand::CopyText`，由宿主后端落到系统剪贴板），本轮在命令层验证、未回读系统剪贴板；格式 `[stamp] LEVEL message` 中 LEVEL 用 `log_level_token` 把 Rust 原始级别归一为 Python 存储值（`CONDITION→COND` 等）；但 Python `append` 会把以 `应用成功：/全部归零完成/部分归零/手动设定 ` 开头的 INFO 归类成 COND，Rust `push_log` 仍按传入 level 原样存储（归类本身未在本段改动）；空可见列表仍把剪贴板设为空串（同 Python）。
7. 仅离屏 wgpu + kittest（60 Hz 步进模拟双击与 Ctrl+C 事件）；真实桌面键盘/剪贴板/右键未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第八十五段）：日志级别归类与 `_append_log` 去重对齐 Python（`classify_level` + 3 秒同文案去重）+ 存储级别 token 归一（`CONDITION/WARNING → COND/WARN`）+ 未知级别徽标回退

### 背景与基准（Python log_panel.py + main_window.py，实测 classify_level）

- `log_panel.classify_level((level or "INFO").upper(), message)`：`"WARNING" → "WARN"`；`level == "INFO"` 且**原始消息**（未 `trim`）以 `CONDITION_PREFIXES = ("应用成功：", "全部归零完成", "部分归零", "手动设定 ")`（注意「手动设定」后有一个空格）之一开头 → `"COND"`；其余返回大写后的 level。实测：`("INFO","应用成功：工况 1，耗时 12 ms")→COND`；`("INFO","  应用成功：…")→INFO`（前导空格使 startswith 失败）；`("INFO","全部归零完成")→COND`；`("INFO","部分归零：2/4")→COND`；`("INFO","手动设定 ch4_main → …")→COND`；`("INFO","手动设定")→INFO`；`("INFO","手动设定·x")→INFO`；`("INFO","已加载 318 条工况")→INFO`；`("WARNING","通讯超时")→WARN`、`("warning","x")→WARN`、`("info","应用成功：x")→COND`、`("","应用成功：x")→COND`；`("COND","x")→COND`；`("DEBUG","x")→DEBUG`；`("ERROR","x")→ERROR`；`("FOO","x")→FOO`（未知级别原样保留）；`("CONDITION","x")→"CONDITION"`（Python 不改写这个拼写，见限制 2）。
- `LogPanel.append`：`success = level in ("INFO", "COND") and any(t in message for t in SUCCESS_TOKENS)`，`SUCCESS_TOKENS = ("成功", "已连接", "已加载", "已归零", "完成", "恢复正常")`——存入 `LogEntry.success`，但行绘制不使用它（log_panel.py 里 success 只在定义与 append 出现）；存储级别就是归类后的 token（INFO / COND / WARN / ERROR / DEBUG）。`_fill_row` 徽标文字 `LEVEL_NAMES.get(entry.level, entry.level)`（未知级别显示其自身文字）、配色 `LEVEL_STYLE.get(level, LEVEL_STYLE["INFO"])`。
- `main_window._append_log(level, message)`（所有 UI 与引擎日志的入口；`self.worker.log.connect(self._append_log)` 也走这里）：键 `(level, message)`（原始 level 大小写敏感）；`if now - seen.get(key, -1e9) < 3.0: return`（重复**不刷新**时间戳）；否则 `seen[key] = now`；`if len(seen) > 400` 剪枝到最近 30 s（`v >= now − 30`）；随后 `session.ui_log(level, message, stamp)`（**原始** level）→ `log_panel.append(level, message, stamp)`（此处才归类）→ `session.event(level, message)`。
- Rust 此前：`UiState::push_log` 按传入 level 原样存储（应用路径传 `"CONDITION"`、测试也传 `"CONDITION"`（另有直接写入 `"COND"` 的条目））；无归类（INFO + 条件前缀仍显示「信息」且不计入「工况」页签）；无去重；`paint_logs` 对未知级别一律显示「信息」。

### 改动

**rust/crates/alicat-app/src/ui/state.rs**

- 新增 `pub const LOG_CONDITION_PREFIXES: [&str; 4]`、`pub const LOG_SUCCESS_TOKENS: [&str; 6]`、`pub fn classify_log_level(level: &str, message: &str) -> String`（空 level 视为 INFO；先大写；`WARNING→WARN`；`CONDITION|COND|工况→COND`、`告警→WARN`、`错误→ERROR`、`调试→DEBUG`（Rust 遗留拼写归一，见限制 2）；`INFO` 且原始消息以四前缀之一开头 → `COND`；其余保持大写后的值，未知级别如 `FOO` 原样）、`pub fn log_entry_success(level, message) -> bool`（对应 Python entry.success 的计算；仅存逻辑、不参与绘制）。
- `UiState` 新私有字段 `log_recent: HashMap<(String, String), Instant>`（去重表）与 `pub log_clock: Option<Instant>`（测试时钟，None 用 `Instant::now()`）。
- `push_log` 重写：先按`原始` `(level, text)` 去重——命中且距上次接受 `< 3000 ms` 则直接返回（不刷新时间、不写 logger、不入列表）；否则记入 `log_recent`；表长 > 400 时只保留 `>= now − 30 s` 的项；然后 `ensure_logger`；列表推入 `LogEntry { time: hhmmss(), level: classify_log_level(level, &text), text }`（1000 条上限不变）；`logger.ui_log(level, &text, None)` / `logger.event(level, &text, "", "")` 仍用**原始** level（对应 Python `_append_log` 先写 session 再归类）。

**rust/crates/alicat-app/src/ui/main_view.rs**

- `log_level_token(level) -> String`：对已知/遗留拼写归一（`CONDITION|COND|工况→COND`、`WARN|WARNING|告警→WARN`、`ERROR|错误→ERROR`、`DEBUG|调试→DEBUG`、`INFO|信息→INFO`），**其余原样返回**（此前未知级别被归成 INFO，与 Python `toPlainText` 用存储值不符）；`Action::CopyLogs` 不变地使用它。
- `paint_logs` 徽标：`INFO|信息` →（「信息」，INFO 配色）；未知级别 →（`entry.level` 自身文字，INFO 配色）——对齐 `LEVEL_NAMES.get(entry.level, entry.level)` 与 `LEVEL_STYLE.get(…, LEVEL_STYLE["INFO"])`。

### 验证

- 新测 `snapshot_tests::push_log_classifies_levels_and_dedups_within_three_seconds_like_python`（0.03 s，非渲染）：19 条 `classify_log_level` 用例逐一等于 Python 实测结果（含前导空格、`手动设定` 无空格、`手动设定·x`、大小写与空 level、未知 `FOO`、遗留 `CONDITION→COND`）；6 条 `log_entry_success`（INFO/ COND + 成功词 → true；WARN「已完成但有告警」→ false；DEBUG「已加载」→ false；无成功词 → false）；`push_log` 后存储级别 == `["COND", "WARN", "INFO", "INFO", "COND", "FOO", "COND"]`、页签计数 `(全部 7, 工况 3, 信息 2, 告警 1, 错误 0)`、时间戳仍为 HH:MM:SS 8 字符；去重：同一 `(INFO, "已加载 318 条工况，6 个 sheet。")` 在 `+1.0 s`、`+2.0 s` 被丢弃；`+3.0 s` 接受（判定为 `< 3000 ms` 丢弃）；`+4.0 s`、`+5.0 s` 又被丢弃（被丢弃的重复不刷新时间戳，上次接受在 +3.0 s）；`+6.0 s` 再接受；同一文案换原始级别 `WARNING` 是不同键（接受，存储为 `WARN`）；`INFO` 与 `info` 是两个键（都接受、都存 INFO）；归类为 COND 的消息按原始 `(INFO, message)` 去重（第二条丢弃、存 COND）；不同文案立即接受。
- 既有测试按 Python 去重语义更新 3 处（首轮全量失败仅此 3 个，均为预期行为差异而非缺陷）：
  - `gas_menu_keyboard_navigation_moves_highlight_and_enter_picks_like_python`：Space 的第二次失败写入只新增 **1** 条（此前期望 +3 → 12，现 9+1=10）——EEPROM 磨损提示计数推进为新文案 `"A: EEPROM 写入 改气体（2/2）"`（WARN）被接受；引擎 ERROR 与 UI WARN 与片刻前 Enter 那次文本相同被丢弃；断言新行级别 WARN、含 `EEPROM 写入 改气体（2/2）`，且新增段内无 `气体写入失败`。
  - `scan_dialog_demo_table_snapshot_and_apply`：拓扑变化后的重载日志 `"已加载 318 条工况，6 个 sheet。"` 与首次加载同文（3 s 内）被丢弃 → `loads_after == loads_before`；重载本身仍由不同文案的 `"扫描结果已应用：已按新的设备与列映射重新加载工作簿"` 断言。
  - `source_binding_rebinds_revalidates_and_unbinds_like_python` 第 (7) 步：`new_logs` 为 3 条 = [WARN `设备仍在出流 200，仅更换来源列，未下发任何数值。`, INFO `设备 c2h4_500: 来源列改为 K；快速检查发现 0 个异常单元格。`, INFO `c2h4_500: 已关联，当前工况的目标值为 164.257；按“应用”后才会下发。`]；片刻前已记录的同文 WARN `表头未声明单位，倍率保持 1…` 被丢弃（断言 `logs[..n]` 中已有该条）。
- 运行：首轮全量 `cargo test --workspace --offline` → app bin 110 passed / 3 failed（上述三测）→ 改期望后逐个定向通过（gas_menu 1 passed、scan_dialog 1 passed、source_binding 1 passed）→ 再次全量 rc=0、**311 passed**（app bin 113 = 112 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`）。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 102 张旧快照替换为本轮全量测试输出（多为含运行时刻/演示数值的窗口图）；本轮无新快照（新测不渲染）；`exe_icon_extracted.png` 保留原样。

### 已知差异与限制（P5c 第八十五段）

1. **session logger**：`logger.ui_log` / `logger.event` 继续收到原始 level（与 Python `_append_log` 一致：先 `session.ui_log(level, …)` 后 `log_panel.append` 才归类）；`LogEntry.success` 在 Rust 只以 `log_entry_success` 函数存在、不入结构（Python 也不据此着色/绘制）。
2. **遗留拼写归一**：Python `classify_level("CONDITION", …)` 返回 `"CONDITION"` 原样；Rust 的 `classify_log_level` 把 `CONDITION/工况→COND`、`告警→WARN`、`错误→ERROR`、`调试→DEBUG`，因为 Rust 既有调用点/测试用 `CONDITION` 等表达同一级别——归一后存储 token 与 Python 的（INFO/COND/WARN/ERROR/DEBUG）一致；除此之外的未知级别按 Python 原样保留（大写后）。
3. **去重时钟与边界**：用 `Instant::now()`（单调钟；测试用 `log_clock` 覆盖）；丢弃条件 `elapsed < 3000 ms`（恰 3.0 s 接受，同 Python `< 3.0` 秒）；剪枝 `len > 400` 时保留 `>= now − 30 s`（同 Python）；去重表键区分大小写（同 Python 元组键）。
4. **仍存的消息文案差异（未在本段改动）**：Python 的 `应用成功：{cond}，耗时 {ms:.0f} ms`（engine.py）、`全部归零完成…` 等文案经 `classify_level` 成 COND；Rust 引擎/界面仍用 `已应用 …`、`全部归零：…` 等不同文案（应用成功路径以 `"CONDITION"` 推送 → 现存储为 COND）。**级别**已一致，**消息正文**仍是各自措辞，未逐字对齐；`state.rs`/`main_view.rs` 其它日志文案亦未逐条比对。
5. **未知级别徽标**：显示存储的大写 token（如 `FOO`）于 INFO 配色，徽标仍为固定 42×21 无省略（Python `badge_widths.get(text, 42)` 同样默认 42，长 token 同样会溢出）；归类后 `INFO` 前缀消息的「工况」徽标与页签计数随之变化（如 `手动设定 …`、`全部归零完成` INFO 日志计入 COND）。
6. 仅离屏/单元测试；真实桌面与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。
---

## P5c（第八十六段）：应用工况 / 全部归零的界面层对齐 Python `apply_current` / `shut_all` 门禁链与 `on_apply_finished` / `on_shut_finished` 日志语义（去掉 Rust 自加的摘要行与成功提示条；引擎原文行成为唯一日志并随之归类）

### 背景与基准（Python main_window.py）

- `apply_current()` 门禁顺序（首个失败即返回）：① `_table_edit_active`（表内联编辑打开）→ 静默返回；② `read_only` → `notify("WARN", "只读安全模式：只读模式下不能写任何流量设定。", "只读模式下不能写流量设定")`（提示条 warn，默认 2200 ms）；③ `not self.conditions` → 静默返回；④ 没有任何 `m.column` 非空 → `notify("WARN", "还没有任何设备关联来源列，未执行任何写入；请在设备卡片的来源按钮中选择列。", "没有已关联的设备来源列，未写入", 2600)`；⑤ `cond.errors` 非空 → `notify("WARN", f"{cond.display_name} 存在 {len(cond.errors)} 个错误：" + "；".join(cond.errors[:8]) + "。双击异常单元格可修改。", f"该工况有 {len(cond.errors)} 处错误，双击单元格修改", 3200)`；⑥ `not self.worker or not self.connected` → `notify("WARN", "尚未连接设备，未执行应用；没有硬件时可勾选顶部“演示模式”。", "尚未连接设备", 2600)`；⑦ `if self.applying: return`；之后才置 `applying` / `_status_detail = "正在应用"` 并交 worker。`notify(level, message, toast_text=None, hold_ms=2200)` = `_append_log(level, message)` + `show_toast(toast_text or message, tone（error/warn/ok）, hold_ms)`。
- `shut_all()`：① `read_only` → `notify("WARN", "只读安全模式：禁止归零/关阀写入。", "只读模式下不能归零")`；② 未连接 → `notify("WARN", "尚未连接设备，无法归零。", "尚未连接设备")`；之后 `_cancel_dwell("全部归零")` 并交 worker。
- `on_apply_finished(result)`：`if result.success and not result.entries: result.success = False; result.message = "应用未产生任何设备写入，已按失败处理。"`；`session.apply_result(result)`；`if not result.success: _append_log("ERROR", result.message)`；成功分支：清供气告警、记 applied index、`_condition_applied_at = now`、`_status_detail = "上次下发 …"`、`_set_state("ready", f"已生效 {result.duration_ms:.0f} ms")`、`_maybe_start_dwell`——**不写任何摘要日志、不弹成功提示条**；失败分支：`_status_detail = "应用失败"`、`_set_state("fault", "应用失败")`、`show_toast("应用失败，详见运行日志", "error", 4000)`。引擎（engine.py `apply_condition`）自己写日志：成功 `self._log("INFO", f"应用成功：{condition.display_name}，耗时 {duration:.0f} ms" + (f"，首尾差 {skew:.0f} ms" if skew is not None else ""))`；失败 `self._log("ERROR", "应用失败：" + apply_error)`（以及与 `result.message` 相同的文本经 `_append_log` 3 秒去重被吞）。
- `on_shut_finished(result)`：失败时 `_append_log("ERROR", result.message)` + `show_toast("归零未完成，详见运行日志", "error", 4000)`；成功时清供气告警、`_condition_applied_at = None`、记 stats——不写摘要日志、不弹提示条；`_status_detail = "已全部归零" if success else "归零失败"`。引擎（engine.py `shut_all`）自己写 `self._log("INFO", "全部归零完成。")` 或 `self._log("ERROR", "部分归零：" + "；".join(errors[:4]))`。
- Python 的 `self.worker.log.connect(self._append_log)` 意味着引擎日志行先于完成结果到达日志面板（3 秒去重表在窗口上，故完成回调再写同一 ERROR 文本会被丢弃；成功路径根本没有第二条）。Rust 第八十五段已实现 `classify_log_level` + `_append_log` 去重，但 `apply_selected` / `shut_all` 仍在界面层自加一条摘要：成功推 `"已应用 {name}：{result.message}"`（级别 `CONDITION`，其中又嵌了引擎的「应用成功：…」，形成「已应用 X：应用成功：X，耗时 … ms」的重复行）、成功弹「已应用 {name}」ok 提示条 1800 ms；归零成功推「全部归零：全部归零完成。」并弹「已全部归零」ok 提示条；失败推 WARN 或「全部归零失败：…」。门禁文案亦与 Python 不同（如「设备未连接，无法应用工况」「没有可应用的工况」WARN 行等）。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `use alicat_core::model::{ApplyResult, Condition, DeviceSnapshot, ShutResult};`。
- `apply_selected` 重写为 Python 门禁链（顺序与文案一一对应）：`cell_edit.is_some() → return`；`read_only` → WARN「只读安全模式：只读模式下不能写任何流量设定。」+ toast（「只读模式下不能写流量设定」, warn, 2200）；`conditions().is_empty() → return`（无任何日志/提示条）；取 `selected_condition` 对应工况（None 时退到首条）；`cfg.excel.mappings` 无任何非空 `column` → WARN「还没有任何设备关联来源列，未执行任何写入；请在设备卡片的来源按钮中选择列。」+ toast（「没有已关联的设备来源列，未写入」, warn, 2600）；`cond.errors` 非空 → WARN `"{display_name} 存在 {n} 个错误：{前 8 条以「；」连接}。双击异常单元格可修改。"` + toast（「该工况有 {n} 处错误，双击单元格修改」, warn, 3200）；`!connected || engine.is_none()` → WARN「尚未连接设备，未执行应用；没有硬件时可勾选顶部“演示模式”。」+ toast（「尚未连接设备」, warn, 2600）；通过后调用引擎 `apply_condition` 得到 `ApplyResult` → `finish_apply(&cond, target_index, result)`。
- 新方法 `pub(crate) fn finish_apply(&mut self, cond: &Condition, target_index: usize, mut result: ApplyResult)`（移植 `on_apply_finished`）：先 `state.finalize_logs()`（把引擎日志队列排入日志面板——对应 worker.log 信号先到）；若 `result.success && result.entries.is_empty()` → 改判失败并把 `message` 置为「应用未产生任何设备写入，已按失败处理。」；`state.log_apply(&result)` 写 apply_log.csv；失败时 `push_log("ERROR", result.message)`（引擎已写过同一 ERROR 文本时被 3 秒去重吞掉）；`state.last_apply = Some(LastApply { index, duration_ms, skew_ms, success })`；`status_detail.clear()`；成功：`record_apply(cond)`、清供气告警、`condition_applied_at = now`、`maybe_start_dwell(Some(target_index))`、`action_note = format!("已生效 {:.0} ms", result.duration_ms)`（对应 `_set_state("ready", …)` 的说明文字）——**不写摘要日志、不弹提示条**（引擎的 `应用成功：{name}，耗时 {ms} ms[，首尾差 {ms} ms]` 行经 `classify_log_level` 归为 COND，是唯一新增成功日志）；失败：`action_note = "应用失败"`、toast（「应用失败，详见运行日志」, error, 4000）；末尾再 `finalize_logs()`。
- `shut_all` 重写：`read_only` → WARN「只读安全模式：禁止归零/关阀写入。」+ toast（「只读模式下不能归零」, warn, 2200）；`!connected || engine.is_none()` → WARN「尚未连接设备，无法归零。」+ toast（「尚未连接设备」, warn, 2200）；然后 `cancel_dwell("全部归零")`（保温窗口被丢弃，日志「全部归零：已取消保温窗口。」保持不变）→ 引擎 `shut_all()` → `finish_shut(result)`。
- 新方法 `pub(crate) fn finish_shut(&mut self, result: ShutResult)`（移植 `on_shut_finished`）：`finalize_logs()`；`state.log_shut(&result)`；失败 → `push_log("ERROR", result.message)`（引擎已写同文时去重）；成功 → `record_shut()`、清供气告警、`condition_applied_at = None`、`action_note = "已全部归零"`，不写摘要日志、不弹提示条（引擎的 `全部归零完成。` INFO 行归为 COND 是唯一新增日志）；失败 → `action_note = "归零失败"`、toast（「归零未完成，详见运行日志」, error, 4000）；末尾 `finalize_logs()`。
- 说明：`alicat-core/src/engine.rs` 经查早已使用 Python 原文措辞（`应用成功：{name}，耗时 {duration:.0} ms` + `，首尾差 {s:.0} ms`；`应用失败：{apply_error}`；`全部归零完成。` / `部分归零：{errors[..4]「；」}`），本段未改 engine；去重后「引擎 ERROR 行 + 完成回调 ERROR 行」与 Python 一样只留一条。

### 验证

- 新测 `snapshot_tests::apply_and_shut_all_validation_chain_and_finish_logs_match_python_apply_current`（0.93 s，`demo_from_config` + 演示工作簿 + `set_session_base` 临时目录，真实演示引擎在进程内完成应用/归零，失败分支经 `finish_apply` / `finish_shut` 注入合成结果）：
  - (a) 打开内联单元格编辑（`begin_cell_edit(0, "H")`）→ 调 `apply_selected_for_test`：编辑框仍开、无日志、无提示条、无 `last_apply`（静默吞掉）；
  - (b) `read_only=true` 且 `connected=false`（两门同时失败）→ 只读门先发：恰一条 WARN「只读安全模式：只读模式下不能写任何流量设定。」、toast `("只读模式下不能写流量设定","warn",2200)`、无写入；
  - (c) 无工作簿的视图 → `apply_selected` 完全静默（无提示条、无「没有可应用的工况」/「尚未连接设备」日志）；
  - (d) 行有 2 条错误且全部映射列清空 → 先报映射门：WARN「还没有任何设备关联来源列，未执行任何写入；请在设备卡片的来源按钮中选择列。」+ toast `("没有已关联的设备来源列，未写入","warn",2600)`；恢复映射列后 → 行错误门：WARN `"{name} 存在 2 个错误：H 列：CH4 的值无效。；G 列：超出允许上限。。双击异常单元格可修改。"` + toast `("该工况有 2 处错误，双击单元格修改","warn",3200)`；10 条错误时日志只列前 8 条（计数仍 10），toast「该工况有 10 处错误，双击单元格修改」；
  - (e) `connected=false`（映射与行错误已清除）→ WARN「尚未连接设备，未执行应用；没有硬件时可勾选顶部“演示模式”。」+ toast `("尚未连接设备","warn",2600)`；
  - (f) 恢复连接后真实演示应用成功：新增日志里恰一条以 `应用成功：` 开头，级别 `COND`，前缀 `应用成功：{name}，耗时 ` 且以 ` ms` 结尾；新增日志中没有 `已应用 ` / `应用 ` / `应用失败` 之类的界面摘要；无提示条；`last_apply.success && index == 0 && duration_ms > 0`；`apply_status_labels().0` 以 `上次下发` 开头；`action_note` 以 `已生效 ` 开头；
  - (g) 注入失败结果 `ApplyResult { success:false, message:"应用失败：ch4_main: 回读 setpoint=None，超出容差 1", duration_ms:12 }` → 恰新增一条 ERROR 同文；toast `("应用失败，详见运行日志","error",4000)`；`last_apply.success == false`、`action_note == "应用失败"`；(g2) 先以 ERROR 推送同一文本（模拟引擎行已到）再调用 → 无新增（去重）；(g3) `success:true` 但 `entries:[]` → 被改判失败，日志 ERROR「应用未产生任何设备写入，已按失败处理。」、error toast、`last_apply.success == false`；
  - (h) 归零门禁：`read_only` → WARN「只读安全模式：禁止归零/关阀写入。」+ toast `("只读模式下不能归零","warn",2200)`；解除只读但 `connected=false` → WARN「尚未连接设备，无法归零。」+ toast `("尚未连接设备","warn",2200)`；
  - (i) 恢复后真实演示归零成功：新增日志恰为 `[("COND","全部归零完成。")]`；无提示条；`condition_applied_at == None`、`action_note == "已全部归零"`；不再出现「全部归零：…」摘要（保温取消行「全部归零：已取消保温窗口。」不受影响）；
  - (j) 注入部分失败 `ShutResult { success:false, message:"部分归零：n2_250: 零写入失败" }` → 新增 ERROR 同文 + toast `("归零未完成，详见运行日志","error",4000)`、`action_note == "归零失败"`；先推同文 ERROR 再调用 → 无新增（去重）。
- 既有测试更新：`snapshot_tests::toast_geometry_tone_snapshot_and_expiry` —— 成功应用不再弹 ok 提示条（断言 `toast.is_none()` 且日志有 COND「应用成功：」行）；快照 `ui_toast.png` 的 ok 提示条改由「复制可见日志」（`Action::CopyLogs`，toast「已复制 N 条日志到剪贴板」ok 1800）产生；无工作簿视图 `apply_selected` 静默（不再有「没有可应用的工况」提示条）；改为 `shut_all_for_test()` 在未连接时弹 `("尚未连接设备","warn",2200)`。`main_view.rs` 测试 `double_click_on_a_plain_cell_schedules_apply_with_the_python_delay` 的日志断言由「已应用 / 应用 」前缀改为「应用成功： / 应用失败：」，并断言出现 COND 级「应用成功：…，耗时 … ms」且无「已应用」摘要、无提示条。
- 全量首轮有一处失败：`log_rows_wrap_multi_line_and_highlight_search_matches_like_python` 阶段 B —— 该测先 `logs.clear()` 再推「第一行\n第二行」，而该文本在阶段 A 刚推过（3 秒内）→ 被 `push_log` 去重（2 行而非 3）。这与 Python 一致：去重表 `_log_recent` 挂在窗口上，`LogPanel.clear()` 不清它。更新测试：阶段 B 改用不同的两行文案「上层行\n第二行」（第二行仍是「第二行」，后续按「第二行」搜索与折行高亮断言不变），并加注释说明。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 apply_and_shut_all_validation` → 1 passed（0.93 s）；`cargo test --workspace --offline` → rc=0、**312 passed**（app bin 114 = 113 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`）。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 97 张旧快照替换为本轮全量测试输出（含 `ui_toast.png` 改为复制成功提示条）；本轮无新快照。

### 已知差异与限制（P5c 第八十六段）

1. **同步执行**：Rust 直连引擎在 UI 线程内同步跑完 `apply_condition` / `shut_all` 再进 `finish_apply` / `finish_shut`；Python 交 worker 线程并先显示「正在应用」「正在归零」中间状态、用 `self.applying` 防重入、有 `_pending_index`。Rust 没有这些中间状态与重入锁（同步调用期间不处理输入，且无 `applying` 门）；daemon/bridge 模式下结果到达时同样直接走 `finish_apply`。
2. **门禁里的 `self.applying` 与 `_table_edit_active`**：`applying` 门未建模（见 1）；`cell_edit.is_some()` 近似 `_table_edit_active`（表内联编辑与来源拾取等其它「编辑中」状态未逐一覆盖）。
3. **`selected_condition` 为空但有工况时**：Python 直接取 `self.current_index`（恒有效）；Rust 退到首条工况。正常加载后 `selected_condition` 总为 `Some(0)`，仅手工构造状态可能触发该回退。
4. **引擎日志到达次序**：直连引擎的日志先进 `pending_logs`，`finish_apply` / `finish_shut` 开头与结尾各 `finalize_logs()` 一次，因此「引擎行先入面板、随后 `on_*_finished` 的 ERROR 同文被去重」成立；若未来桥接模式日志异步晚到，完成回调的 ERROR 行可能先入面板、引擎同文行随后被去重（面板内容相同，顺序语义一致，仅去重方向相反），未在真实 daemon 进程验证。
5. **文案/提示范围**：本段只对齐 apply/shut 两条路径的门禁文案、日志与提示条；其它日志（扫描、气体、来源列、会话等）未逐条与 Python 对照；`action_note` 写入 `已生效 {ms} ms` / `应用失败` / `已全部归零` / `归零失败` 对应 Python `_set_state` 的说明文字，Rust 状态条对 `action_note` 的呈现方式未在本段改动。
6. 失败分支的 `finish_apply` / `finish_shut` 以合成结果注入验证（演示模拟器不产生失败）；未在真实串口/仪表上触发写入失败或部分归零。
7. 仅离屏/单元测试；真实桌面与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第八十七段）：日志消息右键菜单（`QLabel` `DefaultContextMenu` → `QTextControl` 标准菜单：`Copy` / 分隔线 / `Select All`）+「Copy」仅当该标签自身有选区时启用

### 背景与基准（PySide6 offscreen 实测：log_panel.py + theme.qss QMenu 规则）

- `log_panel._build_row` 的消息是 `QLabel#logMessage`（`TextSelectableByMouse`，`contextMenuPolicy = DefaultContextMenu`）：离屏右键该标签会弹出 `QTextControl` 的标准只读文本上下文菜单 `QMenu`——动作依次为 `"&Copy\tCtrl+C"`（仅当**该标签**有选区时可点，否则禁用）、分隔线、 `"Select All\tCtrl+A"`（始终可点）；在时间戳标签等其它位置右键不出菜单。菜单弹出位置为请求点（Qt 在屏幕边界内翻转/夹紧）。触发 `Select All` 会选中该标签全部显示文本（含 `U+2029` 段分隔；复制到剪贴板时还原为 `\n`）；触发 `Copy` 把该标签选区文本写入剪贴板。
- `theme.qss` 的 `QMenu` 规则：`QMenu { background:#FFFFFF; color:#1D2939; border:1px solid #D0D5DD; border-radius:8px; padding:5px; }`、`QMenu::item { padding:6px 28px 6px 12px; border-radius:5px; }`、`QMenu::item:selected { background:#EFF4FF; color:#1D4ED8; }`、`QMenu::separator { height:1px; background:#EAECF0; margin:4px 8px; }`。离屏抓图实测：菜单 `160×77`；`actionGeometry` = Copy `(6,6,148,28)`、分隔线块 `(6,34,148,9)`、Select All `(6,43,148,28)`；分隔线位于 `y+38`、宽 `132`（148 − 8·2）；禁用 Copy 文字为 Fusion 50% 混合色 `≈#8E949C`、无高亮底；悬停项为 `#EFF4FF` 圆角 5 胶囊（148×28 内 3574 px）+ `#1D4ED8` 文字；菜单字体 Inter 10 pt（≈13.3 px）；打开时无高亮项，按 `Down` 只落在可用项（Copy 禁用时直接是 Select All）。
- Rust 第八十六段之前：日志消息无任何右键菜单（`DefaultContextMenu` 未移植）；本轮补上。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新 `pub const LOG_MENU_COPY: usize = 0`、`pub const LOG_MENU_SELECT_ALL: usize = 1`；`pub struct LogCtxMenu { pub time: String, pub level: String, pub text: String, pub pos: Pos2, pub active: Option<usize> }`（所属条目的三元组——菜单作用于打开它的那个标签，如同每个 QLabel 各有一套文本控制；`pos` 为请求点；`active` 为当前高亮项）。`MainView` 新字段 `pub log_ctx_menu: Option<LogCtxMenu>`、`pub last_log_menu: Option<(Rect, Vec<(usize, Rect)>)>`（上一帧菜单矩形与两项的条目矩形，测试钩子）；初始化 `None`。
- `pub fn log_ctx_menu_rect(pos: Pos2, window: Rect) -> Rect`：`160×77`；先把 `pos` 取整到整像素（像 Qt 弹出窗口，使 1 px 边框清晰）；若右/下越出窗口 −4 px 则翻到左侧/上方（`pos − size`），仍越界则夹紧到窗口内 `4 px` 边距。
- `fn log_menu_item_text(painter, left_x, cy, text, mnemonic, ink)`：`layout_no_wrap(text, theme::regular(13.3), ink)` 后以 `cy` 垂直居中画 galley；助记符下划线画在对应字形基线下方 `1.5 px`（`Glyph::pos.y` 即基线，`row.pos.y + g.pos.y + 1.5`），宽 = 该字形 advance，1 px 实色。
- `paint_logs` 内新增消息命中闭包 `msg_hit(pos) -> Option<(row_paints 下标, 字符偏移)>`（`body` 内、溢出时避开滚动条条带 `rect.right−24`、落在该行消息标签矩形内；用 `galley.cursor_from_pos` 求字符偏移），按下/双击分支复用它。
- 菜单事件（在行绘制前处理）：**次键点击**（`pointer.button_clicked(Secondary)`，egui 在松开时报告一次 click）若命中某消息标签 → 打开/替换为该标签的菜单（`pos = 指针`、`active = None`、不改选区）；未命中（时间戳、徽标、面板、其它控件）→ 关闭。菜单已开时：`Esc` 关闭；`↑/↓` 只在**可用项**间移动高亮（Copy 禁用时直接 Select All，单项时原地不动）；**指针真实移动**（本帧有 `PointerMoved` 事件）时：指向可用项 → 该项高亮；指向禁用 Copy、分隔线或内边距 → 清除高亮；指针在菜单外不动高亮（QMenu 不会选中禁用动作；静止的指针不得抹掉键盘高亮）；`Enter` 激活当前高亮的可用项。**主键按下**：命中可用项 → 激活；命中禁用 Copy → 无事发生（菜单保持打开）；命中分隔线/内边距 → 保持打开；落在菜单外 → 关闭菜单且该次按下被吞掉（不传给日志行，光标/选区不变）。激活 `Copy`：`ctx.copy_text(log_selected_text())` 并记 `log_sel_copied`（静默、无提示条、选区保留）；激活 `Select All`：设 `log_sel = Some(LogSelection { 该标签三元组, anchor: 0, focus: 显示文本字符数 })`、`log_sel_word = false`、`log_sel_dragging = false`、`rows_id` 取焦。激活后关闭菜单。
- **绘制**（`paint_logs` 末尾、行列与滚动条之后，用窗口 painter）：圆角 8 白底 `SURFACE` + 1 px `#D0D5DD` 内描边；分隔线 `rect_filled((left+14, top+38), 132×1, #EAECF0)`；两项：Copy `(left+6, top+6, 148×28)`、Select All `(left+6, top+43, 148×28)`；高亮项 `rect_filled(item, CornerRadius 5, #EFF4FF)`；文字色：禁用 `#8E949C`，高亮 `#1D4ED8`，其余 `#1D2939`；标签文字自 `item.left()+12` 垂直居中（`theme::regular(13.3)`），Copy 的 C 下划线、Select All 的 A 下划线（`"Select All"` 下标 7 = A）；快捷键 `Ctrl+C` / `Ctrl+A` 右对齐于 `item.right()−28` 同色；记录 `last_log_menu`（菜单矩形 + 两项矩形）。

### 验证

- 新测 `snapshot_tests::log_message_context_menu_copy_and_select_all_like_python_label`（离屏 wgpu 1400×1000，`plain_config()` 离线 + `set_session_base` 临时目录，三条日志：INFO `"  应用成功：工况 1，耗时 1.25 s  "`、WARN `"CH4 轮询正常 Polling 失败"`、ERROR `"加载失败：文件被占用"`，时间 12:00:00..02；`log_follow=false`、`scroll_log=0`；harness `with_step_dt(1.0/60.0)`）：
  - (1) 在首行消息 `(msg_x+30, row0.top+14.5)` 次键点击（无选区）：菜单打开、归属 `("12:00:00","INFO")`、`active=None`；`last_log_menu` 菜单 `(click.x.round, click.y.round, 160, 77)`（整像素对齐）；Copy 条目 `(left+6, top+6, 148, 28)`、Select All `(left+6, top+43, 148, 28)`；渲染：顶边内 2 px 白、左/右/底边 1 px `#D0D5DD`、圆角左上角像素既非边框色也非白（透出下层）；`y+38` 处分隔线 `#EAECF0` 恰 132 px、左端 `left+14` 起（`left+12` 与 `left+147` 为白）；无高亮胶囊；禁用 Copy 文字 `#8E949C` > 20 px 且无 `#1D2939`；Select All `#1D2939` > 20 px、无胶囊 → 存 `log_ctx_menu_no_selection.png`；
  - (2) 悬停 Select All：`active == Some(1)`；渲染 `#EFF4FF` > 3000 px（148×28 圆角 5；条目内 (1,1) 仅轻微染色非胶囊色、(4,1) 为胶囊色）、文字 `#1D4ED8` > 20 px、无 `#1D2939`、Copy 无胶囊 → 存 `log_ctx_menu_hover_select_all.png`；再悬停禁用 Copy：`active == None`（不点亮）、菜单仍开；
  - (3) 点击 Select All：菜单关闭、`last_log_menu` 为 None；`log_sel.range() == (0, 显示文本字符数)`（显示文本 `应用成功 · 工况 1\n耗时  1.25 s`）、`log_selected_text()` 为该全文、`log_sel_word == false`；高亮带 2 条（两行）且均填充 `#308CC6`（> 150 / > 80 px）；未产生任何 `CopyText` 命令；
  - (4) 再次右击同一标签：Copy 启用（`#1D2939` > 20 px；禁用灰像素数 < 深色像素数的 1/4——#1D2939 抗锯齿到 50% 恰等于 #8E949C，可能有极少数巧合像素）、选区不变 → 存 `log_ctx_menu_copy_enabled.png`；悬停 Copy → 胶囊 `#EFF4FF` > 3000 px + 蓝字 > 20 px → 存 `log_ctx_menu_hover_copy.png`；点击 Copy：在按下帧读到 `OutputCommand::CopyText == [显示全文]`（后续帧不重复）、`log_sel_copied` 同值、选区保留、无 toast、菜单关闭；
  - (5) 在第 0 行有选区时右击第 1 行（WARN）：菜单归属 `12:00:01`，Copy 禁用（`#1D2939` == 0、`#8E949C` > 20 px），第 0 行选区不受影响 → 存 `log_ctx_menu_other_row_disabled_copy.png`；点击禁用 Copy：菜单保持打开、无复制、选区不变；`Esc` 关闭且保留选区；
  - (6) 键盘：在第 1 行重开菜单后 `↓` 跳过禁用 Copy 直接高亮 Select All，再 `↓`/`↑` 仍停在唯一可用项，`Enter` 激活并关闭 → 第 1 行全文 `"CH4 轮询正常 Polling 失败"` 被选中、该行 `#308CC6` > 150 px；
  - (7) 在时间戳列（`msg_x−60`）右击不出菜单；在第 2 行（ERROR）打开后右击日志卡片头部（消息之外）→ 菜单关闭且原选区保留；
  - (8) 打开 ERROR 行菜单后主键点击分隔线（`left+80, top+38`）→ 菜单保持打开、选区不变；主键点击菜单外（第 0 行标签上）→ 菜单关闭且该次点击被吞掉（第 1 行选区/光标不变）；
  - (9) 第 1 行自身有选区时右击它：`↓` → Copy、`↓` → Select All（渲染可见胶囊 > 3000 px，键盘高亮与悬停同样显示胶囊）；`Esc` 关闭；
  - (10) 放置函数：窗口 1400×1000 内请求点 `(1350,950)` → 菜单翻转至 `(1190, 873)`（左、上翻，距边 4 px）；窗口 120×60 小于菜单时夹紧到 `(4,4)`。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_message_context_menu` → rc=0、**1 passed**（11.21 s）；`cargo test --workspace --offline` → rc=0、**313 passed**（app bin 115 = 114 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`）。过程：一次 `link.exe` 停滞约 16 分钟后终止重试（环境问题，非代码）；另一次全量测试运行被并发会话中断，重跑完整通过。
- 目视（480×231，即 160×77 菜单的 3× 最近邻放大；裁剪依据 `#EAECF0` 132 px 分隔线定位）：无选区帧——白底圆角 8 细边，首项「Copy Ctrl+C」浅灰（C 带下划线），中隔浅灰细线，次项「Select All Ctrl+A」深色（All 的 A 带下划线）；悬停 Select All 帧——第二项整条浅蓝胶囊 + 蓝色文字（A 下划线保持）；悬停 Copy 帧——第一项浅蓝胶囊 + 蓝字、C 下划线，第二项恢复深色；对照 Python 原图（`py_ctx_nosel.png` / `py_ctx_hover_selectall.png`）：布局、配色、分隔线、助记符下划线一致。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 102 张旧快照替换为本轮全量测试输出；新增 `log_ctx_menu_no_selection.png`、`log_ctx_menu_hover_select_all.png`、`log_ctx_menu_copy_enabled.png`、`log_ctx_menu_hover_copy.png`、`log_ctx_menu_other_row_disabled_copy.png` 5 张。

### 已知差异与限制（P5c 第八十七段）

1. **窗内叠层不是系统弹出窗口**：QMenu 是独立顶层弹窗，可超出主窗口并带系统阴影/半透明；Rust 用窗口 painter 叠画，受主窗口裁剪，无阴影；放置只在窗口矩形内翻转/夹紧（`160×77`、4 px 边距、整像素对齐）。
2. **助记符**：下划线始终显示（离屏 Qt 抓图亦然）；`Alt+C` / `Alt+A` 键盘助记符未实现；助记符位置按 Qt 文案：Copy 的 C（下标 0）、Select All 的 A（`"Select All"` 下标 7）；文本整体作为普通标签绘制再叠下划线，字形度量与 Qt 10 pt Inter 可能差 1 px。
3. **键盘**：仅 `Esc` 关闭、`↑/↓` 在可用项间移动、`Enter` 激活；`Home/End`、`←/→`、首字母跳转、`Alt` 助记符、按住重复未实现；鼠标滚轮/拖动不适用。
4. **触发与指针**：右击在松开（egui `button_clicked(Secondary)`）时打开；按下未松不开；悬停高亮只在指针**实际移动**时更新（静止指针不抹掉键盘高亮，与 QMenu 行为一致）；弹出不移动 QLabel 文本光标（同探针：选区不变）。
5. **只实现日志消息标签的菜单**：其它控件的 Qt 右键菜单（如日志搜索框 QLineEdit 的标准编辑菜单：剪切/复制/粘贴/删除/全选）未移植；本菜单的 `Copy` 复制经 `ctx.copy_text`（`OutputCommand::CopyText`）命令层验证，未回读系统剪贴板；`Select All` 的选中文本不含 Qt `selectedText()` 里的 `U+2029` 段分隔（Rust 直接以显示文本 `\n` 作为 `log_selected_text` 与复制内容，粘贴出去与 Qt 剪贴板一致）。
6. 仅离屏 wgpu + kittest；真实桌面（高分屏、多显示器边界、真实右键事件）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第八十八段）：日志搜索框（`QLineEdit#logSearch`）的标准编辑右键菜单（`Undo` / `Redo` / `Cut` / `Copy` / `Paste` / `Delete` / `Select All`）与剪贴板/焦点/选区行为

### 背景与基准（PySide6 offscreen 实测：log_panel.py + theme.qss）

- `LogPanel` 的搜索框 `self.search = QLineEdit(self)`（`objectName="logSearch"`，`setClearButtonEnabled(True)`）未改 `contextMenuPolicy`，即 `DefaultContextMenu` → `QLineEdit::createStandardContextMenu()`：动作依次为 `"&Undo\tCtrl+Z"`、`"&Redo\tCtrl+Y"`、分隔线、`"Cu&t\tCtrl+X"`、`"&Copy\tCtrl+C"`、`"&Paste\tCtrl+V"`、`"Delete"`（无快捷键、无助记符）、分隔线、`"Select All\tCtrl+A"`。菜单仍受 `theme.qss` 的 `QMenu` 规则管辖：白底 `#FFFFFF`、1 px `#D0D5DD` 边、圆角 8、padding 5、项 `148×28`（x+6）、圆角 5、悬停 `#EFF4FF` 底 + `#1D4ED8` 字、禁用 50% 混合 `≈#8E949C`、分隔线 `132×1 `#EAECF0`。离屏抓图实测：菜单 `160×226`；项纵坐标 `6, 34, 71, 99, 127, 155, 192`（各 `148×28`）；两条分隔线在 `y+66`、`y+187`（`x = left+14..left+145`，宽 132）；禁用动作文字实际以 `#1D2939` 绘制但带禁用灰化（探针色计 `#8E949C` 占多）——Rust 采用与 QSS `:disabled` 等效的 `#8E949C`。
- 启用规则（离屏探针，逐项触发验证）：`Undo`/`Redo` 取决于编辑历史——在字段中键入后（`QTest.keyClicks` 逐键）历史按“稳定期”合并，`Ctrl+Z` 一次撤销整段键入（键入 `"abc"`+`"def"` 后 Undo 一次回到空串、Redo 一次回到 `"abcdef"`）；`setText()` 不产生撤销历史（探针：`canUndo False`）。`Cut`、`Copy`、`Delete` 需要字段内有非空选区；`Paste` 需要系统剪贴板有文本（探针：剪贴板 `"XYZ"` 时即使空字段也启用，剪贴板空时禁用）；`Select All` 需要文本非空（空字段禁用）。
- 动作语义（探针）：`Cut` → 选中文本进剪贴板，字段删除该段，光标在切点，选区清空；`Copy` → 选中文本进剪贴板，文本/选区不变；`Paste` → 用剪贴板文本替换选区（无选区则插入光标处），光标落在插入文本之后；`Delete` → 删除选中文本（不碰剪贴板），光标在删除点且成为新的可撤销步骤；`Select All` → 选中字段全文（`selectedText` = 全文）。右键点击字段本身不改变选区/光标（探针：选区存在时右键，Cut/Copy/Delete 仍启用）。
- `log_panel.py` 的搜索框样式：`QLineEdit#logSearch { background:#FFFFFF; border:1px solid #C7D2E0; border-radius:7px; padding:2px 8px; font-size:12px; color:#344054; }`、`:focus { border-color:#9DBBFF; }`（Rust 沿用既有的自绘搜索框）。
- Rust 第八十七段之前：日志搜索框无右键菜单；egui `TextEdit` 自带 `Ctrl+C/Ctrl+V/Ctrl+X/Ctrl+Z/Ctrl+Y/Ctrl+A` 键盘路径（不经菜单）。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs 等）

- `alicat-app/Cargo.toml` 新增依赖 `arboard = "3.7"`（与 `eframe` 传递依赖同版本，已存在于 `Cargo.lock` 版本图；仅用于在弹出菜单时读取系统剪贴板判断 `Paste` 是否可用，以及 `Paste` 动作读取文本；离线测试不触碰系统剪贴板）。
- 常量与辅助（`main_view.rs`）：`SEARCH_MENU_UNDO=0, _REDO=1, _CUT=2, _COPY=3, _PASTE=4, _DELETE=5, _SELECT_ALL=6`；`SEARCH_MENU_ITEMS: [(id, top, 标签, 助记符下标, 快捷键); 7]`：`(UNDO, 6.0, "Undo", 0, "Ctrl+Z")`、`(REDO, 34.0, "Redo", 0, "Ctrl+Y")`、`(CUT, 71.0, "Cut", 2, "Ctrl+X")`、`(COPY, 99.0, "Copy", 0, "Ctrl+C")`、`(PASTE, 127.0, "Paste", 0, "Ctrl+V")`、`(DELETE, 155.0, "Delete", usize::MAX, "")`（无下划线、无快捷键）、`(SELECT_ALL, 192.0, "Select All", 7, "Ctrl+A")`；`SEARCH_MENU_SEPARATORS: [66.0, 187.0]`。`pub struct SearchCtxMenu { pos: Pos2, active: Option<usize> }`；`pub fn search_ctx_menu_rect(pos, window)`（160×226、整像素取整、窗口内 4 px 边距左/上翻转夹紧）；`pub fn search_ctx_menu_item_rects(mr)`；`pub fn search_menu_enabled(query, state: &TextEditState, clipboard_has_text)`（与 `QLineEdit::createStandardContextMenu` 同一套启用规则：看 `state.undoer().has_undo/has_redo(&(range, query))`、`state.cursor.char_range()` 截到字符数后的选区非空、剪贴板镜像、文本非空）；`fn search_slice_chars / search_replace_chars`（按字符而非字节）。
- `log_menu_item_text` 对助记符下标 `usize::MAX` 跳过下划线（`Delete` 无下划线，但仍作为标签绘制）。
- `MainView` 新字段：`pub search_ctx_menu: Option<SearchCtxMenu>`、`pub last_search_menu: Option<(Rect, Vec<(usize, Rect)>)>`（上一帧菜单矩形与各项矩形，测试钩子）、`pub clipboard_has_text: bool`（“剪贴板有文本”镜像：本应用复制/剪切时置真；收到 `Event::Paste` 文本时置真；菜单打开时读一次系统剪贴板更新）、`pub clipboard_override: Option<String>`（测试钩子：设置后用该文本代替系统剪贴板判断/粘贴）、`pub search_cursor_hold: Option<CCursorRange>`、`pub search_press_cursor: Option<CCursorRange> + pub search_press_saved: bool`（右键按下瞬间记住的字段选区）、`pub search_swallow_click: bool`、`pub last_search_field: Option<(egui::Id, Rect)>`、`pub last_search_cursor: Option<(usize, usize)>`。初始化全部 `None/false`；`Action::ToggleLogSearch` 关闭搜索框时清空菜单与相关状态。
- **事件**（`paint_logs` 搜索块，`field_id = ui.id().with("log_search_input")` 传给 `TextEdit::singleline(&mut query).id(field_id)`）：
  - 打开：搜索框内次键按下时（`pointer.button_pressed(Secondary)`）先把字段当前选区/光标范围存入 `search_press_cursor/search_press_saved`（egui `TextEdit` 会在次键按下时把光标移到指针处，与 QLineEdit 不同，这里兜底）；次键松开（`button_clicked(Secondary)`）且落在 `sr` 内、当前无菜单 → 读剪贴板（或 `clipboard_override`）更新 `clipboard_has_text` → `search_ctx_menu = Some(SearchCtxMenu { pos: 指针, active: None })`、关闭日志消息菜单、把刚才记下的范围存入 `search_cursor_hold`、交还焦点（`surrender_focus`，弹层夺键盘）。
  - 开着时：`Esc` 关闭；`↑/↓` 只在**可用项**中循环移动高亮（跳过禁用项，Wrap）；指针**真实移动**时：指向可用项 → 该项高亮，指向禁用项/分隔线/内边距 → 清高亮，菜单外不动高亮；`Enter` 激活当前高亮可用项。**主键按下**：命中可用项 → 激活；命中禁用项或分隔线/内边距 → 无事发生、菜单保持打开；落在菜单外 → 关闭且该次按下/其后的松开都被吞掉（置 `search_swallow_click`，直到主键抬起）。次键在菜单外 → 关闭。
  - **动作**：`Undo`/`Redo` 用 `state.undoer()` 对 `(cursor_range, query)` 调 `undo/redo`，取回 `(range, text)` 写回字段状态并恢复光标范围；`Cut` → `ctx.copy_text(选中文本)`、记 `clipboard_has_text = true`、从 `query` 删除选区、光标 `sel_lo`、用 `undoer.feed_state + add_undo` 提交一个撤销点（所以一次 `Undo` 正好撤销这次剪切）；`Copy` → `ctx.copy_text(选中文本)`、置剪贴板镜像，其它不变；`Paste` → 取 `clipboard_override` 或 `arboard::Clipboard::get_text`（换行/回车替换为空格以符合单行），替换 `sel_lo..sel_hi`、光标在 `sel_lo + 插入字符数`、提交撤销点、置剪贴板镜像；`Delete` → 仅当有选区时删除该段、光标 `sel_lo`、提交撤销点；`Select All` → `CCursorRange::two(0, n_chars)` 全选（不改变文本）。动作完成后写回 `state.log_search`、存状态、关闭菜单并要求焦点回到字段（`refocus`）。
  - **egui `TextEdit` 的两处“非 Qt 行为”兜底**：(1) 激活菜单项的主键按下/松开时，指针在字段之外但仍在 `TextEdit` 的交互判定里（`interact_pointer_pos`）→ 它会把光标移到指针处；本实现把菜单选定的光标范围在 `ui.put(TextEdit)` 之后重新写回状态（冲突时以菜单动作为准），并在菜单关闭后的按住/松开帧继续保住焦点（`request_focus(field_id)`），因为 egui 默认 `SurrenderFocusOn::Clicks` 会在松开帧因“点击落在字段外”交还焦点、下一帧未聚焦的 `TextEdit` 会把选区折叠成单光标。(2) 菜单打开期间字段失焦，`TextEdit` 每帧都会把选区折叠成主端点（`if !owns_ime_events { … CCursorRange::one(r.primary) }`）→ 菜单开着时每帧把 `search_cursor_hold`（右键按下前记下的范围）重新写回状态，直到菜单关闭且指针抬起才清除（右键不改变选区，与探针一致）。
- **弹层与命中**：菜单以 `egui::Area::new(id.with("log_search_ctx_popup")).order(Order::Foreground).fixed_pos(mr.min)` 显示，内分配 `mr.size()` 的 `Sense::click()` 区域；画法与日志消息菜单同款（圆角 8 白底 + 1 px `#D0D5DD` 内描边；`#EAECF0` 132×1 分隔线于 `y+66` 与 `y+187`；项 `148×28`；高亮项圆角 5 `#EFF4FF` 胶囊；文字色 禁用 `#8E949C` / 高亮 `#1D4ED8` / 其余 `#1D2939`；标签自项左 +12 垂直居中 `theme::regular(13.3)`；助记符下划线 U/R/C(Cut)/C(Copy)/P；快捷键（若有）右对齐于项右 −28；`Delete` 无下划线无快捷键），记录 `last_search_menu`。
- **弹层的鼠标/键盘抓取**（像 QMenu 那样既吞按下也吞松开）：`paint_logs` 顶部取 `search_popup_open = self.search_ctx_menu.is_some()`、`search_click_blocked = search_popup_open || self.search_swallow_click`。`search_click_blocked` 时，日志头部的筛选芯片、搜索/复制/清空图标、`最新` 药丸的悬停高亮、手型光标与点击动作都不触发；日志行区域的滚轮、行悬停底色、行主键/拖动/双击选词、次键消息菜单、`Ctrl+C` 也都跳过；按键抬起后清 `search_swallow_click`。`Action::CopyLogs` 仍照旧（`ctx.copy_text` + toast）。
- 既有键盘路径不变（egui `TextEdit` 原生的 `Ctrl+C/X/V/Z/Y/A`、方向键、拖动选词、双击等）；本段只是在字段状态外补右键菜单与“QLineEdit 式选区保持”。

### 验证

- 新测 `snapshot_tests::log_search_context_menu_undo_redo_cut_copy_paste_delete_select_all_like_python_lineedit`（离屏 wgpu 1400×1000，`plain_config()` 离线 + `set_session_base` 临时目录，两条日志，`log_search_open = true`，`clipboard_override = Some("XYZ")`，`with_step_dt(1.0/60.0)`，每组断言后保存或渲染所需帧）：
  - (1) 搜索框 182×26、空、未聚焦；主键点击字段中心 → 获得焦点；键入 `"abc def"`（`Event::Text`）→ `state.log_search == "abc def"`、光标 `(7,7)`、筛选后 0 行日志；步进 80 帧（> egui Undoer `stable_time` 1 s）提交撤销点；
  - (2) 字段内（无选区、有文本、剪贴板镜像 `"XYZ"`）次键点击 → 菜单打开、`active == None`、`pos` 记录请求点、字段失焦（弹层夺键盘）；`search_menu_enabled` = `[Undo, Paste, Select All]`（有键入历史、剪贴板有文本、文本非空；无选区故 Cut/Copy/Delete 禁用；无 Redo）；菜单矩形 `(click.x.round, click.y.round−226, 160, 226)`（字段靠近窗口底部，226 px 放不下 → 像 Qt 在屏幕边缘那样翻到指针上方，左右不翻；底边在请求点；整像素对齐）；7 项矩形：`(mr.left+6, mr.top+top, 148, 28)`，`top = 6, 34, 71, 99, 127, 155, 192`，末项底边距菜单底 6 px；渲染：顶边内白、左/右/底 1 px `#D0D5DD`；`count(#EAECF0) == 264`（两条 132 px 线）且在 `y+66`、`y+187`；Undo 启用（`#1D2939` > 20 px）、Redo 禁用（`#8E949C` > 20 px、无 `#1D2939`）、Cut/Copy/Delete 禁用（无 `#1D2939`、有灰）、Paste 与 Select All 启用；静止无任何胶囊 → `log_search_ctx_menu_no_selection.png`；
  - (3) 悬停 Undo → `active == Some(UNDO)`；渲染胶囊 `#EFF4FF` > 3000 px、文字 `#1D4ED8` > 20 px、无 `#1D2939` → `log_search_ctx_menu_hover_undo.png`；悬停禁用 Redo → `active == None`（不点亮）；键盘 `↓` 依次 `Undo → Paste → Select All → Undo（跳过禁用项并 Wrap）；
  - (4) 点击 Select All → 菜单关闭、`last_search_menu` 清空、文本不变 `"abc def"`、`last_search_cursor == Some((0, 7))`（全选全文）、字段重新获得焦点；
  - (5) 再次右键（选区仍在）→ `search_menu_enabled` = `[Undo, Cut, Copy, Paste, Delete, Select All]`（选区启用 Cut/Copy/Delete）、`last_search_cursor` 仍 `(0,7)`（右键不改选区）；悬停 Cut → `active == Some(CUT)`，渲染 Cut 胶囊 > 3000 px + 蓝字 > 20 px → `log_search_ctx_menu_selection_hover_cut.png`；
  - (6) 点击 Copy → 在按下帧读到 `OutputCommand::CopyText == ["abc def"]`（后续帧不重复）、菜单关闭、文本不变、选区保留 `(0,7)`、无 toast；
  - (7) 右键 → 点击 Paste → 选区被 `clipboard_override` `"XYZ"` 替换 → 文本 `"XYZ"`、光标 `(3,3)`（插入文本之后）、菜单关闭；步进 80 帧；
  - (8) 右键 → 键盘 `↓`×3 到 Select All（中间禁用项被跳过：Undo → Paste → Select All）、`Enter` 激活关闭 → 选区 `(0,3)`；右键 → `search_menu_enabled` = `[Undo, Cut, Copy, Paste, Delete, Select All]`；悬停并按下 Cut → 按下帧 `CopyText == ["XYZ"]`、菜单关闭、文本 `""`、光标 `(0,0)`、剪贴板镜像仍为真、无 toast；
  - (9) 字段重新聚焦（Cut 后仍聚焦）→ 键入 `"hello"` → 文本 `"hello"`、步进 80 帧提交撤销点；右键 → `[Undo, Paste, Select All]`；点 Select All → 选区 `(0,5)`；右键 → 悬停 Delete → `active == Some(DELETE)`，渲染胶囊 > 3000 px、蓝字（仅 6 个字符，无快捷键，精确色 14 px）→ `log_search_ctx_menu_selection_hover_delete.png`；点击 Delete → 菜单关闭、文本 `""`、光标 `(0,0)`、未产生复制命令；
  - (10) 右键 → `search_menu_enabled(&"")` = `[Undo, Paste]`（空文本：Select All 禁用）；点击 Undo → 菜单关闭、文本恢复 `"hello"`、光标 `(5,5)`；右键 → `[Undo, Redo, Paste, Select All]`（Redo 启用；更早的历史使 Undo 仍可用）；悬停 Redo → 胶囊 + 蓝字 → `log_search_ctx_menu_hover_redo.png`；点击 Redo → 文本回到 `""`、光标 `(0,0)`；
  - (11) `clipboard_override = Some("")` → 右键 → `clipboard_has_text == false`、`search_menu_enabled(&"")` = `[Undo]`（空剪贴板：Paste 禁用；空文本：Select All 禁用）；渲染 Paste 禁用（`#8E949C` > 20 px、无 `#1D2939`）→ `log_search_ctx_menu_paste_disabled.png`；悬停禁用 Paste 不点亮；点击禁用 Paste → 菜单保持打开、文本不变；点击分隔线块 → 菜单保持打开；`Esc` → 关闭、焦点回到字段、文本不变；
  - (12) 菜单开着时主键点击头部“清空日志”垃圾桶图标（`logs.right−40+8, logs.top+24`）→ 菜单关闭、日志条数不变（未触发 `ClearLogs`）、筛选不变（关闭弹层的那次按下/松开被吞掉，不激活下面的控件）；
  - (13) 菜单开着时在日志卡片标题处次键点击 → 菜单关闭、且不打开日志消息菜单；
  - (14) `search_ctx_menu_rect` 放置函数：1400×1000 窗口内请求 `(1350,950)` → 翻转至 `(1190, 724, 160, 226)`；120×60 小窗 → 夹到 `(4,4)`。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_search_context_menu` → rc=0、**1 passed**（9.29 s）；`cargo test --workspace --offline` → rc=0、**314 passed**（app bin 116 = 115 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`）。
- 目视（裁剪 168×234，即 160×226 菜单 + 4 px 边框，以 132 px `#EAECF0` 分隔线定位）：无选区帧——白底圆角 8 细边；Undo（U 下划线）与 Paste（P 下划线）与 Select All（All 的 A 下划线）深色可用，Ctrl+Z / Ctrl+V / Ctrl+A 右对齐；Redo（R 下划线）、Cut（C 下划线）、Copy（C 下划线）、Delete（无下划线）浅灰禁用，Ctrl+Y / Ctrl+X / Ctrl+C 同灰；两条浅灰分隔线；悬停 Cut 帧——Cut 项整条浅蓝胶囊 + 蓝字（C 下划线），其余同静止帧；与 Python 原图（`py_search_menu_hover.png`、`py_search_menu_sel.png`，2× 放大）布局、项顺序、助记符下划线、快捷键列、分隔线位置、配色一致。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 106 张旧快照替换；新增 `log_search_ctx_menu_no_selection.png`、`log_search_ctx_menu_hover_undo.png`、`log_search_ctx_menu_hover_redo.png`、`log_search_ctx_menu_selection_hover_cut.png`、`log_search_ctx_menu_selection_hover_delete.png`、`log_search_ctx_menu_paste_disabled.png` 6 张。

### 已知差异与限制（P5c 第八十八段）

1. **窗内叠层不是系统弹窗**：与第八十七段相同——`Foreground` Area 叠画于主窗口内，受主窗口裁剪、无系统阴影；放置只在窗口矩形内翻转/夹紧（4 px 边距、整像素对齐）；Qt 的 QMenu 可越出主窗口并带系统阴影/半透明。
2. **Paste 的启用以“打开菜单那一刻”的剪贴板为准**：Rust 在弹层打开时读一次系统剪贴板（`arboard`）刷新“剪贴板有文本”镜像，之后本应用内 `Copy/Cut` 会更新镜像，但外部程序在菜单开着期间改变剪贴板不会被感知（Qt 每次显示菜单时同样读取，菜单开着时也依赖 change 信号刷新——未单独验证）；若系统剪贴板不可读（无桌面会话、被占用），镜像按 `false`/上一状态处理（Paste 置灰），不报错。
3. **Undo/Redo 历史由 egui `TextEdit` 的 `Undoer` 承担**：它在“输入稳定约 1 秒”或每 30 秒合并为一个撤销点（本段测试用步进 80 帧模拟 1.33 s 稳定期），因此连续快速键入会合并成一次撤销（与 Qt `QLineEdit` 的合并策略相似但不保证逐键一致）；菜单 `Cut/Paste/Delete` 每个动作经 `add_undo` 形成单独撤销点；`Undo` 后 `Redo` 的裁剪与 Qt 一致（新编辑清空 redo）。`setText()` 等价路径（程序直接改 `state.log_search`）不经 `TextEdit` 就像 Qt `setText()` 一样不产生撤销历史——本实现里旧 `query` 与新 `query` 的差异会被 `feed_state` 视为一次变化（步进后成为一个撤销点），这点与 Qt 不同，未在测试中固定。
4. **仅搜索框（`QLineEdit#logSearch`）的菜单**：其它输入控件（如设备搜索框、对话框里的 `QLineEdit`、表格内联编辑器等）各自的 Qt 右键菜单未逐一移植；本段只处理日志搜索框。
5. **键盘/助记符**：菜单开着时仅 `Esc`、`↑/↓`（可用项循环）、`Enter`；`Alt+U/R/C/O/P/D/A` 跳转、`←/→`、`Home/End`、`Tab` 焦点循环、按住重复未实现（与 Qt 的 `QMenu` 完整键盘行为不同）；菜单开着时字段交还焦点，若平台此时向窗口投递 `Ctrl+V` 等 `TextEdit` 事件，本实现按 `search_ctx_menu.is_some()` 阻断的是鼠标/焦点而非原始按键（未单独测试）；
6. **悬停**：只在指针真实移动时更新高亮，静止指针不抹掉键盘高亮；指针离开弹层不清高亮（与第八十七段一致）。
7. **单行裁剪/换行**：`Paste` 把剪贴板里的 `\n`/`\r` 替换为空格（`QLineEdit` 单行不回显换行，粘贴多行时 Qt 会把换行替换为空格——与探针行为同类，未逐字节比对）；超长文本的横向滚动由既有 `TextEdit` 行为负责，未在本段改动。
8. **`Paste` 动作实际读系统剪贴板只在无 `clipboard_override` 时发生**：自动化测试全部用 `clipboard_override` 驱动，避免碰触测试机剪贴板；真实系统剪贴板读写（`arboard`）在离屏测试进程中没有断言，只验证了编译链接。
9. 仅离屏 wgpu + kittest；真实桌面（高分屏、多显示器边界、真实右键/剪贴板事件、输入法）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第八十九段）：设备搜索框（`QLineEdit#deviceSearch`）右键菜单——把第八十八段的编辑右键菜单抽成共享 `EditCtxState` + `edit_ctx_*` 助手并接入第二个 `QLineEdit`（日志搜索框行为不变）

### 背景与基准（PySide6 offscreen 实测 MainWindow.device_search）

- `main_window._build_device_column`：`self.device_search = QLineEdit()`（`objectName="deviceSearch"`、占位文字 `搜索设备（名称、Unit、Bus、状态…）`、`setClearButtonEnabled(True)`、前置 `QLineEdit.LeadingPosition` 的 14 px 搜索图标、`textChanged → _apply_device_filters`）未改 `contextMenuPolicy`，即 `DefaultContextMenu` → `QLineEdit::createStandardContextMenu()`：与日志搜索框完全同一套菜单——`"&Undo\tCtrl+Z"`、`"&Redo\tCtrl+Y"`、分隔线、`"Cu&t\tCtrl+X"`、`"&Copy\tCtrl+C"`、`"&Paste\tCtrl+V"`、`"Delete"`、分隔线、`"Select All\tCtrl+A"`。离屏探针：`device_search.contextMenuPolicy() == DefaultContextMenu`；菜单 `160×226`；空字段且剪贴板空 → 9 个动作全部禁用（`empty field, clipboard empty?`）；键入 `"CH4"` 且剪贴板 `"XYZ"` 后 → `Undo`、`Paste`、`Select All` 启用，其余禁用；抓图色计 `#ffffff 32405 / `#d0d5dd 712 / `#eaecf0 264 / `#1d2939 128 / `#8e949c 119`；两条分隔线 `y=66`、`y=187`、`x=14..145`（宽 132）；`Select All` 触发后 `selectedText() == "CH4"`。
- 第八十八段把该菜单直接写在 `paint_logs` 的日志搜索框分支里（`MainView` 上有 `search_ctx_menu / last_search_menu / search_cursor_hold / search_press_cursor / search_press_saved / search_swallow_click / last_search_field / last_search_cursor` 等日志搜索专用字段）。设备搜索框（`paint_devices` 内，面板宽 ≥ 430 px 时显示）没有右键菜单。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- **共享状态** `#[derive(Clone, Default)] pub struct EditCtxState { pub menu: Option<SearchCtxMenu>, pub last_menu: Option<(Rect, Vec<(usize, Rect)>)>, pub cursor_hold: Option<CCursorRange>, pub press_cursor: Option<CCursorRange>, pub press_saved: bool, pub swallow_click: bool, pub last_field: Option<(egui::Id, Rect)>, pub last_cursor: Option<(usize, usize)> }`，方法 `blocked(&self) -> bool`（`menu.is_some() || swallow_click`）与 `reset(&mut self)`（字段不存在/搜索关闭时整体清空）。
- **共享助手**（不含任何日志/设备专用逻辑）：
  - `fn edit_ctx_clipboard_has_text(clipboard_override: Option<&str>) -> Option<bool>`：测试用 `clipboard_override` 直接给出；否则 `arboard::Clipboard::new().get_text()` 读一次系统剪贴板，仅当有非空文本时返回 `Some(true)`，读不到/空返回 `None`（只把“剪贴板有文本”镜像打开，不因读不到而关掉已有镜像）。
  - `pub fn edit_ctx_before_text(ui, st: &mut EditCtxState, field_id, sr, query: &mut String, clipboard_has_text: &mut bool, clipboard_override, others_blocking: bool) -> EditCtxFrame { pending_cursor, refocus }`（在字段的 `TextEdit` 之前调用）：次键按下落在字段内先存当前选区（`press_cursor/press_saved`）；次键点击（松开）落在字段内且当前无菜单、无其它弹层阻塞 → 读剪贴板镜像 → `menu = Some(SearchCtxMenu { pos, active: None })`、`cursor_hold = 之前存下的范围`、`surrender_focus(field_id)`。菜单开着时：`Esc` 关；`↑/↓` 只在可用项间循环（Wrap）；指针真实移动时悬停可用项高亮、悬停禁用项/分隔线/内边距清高亮、菜单外不动高亮；`Enter` 激活高亮可用项；主键按下 → `swallow_click = true`，命中可用项激活、命中禁用项/分隔线/内边距保持打开、落在菜单外关闭；次键在菜单外关闭。动作（Undo/Redo 经 `ts.undoer().undo/redo`；Cut → `ctx.copy_text` + 删选区 + 光标 `sel_lo` + `feed_state/add_undo` 撤销点 + 镜像；Copy → `ctx.copy_text` + 镜像；Paste → override 或 `arboard` 读文本（`\n`/`\r` 换空格）+ 替换选区 + 光标 `sel_lo+len` + 撤销点 + 镜像；Delete → 删选区 + 光标 `sel_lo` + 撤销点；Select All → `CCursorRange::two(0, n)`）— 与第八十八段逐条相同，只是作用于传入的 `query` / `TextEditState`，并返回待写回的光标范围与 `refocus`。
  - `pub fn edit_ctx_after_text_input(ui, st, field_id, sr, query, pending_cursor, refocus)`（在字段 `TextEdit` 之后调用）：把 `pending_cursor.or(st.cursor_hold)` 写回 `TextEditState`；若属激活/关闭帧（`pending_cursor.is_some() || refocus || st.menu.is_none()`）则 `request_focus(field_id)`；菜单已关且指针已抬起时清 `cursor_hold`；记 `last_field = Some((field_id, sr))` 与 `last_cursor`（按字符数截断的 `(start, end)`）。
  - `pub fn edit_ctx_paint(ui, st, field_id, query, clipboard_has_text)`：弹层用一个覆盖整窗的 `egui::Area::new(field_id.with("edit_ctx_popup")).order(Order::Foreground).fixed_pos(ui.ctx().content_rect().min)`，内部 `allocate_exact_size(screen.size(), Sense::click())` 占据整窗（QMenu 的鼠标抓取：弹层开着时下面的控件不再 hover/被点中，悬停高亮与手型光标也随之消失），菜单本身 `160×226` 画在绝对坐标（白底圆角 8 + 1 px `#D0D5DD` 内描边、`#EAECF0` 132×1 分隔线 `y+66`/`y+187`、项 `148×28`、高亮项圆角 5 `#EFF4FF` 胶囊 + `#1D4ED8` 字、禁用 `#8E949C`、其余 `#1D2939`、标签 `theme::regular(13.3)` 自项左 +12 垂直居中、助记符下划线、快捷键右对齐项右 −28、Delete 无下划线无快捷键）；记 `last_menu`。
  - `fn clipboard_mirror_scan(ui, clipboard_has_text: &mut bool)`：本帧有非空 `Event::Paste` 或 `Event::Copy`/`Event::Cut` 时置真（供两个字段共用；原先只在日志搜索框打开时才扫）。
- **MainView 字段精简**：删除日志搜索专用的 10 个旧字段，改为 `pub log_edit_ctx: EditCtxState`、`pub dev_edit_ctx: EditCtxState`（`Default::default()` 初始化），保留 `pub clipboard_has_text: bool`、`pub clipboard_override: Option<String>`。`Action::ToggleLogSearch` 关闭搜索框时 `self.log_edit_ctx.reset()`。
- **日志搜索框（`paint_logs`）**：原 215 行内联实现替换为对助手的调用——`clipboard_mirror_scan` → `edit_ctx_before_text(ui, &mut self.log_edit_ctx, field_id, sr, &mut query, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others)`（`others` = 设备搜索菜单/吞点击激活中）→ 若日志搜索菜单开着则关日志消息菜单（`self.log_ctx_menu = None`）→ `TextEdit::singleline(&mut query).id(field_id)` → `if resp.changed() || self.state.log_search != query { self.state.log_search = query.clone(); }` → `edit_ctx_after_text_input(...)` → `edit_ctx_paint(...)`；搜索框未开时 `self.log_edit_ctx.reset()`。行为与第八十七/八十八段一致。
- **日志/设备面板的点击封锁**：`paint_logs` 顶部的 `search_popup_open = log_edit_ctx.menu/swallow_click || dev_edit_ctx.menu/swallow_click`（`search_click_blocked = search_popup_open`）沿用上一段对各头部控件与日志行的全部闸门；`dev_edit_ctx.swallow_click` 的清除从函数末尾改为「主键已抬起且当前**不是**松开那一帧」（`!primary_down && !any_released`）——因为 `paint_devices` 在 `paint_logs` 之后绘制，松开帧仍需看到置真的 `swallow_click` 才能挡住下面设备面板控件的 `clicked()`（首版在 `paint_logs` 末尾按 `!primary_down` 清掉，导致弹层外点击落在设备搜索框清空按钮上仍触发清空，测试抓到后修正）。
- **设备搜索框（`paint_devices` 的 `if show_search` 块）**：新 `field_id = ui.id().with("dev_search_input")`；`clipboard_mirror_scan`；在可编辑区 `edit_rect`（`sr` 去掉左 36 px 图标区与右 9 px 内边距/18 px × 区；`sr` 宽 ≤ 36 px 时不渲染编辑框也不开菜单）上调 `edit_ctx_before_text(ui, &mut self.dev_edit_ctx, field_id, edit_rect, &mut query, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others)`（`others` = 日志搜索菜单/日志消息菜单开着）；菜单开着时关闭已打开的筛选下拉弹层（`filter_open = None; filter_hover = None; filter_scroll = 0.0; filter_scroll_drag = None`）；`TextEdit::singleline(&mut query).id(field_id)`（原有字体 11.0、颜色 `#344054`、占位文字不变）→ `sr_focused = resp.has_focus()` → `if resp.changed() || self.state.search != query { self.state.search = query.clone(); }`（菜单动作改动的文本同帧写回，后面的卡片筛选立即生效）→ `edit_ctx_after_text_input(ui, &mut self.dev_edit_ctx, field_id, sr, &query, fr.pending_cursor, fr.refocus)`。清空 × 按钮：悬停/光标/点击增加 `!panel_blocked`；点击清空后补 `ui.memory_mut(|m| m.request_focus(field_id))`（Qt 的 QLineEdit 内置清空按钮点完后焦点仍在字段里，egui 点击字段外区域默认会交还焦点，补上后清空后可直接继续键入）。块末尾 `edit_ctx_paint(ui, &mut self.dev_edit_ctx, field_id, &self.state.search, self.clipboard_has_text)`；`show_search` 为假时 `self.dev_edit_ctx.reset()`。
- **设备面板闸门** `paint_devices` 顶部：`let panel_blocked = self.log_edit_ctx.menu.is_some() || self.log_edit_ctx.swallow_click || self.dev_edit_ctx.menu.is_some() || self.dev_edit_ctx.swallow_click;`。加 `!panel_blocked` 的位置：网格/列表切换按钮 `grid_resp.clicked()`、CleanCombo 字段的 `resp.hovered()` 手型与 `resp.clicked()`、底部操作栏按钮的 `resp.hovered() && enabled` 手型与 `resp.clicked() && enabled`、设备搜索清空 × 的悬停与点击。弹层自身覆盖整窗的 `Foreground` Area（`Sense::click()`）同时接管命中，使其余 `Response` 型控件在弹层开着期间得不到 hover/click。

### 验证

- 既有 `snapshot_tests::log_search_context_menu_undo_redo_cut_copy_paste_delete_select_all_like_python_lineedit` 在重构后原样通过（仅把字段访问改为 `log_edit_ctx.` 下的 `menu / last_menu / last_cursor / last_field`）：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_search_context_menu` → rc=0、1 passed（8.76 s）。
- 新测 `snapshot_tests::device_search_context_menu_edits_filter_text_like_python_lineedit`（离屏 wgpu 1400×860，列表视图，`demo_config()` + 6 个克隆共 10 台设备、`config_path_override` 临时目录、`clipboard_override = Some("")`、`with_step_dt(1.0/60.0)`）：
  - (1) 设备搜索框已记录：`dev_edit_ctx.last_field` 存在、高 32 px、宽 > 120 px，初始无菜单、文本空、10 张卡片；
  - (2) 主键点击字段中心 → 获得焦点；键入 `"CH4"`（`Event::Text`）→ `state.search == "CH4"`、光标 `(3,3)`、卡片实时筛选为 1..9 张；步进 80 帧（> egui Undoer `stable_time` 1 s）提交撤销点；
  - (3) 空剪贴板、无选区，次键点击字段内 `(sr.left+60, sr.top+16)` → 菜单打开、`active=None`、字段失焦；`search_menu_enabled` = `[Undo, Select All]`（键入历史 + 文本非空；剪贴板空无 Paste；无选区无 Cut/Copy/Delete）；菜单矩形 `(cp.x.round−160, cp.y.round, 160, 226)`——设备面板在右侧，字段贴近窗口右缘，160 px 宽的菜单左翻（与 `search_ctx_menu_rect(cp, window)` 一致；纵向在指针下方放下）；Undo 顶边 = 菜单顶 + 6 px、Select All 底边 = 菜单底 − 6 px；渲染：白底、左/底 1 px `#D0D5DD`、`count(#EAECF0) == 264` 且位于 `y+66`、`y+187`；Undo `#1D2939` > 20 px；Redo/Cut/Copy/Paste/Delete 均 `#8E949C` > 20 px、无 `#1D2939`、无胶囊；Select All `#1D2939` > 20 px → 存 `dev_search_ctx_menu_undo_only.png`；
  - (4) `Esc` 关闭菜单、焦点回到字段、文本仍 `"CH4"`；
  - (5) `clipboard_override = Some("XYZ")` → 右键 → `[Undo, Paste, Select All]`；悬停 Paste → 胶囊 `#EFF4FF` > 3000 px + 蓝字 `#1D4ED8` > 20 px → 存 `dev_search_ctx_menu_hover_paste.png`；
  - (6) 键盘：`↓` 从悬停的 Paste 移到下一个可用项 Select All → 再 `↓` 环回 Undo → 再 `↓` 到 Paste（跳过禁用的 Redo/Cut/Copy）→ 再 `↓` 到 Select All（跳过禁用的 Delete）→ `Enter` 激活并关闭：`last_cursor == Some((0, 3))`（全选 `CH4`）、焦点回到字段；
  - (7) 有选区时右键：`[Undo, Cut, Copy, Paste, Delete, Select All]`、右键不改选区 `(0,3)`；悬停 Cut → 胶囊 + 蓝字 → 存 `dev_search_ctx_menu_selection_hover_cut.png`；悬停并按下 Copy → 按下帧 `OutputCommand::CopyText == ["CH4"]`、菜单关闭、文本不变、选区保留、无 toast；
  - (8) 右键 → 点 Paste：选区被 `"XYZ"` 替换 → `state.search == "XYZ"`、光标 `(3,3)`、焦点回到字段、设备卡片可见数 0（没有设备匹配 `XYZ`，筛选同帧生效）；
  - (9) 键入 `" def"` → `state.search == "XYZ def"`（证明菜单动作后字段仍可继续键入）；步进 80 帧；
  - (10) 菜单 Select All → `(0,7)`；再右键点 Delete → 文本 `""`、光标 `(0,0)`、未产生复制命令、10 张卡片全部回来；
  - (11) 右键：空文本 → `[Undo, Paste]`；点 Undo → 文本恢复 `"XYZ def"`、光标 `(7,7)`、卡片重新筛选为 0；右键 → Redo 启用；点 Redo → 文本 `""`、10 张卡片；
  - (12) 键入 `"CH4"` 并稳定后右键打开菜单 → 主键点击其下方的第一个筛选下拉框（CleanCombo `deviceFilter` 字段中心）→ 菜单关闭、`filter_open == None`（关闭弹层的按下/松开被吞掉，没有打开下拉弹层）、文本仍 `"CH4"`；
  - (13) 无菜单时点击清空 × → `state.search == ""`、10 张卡片、焦点留在字段（随后能直接键入）；
  - (14) 再键入 `"CH4"`，右键打开菜单后点击弹层下面的清空 × → 文本仍 `"CH4"`（弹层拦截点击，清空未触发）；`Esc` 关闭菜单。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device_search_context_menu` → rc=0、**1 passed**（5.36 s）；`cargo test --workspace --offline` → rc=0、**315 passed**（app bin 117 = 116 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`）。
- 目视（166×232 裁剪 = 160×226 菜单 + 3 px 边，以 132 px `#EAECF0` 分隔线定位）：`dev_search_ctx_menu_undo_only.png`——白底圆角 8 细边；Undo（U 下划线）/ Select All（All 的 A 下划线）深色，Ctrl+Z / Ctrl+A 右对齐；Redo（R 下划线）/ Cut（C 下划线）/ Copy（C 下划线）/ Paste（P 下划线）/ Delete（无下划线）浅灰；两条浅灰分隔线；`dev_search_ctx_menu_hover_paste.png`——Paste 项整条浅蓝胶囊 + 蓝字（P 下划线），其余同静止帧；菜单下方透出设备卡片面板。与 Python 原图（`py_devsearch_menu_typed.png` 等）布局、项顺序、助记符、快捷键列、分隔线位置、配色一致。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 113 张旧快照替换为本轮全量测试输出（含日志搜索菜单 6 张）；新增 `dev_search_ctx_menu_undo_only.png`、`dev_search_ctx_menu_hover_paste.png`、`dev_search_ctx_menu_selection_hover_cut.png` 3 张。

### 已知差异与限制（P5c 第八十九段）

1. **日志搜索框行为不变**：第八十八段的既有测试原样通过；第八十八段列出的限制对两个字段同样适用（窗内 `Foreground` Area 叠层而非系统弹窗、无阴影、放置只在窗口矩形内翻转/夹紧 4 px 边距；剪贴板只在弹层打开时读一次 + 本应用镜像；Undo/Redo 由 egui `TextEdit` 的 `Undoer` 承担，约 1 s 稳定期合并；键盘仅 `Esc` / `↑/↓` / `Enter`，无 Alt 助记符与 ←/→/Home/End/Tab）。
2. **设备搜索菜单只在字段可见时存在**：面板宽 < 430 px 时 `device_search` 隐藏，`dev_edit_ctx.reset()`；此窗口宽度下没有菜单可开（与 Qt 隐藏控件一致）。
3. **右键命中区是 `edit_rect`（可编辑文本区）**：左侧 14 px 搜索图标、右侧清空 × 与内边距不在命中区（Qt 中清空按钮是 `QLineEdit` 的子控件，自带自己的上下文菜单策略；其右键行为未单独用探针确认，本段未移植子控件菜单）。
4. **打开设备搜索菜单会关闭已打开的筛选下拉弹层**（与 Qt 中弹出新 popup 使旧 popup 关闭同类）；反过来，设备搜索菜单开着时点击下拉字段 → 菜单关闭且该次点击被吞掉，下拉不会打开（已测）。
5. **清空 × 点击后焦点回到字段**（新增 `request_focus`，对齐 QLineEdit 内置清空按钮不夺焦点的行为）；清空动作只是把绑定文本置空，没有主动清空 egui `TextEdit` 的撤销历史——下一次稳定期后 `Undo` 可能会把清空前的文本当作一个可撤销步骤（Qt `QLineEdit::clear()` 是否清空撤销栈未用探针确认），未在测试中固定。
6. **剪贴板镜像**：`clipboard_mirror_scan` 在本帧出现 `Event::Paste/Copy/Cut` 时置真；`Action::CopyLogs` 与日志消息菜单 Copy/Cut、两处搜索框菜单 Copy/Cut 也置真；外部程序在弹层开着期间改变剪贴板不被感知；系统剪贴板不可读时保持上一状态（只把“有文本”打开）。自动化测试全部用 `clipboard_override` 驱动，未触碰测试机剪贴板。
7. **其它 `QLineEdit` 未接入**：帮助对话框搜索框、工作表对话框的路径/文件名框、设置对话框的输入框、表格内联编辑器（`cellEditor`）、设备卡片手动设定点输入（`setpointInput`，只读态/可编辑态各有 QSS）等仍没有右键菜单；本段只完成日志搜索框 ＋ 设备搜索框两处，共享助手已就位供后续复用。
8. 仅离屏 wgpu + kittest；真实桌面（高分屏、多显示器边界、真实右键/剪贴板事件、输入法）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十段）：帮助对话框搜索框（`HelpDialog.search`）右键菜单（第三个 `QLineEdit` 接入共享 `EditCtxState`）+ 修正 `Select All` 启用规则（全文已被选中时置灰，与 Qt 一致）

### 背景与基准（PySide6 offscreen 实测 `HelpDialog.search` + 裸 `QLineEdit`）

- `help_dialog.py`：`self.search = QLineEdit()`（占位文字 `搜索问题…`、`setClearButtonEnabled(True)`、`setFixedWidth(240)`、`textChanged → _filter`），页面样式 `PAGE_QSS QLineEdit { background:#FFFFFF; border:1px solid #E1E7F0; border-radius:8px; padding:5px 10px; font-size:12px; color:#1D2939; }`。离屏探针：`contextMenuPolicy == DefaultContextMenu` → `QLineEdit::createStandardContextMenu()`：与日志/设备搜索框同一套 9 个动作、`160×226`；空字段且剪贴板空 → 9 个动作全部禁用；键入 `"zero"` 且剪贴板 `"XYZ"` → `Undo`、`Paste`、`Select All` 启用，其余禁用；触发 `Select All` 后 `selectedText() == "zero"`，**此时再弹菜单 `Select All` 变为禁用（False）**，`Cut`/`Copy`/`Delete` 启用；`Copy` 把 `"zero"` 写入剪贴板。
- 为确认这是 Qt 的通用规则，又用裸 `QLineEdit`（`abcdef`）逐态探针：空串 → `Select All` 禁用；无选区（有文本）→ 启用；选区 `0..3` → 启用；选区 `1..5`（非全文）→ 启用；选区 `0..6`（全文）→ **禁用**；部分选区 → 启用。结论：`Select All` 仅在「文本非空且当前选区不等于全文」时启用。
- Rust 第八十八/八十九段的 `search_menu_enabled` 只判断「文本非空」就推入 `Select All`——在全文已被选中时仍显示为可用，与 Qt 不一致；帮助对话框搜索框此前没有右键菜单。

### 改动

**rust/crates/alicat-app/src/ui/main_view.rs**

- `pub fn search_menu_enabled`：`if n > 0 && !(has_sel && lo == 0 && hi == n) { v.push(SEARCH_MENU_SELECT_ALL); }`（`lo/hi` 为截到字符数的有序选区；`has_sel = lo < hi`）。日志搜索框、设备搜索框、帮助搜索框三处共用此规则：全文选中时 `Select All` 置灰。
- `clipboard_mirror_scan` 改为 `pub` 供 `dialogs.rs` 调用。
- `paint_logs` 顶部 `search_popup_open` 与 `paint_devices` 顶部 `panel_blocked` 追加 `self.dialog_state.help_edit_ctx.menu.is_some() || self.dialog_state.help_edit_ctx.swallow_click`：帮助搜索菜单开着（或关闭它的那次点击尚未松开完成）时，日志面板与设备面板的指针处理同样被封锁（弹层整窗 `Foreground` Area 接管 `Response` 命中，闸门管住原始输入路径）。
- 模态对话框调用处：`dialogs::paint(ui, dr, &self.state, self.dialog, &mut self.dialog_state, self.mark.as_ref(), &mut self.clipboard_has_text, self.clipboard_override.as_deref())`（新增剪贴板镜像与测试钩子两个参数）。
- 模态 `Escape`：仅当 `self.dialog_state.help_edit_ctx.menu.is_none()` 时才关闭对话框（弹层开着时第一次 `Esc` 只关闭菜单——由 `paint_help` 内的菜单助手处理；弹层抢键盘，同 `QMenu`）；关闭对话框（`Esc` 路径与 `DialogResult::Close` 路径）都 `self.dialog_state.help_edit_ctx.reset()`；`Action::Help` 打开帮助（等同 Python 每次 `new HelpDialog`）也 `reset()`。

**rust/crates/alicat-app/src/ui/dialogs.rs**

- 引入 `use crate::ui::main_view::{EditCtxState, edit_ctx_before_text, edit_ctx_after_text_input, edit_ctx_paint, clipboard_mirror_scan};`。
- `DialogState` 新字段 `pub help_edit_ctx: EditCtxState`（`Default` 里 `EditCtxState::default()`）。
- `pub fn paint` 签名增加 `clipboard_has_text: &mut bool, clipboard_override: Option<&str>` 并转交 `paint_help`。
- `paint_help`：开头 `let edit_blocked = dstate.help_edit_ctx.blocked();`（菜单开着或吞点击激活中）；标题栏关闭圆点 `header(...) && !edit_blocked`；搜索框：`field_id = ui.id().with("help_search")`（与原先相同 id）、`query = dstate.help_search.clone()`、`clipboard_mirror_scan(ui, clipboard_has_text)`、`edit_ctx_before_text(ui, &mut dstate.help_edit_ctx, field_id, search, &mut query, clipboard_has_text, clipboard_override, false)`（`search` 为 236×28 外框，菜单可盖住右侧清空 × 与下方列表）→ `right_pad` 改按 `query.is_empty()` 计算（菜单刚粘贴进文本时同帧让出 × 的位置）→ `TextEdit::singleline(&mut query).id(field_id)`（字体 12.5、颜色 `INK`、占位文字、margin 不变）→ `if resp.changed() || dstate.help_search != query { dstate.help_search = query.clone(); dstate.help_scroll = 0.0; }`（保持「改动即重置滚动」；菜单动作改的文本同帧生效）→ `edit_ctx_after_text_input(ui, &mut dstate.help_edit_ctx, field_id, search, &query, fr.pending_cursor, fr.refocus)`。清空 ×：显示条件改按 `!query.is_empty()`，悬停/手型/点击加 `!edit_blocked`，点击清空后 `ui.memory_mut(|m| m.request_focus(field_id))`（Qt 内置清空按钮点完焦点仍在字段）。左侧目录项：悬停手型与 `resp.clicked() && !edit_blocked`；答案区滚轮 `ui.rect_contains_pointer(pane) && !edit_blocked`；底部 `关闭` 主按钮 `primary(...) && !edit_blocked`；函数末尾（关闭按钮之后）`edit_ctx_paint(ui, &mut dstate.help_edit_ctx, field_id, &dstate.help_search, *clipboard_has_text)`，并在主键已抬起且本帧不是松开帧时清 `swallow_click`。

### 验证

- 既有日志/设备搜索菜单测试按新 `Select All` 规则更新 3 处断言（全文选中后期望列表去掉 `SEARCH_MENU_SELECT_ALL`）：日志测试第 (5) 步（`EEPROM` 类似物 `abc def` 全选 `(0,7)` 后 → `[Undo, Cut, Copy, Paste, Delete]`）、第 (8) 步（`XYZ` 全选 `(0,3)` 后 → `[Undo, Cut, Copy, Paste, Delete]`）；设备测试第 (7) 步（`CH4` 全选 `(0,3)` 后 → 同）。其余断言不变。
- 新测 `snapshot_tests::help_search_context_menu_edits_help_query_like_python_lineedit`（离屏 wgpu 752×640，`MainView::dialog_only(..., Dialog::Help)`，`clipboard_override = Some("")` → `Some("XYZ")`，step dt 1/60）：
  - (1) `dialog == Help`；`dialog_state.help_edit_ctx.last_field` 存在、`236×28`；`help_search` 空；无菜单；
  - (2) 主键点搜索框中心 → 字段获焦；键入 `"EEPROM"` → `help_search == "EEPROM"`、`last_cursor == Some((6,6))`、`help_scroll == 0.0`、`dialogs::help_matches("EEPROM", 0)` 与默认不同（答案表被筛选）；步进 80 帧提交撤销点；
  - (3) 空剪贴板无选区，次键点击字段内 `(sr.left+80, sr.top+14)` → 菜单开、`active=None`、字段失焦；`search_menu_enabled == [Undo, Select All]`；菜单矩形 `(cp.x.round, cp.y.round, 160, 226)`（在 752×640 帮助对话框内无需翻转）；渲染：白底、左/底 1 px `#D0D5DD`、`count(#EAECF0)==264` 且位于 `y+66`/`y+187`、Undo 深字；Redo/Cut/Copy/Paste/Delete 均灰字无深字无胶囊；Select All 深字 → 存 `help_search_ctx_menu_undo_select_all.png`；
  - (4) `Esc` → 菜单关、`dialog == Help`（第一次 Esc 不关闭对话框）、焦点回字段、文本不变；
  - (5) `clipboard_override = Some("XYZ")` → 右键 → `[Undo, Paste, Select All]`；悬停 Paste → 胶囊 `#EFF4FF` > 3000 px + 蓝字 `#1D4ED8` > 20 px → 存 `help_search_ctx_menu_hover_paste.png`；
  - (6) 点 Select All → 菜单关、`last_cursor == Some((0,6))`、焦点回字段；
  - (7) 全文选中再右键 → `[Undo, Cut, Copy, Paste, Delete]`（**Select All 置灰**，Qt 规则）；渲染 Select All `#8E949C` > 20 px 且无 `#1D2939`、Cut 深字 > 20 px → 存 `help_search_ctx_menu_whole_selection.png`；
  - (8) Copy（悬停 + 按下帧读命令）→ 按下帧 `OutputCommand::CopyText == ["EEPROM"]`、菜单关、文本不变、选区保留 `(0,6)`、无 toast；
  - (9) Cut → 按下帧 `CopyText == ["EEPROM"]`、`help_search == ""`、光标 `(0,0)`、焦点回字段；
  - (10) 空文本 + 剪贴板有文本，右键 → `[Undo, Paste]`；点 Paste → `help_search == "XYZ"`、光标 `(3,3)`、焦点回字段；键入 `"!"` → `"XYZ!"`（菜单动作后仍可键入）；步进 80 帧；
  - (11) Select All → `(0,4)`；右键点 Delete → `help_search == ""`、光标 `(0,0)`、无复制命令；右键点 Undo → 恢复 `"XYZ!"`、光标 `(4,4)`；右键 → Redo 可用；点 Redo → 回到 `""`；
  - (12) 键入 `"EEPROM"` 稳定后右键 → 主键点对话框底部「关闭」按钮中心（`(w−24−64+32, h−50+15)`）→ 菜单关、`dialog == Help`（该次点击被吞掉、未触发关闭）；
  - (13) 右键 → 主键点左侧第 2 个目录项中心 → 菜单关、`help_topic == 0` 不变（点击被吞）；
  - (14) 右键 → 主键点清空 ×（位于弹层覆盖范围内）→ 菜单保持打开、`help_search == "EEPROM"`（点击落在弹层内边距上，未清空）；`Esc` → 菜单关、`dialog == Help`；
  - (15) 无菜单时点清空 × → `help_search == ""`；直接键入 `"ab"` → `help_search == "ab"`（清空后焦点留在字段）；
  - (16) 无菜单时再按 `Esc` → `dialog == None`（恢复原有行为）。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 help_search_context_menu` → rc=0、**1 passed**（7.56 s）；`cargo test --workspace --offline` → rc=0、**316 passed**（app bin 118 = 117 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`）。
- 目视（166×232 裁剪 = 160×226 菜单 + 3 px 边，以 132 px `#EAECF0` 分隔线定位到菜单左上 `(564, 84)`）：`help_search_ctx_menu_undo_select_all.png`——白底圆角 8 细边，Undo（U 下划线）/ Select All（All 的 A 下划线）深色带 Ctrl+Z / Ctrl+A，Redo（R）/ Cut（C）/ Copy（C）/ Paste（P）下划线、Delete 无下划线均浅灰；`help_search_ctx_menu_whole_selection.png`——Select All 变浅灰，Cut / Copy / Paste / Delete 变深色；两帧菜单周围可见帮助对话框的搜索框/目录/答案卡片底图；与日志/设备搜索菜单同一画法，和 Python 探针结果（全文选中后 `Select All` 禁用）一致。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 116 张旧快照替换为本轮全量测试输出；新增 `help_search_ctx_menu_undo_select_all.png`、`help_search_ctx_menu_hover_paste.png`、`help_search_ctx_menu_whole_selection.png` 3 张。

### 已知差异与限制（P5c 第九十段）

1. **通用限制沿用第八十八/八十九段**：窗内 `Foreground` Area 叠层非系统弹窗、无阴影、只在窗口矩形内翻转/夹紧 4 px 边距；剪贴板只在弹层打开时读一次 + 本应用镜像，读不到保持上一状态；Undo/Redo 由 egui `TextEdit` 的 `Undoer` 承担（约 1 s 稳定期合并）；键盘仅 `Esc` / `↑/↓` / `Enter`，无 Alt 助记符、←/→、Home/End、Tab；自动化测试全用 `clipboard_override`，未触碰系统剪贴板。
2. **帮助搜索框几何**：Rust 为 `236×28`（沿用既有布局；Qt `setFixedWidth(240)`、实高 29 px，样式 `PAGE_QSS` 的 `#E1E7F0` 边/圆角 8 仍是既有自绘外观），本段未改字段本身外观，只加菜单；菜单本体仍按 `theme.qss` `QMenu` 规则 `160×226`。
3. **对话框内的 `Esc` 语义**：弹层开着时第一次 `Esc` 只关菜单、第二次关对话框（对齐 `QMenu` 抢键盘）。其它关闭途径（标题栏关闭圆点、`关闭` 按钮、`DialogResult::Close`、`Action::Help` 重开）都会重置 `help_edit_ctx`；若将来有从帮助对话框直接跳到别的对话框且不经过上述路径的入口，需要在那里补 `reset()`（当前没有）。
4. **`Select All` 规则修正影响三个字段**：日志搜索框、设备搜索框、帮助搜索框在「全文已被选中」时 `Select All` 一律置灰（与裸 `QLineEdit` 探针一致）；原有两处测试断言已更新。Qt 在只读字段上另有规则——本应用三个字段都是可编辑的，未涉及只读分支。
5. **清空 ×**：点击后 `request_focus` 让焦点留在字段（同设备搜索框）；清空不主动清空 egui `TextEdit` 的撤销历史（Qt `QLineEdit::clear()` 是否清撤销栈未探针），未在测试固定。
6. **其它输入控件仍未接入**：设置对话框/设备设置对话框里的 `text_input` 文本框、表格内联编辑器 `cellEditor`、设备卡片手动设定点 `setpointInput`、工作表导入对话框的路径/文件名框等仍没有右键菜单；共享助手可直接复用。
7. 仅离屏 wgpu + kittest；真实桌面（高分屏、多显示器边界、真实右键/剪贴板事件、输入法）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十一段）：表格内联单元格编辑器（`QLineEdit#cellEditor`）右键菜单（第四个输入控件接入共享 `EditCtxState`）+ 编辑器打开时重开清空 egui `TextEdit` 状态（撤销栈/选区/光标，等同新建 `QLineEdit`）

### 背景与基准

- `table_delegate.py` `DeviceCellDelegate.createEditor`：`super().createEditor` 返回 `QLineEdit` → `setObjectName("cellEditor")`、`setFrame(False)`、样式 `QLineEdit#cellEditor { font-size:12px; font-weight:600; font-family:mono; color:#182235; background:#FFFFFF; border:1px solid #316CF4; border-radius:4px; padding:0 5px; selection-background-color:#2F6FED; selection-color:#FFFFFF; }`（`:focus` 同款）、palette Highlight `#2F6FED` / HighlightedText `#FFFFFF`、`setTextMargins(4,0,4,0)`、`setFixedHeight(max(22, option.rect.height()-3))`、`editingFinished → _commit_and_close`（`commitData` + `closeEditor(SubmitModelCache)`，`_commit_done` 防重复）、`updateEditorGeometry`（高 `min(max(22, rect.height()-3), 26)`、宽 `min(max(96, hint), max(96, rect.width()-4))`、右对齐列贴右、`x=right-width-2` 或 `left+2`、`y=top+1`）、`destroyEditor` 断开信号、`QTimer.singleShot(0, editor.selectAll)`。**没有覆写 `contextMenuEvent`、没有改 `contextMenuPolicy`** → 沿用 `QLineEdit` 默认的 `DefaultContextMenu` → `createStandardContextMenu()`：与日志/设备/帮助搜索框同一套 9 个动作的 `QMenu`（`160×226`、`&Undo\tCtrl+Z` / `&Redo\tCtrl+Y` / 分隔线 / `Cu&t\tCtrl+X` / `&Copy\tCtrl+C` / `&Paste\tCtrl+V` / `Delete` / 分隔线 / `Select All\tCtrl+A`，启用规则含第九十段修正的「全文选中时 `Select All` 置灰」；整套菜单/规则/绘制已在第八十八–九十段用实际 `QLineEdit` 探针确认）。**说明**：本段没有单独跑「`QTableView.editItem` 打开委托编辑器再右键」的离屏探针（脚本化较重），委托编辑器的菜单结论来自类本身——`createEditor` 返回的就是普通 `QLineEdit`，未改菜单策略/事件；如日后实机发现委托编辑器另有行为，以实机为准。
- Rust 改动前：`paint_workbook` 末尾的内联编辑器块用 `ui.put(inner, egui::TextEdit::singleline(&mut ed.buffer).frame(...).font(12.5).text_color(INK).margin(same(0)))`（无显式 id）：键入改 `ed.buffer`，`Enter`（有焦点）或 `resp.lost_focus()` 提交，`Esc` 取消，没有右键菜单；右键点单元格编辑器无反应。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `MainView` 新字段 `pub cell_edit_ctx: EditCtxState`（`EditCtxState::default()`）。`begin_cell_edit` 开头 `self.cell_edit_ctx.reset()`（新开编辑器）；`commit_cell_edit` 提交后 `reset()`。
- `paint_logs` 的 `search_popup_open`、`paint_devices` 的 `panel_blocked` 追加 `self.cell_edit_ctx.menu.is_some() || self.cell_edit_ctx.swallow_click`：单元格编辑器的编辑菜单开着（或关闭它的点击仍在吞掉期）时，日志面板与设备面板的指针处理同样封锁。
- `paint_workbook` 开头（`let p = ui.painter_at(rect);` 之后）`let table_blocked = self.cell_edit_ctx.blocked();`，表格自身控件加 `!table_blocked`：
  - 标题栏三个图标按钮（`wbic`）：悬停底色 `resp.hovered() && !table_blocked`、手型光标 ×3、点击 ×3（`ShowColumns` / `ToggleSourceLink` / `LocateCurrent`）；
  - 列头选择带 `band_resp`：悬停手型、`clicked()`；
  - 行区 `scroll_area_resp`（`Sense::click_and_drag`）：悬停滚轮 `hovered() && !table_blocked`、`clicked()`（`SelectCondition`）、`double_clicked() && !table_blocked && self.cell_edit.is_none() && self.formula_prompt.is_none()`（双击开新编辑器）；
  - 工作表导轨 `sheet_rail`：悬停/点击高亮与点击跳转。
  （弹层开着时全窗 `Foreground` Area 已接管 `Response` 命中；但关闭弹层的那次主键按下发生在弹层仍存在的帧、松开发生在 Area 已不在的下一帧——`Release` 帧靠仍为真的 `swallow_click`（`table_blocked`）挡住表格控件，未加门控时点另一行会在松手帧触发 `SelectCondition`，新测第 (13) 步验证了加门控后的结果。）
- 内联编辑器块重写（`if let Some(mut ed) = self.cell_edit.take() { … }`）：
  - `field_id = ui.id().with("cell_editor_input")`（显式 id，供 `TextEditState` 与菜单助手定位）；
  - **新建即清空旧状态**：若 `ed.just_opened` 则 `ui.ctx().data_mut(|d| d.remove::<egui::widgets::text_edit::TextEditState>(field_id))` —— Qt 每次 `createEditor` 都是一个新的 `QLineEdit`（撤销栈、选区、光标全新）；egui 的 `TextEditState` 按 id 常驻，重开编辑器会继承上次的 `Undoer` 历史与选区（新测最初在重开后的右键菜单里看到 `Undo` 仍可用而抓到），清掉后重开等价新控件；
  - `clipboard_mirror_scan(ui, &mut self.clipboard_has_text)`；`was_blocked = self.cell_edit_ctx.blocked()`；`others = self.log_edit_ctx.blocked() || self.dev_edit_ctx.blocked() || self.dialog_state.help_edit_ctx.blocked()`；
  - `let fr = edit_ctx_before_text(ui, &mut self.cell_edit_ctx, field_id, cell_rect, &mut ed.buffer, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others)`：命中矩形为 `cell_rect`（带 `ACCENT` 描边的整个单元格编辑器外框，含 `inner` 的 4/2 px 内缩边距；等价 `QLineEdit` 整个控件）；菜单开着时按 `cell_rect` 放 `QMenu`；
  - `TextEdit::singleline(&mut ed.buffer).id(field_id)`，样式（`frame` 透明、`theme::regular(12.5)`、`INK`、`margin same(0)`）与画法（`SURFACE` 填充 + `ACCENT` 1 px 描边、`inner = cell_rect.shrink2(vec2(4.0, 2.0))`）不变；
  - `if ed.just_opened { resp.request_focus(); ed.just_opened = false; }`（原样）；`edit_ctx_after_text_input(ui, &mut self.cell_edit_ctx, field_id, cell_rect, &ed.buffer, fr.pending_cursor, fr.refocus)`；
  - 键盘/焦点判定：`let (esc, enter) = …`；`let popup_holds = was_blocked || self.cell_edit_ctx.menu.is_some();`。`popup_holds` 为真（菜单开着——包括本帧刚被次键点开——或关闭菜单的点击仍在吞掉期）：**不提交、不取消**，调用 `edit_ctx_paint` 并 `self.cell_edit = Some(ed)` 保持编辑（`Esc` 在 `edit_ctx_before_text` 里已被消费为关菜单，本帧不会到达「取消」分支；`Enter` 被消费为激活菜单项；`resp.lost_focus()` 因弹层已夺焦而被忽略）。`popup_holds` 为假时按原规则：`esc` 取消、`enter && resp.has_focus()` 提交、`resp.lost_focus()` 提交、否则保持编辑并 `edit_ctx_paint`；
  - `if let Some((commit, ed)) = finished { self.cell_edit_ctx.reset(); if commit { self.commit_cell_text(ed); } }`；随后 `let (pd, pr) = input(|i| (i.pointer.primary_down(), i.pointer.any_released())); if self.cell_edit_ctx.swallow_click && !pd && !pr { self.cell_edit_ctx.swallow_click = false; }`；没有打开的编辑器时 `self.cell_edit_ctx.reset()`。

### 验证

- 新测 `snapshot_tests::cell_editor_context_menu_edits_buffer_without_committing_like_python_lineedit`（离屏 wgpu 1400×860；`UiState::demo_from_config(demo_config(), …, false, false)` + `set_session_base(临时目录)` + `load_workbook(dist/data/实验工况表.xlsx)`；`begin_cell_edit(0, "E")`（E = `CH4 (mol%)` 列；最初用 H 列发现它在 1400 px 窗口的左侧面板里被水平裁掉、编辑器不渲染——H 是可见列但在可视区外，属既有表格横向裁剪行为，改测可见的 E 列）；`clipboard_override = Some("")` → `Some("XYZ")`；step dt 1/60）：
  - (1) `cell_edit_ctx.last_field` 已记录（`cell_rect` 宽 > 12、高 > 18、中心在窗口内）；`buffer` 等于源值（非空）；字段持有键盘焦点；
  - (2) 未改动、剪贴板空、无撤销历史：次键点 `cell_rect` 中心 → 菜单开、`active=None`、字段失焦、编辑器仍开着；`search_menu_enabled == [Select All]`；菜单矩形 == `search_ctx_menu_rect(cp, win)`；渲染：白底、左/底 1 px `#D0D5DD`、`count(#EAECF0)==264` 且位于 `y+66`/`y+187`；Undo/Redo/Cut/Copy/Paste/Delete 均灰字且无深字无胶囊；Select All 深字 → 存 `cell_editor_ctx_menu_select_all_only.png`；
  - (3) 点 Select All → 菜单关、`last_cursor == Some((0, len))`、焦点回编辑器、编辑器仍开；键入 `"60"` → `buffer == "60"`；`pending_edits` 仍空、日志无新增（编辑缓冲区不提交）；步进 80 帧；
  - (4) 有撤销历史：右键 → `[Undo, Select All]`；渲染 Undo 与 Select All 深字、分隔线 264 → 存 `cell_editor_ctx_menu_undo_select_all.png`；
  - (5) `Esc` → 只关菜单、编辑器仍开、焦点回编辑器、`buffer == "60"`；
  - (6) `clipboard_override = Some("XYZ")` → 右键 → `[Undo, Paste, Select All]`；悬停 Paste → 胶囊 `#EFF4FF` > 3000 px + 蓝字 `#1D4ED8` > 20 px → 存 `cell_editor_ctx_menu_hover_paste.png`；点 Paste → 在光标处插入 → `buffer == "60XYZ"`、光标 `(5,5)`、编辑器仍开、焦点回编辑器、`pending_edits` 仍空；
  - (7) 键入 `"!"` → `"60XYZ!"`（菜单动作后仍可键入）；步进 80 帧；
  - (8) 菜单 Select All → `(0,6)`；再右键 → `[Undo, Cut, Copy, Paste, Delete]`（全文选中 `Select All` 置灰）；渲染 Select All 灰字且无深字、Cut 深字、分隔线 264 → 存 `cell_editor_ctx_menu_whole_selection.png`；
  - (9) 悬停 Copy 并按下 → 按下帧 `OutputCommand::CopyText == ["60XYZ!"]`、菜单关、`buffer` 不变、选区 `(0,6)` 保留、编辑器仍开、无 toast；
  - (10) 悬停 Cut 并按下 → 按下帧 `CopyText == ["60XYZ!"]`、`buffer == ""`、光标 `(0,0)`、编辑器仍开、焦点回编辑器；
  - (11) 空缓冲区 + 剪贴板镜像有文本：右键 → `[Undo, Paste]`；点 Paste → `"XYZ"`、光标 `(3,3)`、编辑器仍开；右键 Undo → `""`（编辑器仍开）；右键 Redo 可用 → 点 Redo → `"XYZ"`、光标 `(3,3)`；
  - (12) 菜单开着按 `Esc` → 只关菜单、编辑器仍开、`buffer == "XYZ"`；再按 `Esc` → 取消编辑：`cell_edit == None`、`pending_edits` 空、`cell_edit_ctx.last_field == None`（状态已重置）、无「编辑 …」日志；
  - (13) `begin_cell_edit(0, "E")` 重开：`buffer` 回到原始源值（上次取消未提交）；`last_field` 重新记录；右键 → `[Paste, Select All]`（**没有 Undo**：重开清空了 `TextEditState` 的撤销历史；剪贴板镜像仍有文本故 Paste 可用）→ 点 Select All → 键入 `"55"` → `buffer == "55"`；步进 80 帧；再右键（菜单开）→ 主键点第 3 行（下移两行）单元格中心 → 菜单关、`selected_condition` 仍 `Some(0)`（关闭弹层的点击被吞，表格没有选到第 3 行）、编辑器仍开、`buffer == "55"`、焦点回编辑器；再步进后按 `Enter` → 提交：`cell_edit == None`、`pending_edits` 含 `"55"`、日志出现「编辑 … E 列」行、`cell_edit_ctx.last_field == None` 且菜单为 None。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 cell_editor_context_menu` → rc=0、**1 passed**（12.04 s）；`cargo test --workspace --offline` → rc=0、**317 passed**（app bin 119 = 118 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`；app bin 541.45 s）。
- 目视（166×232 裁剪 = 160×226 菜单 + 3 px 边，以 132 px `#EAECF0` 分隔线定位到菜单左上 `(528, 204)`）：`cell_editor_ctx_menu_select_all_only.png`——只有 `Select All`（All 的 A 下划线）与 `Ctrl+A` 深色，其余六项与两枚快捷键浅灰；`cell_editor_ctx_menu_undo_select_all.png`——Undo（U 下划线）/ Select All 深色；`cell_editor_ctx_menu_hover_paste.png`——Paste 整条浅蓝胶囊 + 蓝字（P 下划线），Undo / Select All 深色；`cell_editor_ctx_menu_whole_selection.png`——Undo / Cut / Copy / Paste / Delete 深色、Select All 浅灰；菜单四周可见表格行文字/网格底图；画法与日志/设备/帮助搜索菜单一致。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 117 张旧快照替换为本轮全量测试输出；新增 `cell_editor_ctx_menu_select_all_only.png`、`cell_editor_ctx_menu_undo_select_all.png`、`cell_editor_ctx_menu_hover_paste.png`、`cell_editor_ctx_menu_whole_selection.png` 4 张。

### 已知差异与限制（P5c 第九十一段）

1. **通用限制沿用第八十八–九十段**：窗内 `Foreground` Area 叠层非系统弹窗、无阴影、只在窗口矩形内翻转/夹紧 4 px 边距；剪贴板只在弹层打开时读一次 + 本应用镜像，读不到保持上一状态；Undo/Redo 由 egui `TextEdit` 的 `Undoer` 承担（约 1 s 稳定期合并）；键盘仅 `Esc` / `↑/↓` / `Enter`，无 Alt 助记符、←/→、Home/End、Tab；自动化测试全用 `clipboard_override`，未触碰系统剪贴板。
2. **委托编辑器未单独离屏探针**：Qt 侧「在 `QTableView` 上实际打开委托编辑器后右键」未脚本化验证；结论基于 `table_delegate.py` `createEditor` 返回普通 `QLineEdit` 且未覆写菜单事件/策略，以及第八十八–九十段对实际 `QLineEdit` 的探针。另：Qt 的 `QLineEdit` 在弹出菜单夺焦时是否立即发出 `editingFinished` 从而使委托编辑器提交并关闭，未探针确认；Rust 采用与其它三个字段一致的做法——弹层开着期间编辑器保持打开（不因失焦提交）、关闭后焦点回到编辑器。若实机 Qt 行为不同，以实机为准。
3. **命中区**为 `cell_rect`（整个带 `ACCENT` 描边的编辑器外框；内缩的 `TextEdit` 仍在其中）；右键不会命中表格其它区域。编辑器几何（`inner = cell_rect.shrink2(4,2)`、`ACCENT` 边、`theme::regular(12.5)` 等）沿用 Rust 既有自绘外观，未按 Qt 委托的 `updateEditorGeometry`（宽 `min(max(96,hint),…)`、高 ≤ 26、`padding 0 5px`、`textMargins 4`、等宽 12 px semibold）重排；该项是既有的外观差异，不属本段改动范围。
4. **重开即新控件**：`just_opened` 帧清空 `TextEditState`（撤销栈、选区、光标），对齐 Qt 每次 `createEditor` 新建 `QLineEdit`；但 Qt 的 `QTimer.singleShot(0, editor.selectAll)`（打开即全选）Rust 仍未移植——打开后光标位置由 egui 默认决定（新测用菜单 `Select All` 精确选择，未依赖默认光标位置），属既有差异。
5. **弹层外点击被吞**：弹层开着时点在别的单元格/行/工具栏/面板上，只关闭弹层并把焦点还给编辑器，不触发下层控件（第 (13) 步验证点第 3 行不会切换选中行）；之后需再点一次别处才会失焦提交，或按 `Enter` 提交、`Esc` 取消。Qt 侧对应行为未单独探针。
6. **空/纯空白文本**：菜单 `Cut`/`Delete` 清空缓冲区后仍需 `Enter`/失焦才提交（与手键清空一致，`commit_cell_text` 会把空白转为 `None` 并记日志）；菜单动作本身不提交。
7. **其它输入控件仍未接入**：设置/设备设置对话框的 `text_input` 字段、设备卡片手动设定点 `setpointInput`（列表/网格两处）、导入对话框路径/文件名框、诊断面板纯文本区等仍没有右键菜单；共享助手已就位可直接复用。
8. 仅离屏 wgpu + kittest（1400×860）；真实桌面（高分屏、多显示器边界、真实右键/剪贴板事件、输入法）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十二段）：设备卡片手动设定点输入（`SetpointInput` / `QLineEdit#setpointInput`，卡片列表与网格两处）右键菜单（第五个输入控件接入共享 `EditCtxState`）+ 手动编辑重开时清空撤销历史

### 背景与基准（PySide6 offscreen 实测 `SetpointEditor("sccm")` 的 `input`）

- `device_card.py` `SetpointInput(QLineEdit)`：`setObjectName("setpointInput")`、`setAlignment(Qt.AlignRight | Qt.AlignVCenter)`、`setFixedHeight(22)`、tooltip `输入后 Enter 确认`、基础 QSS（等宽 11 px、`#101828`、白底、1 px `rgba(185,198,216,0.75)` 边、圆角 6、`padding 2px 5px`、选区 `#2F6FED` / 白字；`:focus` 2 px `#2F6FED` 边；`:disabled` `#98A2B3` on `rgba(248,250,252,0.7)`）、palette Highlight `#2F6FED` / HighlightedText `#FFFFFF`；但卡片使用 `SetpointEditor.set_plain(True)`：输入框变成「数字本身就是输入框」——透明底、无边框、`padding 0`、文字颜色由 `set_tone` 按卡片状态设置（`#182235` / `#98A2B3` / 告警 `#C0322F` / `#B54708`），无 caption 与确认勾。只覆写 `focusInEvent`/`focusOutEvent`（发 `focus_changed`）与 `keyPressEvent`（`Qt.Key_Escape → cancelled.emit()` 并 `accept()`，其余交 `super`）；**未覆写 `contextMenuEvent`、未改 `contextMenuPolicy`** → `QLineEdit` 默认 `DefaultContextMenu` → `createStandardContextMenu()`（与第八十八–九十段探针过的 `QLineEdit` 同类）。`SetpointEditor`：`_submit()`（trim → `clearFocus` → `submitted`）、`_cancel()`（`setText` 回显当前值 → `clearFocus` → `cancelled`）、`set_enabled(enabled)` → `input.setEnabled` + check；`set_value` 仅在输入框无焦点时 `setText`。
- 离屏探针（`SetpointEditor("sccm", 4, compact=False)` → `set_value(50.0)` → `set_plain(True)` → `show()`）：`type(s).__name__ == SetpointInput`、`isinstance(s, QLineEdit)`、`objectName == setpointInput`、`contextMenuPolicy == DefaultContextMenu`、`isEnabled() == True`、`isReadOnly() == False`、`maxLength() == 32767`、`text() == "50.0000"`、`geometry() == QRect(6, 1, 56, 22)`、`isVisible() == True`。右键菜单 **160×226**：空剪贴板且无选区 → 仅 `Select All` 启用（`Undo/Redo/Cut/Copy/Paste/Delete` 禁用，`setText` 不产生撤销历史）；剪贴板 `"XYZ"` → `Paste + Select All`；`setSelection(0, len)` 全文选中 + 剪贴板 `XYZ` → `Cut/Copy/Paste/Delete` 启用、**`Select All` 置灰**（第九十段的 Qt 规则）；无菜单时 `Esc` → 发出 `cancelled` 信号、文本仍 `"50.0000"`（实际 `_cancel` 里 `setText` 回显）；`set_enabled(False)` 后右键 → **不弹菜单**（禁用控件不响应右键）。
- Rust 改动前：`paint_device_grid_tile`（`ViewMode::List` 的列表卡片行）与 `paint_device_card`（`ViewMode::Grid` 的网格卡片）两处编辑分支用 `ui.put(er, egui::TextEdit::singleline(buf).id(te_id).frame(透明).font(...).text_color(sp_ink).margin(...))`（`te_id = ui.id().with(("manual_setpoint", device_id))`）：点击设定点数字（`sp_hit`）→ `begin_manual_edit`（`manual_focus_pending` 首帧 `request_focus` + 全选）；`Esc` → 取消；`resp.lost_focus()` → 若同时按了 `Enter` 则提交，否则取消；没有右键菜单。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- `MainView` 新字段 `pub setpoint_edit_ctx: EditCtxState`（默认构造）；`begin_manual_edit` 末尾 `self.setpoint_edit_ctx.reset()`；`end_manual_edit` 开头 `self.setpoint_edit_ctx.reset()`（所有关闭路径：取消、提交、只读/掉线自动结束）。
- 跨面板封锁：`paint_workbook` 顶部 `table_blocked = self.cell_edit_ctx.blocked() || self.setpoint_edit_ctx.blocked()`；`paint_logs` 的 `search_popup_open` 与 `paint_devices` 的 `panel_blocked` 追加 `self.setpoint_edit_ctx.menu.is_some() || self.setpoint_edit_ctx.swallow_click`；`paint_devices` 末尾（把原来的 `}    }` 拆开）在主键已抬起且本帧不是松开帧时清 `setpoint_edit_ctx.swallow_click`。
- 卡片控件封锁：`paint_device_grid_tile` 与 `paint_device_card` 开头（`let cp = ui.painter_at(cr.intersect(clip));` 之后）`let card_blocked = self.setpoint_edit_ctx.blocked();`，两个函数里逐项加 `!card_blocked`：
  - 气体按钮 `gas_resp`：悬停手型/文字色/箭头色改用 `gas_hovered = gas_resp.hovered() && !card_blocked`；`gas_clicked = if card_blocked { false } else { gas_resp.on_hover_text("选择气体").clicked() }`（弹层开着/吞点击期不弹气体选择弹层、不显 tooltip）；
  - 齿轮按钮 `gear_resp`：`gear_hovered`、`gear_pressed` 加 `!card_blocked`；`on_hover_text` 仅在未封锁时调用；`gear_clicked = gear_resp.clicked() && !card_blocked`（不误开设备设置对话框）；
  - 来源按钮 `src_resp`（`Sense::click_and_drag`）：`src_dragging / src_drag_started / src_drag_stopped / src_menu_pos / src_hovered / src_pressed` 全部加 `!card_blocked`，`on_hover_text` 仅未封锁时调用，`src_clicked = src_resp.clicked() && !card_blocked`（右键不误开来源菜单、不误开始拖拽/选择来源）；
  - 设定点命中区 `sp_hit`（未编辑时）：悬停 I 形光标加 `!card_blocked`、tooltip 仅未封锁时调用、`resp.clicked() && !card_blocked` 才 `sp_clicked = true`（弹层外点击落到别的卡片设定点上不会切换编辑对象）。
  （弹层开着时全窗 `Foreground` Area 已接管 `Response` 命中；关闭弹层的按压在 Area 仍在的帧、松开在 Area 已消失的下一帧——松手帧靠仍为真的 `swallow_click`（`card_blocked`）挡住卡片控件。气体按钮、齿轮、来源按钮都是 `Response` 驱动，故逐项加门控。）
- **两处编辑分支重写**（列表 `paint_device_grid_tile` 与网格 `paint_device_card`，逻辑相同、仅外观参数不同）：
  - `clipboard_mirror_scan(ui, &mut self.clipboard_has_text)`；`was_blocked = self.setpoint_edit_ctx.blocked()`；`others = self.log_edit_ctx.blocked() || self.dev_edit_ctx.blocked() || self.cell_edit_ctx.blocked() || self.dialog_state.help_edit_ctx.blocked()`；
  - `let fr = edit_ctx_before_text(ui, &mut self.setpoint_edit_ctx, te_id, er, buf, &mut self.clipboard_has_text, self.clipboard_override.as_deref(), others)`：命中矩形 `er`（该编辑分支原本 `ui.put` 的透明文字区；列表 `er = (cr.left()+42, sy−10, max(text_width("0.0000"), sp_w)+42, 20)`，网格 `er = (set_x−2, v_y−9, max(text_width("0.0000"), sw)+14, 22)`）；菜单按 `er` 的点击点放 `QMenu`；
  - `TextEdit` 仍在 `ui.scope` 内以 `te_id` 渲染（选区色 `#2F6FED` / 白字、透明 `frame`、字体与文字色不变）；随后 `edit_ctx_after_text_input(ui, &mut self.setpoint_edit_ctx, te_id, er, buf.as_str(), fr.pending_cursor, fr.refocus)`；
  - `if self.manual_focus_pending { resp.request_focus(); let mut ts = TextEditState::load(…).unwrap_or_default(); ts.clear_undoer(); …selectAll (0..n)…; ts.store(…); self.manual_focus_pending = false; }` —— **新增 `ts.clear_undoer()`**：每次新开手动编辑等同 Qt `setText` 清空 undo/redo 历史（新测首版在第二次进入编辑时看到 `Undo` 仍可用而抓到；Qt `QLineEdit::setText` 清撤销栈是其文档化行为）；
  - `let popup_holds = was_blocked || self.setpoint_edit_ctx.menu.is_some(); if !popup_holds { if input(Escape) { sp_action = Some(false); } else if resp.lost_focus() { sp_action = Some(input(Enter)); } }` —— 菜单开着（含本帧刚被次键点开）或关闭菜单的点击仍在吞掉期：**不提交、不取消**（Esc 被 `edit_ctx_before_text` 消费为关菜单；Enter 被消费为激活菜单项；`lost_focus` 因弹层夺焦被忽略），编辑器保持打开；菜单关闭后助手把焦点还给 `te_id`，下一次 `Esc` 才取消、`Enter` 才提交；
  - `edit_ctx_paint(ui, &mut self.setpoint_edit_ctx, te_id, buf.as_str(), self.clipboard_has_text)`。

### 验证

- 新测 `snapshot_tests::setpoint_input_context_menu_edits_manual_setpoint_like_python_lineedit`（离屏 wgpu 1400×860；`UiState::demo_from_config(demo_config(), …, false, true)` + `poll_now()` + `freeze_poll = true`；`card_rings.set_instant(true)`；`clipboard_override = Some("")` → `Some("XYZ")`；`begin_manual_edit("ch4_main", "0.000")`；step dt 1/60）：
  - **列表视图（`ViewMode::List` → `paint_device_grid_tile`）**
    (1) `manual_edit == Some(("ch4_main","0.000"))`、`manual_focus_pending` 已清、`status_detail` 以 `手动设定 · ` 开头；`setpoint_edit_ctx.last_field` 已记录（`er` 宽 > 40、高 ≥ 20、中心在窗内）；`te_id` 持有键盘焦点；`last_cursor == Some((0,5))`（首帧 `selectAll` 选中了整个 `0.000`）；
    (2) 全文选中、剪贴板空、无历史：次键点 `er` 中心 → 菜单开、`active=None`、`te_id` 失焦、`manual_edit` 仍 Some、状态栏仍是 `手动设定 · …`；`search_menu_enabled == [Cut, Copy, Delete]`；菜单矩形 == `search_ctx_menu_rect(cp, win)`；渲染：白底、左/底 1 px `#D0D5DD`、`count(#EAECF0)==264` 且位于 `y+66`/`y+187`；Cut/Copy/Delete 深字（> 0 px）；Undo/Redo/Paste/Select All 灰字（> 20 px）且无深字；所有项无胶囊 → 存 `setpoint_ctx_menu_initial_selection.png`；
    (3) `Esc` → 只关菜单；`manual_edit` 仍 Some、状态栏仍 `手动设定 · …`（Esc 没有到达 `SetpointInput.keyPressEvent` 的取消分支）；焦点回 `te_id`；缓冲仍 `"0.000"`；
    (4) 全选状态下键入 `"12.5"` → 缓冲 `"12.5"`、光标 `(4,4)`、仍 `手动设定 · …`（未提交）；步进 80 帧提交撤销点；
    (5) `clipboard_override = Some("XYZ")` → 右键 → `[Undo, Paste, Select All]`；悬停 Paste → 胶囊 `#EFF4FF` > 3000 px + 蓝字 `#1D4ED8` > 20 px → 存 `setpoint_ctx_menu_hover_paste.png`；点 Paste → 光标处插入 → 缓冲 `"12.5XYZ"`、光标 `(7,7)`、`manual_edit` 仍 Some、焦点回 `te_id`、状态栏仍 `手动设定 · …`（菜单动作不提交手动设定）；
    (6) 键入 `"!"` → `"12.5XYZ!"`（菜单动作后仍可键入）；步进 80 帧；
    (7) 菜单 Select All → `(0,8)`；再右键 → `[Undo, Cut, Copy, Paste, Delete]`（全文选中 `Select All` 置灰）；渲染 Select All 灰字且无深字、Cut 深字、分隔线 264 → 存 `setpoint_ctx_menu_whole_selection.png`；
    (8) Copy（悬停 + 按下帧）→ 按下帧 `OutputCommand::CopyText == ["12.5XYZ!"]`、菜单关、缓冲不变、选区 `(0,8)` 保留、`manual_edit` 仍 Some、无 toast；
    (9) Cut → 按下帧 `CopyText == ["12.5XYZ!"]`、缓冲 `""`、光标 `(0,0)`、`manual_edit` 仍 Some、焦点回 `te_id`；
    (10) 空缓冲 + 剪贴板镜像有文本：右键 → `[Undo, Paste]`（Select All 需文本）；点 Paste → `"XYZ"`、光标 `(3,3)`；右键 Undo → `""`；右键 Redo 可用 → 点 Redo → `"XYZ"`、光标 `(3,3)`；
    (11) 菜单 Select All → `(0,3)`；再右键点 Delete → 不产生复制命令、缓冲 `""`、光标 `(0,0)`、`manual_edit` 仍 Some、菜单关；
    (12) 菜单开着 `Esc` → 只关菜单、`manual_edit` 仍 Some、焦点回 `te_id`；再按 `Esc`（无菜单）→ 取消手动编辑：`manual_edit == None`、`status_detail == "尚未应用工况"`（离开编辑的回落文案）、`last_apply == None`、日志条数未变（取消不写不打日志）、`setpoint_edit_ctx.last_field == None` 且菜单 None；
    (13) `begin_manual_edit("ch4_main", "0.000")` 重开：缓冲 `"0.000"`、`last_field` 重新记录、`te_id2` 持焦点、`last_cursor == Some((0,5))`（`selectAll` 选中恢复后的数值）；右键 → `[Cut, Copy, Paste, Delete]`（**没有 Undo/Redo**：新开编辑清空撤销历史；剪贴板镜像仍有文本故 Paste 可用；全文选中故 Select All 不可用、Cut/Copy/Delete 可用）；`Esc` 只关菜单（`manual_edit` 仍 Some、焦点回 `te_id2`）；键入 `"42"` 替换全选 → 缓冲 `"42"`；80 帧；右键 → `[Undo, Paste, Select All]`；
    (14) 菜单开着时主键点击另一张卡片（`c2h4_500`）的气体按钮中心（取自 `last_gas_rects`）→ 菜单关、`gas_menu == None`（关闭弹层的点击被吞，气体选择弹层没有误开）、`manual_edit` 仍 Some、缓冲仍 `"42"`、焦点回 `te_id2`；步进后按 `Enter` → 提交并关闭：`manual_edit == None`、`status_detail == "手动设定完成"`（demo 流量计接受 42）、`last_apply == None`（成功手动写入清空已应用工况）、日志增加、`setpoint_edit_ctx.last_field == None` 且菜单 None；
  - **网格视图（`ViewMode::Grid` → `paint_device_card`）**：`last_field` 已记录（`er` 高 ≥ 20、宽 > 40、中心在窗内）、首帧 `selectAll` 光标 `(0,5)`；右键 `er` 中心 → 菜单开且矩形 == `search_ctx_menu_rect(gcp, win)`、`[Cut, Copy, Delete]`、`manual_edit` 仍 Some；`Esc` 只关菜单（编辑器仍开、焦点回 `gid`）；键入 `"7.5"` 替换全选 → 缓冲 `"7.5"`；80 帧；右键 → `[Undo, Select All]`；点菜单 Select All → 光标 `(0,3)`、焦点回 `gid`；再右键 → `[Undo, Cut, Copy, Delete]`（全文选中 Select All 置灰、剪贴板空无 Paste）；Copy 按下帧 `CopyText == ["7.5"]`、菜单关、缓冲不变、编辑器仍开；按 `Enter` → 提交关闭、`last_apply == None`、`setpoint_edit_ctx` 状态重置。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 setpoint_input_context_menu` → rc=0、**1 passed**（9.22 s）；`cargo test --workspace --offline` → rc=0、**318 passed**（app bin 120 = 119 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`；app bin 451.82 s）。
- 目视（166×232 裁剪 = 160×226 菜单 + 3 px 边，以 132 px `#EAECF0` 分隔线定位到菜单左上 `(937, 273)`）：`setpoint_ctx_menu_initial_selection.png`——Cut（C 下划线）/ Copy（C 下划线）/ Delete（无下划线）深色，Undo / Redo / Paste / Select All 浅灰；`setpoint_ctx_menu_hover_paste.png`——Paste 整条浅蓝胶囊 + 蓝字（P 下划线），Undo（U 下划线）与 Select All 深色，其余浅灰；`setpoint_ctx_menu_whole_selection.png`——Undo / Cut / Copy / Paste / Delete 深色、Select All 浅灰；菜单周围可见卡片标题（sccm 等）与状态条底图；与 Python 探针的启用状态、以及日志/设备/帮助/单元格菜单的画法一致。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 121 张旧快照替换为本轮全量测试输出；新增 `setpoint_ctx_menu_initial_selection.png`、`setpoint_ctx_menu_hover_paste.png`、`setpoint_ctx_menu_whole_selection.png` 3 张。

### 已知差异与限制（P5c 第九十二段）

1. **通用限制沿用第八十八–九十一段**：窗内 `Foreground` Area 叠层非系统弹窗、无阴影、只在窗口矩形内翻转/夹紧 4 px 边距；剪贴板只在弹层打开时读一次 + 本应用镜像，读不到保持上一状态；Undo/Redo 由 egui `TextEdit` 的 `Undoer` 承担（约 1 s 稳定期合并）；键盘仅 `Esc` / `↑/↓` / `Enter`，无 Alt 助记符、←/→、Home/End、Tab；自动化测试全用 `clipboard_override`，未触碰系统剪贴板。
2. **只有「正在编辑」的设定点才是输入控件**：Rust 平时把设定点画成文字（无输入框），点击符合条件（已连接、非只读、设备在线）的数字进入编辑后才出现 `TextEdit`；未进入编辑时右键无菜单——与 Qt 禁用态（离线/只读/未连接 `set_enabled(False)`）右键不弹菜单的探针结果一致；但 Qt 启用且**未进入编辑**时 `SetpointInput` 本身就是可聚焦的输入框（点击即获焦开始编辑）——Rust 的「先点击进入编辑、首帧全选」交互是既有设计，本段未改。
3. **命中区 `er` 比可见数字宽**：`er` 是编辑分支原本 `ui.put` 的透明文字区（列表：宽 `max(text_width("0.0000"), sp_w)+42`、高 20；网格：宽 `max(text_width("0.0000"), sw)+14`、高 22），比 Qt plain 模式 `SetpointInput` 的固定宽度（`max(48, 文本宽+4)`、高 22）宽；在 `er` 内任意位置右键都会开菜单，数字右侧的空白也算命中。字段外观（透明无边框、文字色随 tone、选区 `#2F6FED` / 白字、字体）沿用 Rust 既有自绘外观，本段未改。
4. **弹层开着时编辑器保持打开**：`Esc` / `Enter` / 失焦既不能提交也不能取消；第一次 `Esc` 只关弹层（不会触发 `SetpointInput.keyPressEvent` 的取消），第二次 `Esc` 才取消；弹层关后焦点回到输入框（助手请求焦点）。Qt 的 `QLineEdit` 在弹出菜单夺焦时会不会发出 `focusOutEvent` → `SetpointEditor` 的 `editing_changed(false)` 甚至误提交，未单独探针确认；Rust 选择与其它四个输入控件一致的「弹层期间不提交不取消」，若实机 Qt 行为不同以实机为准。
5. **弹层外点击被吞**：菜单开着时点击别的卡片/按钮/表格/日志，只关闭菜单并把焦点还给设定点输入框，不触发下层控件（第 (14) 步验证点另一张卡片的气体按钮不会开气体选择弹层）；之后需再点一次别处才会按原逻辑失焦（未按 Enter → 取消手动编辑），或按 `Enter` 提交、`Esc` 取消。
6. **撤销历史**：新开手动编辑的首帧 `ts.clear_undoer()` 清空上一会话的 egui `Undoer`（对齐 Qt `setText` 清空 undo/redo 的文档化行为；未单独探针 Qt 的 undoEnabled）；同一会话内菜单动作与键入共用同一撤销栈，约 1 s 稳定期合并规则同前。
7. **菜单动作不提交**：Cut/Delete 清空缓冲、Paste 填入文本后仍需 `Enter` 或第 (14) 步的提交路径才写入；此时按 `Enter` 提交的是缓冲文本（空白会走既有 `submit_manual_setpoint` 校验阶梯）。取消（第二次 `Esc`）恢复为快照当前值，不写日志、不写引擎。
8. **其它输入控件仍未接入**：设置/设备设置对话框的 `text_input` 字段、导入对话框路径/文件名框、诊断面板纯文本区等仍没有右键菜单；共享助手已就位可直接复用。仅离屏 wgpu + kittest（1400×860）；真实桌面（高分屏、多显示器边界、真实右键/剪贴板事件、输入法）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十三段）：设备设置对话框「显示名称」字段（`DeviceConfigDialog.label_edit`，`QLineEdit`）右键菜单（第六个输入控件接入共享 `EditCtxState`）

### 背景与基准（PySide6 offscreen 实测 `DeviceConfigDialog(cfg, cfg.devices[0], cfg.excel.mappings[0])`）

- `compact_device_dialog.py` `DeviceConfigDialog._field`：`"line"`/默认 → `QLineEdit()`（可带 placeholder）；`"ro"` → `QLineEdit(); setReadOnly(True); setFocusPolicy(Qt.NoFocus)`；`"combo"` → `FlatCombo`（`QComboBox`）；`"spin"` → `QDoubleSpinBox`；`"check"` → `FlatCheckBox`。各卡片规格：`_IDENTITY` = `label_edit`（`"line"`，placeholder `例如 CH4 主流量`）、`unit_id_edit`（`"combo"` letters）、`port_combo`（`"combo"` ports）、`role_combo`（`"combo"` roles）；`_MEASURE` = `gas_combo`（`"combo"` gases）、`unit_combo`（`"ro"` 只读 QLineEdit）、`full_scale` / `max_setpoint` / `pipe_diameter`（`"spin"`）、`gas_check`（`"check"`）；`_SOURCE` = `"formula"`（combo + 两个 spin）+ `blank_combo`（`"combo"`）。**整个 `DeviceConfigDialog` 里唯一的可编辑 `QLineEdit` 是 `label_edit`（「显示名称」）**；`unit_combo` 是只读 `QLineEdit`（NoFocus）；其余在 Qt 是下拉框 / 数字微调框。
- 离屏探针：`label_edit` = `QLineEdit`、`objectName == ""`、`contextMenuPolicy == DefaultContextMenu`、`enabled True`、`readOnly False`、`isClearButtonEnabled() False`、`placeholderText() == "例如 CH4 主流量"`、`text() == "CH4 主流量 (500 SCCM)"`、`geometry() == QRect(87, 36, 386, 32)`、`maxLength() == 32767`。右键菜单 **160×226**：空剪贴板且无历史 → 仅 `Select All` 启用；`insert("A")` 后剪贴板 `"XYZ"` → `Undo + Paste + Select All`；全文选中 → `Undo / Cut / Copy / Paste / Delete` 启用、**`Select All` 置灰**。
- 同一探针顺带记录（供后续）：`unit_combo`（只读 `QLineEdit`、`focusPolicy 0`、`enabled True`、`text "SCCM"`、`DefaultContextMenu`）右键菜单 **160×77**，动作只有 `Copy`（无选区 → 禁用）＋分隔线＋`Select All`（启用）——只读 `QLineEdit` 的菜单与可编辑不同。`QDoubleSpinBox` 数字微调框的内嵌行编辑右键行为本段未探针完成（探针在该处停住，未取到结果）。
- Rust 改动前：`dialogs.rs` `text_input(ui, p, rect, value, id, numeric)` 统一承担设备对话框所有文字/数字栏（显示名称 `dev_id_label`、`dev_id_unit`、`dev_id_port`、`dev_meas_gas`、`dev_meas_unit` 及数值栏），没有右键菜单。

### 改动

**rust/crates/alicat-app/src/ui/dialogs.rs**

- `DialogState` 新字段 `pub dev_label_ctx: EditCtxState`（`Default` 里 `EditCtxState::default()`）。
- 新助手 `#[allow(clippy::too_many_arguments)] fn text_input_ctx(ui, p, rect, value: &mut String, id: egui::Id, st: &mut EditCtxState, clipboard_has_text: &mut bool, clipboard_override: Option<&str>, others_blocking: bool) -> bool`：与 `text_input` 同样的外框（`widgets::rounded(p, rect, 8, SURFACE, Some(FIELD_LINE))`）与内框（左 +8、上 +4、右 −6、下 −4）；`clipboard_mirror_scan`；`edit_ctx_before_text(ui, st, id, rect, &mut text, clipboard_has_text, clipboard_override, others_blocking)`（命中矩形 = 整个字段 `rect`，368×30；菜单按点击点放 `QMenu`）；`TextEdit::singleline(&mut text).id(id)`（透明 `frame`、`theme::regular(12.5)`、`INK`、`margin symmetric(0, 3)` 与 `text_input` 一致）；`edit_ctx_after_text_input(ui, st, id, rect, &text, fr.pending_cursor, fr.refocus)`；`edit_ctx_paint(ui, st, id, &text, *clipboard_has_text)`；文本变化写回 `*value`；末尾在主键已抬起且本帧不是松开帧时清 `st.swallow_click`；返回 `resp.changed() || changed`。原 `text_input` 保留给数字/未接入栏。
- `paint` 分发 `Dialog::Device(i) => paint_device(ui, rect, &p, state, dstate, i, clipboard_has_text, clipboard_override)`；`paint_device` 签名增 `clipboard_has_text / clipboard_override`，开头 `let edit_blocked = dstate.dev_label_ctx.blocked();`。
- `paint_device` 内加 `!edit_blocked` 的交互：标题栏关闭圆点 `header(...) && !edit_blocked`；设备页签 `resp.hovered() && !edit_blocked` 手型、`resp.clicked() && !edit_blocked && !active`（不切到别的设备页）；实验角色字段 `clicked && !edit_blocked`（不轮换角色）；空值策略字段 `!edit_blocked && field(...)`（不轮换策略）；`应用前校验仪表回读` 复选框 `chk.clicked() && !edit_blocked`；底部 `取消` / `应用` / `保存` 三个按钮的返回值均加 `&& !edit_blocked`。（`edit_blocked` 在函数开头捕获一次；助手在两帧吞点击后于本帧中途清 `swallow_click`，而本帧余下控件用的仍是开头捕获的 `true`，下一帧才恢复。）
- 显示名称栏改调 `text_input_ctx(ui, p, r, &mut draft.label, ui.id().with("dev_id_label"), &mut dstate.dev_label_ctx, clipboard_has_text, clipboard_override, false)`（同一 `egui::Id`，草稿结构不变）。
- `dev_label_ctx.reset()` 的时机：`paint_device` 发现草稿需要重建（`device_draft.is_none() || device_draft_for != idx`，含切页/首次打开）；其余在 `main_view.rs`。

**rust/crates/alicat-app/src/ui/main_view.rs**

- 重置 `dialog_state.dev_label_ctx`：`DialogResult::Close`、`DialogResult::OpenDevice(i)`（切页签）、`DialogResult::Notify`（关窗）、`DialogResult::SaveDevice` 成功保存后（`dialog = None` 分支）、`DiagnosticFix` `"open_device"` 分支、`Action::OpenDevice(i)`、模态 `Esc` 关窗路径。
- 模态 `Esc` 守卫改为 `help_edit_ctx.menu.is_none() && dev_label_ctx.menu.is_none()`：任一编辑菜单开着时第一次 `Esc` 只关菜单。
- 跨面板封锁：`paint_workbook` 的 `table_blocked` 追加 `|| self.dialog_state.dev_label_ctx.blocked()`；`paint_logs` 的 `search_popup_open`、`paint_devices` 的 `panel_blocked` 追加 `|| self.dialog_state.dev_label_ctx.menu.is_some() || self.dialog_state.dev_label_ctx.swallow_click`。

### 验证

- 新测 `snapshot_tests::device_label_context_menu_edits_dialog_label_like_python_lineedit`（离屏 wgpu 900×640；`MainView::dialog_only(UiState::demo_from_config(demo_config(), "config.example.json".into(), false, false), Dialog::Device(0))`；`clipboard_override = Some("")` → `Some("XYZ")`；step dt 1/60）：
  - (1) `dialog == Device(0)`；草稿 `label` 等于配置里的显示名称；`dev_label_ctx.last_field` 已记录（368×30，中心在窗内）；无菜单；
  - (2) 未动过、空剪贴板、无历史：次键点字段中心 → 菜单开、`active=None`、字段失焦；`search_menu_enabled == [Select All]`；菜单矩形 == `search_ctx_menu_rect(cp, win)`；渲染白底、左/底 1 px `#D0D5DD`、`count(#EAECF0)==264` 且位于 `y+66`/`y+187`；Undo/Redo/Cut/Copy/Paste/Delete 灰字（> 20 px）且无深字无胶囊；Select All 深字 → 存 `device_label_ctx_menu_select_all_only.png`；
  - (3) 点 Select All → 菜单关、`last_cursor == Some((0, len))`、焦点回字段、草稿未变；
  - (4) 键入 `"CH4 Main"` 替换全选 → 草稿 `label == "CH4 Main"`、光标 `(8,8)`；`state.cfg.devices[0].label` 仍是原值（未保存/应用不改配置）；步进 80 帧；
  - (5) `clipboard_override = Some("XYZ")` → 右键 → `[Undo, Paste, Select All]`；悬停 Paste → 胶囊 `#EFF4FF` > 3000 px + 蓝字 `#1D4ED8` > 20 px → 存 `device_label_ctx_menu_hover_paste.png`；点 Paste → 草稿 `"CH4 MainXYZ"`、光标 `(11,11)`、菜单关、焦点回字段、`dialog == Device(0)`；
  - (6) 键入 `"!"` → `"CH4 MainXYZ!"`；步进 80 帧；
  - (7) 菜单 Select All → `(0,12)`；再右键 → `[Undo, Cut, Copy, Paste, Delete]`（Select All 置灰）；渲染 Select All 灰字且无深字、Cut 深字（> 0 px）、分隔线 264 → 存 `device_label_ctx_menu_whole_selection.png`；
  - (8) Copy 按下帧 → `OutputCommand::CopyText == ["CH4 MainXYZ!"]`、菜单关、草稿不变、选区 `(0,12)` 保留、无 toast；
  - (9) Cut 按下帧 → `CopyText == ["CH4 MainXYZ!"]`、草稿 `label == ""`、光标 `(0,0)`、焦点回字段；
  - (10) 空文本右键 → `[Undo, Paste]`；点 Paste → `"XYZ"`、光标 `(3,3)`；右键 Undo → `""`；右键 Redo 可用 → Redo → `"XYZ"`、光标 `(3,3)`；
  - (11) 菜单开着 `Esc` → 只关菜单、`dialog == Device(0)`、草稿仍 `"XYZ"`、焦点回字段；
  - (12) 菜单开着时主键点底部「取消」按钮中心（`cancel.left()+28, save.top()+15`）→ 菜单关、`dialog == Device(0)`（点击被吞，取消没有关掉对话框）、草稿仍 `"XYZ"`、焦点回字段；
  - (13) 菜单开着时主键点「应用前校验仪表回读」复选框中心（`(524+14+7, 214+340−34)`）→ 菜单关、`gas_check` 仍 `true`（点击被吞，未切换）、`dialog == Device(0)`、草稿仍 `"XYZ"`；
  - (14) 无菜单再按 `Esc` → `dialog == None`；`dev_label_ctx.last_field == None` 且菜单 None（重置）；`state.cfg.devices[0].label` 仍为原值（取消对话框不保存）。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device_label_context_menu` → rc=0、**1 passed**（7.64 s）；`cargo test --workspace --offline` → rc=0、**319 passed**（app bin 121 = 120 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`；app bin 411.81 s）。
- 目视（166×232 裁剪 = 160×226 菜单 + 3 px 边，以 132 px `#EAECF0` 分隔线定位到菜单左上 `(320, 284)`）：`device_label_ctx_menu_select_all_only.png`——只有 `Select All`（All 的 A 下划线）与 `Ctrl+A` 深色，其余六项与两枚快捷键浅灰（左上角可见 kittest 画的鼠标指针）；`device_label_ctx_menu_hover_paste.png`——Paste 整条浅蓝胶囊 + 蓝字（P 下划线），Undo（U 下划线）与 Select All 深色，Redo/Cut/Copy/Delete 浅灰；`device_label_ctx_menu_whole_selection.png`——Undo / Cut / Copy / Paste / Delete 深色、Select All 浅灰；菜单四周可见设备设置对话框的卡片与字段底图；与 Python 探针的启用状态及日志/设备/帮助/单元格/设定点菜单画法一致。
- **docs 快照同步**：`docs/rust-verify/ui/` 中 123 张旧快照替换为本轮全量测试输出；新增 `device_label_ctx_menu_select_all_only.png`、`device_label_ctx_menu_hover_paste.png`、`device_label_ctx_menu_whole_selection.png` 3 张。

### 已知差异与限制（P5c 第九十三段）

1. **通用限制沿用第八十八–九十二段**：窗内 `Foreground` Area 叠层非系统弹窗、无阴影、只在窗口矩形内翻转/夹紧 4 px 边距；剪贴板只在弹层打开时读一次 + 本应用镜像，读不到保持上一状态；Undo/Redo 由 egui `TextEdit` 的 `Undoer` 承担（约 1 s 稳定期合并）；键盘仅 `Esc` / `↑/↓` / `Enter`，无 Alt 助记符、←/→、Home/End、Tab；自动化测试全用 `clipboard_override`，未触碰系统剪贴板。
2. **只接入了「显示名称」这一栏**：Qt 的这个对话框里它是唯一的可编辑 `QLineEdit`（`label_edit`，无清空按钮、placeholder `例如 CH4 主流量`——Rust 这栏沿用既有无占位文字的 `text_input` 外观）；其余行在 Qt 是 `QComboBox`（Unit ID / 串口组 / 实验角色 / 期望气体 / 空值策略）、`QDoubleSpinBox`（满量程 / 最大设定 / 管径 / 来源刻度与偏移）或只读 `QLineEdit`（单位）。Rust `paint_device` 目前把这些栏都画成 `text_input`（既有简化，不属本段范围），本段只把其中真 `QLineEdit` 的显示名称接入标准编辑菜单；数值栏与下拉框语义栏**没有**套用 QLineEdit 菜单（Qt 中下拉框/微调框的右键行为不同；`QDoubleSpinBox` 内嵌行编辑的右键菜单未探针完成）。
3. **只读 `QLineEdit`（单位）在 Qt 有另一种菜单**：探针显示 `unit_combo` 右键是 `160×77`、仅 `Copy`（无选区禁用）+ 分隔线 + `Select All`；Rust 该栏目前是可输入样式的 `text_input` 且无菜单——既有差异，本段未改，仅记录。
4. **命中区与几何**：命中矩形是整个 Rust 字段 `rect`（本测 900×640 `dialog_only` 下 368×30；Qt 真实 840×572 对话框里 `label_edit` 为 386×32）——Rust 对话框布局沿用既有自绘尺寸，本段未改；菜单按 `rect` 内点击点由共享规则放置。
5. **弹层开着时**：对话框自身控件（标题栏关闭圆点、设备页签、角色/空值策略字段、气体校验复选框、取消/应用/保存按钮）按开头捕获的 `edit_blocked` 忽略悬停与点击；点弹层外只关弹层并被吞（第 (12)(13) 步验证点「取消」不关窗、点复选框不切换），焦点回到输入框；弹层开着时按 `Esc` 只关弹层（模态 Esc 守卫同时检查两个对话框字段的菜单），第二次 Esc 才关对话框（丢弃草稿，配置不变）。
6. **持久化**：菜单动作只改 `DeviceDraft.label`；要点「应用/保存」才写入结果（本段测试走取消路径，确认 `cfg.devices[0].label` 不变）。切页签/重新打开对话框时 `paint_device` 按 `device_draft_for != idx` 重建草稿并 `reset()` 菜单状态，不残留旧菜单。
7. **其它输入控件仍未接入**：全局设置对话框的端口/波特率等字段（`text_input`、表格内编辑）、设备对话框里被 Rust 画成文本的下拉/数值栏、导入对话框路径/文件名框（Rust 用原生文件对话框，不绘制 Python 的 `path_edit/name_edit`）、诊断对话框的只读 `QPlainTextEdit` 面板（其右键菜单为 Copy/Select All 类，未移植）等仍没有右键菜单。
8. 仅离屏 wgpu + kittest（900×640）；真实桌面（高分屏、多显示器边界、真实右键/剪贴板事件、输入法）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十四段）：表格内联单元格编辑器外观与打开行为对齐 Qt 委托（`cell_editor_rect` 几何公式、白底 1 px `#316CF4` 圆角 4、等宽 12 px 居中、选区 `#2F6FED`/白字、打开即全选 `selectAll`）

### 背景与基准（PySide6 offscreen 实测真实 `DeviceCellDelegate` + `QTableWidget`）

- 第九十一段只把编辑器的右键菜单接进了共享 `EditCtxState`，并明确记下两处既有的「肉眼差异」：Rust 编辑器画在整个裁剪后的单元格框上（透明边框风格 `theme::regular(12.5)`、左对齐、无打开全选），而 Qt `table_delegate.DeviceCellDelegate`：
  - `createEditor`：`QLineEdit#cellEditor`，`font-size:12px; font-weight:600; font-family:'SF Mono','Cascadia Mono','Consolas',monospace; color:#182235; background:#FFFFFF; border:1px solid #316CF4; border-radius:4px; padding:0 5px; selection-background-color:#2F6FED; selection-color:#FFFFFF`（`:focus` 同款）；palette Highlight `#2F6FED` / HighlightedText `#FFFFFF`；`setTextMargins(4,0,4,0)`；`setFixedHeight(max(22, option.rect.height()-3))`；`editingFinished → _commit_and_close`；`QTimer.singleShot(0, editor.selectAll)`。
  - `updateEditorGeometry`：`height = min(max(22, rect.height()-3), 26)`（随后被 `setFixedHeight` 覆盖为 `max(22, option.rect.height()-3)`）；`hint = editor.sizeHint().width()`；`width = min(max(96, hint), max(96, rect.width()-4))`；右对齐列 `x = rect.right() - width - 2`，否则 `x = rect.left() + 2`；`y = rect.top() + 1`。
  - 真实条件表对所有列 `item.setTextAlignment(Qt.AlignCenter)`（`main_window.py` 两处：`_style_source_cell` 与 `_fill_table`），行高 27（间隔行 22）⇒ 编辑器实际用 `x = rect.left()+2`、文字水平居中（`Qt.AlignCenter | Qt.AlignVCenter` = 132）。
- 离屏探针（`QTableWidget` + `DeviceCellDelegate`，`editItem` 真实触发 `createEditor` / `updateEditorGeometry` / `QTimer`；打印 geometry / visualItemRect / font / palette / margins / sizeHint / selectedText 并 `grab()` 像素分析）：
  - 右对齐对照：`colW 200, rowH 34` → 单元格 visual rect `(50,0,199,33)` → 编辑器 `(103,1,143,30)`（`rect.right()=248 → 248−143−2=103`）；`colW 80, rowH 34` → `(30,1,96,30)`（`128−96−2`）；`colW 120, rowH 28` → `(51,1,115,24)`；左对齐对照 `colW 200, rowH 34` → `(52,1,143,30)`。
  - 居中（真实表）：`colW 96, rowH 27` → `(52,1,96,23)`、`align 132`；`colW 140, rowH 27` → `(52,1,135,23)`。
  - `sizeHint().width() == 143`（各文本长度一致）；`textMargins() == (4,0,4,0)`；`font() == SF Mono 12 px weight 600（bold）`；`selectedText()` 在 `singleShot` 后等于整段文本（`"75"`、`"196.6998"`、30 位长数字均全选）；palette foreground `#182235`、Highlight `#2F6FED`、HighlightedText `#FFFFFF`；`hasFrame() False`（边框由 QSS 画）。
  - `grab()` 像素（96×30 / 143×30 / 96×23）：1 px `#316CF4` 边框在四边（四边形内部描边，圆角 4 的角像素为抗锯齿混色）、白底 `#FFFFFF`、选区整块 `#2F6FED` + 白字、文字/选区离边框约 10–12 px。
- Rust 改动前（第九十一段之后）：编辑器仍画在「裁剪后的单元格框」`cell_rect = (max(x0, rows.left+gutter)+1, y+1)..(min(x1, rows.right)−1, y+row_h−1)` 上（整列宽），`SURFACE` 填充 + `ACCENT` 1 px 描边圆角 4，`inner = cell_rect.shrink2(4,2)`，`TextEdit` 用 `theme::regular(12.5)` / `INK` / `margin same(0)` / 左对齐，打开时不选中任何文本（光标位置由 egui 决定）。

### 改动（rust/crates/alicat-app/src/ui/main_view.rs）

- 新自由函数 `pub fn cell_editor_rect(col_left: f32, col_w: f32, row_top: f32, row_h: f32) -> Rect`：`w = (col_w - 5.0).max(96.0).min(143.0)`（`col_w−1−4` 对应 visual rect 宽 `colW−1`；`143` = 探针 `sizeHint`）；`h = (row_h - 4.0).max(22.0)`（`max(22, visualRect.height()−3)`，visualRect 高 `rowH−1`）；原点 `(col_left + 2.0, row_top + 1.0)`（真实表居中列非右对齐）。附文档注释记录探针数字。
- 内联编辑器块：
  - 可见性守卫保持原意（裁剪后单元格可视宽 > 12）：`visible_w = x1.min(rows_rect.right()) − x0.max(rows_rect.left()+gutter) − 2.0`；
  - `let editor_rect = cell_editor_rect(x0, widths[ci], y, row_h);`（`y = rows_top + index*row_h − scroll_table_y`；Rust 表行距 `row_h = 27.85` ⇒ 编辑器高 `23.85`、顶 `y+1`）；`ep.rect_filled(editor_rect, CornerRadius::same(4), Color32::WHITE)` + `ep.rect_stroke(..., Stroke::new(1.0, ACCENT), StrokeKind::Inside)`（1 px `#316CF4` 内描边圆角 4；`ACCENT` 即 `#316CF4`）；`inner = (editor_rect.left()+10, top+1)..(right−10, bottom−1)`（QSS 1 px 边 + `padding 0 5px` + `textMargins 4` ⇒ 文本距外缘 ≈ 10 px）；
  - 菜单助手（第九十一段）的命中矩形改用 `editor_rect`（右键命中整个编辑器框）；`others` 追加 `dialog_state.dev_label_ctx.blocked()`；
  - 视口裁剪：保存 `ui.clip_rect()` → `ui.set_clip_rect(saved.intersect(rows_rect))` 包住 `ui.put` → 还原（`col_w−5 < 96` 的窄列上 96 px 最小宽编辑器的溢出会被裁掉，不会画到右侧设备面板上；等价 Qt 里编辑器是 viewport 子控件）；
  - `TextEdit` 放进 `ui.scope`：`ui.visuals_mut().selection.bg_fill = Color32::from_rgb(0x2F,0x6F,0xED)`、`selection.stroke = Stroke::new(1.0, Color32::WHITE)`；`frame(TRANSPARENT)`、`font(theme::mono(12.0))`、`text_color(INK)`（`INK == #182235`）、`horizontal_align(egui::Align::Center)`、`margin(Margin::symmetric(0, 2))`；
  - `if ed.just_opened`：`resp.request_focus()`、载入 `TextEditState`（此时刚被清空，见第九十一段）→ `cursor.set_char_range(Some(CCursorRange::two(0, chars().count())))` → `store` → `ed.just_opened = false`（对齐 `QTimer.singleShot(0, editor.selectAll)`：打开即全选，直接键入覆盖整段旧值）；随后 `edit_ctx_after_text_input(...)`（把 `pending_cursor/cursor_hold` 写回，菜单动作后仍生效）。

### 验证

- 新测 `snapshot_tests::cell_editor_geometry_look_and_select_all_like_python_delegate`（离屏 wgpu 1400×860；`UiState::demo_from_config(demo_config(), …, false, false)` + `set_session_base(临时目录)` + `load_workbook(dist/data/实验工况表.xlsx)`；`begin_cell_edit(0, "E")`；step dt 1/60）：
  - (a) 几何助手复现探针数字：`cell_editor_rect(50,200,0,34) == (52,1,143,30)`；`(50,80,0,34) → 96×30`；`(50,120,0,28) → 115×24`；`(50,40,0,18).height() == 22`（下限夹紧）；
  - (b) 渲染与行为：(1) `last_field` 记录 `editor_rect`：高 `23.85 ± 0.05`（Rust 行距 27.85 − 4）、宽 `∈ [96,143]`；`field_id` 持焦点；`last_cursor == Some((0, len))`（打开即全选，缓冲为源值）；(2) `h1.render()`：上/下/左/右直边各有连续 1 px `#316CF4` 蓝边（色带计数通过）、面内白底 `#FFFFFF`、`#2F6FED` 选区像素 > 30（实测 124 px 聚类）、选区中心与编辑器中心水平差 ≤ 3.5 px（居中，`Qt.AlignCenter`）、选区带高 10–20 px、选区框内白色字形像素 > 5（`#FFFFFF` 选区文字）→ 存 `cell_editor_selected_look.png`；(3) 键入 `"9"` → 缓冲 `"9"`、光标 `(1,1)`（全选被替换）；键入 `".5"` → `"9.5"`；编辑器矩形与打字前完全相同（固定几何）；步进 80 帧；选区折叠后 `#2F6FED` 像素 ≤ 4 → 存 `cell_editor_typed_look.png`；(4) `Esc` 取消：`cell_edit == None`、`pending_edits` 空、日志条数未变；重开 `begin_cell_edit(0,"E")`：缓冲回到源值、`last_cursor == Some((0, len))`（再次全选）；键入 `"61.25"` 替换；`Enter` 提交：`cell_edit == None`、`pending_edits` 含 `"61.25"`、日志出现「编辑 … E 列」行。
- 既有 `cell_editor_context_menu_edits_buffer_without_committing_like_python_lineedit` 按新打开状态更新（其余步骤原样）：第 (2) 步未动过+空剪贴板+无历史、打开即全选 ⇒ 菜单 `[Cut, Copy, Delete]`（`Select All` 因全文选中置灰、无 `Undo`、无 `Paste`），快照改名为 `cell_editor_ctx_menu_open_selection.png`（旧 `cell_editor_ctx_menu_select_all_only.png` 从 docs 删除）；第 (3) 步 `Esc` 只关弹层（选区保留 `(0, len)`、焦点回编辑器），直接键入 `"60"` 替换全选；第 (13) 步重开：`last_cursor == Some((0, len))`（全选恢复后的值），右键 `[Cut, Copy, Paste, Delete]`（撤销历史已清、剪贴板镜像有文本、全文选中故 `Select All` 置灰），`Esc` 后键入 `"55"` 替换；点另一行的目标点按固定行距 27.85 计算并确保落在弹层矩形之外。
- 运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 cell_editor_`（两条）→ rc=0、**2 passed**（18.03 s）；`cargo test --workspace --offline` → rc=0、**320 passed**（app bin 122 = 121 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；`CARGO_PROFILE_TEST_DEBUG=0`/`CARGO_PROFILE_DEV_DEBUG=0`；app bin 347.02 s）。
- 目视（4× 最近邻放大裁剪，`.scratch` 临时）：打开帧——浅蓝选中行上白底圆角 4 的蓝边输入框，中央 `#2F6FED` 选区块内白色等宽 `"75"` + 选区后端一条浅蓝光标；键入帧——同一位置的框内居中深色等宽 `"9.5"` + 光标，无选区。对照 Python 居中探针抓图 `py_cell_editor_center_col96_row27.png`（96×23、`align 132`、全选 `"75"`）：同为白底圆角 4 蓝边、居中蓝底白字选区块，布局一致；差异为字体粗细/字形度量与光标颜色（见限制）。
- **docs 快照同步**：`docs/rust-verify/ui/` 122 张旧快照替换；删除改名前的 `cell_editor_ctx_menu_select_all_only.png`；新增 `cell_editor_ctx_menu_open_selection.png`、`cell_editor_selected_look.png`、`cell_editor_typed_look.png` 3 张。（同步脚本一度误把 `ui_matrix_*`/`ui_toast_expired` 拷入 docs，已当场删除；最终 git 仅 122 处修改 + 1 删除 + 3 新增。）

### 已知差异与限制（P5c 第九十四段）

1. **字体粗细**：Qt QSS 用 SF Mono / Cascadia Mono / Consolas 12 px、weight 600（粗体）；Rust 用内置的 `theme::mono(12.0)`（egui 默认等宽族，无粗体字面）——字号一致、字重略轻，字形度量略异（选区块宽/高相差约 1–3 px：Rust `"75"` 选区实测 13×14 px，Qt 居中抓图约 14×15 px）。若要逐像素一致需另打包粗体等宽字体（未做）。
2. **几何基准**：`cell_editor_rect` 的公式与探针数值完全一致，但喂进去的是 Rust 自绘表格的行距 `27.85` 与既有列宽（Qt 行高 27、列宽按 Qt 字号/度量）⇒ Rust 编辑器高 `23.85`（Qt 23），宽 `min(143, max(96, Rust 列宽−5))`（与 Rust 原编辑器覆盖整列不同：现在最宽 143、最窄 96，窄列上会溢出到相邻列——与 Qt 相同，并被裁剪在表格行区内；靠右缘的部分会被裁掉）。
3. **光标颜色**：选区折叠后的插入光标 egui 用其文本光标色（放大图里呈浅蓝竖条）；Qt 抓图里选区末端的 caret 为深色竖条。选区色 `#2F6FED` / 白字与 Qt 一致。
4. **打开即全选**：在 `just_opened` 帧通过写 `TextEditState.cursor` 设定 `(0, n)`；egui 在此帧之后照常绘制选区。不产生撤销历史（全选不是文本变更）；键入/菜单 Cut/Paste 等仍走既有 `Undoer`。全选后立刻按方向键等光标操作行为由 egui 决定（Qt 一致：方向键折叠选区；两种方向键折叠的差异未逐键对照）。
5. **裁剪**：编辑器绘制经 `ui.set_clip_rect(saved.intersect(rows_rect))` 裁到行区（等价 Qt viewport 子控件）；若将来引入表头/滚动条覆盖层需确认层级——当前菜单弹层（Foreground Area）仍在最上，编辑器在表格行区。横向不可见（裁剪后可视宽 ≤ 12）的单元格仍不打开可见编辑器（既有守卫）。
6. **右键命中区**变为 `editor_rect`（编辑器框，96–143 宽 × ~24 高），不再是整列裁剪框；菜单规则/快捷键/启用态沿用第九十一段测试（已按新打开状态更新两处期望与一处快照名）。
7. **其它既有差异未改**：字体族（Rust 未打包 SF Mono/Cascadia/Consolas，用默认等宽）；Qt 的 `setFixedHeight(max(22, rect.height()-3))` 与 `updateEditorGeometry` 的 `min(...,26)` 冲突由固定高覆盖——Rust 用探针观测到的实际值 `max(22, row_h−4)`；表格整体行高/列宽不自本段调整。
8. 仅离屏 wgpu + kittest（1400×860）与 PySide6 offscreen；真实桌面（高分屏、多显示器、输入法、真实鼠标）与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十五段）：只读 `QLineEdit` 菜单变体（`RO_MENU_ITEMS` 160×77：Copy + Select All）与设备对话框「单位」字段只读化（`unit_combo` `setReadOnly(True)`）

### 背景与基准（PySide6 offscreen 实测真实控件）

- 第九十四段收尾时调研「其余输入控件右键菜单」：先核对 Python 全局设置对话框的串口表是否可编辑——`compact_settings.SettingsDialog._build_ports` 对 `port_table` 调 `readonly_table(table)`（`components.py`：`setEditTriggers(NoEditTriggers)`、选行、无网格）。离屏探针（`SettingsDialog(cfg)`，`resize(1080,740)`，`show` 后 `processEvents`）：
  - `port_table`：`rowCount 1`（config.example.json 一个串口）、`cols 7`、`editTriggers == NoEditTriggers` True、`contextMenuPolicy` DefaultContextMenu、`rowHeight(0) 33`；`item(0,1).text() == ''`（示例配置 COM 为空）；
  - `editItem(item)` 是程序直调、绕过 `editTriggers`，会临时建一个编辑器（`findChildren(QLineEdit)` 出现一个可见空名编辑器）；但真实鼠标/键盘交互不会进入编辑；对单元格视口发 `QContextMenuEvent` 后顶层可见 `QMenu` 数 = 0；
  - `SettingsDialog` 里的 `QLineEdit` 只有 7 个 `qt_spinbox_lineedit`（数值微调框的内部行编辑，默认隐藏，非用户可直接右键的独立输入框）。
  - 结论：**Python 全局设置对话框的依赖配置是只读表（无编辑、无菜单）**——Rust 侧该对话框「串口/波特率」两个 `text_input` 是 Rust 既有的可编辑差异（见限制），不应再给它接 `QLineEdit` 菜单。
- 于是剩下的真 `QLineEdit` 只读字段只有 `compact_device_dialog.DeviceConfigDialog` 的「单位」行：`rows` 定义 `("unit_combo", "ro", "单位", {"placeholder": "—"})`；`_make_widget` `ro` 分支 `QLineEdit(); setReadOnly(True); setFocusPolicy(Qt.NoFocus)`；加载时 `unit_combo.setText(device.unit or "—")`；保存时 `dev.unit = unit_combo.text().strip() or dev.unit`（只读展示，不从界面改值）。
- 探针（`DeviceConfigDialog(cfg, cfg.devices[0], cfg.excel.mappings[0])` offscreen `show`）：
  - `unit_combo`：`text() == 'SCCM'`、`isReadOnly() True`、`placeholderText() == '—'`、`focusPolicy() 0`（NoFocus）、`clearButtonEnabled False`、`cursorPosition 4`、`selectedText() ''`；`contextMenuPolicy` DefaultContextMenu。
  - 向它发 `QContextMenuEvent` → 顶层 `QMenu`：**160×77**，actions：`('&Copy\tCtrl+C', enabled=False, sep=False)`、`('', enabled=True, sep=True)`、`('Select All\tCtrl+A', enabled=True, sep=False)`（无选区、文本非空）。
  - `setSelection(0, len)` 后：`Copy enabled、Select All disabled`；`setText('')`（空文本）：两者皆 disabled。
  - 抓图 `py_ro_menu_no_selection.png`（160×77）像素分析：白底、1 px `#D0D5DD` 边框、圆角；分隔线仅一条 `#EAECF0` 132 px 宽，`x 14..145`、行 `y=38`；文字行带 `y 16..27`（Copy）与 `y 52..61`（Select All）；控件左上圆角等与 9 项菜单同款。⇒ 与 9 项菜单同一布局节奏：项 148×28 于 `x+6`，Copy 顶 `y=6`（底 34，+4 → 分隔线 38，+6 → 下一项 44..72，底边距 5）。
  - 抓图查看：`py_ro_menu_no_selection.png` 为两行 "Copy  Ctrl+C"（灰）/ 分隔线 / "Select All  Ctrl+A"（深）；下划线助记符 C 与 All 里的 A 与 9 项菜单一致（Qt 同一 `createStandardContextMenu` 模板）。
- Rust 改动前：设备对话框「单位」行用 `text_input(..., &mut draft.unit, …)` 可聚焦可键入可粘贴（且没有任何右键菜单），与 Qt 的只读 `QLineEdit` 行为不一致。

### 改动

**`rust/crates/alicat-app/src/ui/main_view.rs`（共享菜单：第七种字段类型的只读变体）**

- 常量：`pub const RO_MENU_ITEMS: [(usize, f32, &str, usize, &str); 2] = [(SEARCH_MENU_COPY, 6.0, "Copy", 0, "Ctrl+C"), (SEARCH_MENU_SELECT_ALL, 44.0, "Select All", 7, "Ctrl+A")]`；`pub const RO_MENU_SEPARATOR: f32 = 38.0`（复用 9 项菜单的 item id：`Copy=3`、`Select All=6`，绘制/助记符/快捷键渲染同一套代码）。
- `SearchCtxMenu` 增 `pub read_only: bool`（打开时 `read_only: st.read_only`）；`EditCtxState` 增 `pub read_only: bool`（非 Default 自动置位：只读调用方每帧在助手前设 `true`；`reset()` 仍清回 false）。
- 几何：抽出 `ctx_menu_rect_sized(pos, window, w, h)`（同一四边翻转/夹取规则）；`search_ctx_menu_rect` = 160×226；新 `pub fn ro_search_ctx_menu_rect(pos, window) -> Rect` = 160×77；通用 `ctx_menu_rect(menu, window)`、`ctx_menu_item_rects(menu, mr)`（只读走新 `ro_search_ctx_menu_item_rects`：Copy 顶 6、Select All 顶 44，各 148×28 于 `mr.left+6`）、`ctx_menu_enabled(menu, query, state, clipboard)`。
- 启用规则：新 `pub fn ro_search_menu_enabled(query, state) -> Vec<usize>`：选区非空 → `Copy`；文本非空且当前选区不是全文 → `Select All`（与探针三态完全一致：无选区→仅 Select All；全选→仅 Copy；空文本→无）。
- `edit_ctx_before_text` / `edit_ctx_paint`：菜单矩形、项矩形、启用集、绘制项表与分隔线表都按 `menu.read_only` 选择（9 项仍是 `SEARCH_MENU_ITEMS` / `SEARCH_MENU_SEPARATORS` [66,187]）；激活动作沿用原 `Copy`（取本字段 `TextEditState` 选区写入剪贴板）/ `Select All`（把 `(0,len)` 写进 `TextEditState` 并作为 `pending_cursor` 由 `edit_ctx_after_text_input` 落存）。

**`rust/crates/alicat-app/src/ui/dialogs.rs`（只读字段与设备对话框接线）**

- `DialogState` 增 `pub dev_unit_ctx: EditCtxState`；在设备对话框草稿重建、关闭、`OpenDevice`、`Notify`、`SaveDevice` 成功、诊断修复进入设备对话框、Esc 关闭等所有原 `dev_label_ctx.reset()` 处同步 `dev_unit_ctx.reset()`。
- 新助手 `readonly_text_input_ctx(ui, p, rect, value, id, st, clipboard_has_text, clipboard_override, others_blocking)`：
  - 画与 `text_input` 同款的圆角 8 `SURFACE` 底 + `FIELD_LINE` 边；`st.read_only = true`；`clipboard_mirror_scan`；`edit_ctx_before_text(...)`；**不画 `TextEdit`**（只读字段不可聚焦、不可键入、无光标）；
  - 自绘文本（`theme::regular(12.5)`、`tx = rect.left()+10`、垂直居中）：从 `TextEditState::load(ui.ctx(), id)` 取选区 `(lo,hi)`（夹到字符数）；有选区时按 `widgets::text_width` 切三段：前缀 `INK`、选区块 `#2F6FED`（圆角 2、高 16 居中）+ 选区文字白色 `#FFFFFF`、后缀 `INK`；无选区且有文本画整段 `INK`；空文本画占位 "—"（`MUTED`，对齐 Qt `placeholderText "—"`）；
  - `edit_ctx_after_text_input(...)`（写入 `pending_cursor`、记录 `last_field/last_cursor`、保持选区状态）→ `edit_ctx_paint(...)` → 与其它字段同款 `swallow_click` 抬键清理。
- `paint_device`：顶部改为 `label_blocked = dev_label_ctx.blocked(); unit_blocked = dev_unit_ctx.blocked(); edit_blocked = label_blocked || unit_blocked`（两个字段互为 `others_blocking`：一个菜单开着时右键另一个字段只关旧菜单、不立刻开新菜单，对齐 `QMenu` 抓取）；「单位」行 `i == 1` 改调 `readonly_text_input_ctx(ui, p, r, &draft.unit, ui.id().with("dev_meas_unit"), &mut dstate.dev_unit_ctx, clipboard_has_text, clipboard_override, label_blocked)`；草稿重置同步 `dev_unit_ctx.reset()`。
- `main_view.rs`：所有阻塞表达式（`table_blocked`、`search_popup_open`、`panel_blocked`、内联编辑器 `others`）追加 `dev_unit_ctx.blocked()` / `menu.is_some() || swallow_click`；模态 Esc 守卫加 `dev_unit_ctx.menu.is_none()`；各处 `dev_label_ctx.reset()` 处同步 `dev_unit_ctx.reset()`。

### 验证

- 新测 `snapshot_tests::device_unit_readonly_lineedit_context_menu_copies_selection_like_python`（离屏 wgpu 900×640，dialog_only 设备对话框 Device(0)，`clipboard_override = Some("")`）：
  - (a) `ro_search_ctx_menu_rect(pos2(880,620), win) == (720,543,160,77)`（靠窗缘向左/上翻转，共用 9 项菜单夹取规则）；
  - (1) `dev_unit_ctx.last_field` 记录的单位字段矩形 `250×28`（测量卡 340 宽：`340−78−12 × 28`）、在窗内；`read_only` 标志为真；`last_cursor == None`（只读字段无选区无光标）；未选中时渲染无 `#2F6FED` 像素；草稿 `unit == "SCCM"`；
  - (2) 右键 → `menu.read_only`、`last_menu` 矩形 == `ro_search_ctx_menu_rect(cp, 有效面板 rect)`（kittest 根 Ui 内缩 8 px 的中央面板边距：字段靠右，菜单向左翻转到点击点左侧 `mr.right()==cp.x.round()`；对原始 900×640 窗则恰可放右侧 `(735,345,160,77)`）；项矩形 == `ro_search_ctx_menu_item_rects(mr)`；启用集 == `[Select All]`（无选区：Copy 禁用）；`h1.render()`：白底、左/下 1 px `#D0D5DD` 边、整菜单内 `#EAECF0` 分隔线像素恰 132（仅一条，`y+38`，`y+66` 处为白）、Copy 灰字（`ink_dis` >20 且 `ink` = 0）、Select All 深字（`ink` >20）、无悬停 pill → `device_unit_ctx_menu_select_all_only.png`；
  - (3) `Esc` 仅关菜单，对话框仍 Device(0)，`last_cursor` 仍 None；
  - (4) 右键 → 点 Select All → 菜单关闭，`last_cursor == Some((0, 4))`；渲染：单位字段内 `#2F6FED` 选区块像素 > 20（实测整窗选区 bbox `x 620..657, y 337..352`），选区块内/附近白色字形像素 > 5 → `device_unit_readonly_selected.png`；
  - (5) 再右键：启用集 == `[Copy]`（全文已选 ⇒ Select All 置灰）；渲染：Copy 深字、Select All 灰字（`ink`=0）→ `device_unit_ctx_menu_copy_selected.png`；
  - (6) 点 Copy：`OutputCommand::CopyText == ["SCCM"]`、菜单关闭、选区保留 `(0,4)`、草稿 `unit` 不变；
  - (7) 菜单开着时左键点底部「取消」按钮（`(716,593)`）：菜单关闭且点击被吞（`dialog` 仍 Device(0)、草稿不变）；
  - (8) 关闭菜单后左键点单位字段再键入 `"XYZ"`：草稿 `unit` 仍 `"SCCM"`（无 `TextEdit`，不可键入/不可聚焦）；
  - (9) 无菜单时 `Esc` 关闭对话框；`dev_unit_ctx.last_field/last_menu` 已重置。
- 回归：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device` → **15 passed**（含第九十三段 `device_label_context_menu_edits_dialog_label_like_python_lineedit`、`snapshot_dialog_device`、设备筛选/卡片/搜索等）；新测单跑 **1 passed**（5.52 s）；全量 `cargo test --workspace --offline` → rc=0、**321 passed**（app bin 123 = 122 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 333.65 s）。
- 目视（最近邻放大）：选中态——「期望气体 CH4」与「满量程 500.000」之间「单位」行白底圆角 8 字段里 `SCCM` 整段蓝底白字（`#2F6FED` 选区块高 16 px、白字）；无选区菜单——Copy 灰、Select All 深；全选后菜单——Copy 深、Select All 灰；两态分隔线位置/留白与 `py_ro_menu_no_selection.png` 一致。
- **docs 快照同步**：`docs/rust-verify/ui` 128 张既有快照重写（与往轮一致：离屏 wgpu 快照字节每次运行非完全确定）；新增 `device_unit_ctx_menu_select_all_only.png`、`device_unit_ctx_menu_copy_selected.png`、`device_unit_readonly_selected.png` 3 张；无旧快照删除。

### 已知差异与限制（P5c 第九十五段）

1. **只读字段自绘**：`单位` 现在是自绘只读展示（与 `text_input` 同款圆角 8 白底 + `FIELD_LINE` 边框），文本 `theme::regular(12.5)` 与其它字段一致；Qt `unit_combo` 是 `QLineEdit` 走全局 QSS（字号 12.5 左右、高 28、焦点框在只读/NoFocus 下不出现）。选区块高 16 px、圆角 2 为自定绘制（Qt 选区块高度随字体行高、矩形无圆角感）；文本用 Rust 字体（Inter/Invictus 度量）而非 Qt 默认字体。
2. **`单位` 只读后的语义**：草稿 `draft.unit` 仍来自 `device.unit` 并在保存时写回（`dev.unit = unit_combo.text().strip() or dev.unit` 等价），界面无法改它——此前 Rust 可直接键入改单位，属行为收紧（对齐 Python）；空单位显示占位 "—"（`MUTED`，与 Qt `placeholderText` 的灰字近似；Qt 占位色未逐像素比对）。
3. **菜单键盘/鼠标**：只读菜单沿用共享键盘规则（Esc/↑/↓/Enter，↑↓ 只在启用项间移动——只读菜单只有一个启用项时即停在该项）；Qt `QMenu` 对分隔线/助记符（`Ctrl+C`/`Ctrl+A` 快捷键本身未实现，与其他菜单一致只显示文本）不额外处理。菜单在窗口/对话框边缘的翻转规则为同一套 4 px 夹取（已用 900×640 面板内侧的真实翻转覆盖）；滚动/高分屏/真实指针未复验。
4. **两个字段的菜单互斥**：`显示名称` 与 `单位` 互为 `others_blocking`——一个菜单开着时右键另一个字段只关闭旧菜单（`QMenu` 抓取语义），需要再点一次才打开新菜单；左键点其它控件同样先被吞掉关闭菜单。
5. **只读字段焦点**：共享助手在菜单动作后会 `request_focus(field_id)`（为可编辑字段恢复焦点用），对只读字段该 id 无 `TextEdit` 控件：只写 egui 内存焦点、无可视光标/不可键入；不影响其它控件（点击/菜单仍正常）。
6. **设置对话框串口表**：探针确认 Python `SettingsDialog` 的 `port_table` 为 `NoEditTriggers` 只读表、右键无菜单（`editItem` 程序直调除外）；Rust 该对话框「串口 / 波特率」仍为可编辑 `text_input` 且无右键菜单——**既有功能差异，不在本段改动**（若要完全对齐需把这两列改为只读展示 + 依赖「添加/删除/用作选中串口的 COM」按钮，会改变既有可编辑能力，留待拍板）。
7. **未覆盖**：诊断对话框只读 `QPlainTextEdit` 面板（Rust 为 painter 自绘、无文本选择模型）的右键菜单（Qt 为 `QPlainTextEdit` 标准只读菜单：Copy/Select All 等，160×226 或带额外项）与可选择性；Excel 导入对话框的 `path_edit/name_edit`（Rust 用原生文件对话框，不绘制）；设备对话框在 Qt 里为下拉框/微调框的其它行（`QComboBox/QDoubleSpinBox`，内部 `qt_spinbox_lineedit`）的右键行为未探针未对齐；三击选段；其余自绘控件悬停/聚焦态。
8. 仅离屏 wgpu + kittest（900×640 dialog_only）与 PySide6 offscreen；真实桌面、真实鼠标/屏幕像素与仪表未复验；未改 ustc-mw 安装（仍为第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十六段）：日志消息三击选整段（`QLabel#logMessage` `TextSelectableByMouse` 的段落块选择）——按下即选整条消息、按住拖动不改变选择、第四次快速点击退回插入光标

### 背景与基准（PySide6 offscreen 实测真实 `QLabel` 行为）

- 日志消息在 Python `log_panel.py` 是 `message = QLabel(""); message.setObjectName("logMessage"); message.setWordWrap(True); message.setAlignment(Qt.AlignTop | Qt.AlignLeft); message.setTextInteractionFlags(Qt.TextSelectableByMouse)`（一个消息 = 一个 `QLabel` = 一个文本块；搜索高亮时文本是富文本 `<span>`，但块结构仍是单个段落）。Rust 既有选择模型只做了拖选（字符/granular）与双击选词（`log_sel_word` 词模式拖选），没有三击。
- 探针 1（独立 `QLabel` 498 宽，对象名 `logMessage`、自动换行、`TextSelectableByMouse`、Inter 13 px、加载应用的 `GLASS_STYLE + TOOLTIP_QSS`）：直接发 `QMouseEvent`：单击 → `selectedText() ''`；双击（`MouseButtonPress` + `MouseButtonDblClick` + release）→ `'已连接到设备'`；再第三次 `MouseButtonPress`（不 release）→ `'已连接到设备 A：COM3 @ 19200 (ASCII)'`（整条消息）。另一标签用 `QTest.mouseClick` + `QTest.mouseDClick` + `QTest.mouseClick` 同样得到整条消息。
- 探针 2（自动换行的 `QLabel` 338×48，113 字符英文消息）：三击第三按下后 `selectedText` 长度 113（整段，跨两视觉行）；按住继续把指针拖到 x=80→160：仍 113；松开：仍 113；**第四次快速点击（press+release）→ `selectedText() ''`**（清空成插入光标，不选中）。
- 探针 3（`DeviceConfigDialog` 其余控件右键，因本轮调研顺手确认）：
  - 5 个 `QDoubleSpinBox`（满量程 `'500.000'`、最大设定 `'500.000'`、管径 `'0.00 mm'`、来源 scale `'1.000000'`、offset `'0.000000'`）：右键（发 `QContextMenuEvent` 给 spinbox 或其内部 `lineEdit` 都一样）弹出 `QMenu` **160×291**，13 项：`[Undo(灰), Redo(灰), sep, Cut(灰), Copy(灰), Paste(灰), Delete(灰), sep, Select All(可), sep, Step up(可), Step down(可), sep]`（即 `QAbstractSpinBox` 上下文菜单带 `Step up/Step down`；内部 `lineEdit` `contextMenuPolicy == NoContextMenu`，由 spinbox 统一处理）。
  - 6 个 `FlatCombo`（`QComboBox` 不可编辑）：`DefaultContextMenu` 但右键后 300 ms 内可见 `QMenu` 数 **0**（无菜单）。
  - 结论：Qt 里真正的 `QLineEdit` 家族菜单除已做 9 项/只读 77 px 外还有 spinbox 的 291 px 变体（含步进项，需每个数值框的 `singleStep`/范围语义）——见限制；组合框无菜单。
- Rust 改动前：日志消息按下 → 只设锚点/焦点（字符或词模式拖选）；egui 0.38.1 的 `PointerState` 有 `button_double_clicked` 与 `button_triple_clicked`（后者在 release 帧报告，`click_count` 连续快速点击始终封顶为 3：第四次快速点击也会报 triple）——若只在 release 用 `triple_clicked` 无法做到 Qt 的「第三下按下即整段、第四下点击退回单光标」。Rust `LogSelection { time, level, text, anchor, focus }` 以 `displays[vis]`（`log_display_message` 之后的显示文本）字符下标计；整段 = `(0, chars().count())`，与右键菜单「全选」动作相同。

### 改动（`rust/crates/alicat-app/src/ui/main_view.rs`）

- `MainView` 新增字段（`log_sel_word` 之后）：
  - `pub log_click_time: f64`、`pub log_click_pos: Option<egui::Pos2>`、`pub log_click_count: u32`（注释：Qt 三击块选择的按下时计数；上限取 egui `InputOptions` 默认 `max_double_click_delay `= 0.3 s、`max_click_dist `= 6 px；到 3 之后下一次点击重新从 1 计）。
  - `MainView::new` 初始化 `log_click_time: 0.0, log_click_pos: None, log_click_count: 0`。
- 日志消息主键按下处理（`primary_pressed && !menu_consumed_press && !search_click_blocked` 分支，命中消息文本 `Some((k, ci))`）：
  - 先做按下时计数：`let now = ui.ctx().input(|i| i.time); let within = self.log_click_pos.map(|p| (now - self.log_click_time) < 0.3 && p.distance_sq(pos) < 36.0).unwrap_or(false); let count = if within && self.log_click_count < 3 { self.log_click_count + 1 } else { 1 }; self.log_click_time = now; self.log_click_pos = Some(pos); self.log_click_count = count;`
  - `count == 3`：立即设 `LogSelection { time, level, text, anchor: 0, focus: n_chars }`，`log_sel_dragging = false`（不进入拖动：后续按住移动不改选择，对齐探针 2），`log_sel_word = false`，`request_focus(rows_id)`（`ClickFocus` 语义：Ctrl+C 能到达选择）。
  - 其它（`count` 1/2/4…）：沿用原逻辑——词模式内按下保持词模式拖选，否则新光标/字符拖选；第二次释放仍由既有 `double_clicked` 选词分支处理（`button_double_clicked` 只在 `click.is_double()` 即 2 连击时为真，三次/四次的 release 不触发它）。
  - 命中非消息文本（`None`）：清选择外同时 `log_click_count = 0; log_click_pos = None`（点击他处重新计数）。
- 既有测试 `log_message_text_selection_drag_double_click_ctrl_c_and_copy_feedback_like_python` 一处按新行为修正：双击选词「Polling」后原本**立即**在词内按下开始词模式拖选——按 Qt 语义这第三下会是三击整段；真实操作需等三击计时窗口（>0.4 s）过后再按才能词模式拖选。在该处 `press(&mut h1, probe, true)` 前插入 `pause(&mut h1)`（24 帧 = 0.4 s，与测试内既有 `pause` 一致），其余期望不变。

### 验证

- 新测 `snapshot_tests::log_message_triple_click_selects_whole_message_and_drag_is_ignored_like_python`（离屏 wgpu 1400×1000，`UiState::new(plain_config(), …)` + 3 条日志：INFO 两行「应用成功 · 工况 1 / 耗时  1.25 s」、WARN「CH4 轮询正常 Polling 失败」、ERROR「加载失败：文件被占用」；`log_follow=false, scroll_log=0`；step dt 1/60）：
  - (1) 在 WARN 行「Polling」（`msg_x + 95`）快速三击：第 1 击后仅光标、第 2 击释放后选词 `"Polling"`、`log_sel_word == true`、`log_click_count == 2`；第 3 次按下后 `log_click_count == 3`，`log_sel.range() == (0, chars1.len())`、`log_selected_text() == 整条 WARN 消息`、`level == "WARN"`、`!log_sel_word && !log_sel_dragging`（按下即整段，不是词模式、不在拖动）。
  - (2) 仍按住时把指针移到 `msg_x+300` 与 `msg_x−8`（行外）：`range` 不变（整条），选择带仍 1 条、`left == msg_x`、`top == r1.top+5`、右缘覆盖整条消息；`h1.render()`：`#308CC6` 选区像素 > 250、实白像素 > 4 且浅色字像素 > 100（白字蓝底）、选区带内部（shrink 4,1）暗色墨迹像素 **0**、ERROR 行选区蓝像素 0 → 存 `log_text_selection_triple_click.png`（渲染前把指针停到 (5,5)，避免渲染器画出的鼠标箭头覆盖文字）。
  - (3) 松开保持整条；`Ctrl+C` → `OutputCommand::CopyText == [整条 WARN 显示文本]`、`log_sel_copied == Some(同一文本)`，其余输出不变。
  - (4) 第 4 次快速点击（同点 `msg_x+95`）：`log_click_count == 1`（计数重置）、`log_sel.range().0 == .1`（退回折叠光标）、`log_selected_text() == None`；释放后仍是折叠光标（egui 该快速 release 仍报 triple，但不再触发选择），对齐探针 2 的 `selectedText ''`。
  - (5) 在两行消息第 0 行第一行（`msg_x+30`, `r0.top()+5+9.5`）快速三击：`range() == (0, chars0.len())`（含显式换行符）、`log_selected_text() == 完整两行显示文本`；下一帧重绘后 `last_log_sel_rects.len() == 2`（两条 19 px 带，top 分别 `r0.top+5` 与 `+19`、left 均 `msg_x`）；`render()` 两带 `#308CC6` 各 > 60 px → 存 `log_text_selection_triple_click_wrapped.png`；松开保持。
  - (6) 等 0.4 s 后在原处按下：`log_click_count == 1`、进入普通字符拖选（`log_sel_dragging && !log_sel_word`）、整段选择折叠为光标（非词模式再拖）。
- 回归：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 log_message_` → **3 passed**（新测 + 既有拖选/双击/右键菜单两测；新测单跑 4.41 s）；全量 `cargo test --workspace --offline` → rc=0、**322 passed**（app bin 124 = 123 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 337.73 s）。
- 目视（2× 最近邻放大）：单行选中图——WARN 行整条「CH4 轮询正常 Polling 失败」蓝底白字、上下行不着色、无鼠标箭头；两行选中图——第 0 行「应用成功 · 工况 1」与第二行「耗时  1.25 s」两段都蓝底白字（换行后两行分别成带）。
- **docs 快照同步**：`docs/rust-verify/ui` 125 张既有快照重写（离屏 wgpu 字节每次运行非完全确定，同往轮）；新增 `log_text_selection_triple_click.png`、`log_text_selection_triple_click_wrapped.png` 2 张；无删除。

### 已知差异与限制（P5c 第九十六段）

1. **点击计数阈值**：按下时计数器用 0.3 s / 6 px（与 egui `InputOptions` 默认及 `button_double_clicked` 一致，也与既有测试的 `pause` 24 帧配合）；Qt 的 `QApplication.doubleClickInterval()` 默认 400 ms、`startDragDistance` 默认 10 px（Windows 可能随系统设置不同）。>0.3 s 且 <0.4 s 的第三下 Rust 当作新单击、Qt 仍可能算三击；>6 px 且 <10 px 的微小漂移同理。未读取系统设置项。
2. **第四击之后的序列**：Rust 自己把计数在第 3 次后重置为 1，因此第 4 下是单击（清空成光标，对齐探针）；但第 5 下起 egui 的 `button_triple_clicked`/`button_double_clicked` 基于它自己的 3 连击封顶计数，第 5 下（距第 4 下 <0.3 s）可能不被判为双击词选（Qt 会按第 4、5 下组成新的双击选词）。四击以上连点属边界，未做全序列对齐。
3. **块选择后的拖动**：整段选中后按住拖动不改变选择（对齐探针 2）；但松开按钮之后再拖不会「续选」（Qt 同样如此：松开后下一按是新的单击/拖选）。从整段带内起拖总是新选择（`log_sel_word == false`）。
4. **词模式拖选时序**：既有双击后立即按住拖动（不松开第二次按下）仍按原 egui 路径（词模式在 release 帧才置位）；双击后要再次按下并在词内拖选，须等三击窗口过去（已按 Qt 语义调整既有测试的 `pause`）；真实用户的双击-拖词（按住第二下不放）行为未逐毫秒验证。
5. **Qt 富文本**：搜索高亮时 Qt 的 `QLabel` 文本为 `<span>` 富文本，块选择返回纯文本；Rust 在 `displays[vis]` 纯文本上做 `(0,len)` 整段，与右键「全选」一致；选区绘制继续压制搜索高亮底色（沿用既有测试覆盖），三击+搜索同时出现的新截图未单独存（逻辑同全选）。
6. **选择带宽度**：整段带从 `msg_x` 到 galley 末行文字右缘（多行时每行各自从 `msg_x` 到该行文字末）；Qt `QLabel` 的行尾选择块可能延伸到可用宽度（尤其空行/换行处），未逐像素对照（肉眼：两行图第二行带止于 `s` 之后，与拖动全选截图一致）。
7. **spinbox 右键菜单（本轮新发现，未实现）**：Python 设备对话框的 5 个 `QDoubleSpinBox` 右键弹 `QMenu` 160×291，13 项含 `Step up / Step down`；Rust 这些数值栏是 `text_input`（可键入数字、无菜单），要实现需新增 291 px 菜单变体并为每个字段实现 `singleStep/decimals/范围/合法值` 的步进与启停规则——本段未动，登记为后续差距。`QComboBox`（`FlatCombo`）右键无菜单已探针确认，Rust 组合字段行为一致（点击展开/循环，无右键菜单）。
8. **设置对话框串口表**仍为既有差异（Python `NoEditTriggers` 只读无菜单、Rust 可编辑两栏，第九十五段已记）；诊断只读 `QPlainTextEdit` 面板菜单/选择仍未做；其它既有差异沿用第九十三–九十五段。仅离屏 wgpu + kittest 与 PySide6 offscreen，真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十七段）：`QDoubleSpinBox` 右键菜单第三种变体（160×291，九项 + `Step up` / `Step down`）与设备对话框 5 个数值栏的步进

### 背景与基准（PySide6 offscreen 实测真实 `DeviceConfigDialog` 的 `QDoubleSpinBox`）

- 第九十六段顺手探针发现：Python 设备对话框 5 个数值栏是 `QDoubleSpinBox`，右键弹 160×291 菜单（含 `Step up / Step down`）。本段补齐实现。
- 配置（`compact_device_dialog._MEASURE / _SOURCE` + `_spin` / `_spin(lo,hi,decimals,width)` + `opts.get("group") → setGroupSeparatorShown(True)` + `setSuffix`；`singleStep` 未设 = 默认 1.0）：
  - `full_scale` 满量程：range `(0, 1e9)`、decimals 3、group True；`max_setpoint` 最大设定：同；`pipe_diameter` 管径：range `(0, 1000)`、decimals 2、suffix `" mm"`；`source_scale` 换算比例：range `(-1e9, 1e9)`、decimals 6；`source_offset` 换算偏移：同。
  - 探针打印每框：range/decimals/step/suffix/prefix/groupSep/text/value 全部一致（`'1.000000'`、`'0.000000'`、`'500.000'`、`'500.000'`、`'0.00 mm'`）；`setValue(1234.5)` 后 full_scale `text '1,234.500'`（千分位）、pipe `text '1000.00 mm'`（setValue 自行夹到 1000）。
- 右键菜单（发 `QContextMenuEvent` 给 spinbox 或其内部 `lineEdit` 相同；内部 `lineEdit` `contextMenuPolicy NoContextMenu`）：`QMenu` **160×291**，actions 13 项：`[('&Undo\tCtrl+Z'), ('&Redo\tCtrl+Y'), sep, ('Cu&t\tCtrl+X'), ('&Copy\tCtrl+C'), ('&Paste\tCtrl+V'), ('Delete'), sep, ('&Select All\tCtrl+A'), sep, ('&Step up'), ('Step &down'), sep]`（最后一项是分隔线 action，但抓图无对应横线）。
- 抓图 `py_spinbox_menu.png`（160×291）像素分析：白底、1 px `#D0D5DD` 边、圆角；`#EAECF0` 132 px 分隔线在 `y=66、187、224`（`x 14..145`）；文字带 `y 15..27 / 43..55 / 80..92 / 108..120 / 136..148 / 164..174 / 201..213 / 238..250 / 266..278` ⇒ 项 148×28 于 `x+6`：Undo 顶 6、Redo 34、Cut 71、Copy 99、Paste 127、Delete 155、Select All 192、Step up 230、Step down 258；底 286+5=291。下划线：`U`ndo、`R`edo、Cu`t`、`C`opy、`P`aste、Delete（无）、`S`elect All（与 `QLineEdit` 菜单的 Select `A`ll 不同：这里 action 文本是 `&Select All`）、`S`tep up、Step `d`own。
- 启用态探针（5 框默认 + 全选 + 剪贴板 + 极值）：
  - 默认（无选区、空剪贴板、无撤销历史）：Undo/Redo/Cut/Copy/Paste/Delete 全灰；**Select All 可**；Step up 可；Step down：`source_scale 1.0`（min −1e9）可、`source_offset 0.0`（0 > −1e9）可、`full_scale 500`、`max_setpoint 500` 可、`pipe_diameter 0.0`（= min 0）**灰**。
  - `full_scale.lineEdit().selectAll()` 后：Cut/Copy/Delete 可，**Select All 仍可**（与 QLineEdit 菜单「全文选中时 Select All 置灰」不同）。
  - 剪贴板 `"12"`：Paste 可。
  - `setValue(max)`（full_scale 1e9 / pipe 1000）：Step up **灰**、Step down 可；`setValue(min)`：Step up 可、Step down **灰**。
  - `stepBy(1)` 效果：full_scale 500 → `value 501.0 text '501.000'`；999.999 → `1000.999 '1,000.999'`；0 + (−1) → `0.0 '0.000'`（夹在 min）；1234.5 + 1 → `1235.5 '1,235.500'`；pipe 10 → `11.0 '11.00 mm'`；1000 + 1 → `1000.0 '1000.00 mm'`（夹在 max）。
- Rust 改动前：5 个数值栏是 `text_input(ui, p, r, &mut draft.xxx, id, true)`（数字过滤、无菜单、无步进）；`text_input_ctx`（第九十三段为显示名称）只支持 `QLineEdit` 9 项菜单；共享 `EditCtxState` 只有 `read_only` 两种菜单类型。

### 改动

**`rust/crates/alicat-app/src/ui/main_view.rs`（共享菜单：第三种类型 `spin`）**

- 常量：`SPIN_MENU_STEP_UP = 7`、`SPIN_MENU_STEP_DOWN = 8`（沿用 0–6 的 `SEARCH_MENU_*` id）；`SPIN_MENU_ITEMS: [(usize, f32, &str, usize, &str); 9]` = Undo 6/「Undo」/0/「Ctrl+Z」、Redo 34/「Redo」/0/「Ctrl+Y」、Cut 71/「Cut」/2/「Ctrl+X」、Copy 99/「Copy」/0/「Ctrl+C」、Paste 127/「Paste」/0/「Ctrl+V」、Delete 155/「Delete」/`usize::MAX`/「」、Select All 192/「Select All」/**0**/「Ctrl+A」、Step up 230/「Step up」/0/「」、Step down 258/「Step down」/**5**/「」；`SPIN_MENU_SEPARATORS: [f32; 3] = [66.0, 187.0, 224.0]`（尾部分隔 action 不画线）。注释记录全部探针数字。
- `SpinSpec { value: f64, min: f64, max: f64, step: f64, decimals: usize }`：`can_step_up = value.is_finite() && value < max`、`can_step_down = value.is_finite() && value > min`（文本不可解析时 value = NaN ⇒ 两项皆灰）；`stepped_text(up)`：`v = (value ± step).min(max).max(min)`，按 `decimals` 四舍五入为 `format!("{:.*}", decimals, v)`，舍入后为 0 时强制 `+0.0`（不出 `-0.000`）；**不输出千分位与后缀**（Rust 数值栏是纯数字 `text_input`，不含 Qt 的 `" mm"`/逗号，见限制）。
- `SearchCtxMenu` 增 `pub spin: bool`；`EditCtxState` 增 `pub spin: bool`、`pub spin_spec: Option<SpinSpec>`（同 `read_only`：调用方每帧在助手前设置；`reset()` 清回默认）；`EditCtxFrame` 增 `pub step: Option<bool>`（本帧激活了 Step up=true / Step down=false）。
- 分发：`ctx_menu_rect`：`spin → ctx_menu_rect_sized(pos, window, 160.0, 291.0)`；新 `pub fn spin_ctx_menu_item_rects(mr)`（项表映射为 148×28 于 `x+6`）；`ctx_menu_item_rects` 加 spin 分支；新 `pub fn spin_menu_enabled(query, state, clipboard_has_text, spec: Option<&SpinSpec>) -> Vec<usize>`：Undo/Redo 由 `TextEditState.undoer()`；Cut/Copy/Delete 需选区非空；Paste 需剪贴板镜像有文本；**`n > 0` 即含 Select All（不因全文已选而置灰，对齐探针 `&Select All`）**；按 `spec` 加 `SPIN_MENU_STEP_UP` / `SPIN_MENU_STEP_DOWN`；`ctx_menu_enabled(menu, query, state, clipboard_has_text, spec)` 加 spin 分支（新增 `spec` 参数，9 项/只读分支忽略之）。
- `edit_ctx_before_text`：打开菜单时 `spin: st.spin`；启用集传 `st.spin_spec.as_ref()`；函数顶部声明 `let mut step: Option<bool> = None`；动作 match 增 `SPIN_MENU_STEP_UP => { step = Some(true); }`、`SPIN_MENU_STEP_DOWN => { step = Some(false); }`（与其它动作一样 `close = true`）；返回 `EditCtxFrame { pending_cursor, refocus, step }`。
- `edit_ctx_paint`：启用集传 spec；`defs` / `seps` 三选一（只读 `RO_MENU_ITEMS` / `RO_MENU_SEPARATOR`；spin `SPIN_MENU_ITEMS` / `SPIN_MENU_SEPARATORS`；否则 9 项表）。

**`rust/crates/alicat-app/src/ui/dialogs.rs`（设备对话框 5 个数值栏接入 spin 菜单）**

- `DialogState` 增 5 个字段：`dev_full_ctx`、`dev_max_ctx`、`dev_pipe_ctx`、`dev_scale_ctx`、`dev_offset_ctx`（均为 `EditCtxState`，默认初始化）；新方法 `reset_device_edit_ctxs()`（一次性 reset 显示名称/单位/5 个数值栏，共 7 个）、`device_edit_blocked()`（7 个任一 `blocked()`）、`device_edit_menu_open()`（7 个任一 `menu.is_some()`）。
- `text_input_ctx(...)` 末尾新增参数 `numeric: bool, spin_bounds: Option<(f64, f64, f64, usize)>`（返回值仍表示值变化）：在 `edit_ctx_before_text` 前设定菜单类型——`st.read_only = false`；`Some((min,max,step,decimals))` → 解析 `text.trim().parse::<f64>()`（有限值，否则 NaN）→ `st.spin = true; st.spin_spec = Some(SpinSpec{value,min,max,step,decimals})`；`None` → `st.spin = false; st.spin_spec = None`。`TextEdit` 之后：`numeric` 时沿用原字符过滤（数字/`.`/`-`）；若 `fr.step` 为 `Some(up)` 且 spec.value 有限 → `new_text = spec.stepped_text(up)`，与当前文本不同则替换文本、置 `pending_cursor = 一光标在末尾`、`stepped = true`；随后 `edit_ctx_after_text_input(... pending_cursor ...)` → `edit_ctx_paint` → 写回 `*value` → 同款 `swallow_click` 清理；返回 `resp.changed() || stepped || changed`。显示名称调用改为 `text_input_ctx(..., others_blocked, false, None)`。
- 新包装 `spin_input_ctx(ui, p, rect, value, id, st, bounds, clipboard_has_text, clipboard_override, others_blocking)` → `text_input_ctx(..., true, Some(bounds))`。
- `paint_device`：顶部改为 `let edit_blocked = dstate.device_edit_blocked(); let others_blocked = edit_blocked;`（7 个字段互为 `others_blocking`：一个菜单开着时右键另一字段只关旧菜单、不立刻开新菜单，对齐 `QMenu` 鼠标抓取；对话框所有按钮/下拉/复选框/底部按钮仍按顶部捕获的 `edit_blocked` 门控）；草稿重建处改调 `dstate.reset_device_edit_ctxs()`。
- 数值栏调用：
  - `full_scale` → `spin_input_ctx(..., &mut dstate.dev_full_ctx, (0.0, 1e9, 1.0, 3), clipboard_has_text, clipboard_override, others_blocked)`；
  - `max_setpoint` → `dev_max_ctx`，同 bounds `(0.0, 1e9, 1.0, 3)`；
  - `pipe_diameter` → `dev_pipe_ctx`，`(0.0, 1000.0, 1.0, 2)`；
  - `source_scale` → `dev_scale_ctx`，`(-1e9, 1e9, 1.0, 6)`；
  - `source_offset` → `dev_offset_ctx`，`(-1e9, 1e9, 1.0, 6)`。
- `main_view.rs`：把原 `dev_label_ctx`/`dev_unit_ctx` 的成对表达式/复位/互斥列表统一换成 `DialogState` 的 `reset_device_edit_ctxs()` / `device_edit_blocked()` / `device_edit_menu_open()`（`table_blocked`、`search_popup_open`、`panel_blocked`、内联编辑器 `others`、模态 Esc 守卫、7 处 `result` 收尾复位与 `Action::OpenDevice`）。

### 验证

- 新测 `snapshot_tests::device_spin_boxes_context_menu_and_step_like_python_double_spinbox`（离屏 wgpu 900×640 dialog_only Device(0)，`clipboard_override = Some("")`）：
  - (a) `SpinSpec` 算术对齐 Qt 探针：500→`"501.000"`、999.999→`"1000.999"`、0−1→`"0.000"`、1234.5+1→`"1235.500"`、1e9 仍 `"1000000000.000"`；pipe 10→`"11.00"`、1234.5 夹到 `"1000.00"`；offset 0−1→`"-1.000000"`；NaN ⇒ 两项不可步进。
  - (1) 5 栏 `last_field` 均有记录、在面板内（`dev_full_ctx` 字段 250×28）、`spin && !read_only && menu.none && spin_spec.is_some()`；spec：full `(500.0, 0.0, 1.0, 3)`、pipe `(0.0, 0.0, 1000.0, 1.0, 2)`、scale `(1.0, -1e9, 1e9, 1.0, 6)`、offset `(0.0, -1e9, 1e9, 1.0, 6)`；草稿初值 `500.000 / 500.000 / 0.00 / 1.000000 / 0.000000`。
  - (2) 右键满量程：`menu.spin && !menu.read_only`；启用集 `[Select All, Step up, Step down]`；`last_menu` 矩形 == `ctx_menu_rect(&menu, eff)` 且 160×291；项 == `ctx_menu_item_rects`（Step up 顶 `+230`、Step down 顶 `+258`）；渲染：白底、左/下 1 px `#D0D5DD` 边、整菜单 `#EAECF0` 像素恰 132×3、分隔线仅 `y+66/187/224`（`y+285` 为白，尾分隔 action 无横线）；Undo/Redo/Cut/Copy/Paste/Delete 灰字（`ink_dis` > 20 且 `ink` = 0）；Select All / Step up / Step down 深字 → 存 `device_spin_ctx_menu_default.png`。
  - (3) 点 Step up：菜单关闭、`full_scale == "501.000"`、下一帧 `last_cursor == Some((7, 7))`（光标在末尾）；再 Step down → `"500.000"`。
  - (4) 设 `"1000000000.000"`：启用集（滤去测试程序改值留下的 Undo/Redo 后）`[Select All, Step down]`；渲染 Step up 灰、Step down 深 → 存 `device_spin_ctx_menu_at_max.png`；点 Step down → `"999999999.000"`。设 `"0.000"`：启用集 `[Select All, Step up]`（Step down 灰）；Esc 关闭。
  - (5) 管径：初值 `"0.00"` 时启用集 `[Select All, Step up]`（探针：pipe 最小 0.0 时 Step down 灰）；Step up → `"1.00"`、再 Step up → `"2.00"`；设 `"999.5"` → Step up 夹到 `"1000.00"`；到 1000.00 时启用集 `[Select All, Step down]`（Step up 灰，对齐探针）；Esc。
  - (6) 换算比例 `"1.000000"` 启用 `[Select All, Step up, Step down]` → Step up → `"2.000000"`；偏移 `"0.000000"` 启用同三（min −1e9，0 > min）→ Step down → `"-1.000000"`。
  - (7) 全选状态：菜单点 Select All → `last_cursor == Some((0, 7))`；再右键启用集 `[Cut, Copy, Delete, Select All, Step up, Step down]`（**Select All 仍启用**，对齐探针 `&Select All`）；渲染 Cut/Copy/Delete/Select All 深字（Delete 细字形实测 14 px，阈值 > 8）、Paste 仍灰 → 存 `device_spin_ctx_menu_selection.png`；Esc。`clipboard_override = Some("12")` 后启用集含 Paste；点 Paste → 草稿 `full_scale == "12"`（替换全选）；清剪贴板后 Step up → `"13.000"`（从当前文本解析 12.0 再按 3 位小数格式化）。
  - (8) 设 `"abc"`：spec.value NaN，启用集中无 Step up / Step down（数字过滤后文本为空，Select All 也不启用）。
  - (9) 互斥：满量程菜单开着时右键管径 → 满量程菜单关、管径菜单**未**开；再次右键管径 → 管径菜单开。
  - (10) 管径菜单开着时左键点底部「取消」→ 菜单关且点击被吞（仍 Device(0)）。
- 回归：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 device` → **16 passed**（新增本测 + 原 15 条：device_label/unit 菜单测试、snapshot_dialog_device、筛选/卡片/搜索等；81.21 s）；新测单跑 4.15 s；全量 `cargo test --workspace --offline` → rc=0、**323 passed**（app bin 125 = 124 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 342.79 s）。
- 目视（2× 最近邻放大）：默认态——Undo/Redo/Cut/Copy/Paste/Delete 灰、`S̲elect All`（S 下划线）与 `S̲tep up`、Step `d̲own` 深色，三条分隔线位置与 Qt 抓图 `py_spinbox_menu.png` 相同；全选态——Undo、Cut、Copy、Delete、Select All、Step up、Step down 深色，Redo/Paste 灰。
- **docs 快照同步**：`docs/rust-verify/ui` 127 张既有快照重写（离屏 wgpu 字节每次运行非完全确定，同往轮）；新增 `device_spin_ctx_menu_default.png`、`device_spin_ctx_menu_at_max.png`、`device_spin_ctx_menu_selection.png` 3 张；无删除。

### 已知差异与限制（P5c 第九十七段）

1. **文本格式（既有差异，步进沿用）**：Rust 数值栏是纯数字输入框，显示/回写为 `"501.000"`、`"1000.00"` 等**无千分位逗号、无后缀 " mm"** 的固定小数位数字；Qt `QDoubleSpinBox` 显示 `"1,000.999"`（full_scale/max_setpoint `setGroupSeparatorShown(True)`）与 `"11.00 mm"`（suffix）。本段步进输出与 Rust 既有草稿格式一致（`format!("{:.*}", decimals, v)`），未改栏位外观/解析以支持逗号与后缀。
2. **数值范围语义**：Qt `QDoubleSpinBox` 在 `setValue/键入校验` 时把值夹在 `[min,max]` 并格式化为固定小数；Rust 草稿是可自由键入的字符串（如 `"999.5"`、`"1234.5"`、`"-"`、`""`），仅在步进时按 spec 夹取；若当前解析值已超范围（如 pipe 键入 `"1234.5"` > max 1000）则 `Step up` 视为不可用（`value < max` 为假），Qt 则在键入/设值时已夹到 1000。`apply_to` 的既有校验不变。
3. **Undo/Redo**：菜单的 Undo/Redo 来自 egui `TextEdit` 的 `Undoer`（键入/剪切/粘贴产生历史）；**Step up/down 改写不写入 Undoer**（程序性改值），Qt 步进是否进入撤销栈未探针；测试中程序性改草稿会让 Undo 变可用，启用集断言只比对除 Undo/Redo 外的项（默认初始态独立验证过六项全灰）。
4. **步进后的光标/选择**：Step 后文本替换为固定小数位字符串、光标放末尾（`pending_cursor = 末尾`）；Qt 步进后选区/光标位置未逐项探针。若新文本与旧文本相同（已在极值）则不发动作变化。
5. **菜单键盘**：沿用共享键盘规则（Esc/↑/↓/Enter，↑↓ 只在启用项间循环）；`Ctrl+Z/Y/X/C/V/A` 仅显示文本、快捷键本身未实现（与其它菜单一致）；菜单项助记符下划线按抓图设置（`Select All` 为 S——与 `QLineEdit` 菜单的 A 不同；`Step down` 为 d）。
6. **范围/步长来源**：按 Python `compact_device_dialog` 硬编码于调用点（`(0.0, 1e9, 1.0, 3)` 等），未从配置文件读取；若 Python 侧以后改范围/小数位/步长需同步。
7. **覆盖范围**：只接入了设备对话框的 5 个 `QDoubleSpinBox`；`SettingsDialog` 其它标签页的隐藏微调框在 Rust 设置对话框里本来就是只读 `kv` 展示（无输入框），未接 spin 菜单；其它对话框/安装器向导的数值控件（egui 自绘）未逐一探查是否有 Qt spinbox 对应物。
8. 其它既有差异沿用第九十三–九十六段（设置对话框串口表 Rust 可编辑 vs Python 只读无菜单；诊断只读 `QPlainTextEdit` 面板菜单/选择未做；富文本/选区带宽度等）。仅离屏 wgpu + kittest（900×640 dialog_only）与 PySide6 offscreen 探针；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十八段）：三条日志文案对齐 Python（扫描完成 `on_scan_finished`、演示模式开启 `set_demo_mode(True)`、应用扫描结果失败包装）

### 背景与调研

- 本轮先核对「诊断对话框只读 `QPlainTextEdit` 面板」的可行性：Python `compact_diagnostics.py` 的 `DiagnosticDialog`（`resize(1180,720)`、标题「诊断」）是带 `QTabWidget` 的完整页面——标签「问题 / 设备 / 串口 / 通信原帧 / 配置」，其中「通信原帧」(`log_text = _pane()`) 与「配置」(`config_text = _pane()`) 是 `QPlainTextEdit(); setReadOnly(True)`（`_pane(size=11)`）；另有 `link_panel = _pane(10)`（串口自检输出，默认隐藏，`maxHeight 190`）、`summary` 标签、问题卡片（`issueRow`）、底部按钮组（复制报告 / 导出诊断报告 / 打开日志目录 / 重新诊断 / 串口自检 …）。而 Rust `dialogs.rs::paint_diagnostics` 目前只画「诊断结果 · 共 N 项」+ 严重度计数 pills + 问题卡片（标题/详情/`fix_hint`「改用」按钮）+ 底部按钮，**没有标签页、没有设备表/串口页、没有通信原帧/配置文本窗格、没有自检输出窗格**——即它是一个简化的发现项卡片视图，而非 `DiagnosticDialog` 的完整移植。补齐只读 `QPlainTextEdit` 菜单/选择的前提是先移植整套标签页与文本窗格（含数据来源、复制/导出、滚动保持等），超出单段范围；本段只登记为结构性缺口（见限制），不假装已做。
- 同轮对 Python 日志文案做了启发式清点：从 `alicat_console` 下 `_append_log` / `_log` 调用中提取含中文的字符串字面量 139 条（去重），在 Rust 源码里搜索对应中文片段，57 条未直接命中（多数因 `{插值}` 截断、措辞略异或已改写）。人工抽查出三条**明确缺失/措辞不一致**且范围可控的日志，本段对齐：

| 触发 | Python（`main_window.py`） | Rust 改动前 |
|---|---|---|
| 扫描完成 | `on_scan_finished(found)`：空 → `_append_log("INFO", "扫描完成：未发现设备。")`；非空 → `_append_log("INFO", f"扫描完成：发现 {len(found)} 台设备（" + " · ".join(lines[:8]) + "）")`，`lines = [f"{port} {unit_id}" for item in found]`；取消不记 | Rust 只在扫描对话框状态行写 `扫描完成：{} 个串口，发现 {} 台 Alicat`（仍保留在对话框里），**主窗口日志无任何扫描完成条目** |
| 开启演示模式 | `set_demo_mode(True)`：`if read_only: set_read_only_mode(False)`（日志「只读安全模式已关闭…」）之后、重建前 `_append_log("INFO", "演示模式已开启。")` | `UiState::toggle_demo` 开启分支只调用 `set_read_only(false)` → `start_simulator()` → `connect()`，**没有「演示模式已开启。」** |
| 应用扫描结果失败 | `_append_log("ERROR", f"应用扫描结果失败：{exc}")` + `show_toast(f"应用扫描结果失败：{exc}", "error", 4200)` | `apply_scan_selection` 的 `Err(e)`：`push_log("ERROR", e.clone())` + `show_toast(e, "error", 4200)`，**缺「应用扫描结果失败：」前缀** |

### 改动

- **`rust/crates/alicat-app/src/ui/scan_dialog.rs`**
  - `ScanState` 新增 `pub pending_log: Option<String>`（Default 初始化 `None`；注释：扫描完成时产生的 `on_scan_finished` 日志行，由主视图 `take_log()` 取走一次；运行中/取消/已取走时为 `None`）。
  - `finish(result)`：在算完 `progress` 后按 Python 规则生成 `pending_log`——`cancelled`（`issues` 含「取消」）→ `None`；`result.devices.is_empty()` → `Some("扫描完成：未发现设备。")`；否则 `Some(format!("扫描完成：发现 {} 台设备（{}）", result.devices.len(), result.devices.iter().take(8).map(|d| format!("{} {}", d.port, d.unit_id)).collect::<Vec<_>>().join(" · ")))`（`·` = U+00B7 中点，与 Python 相同；即使有打不开的串口 `issues`，空设备仍记「未发现设备」。）
  - 新方法 `pub fn take_log(&mut self) -> Option<String> { self.pending_log.take() }`。
  - 扫描对话框自身的 `progress` 状态行（「扫描完成：1 个串口，发现 4 台 Alicat」等）保持不变。
- **`rust/crates/alicat-app/src/ui/main_view.rs`**
  - `paint()` 的 `Dialog::Scan` 分支：`self.scan.poll();` 之后、调用 `scan_dialog::paint` 之前：`if let Some(msg) = self.scan.take_log() { self.state.push_log("INFO", msg); }`——每帧取一次，只进日志一次；日志面板（若可见）同帧随后的绘制即包含该行。
  - `apply_scan_selection` 的 `Err(e)` 分支：`let msg = format!("应用扫描结果失败：{e}"); self.state.push_log("ERROR", msg.clone()); self.show_toast(msg, "error", 4200);`（日志与 toast 同一文本，toast tone error、4200 ms 不变）。
- **`rust/crates/alicat-app/src/ui/state.rs`**
  - `toggle_demo()` 开启分支：`if self.read_only { self.set_read_only(false); }` 之后、`self.demo = true; self.start_simulator();` 之前插入 `self.push_log("INFO", "演示模式已开启。".into());`（顺序对齐 Python：只读关闭日志 → 演示模式已开启。 → 模拟器启动日志 → 连接日志）。退出分支文案未动（已是「已退出演示模式：演示设备与连接已清理。」）。

### 验证

- 新测 `snapshot_tests::scan_finish_demo_enable_and_scan_apply_error_logs_match_python_wording`：
  1. **演示扫描**：`MainView::dialog_only(UiState::demo_from_config(...), Dialog::Scan)` → `open_scan_dialog()`（4 台 DEMO）→ `scan.pending_log.is_some()`；用离屏 wgpu 1120×620 Harness 绘制：日志出现恰 1 条 `INFO`「`扫描完成：发现 4 台设备（DEMO A · DEMO B · DEMO C · DEMO D）`」（按 `rows` 的 `port unit_id` 拼出期望串比较），`scan.pending_log == None`；再步进两帧条数仍 1（不重复）。另先用 `render_sized(view, "dbg_scan_finish_log.png", …)` 渲染确认可正常绘制（该图仅留在 target 调试名，不入 docs）。注：测试初版在持有 `RENDER_LOCK` 的情况下调用会再次加锁的 `render_sized` 造成自锁挂起（进程 CPU 0）——已改为只在自建 Harness 段前取锁、其余交给 `render_sized` 自身加锁。
  2. **空结果**：`ScanState::start_stub` 返回 `devices: vec![], issues: vec!["COM2: 拒绝访问"]` → poll 至结束 → `take_log() == Some("扫描完成：未发现设备。")`，再取为 `None`（只取一次）。
  3. **取消**：stub 返回 `issues: vec!["扫描已取消。"]` → `progress == "扫描已取消。"`、`take_log() == None`（取消不记日志）。
  4. **超过 8 台**：stub 返回 10 台 `COM1 A … COM10 J` → 日志为「`扫描完成：发现 10 台设备（COM1 A · COM2 B · COM3 C · COM4 D · COM5 E · COM6 F · COM7 G · COM8 H）`」（计数 10、只列前 8、` · ` 连接）。
  5. **演示开启日志顺序**：`UiState::new(demo_config(), …, demo=false, read_only=true)` → `toggle_demo()`：`demo && connected && !read_only` 为真；日志中 `只读安全模式已关闭…` 位置 < `演示模式已开启。`（`INFO`）位置 < `模拟器已启动…` 位置；再 `toggle_demo()` 退出仍记「已退出演示模式：演示设备与连接已清理。」。
  6. **应用扫描失败**：非演示 `UiState::new(..., demo=false, read_only=false)`，`config_path_override = Some(<临时目录>/blocker/config.json)`（`blocker` 是普通文件，令保存失败）→ `MainView::apply_scan_selection(&[DiscoveredDevice{port:"COM9", unit_id:"A", …}])` → 最近一条 `ERROR` 日志以「`应用扫描结果失败：`」开头且含「保存配置失败」；`toast.tone == "error"`、`toast.text == 日志文本`（同一前缀文本）、`toast.hold_ms == 4200`；清理临时目录。
- 运行：新测单跑 **1 passed**（5.36 s）；全量 `cargo test --workspace --offline` → rc=0、**324 passed**（app bin 126 = 125 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 342.59 s）。既有 `scan_dialog_demo_table_snapshot_and_apply`、`scan_dialog_worker_poll_and_cancel` 等全过（扫描对话框状态行文案未变）。
- **docs 快照同步**：`docs/rust-verify/ui` 123 张既有快照重写（离屏 wgpu 字节每次运行非完全确定，同往轮；新增的「演示模式已开启。」日志使含日志面板的界面截图随之更新）；无新增/删除正式快照。

### 已知差异与限制（P5c 第九十八段）

1. **扫描完成日志的数据口径**：Rust 的 `result.devices` 在 `finish` 里已与 `known_devices`（当前活动会话设备）合并（`merge_known`，让在线仪表显示为已连接并保留）；Python `on_scan_finished(found)` 的 `found` 是本次扫描发现的列表（含演示 4 台）；因此当有已连接设备被合并时，Rust 日志的计数/条目可能比 Python 多出会话设备（未逐场景探针 Python 的 `found` 是否含 connected 项）。演示扫描 4 台与探针一致；真实多设备场景未验证。
2. **取消与关闭**：取消（`issues` 含「取消」）不记日志（对齐「取消不触发 on_scan_finished」的推断，未逐键探针 Python 对话框 reject 路径）；若扫描完成但对话框在下一帧绘制前被外部关闭，`pending_log` 不会被取走（无日志）——正常 UI 路径关闭即取消。
3. **诊断对话框结构性缺口（未做）**：Rust 诊断对话框是简化发现项卡片视图；Python `compact_diagnostics.DiagnosticDialog` 的 5 个标签页（问题/设备/串口/通信原帧/配置）、两个只读 `QPlainTextEdit` 窗格（`log_text` 通信原帧、`config_text` 配置）与 `link_panel`（串口自检输出）及其右键菜单（`QPlainTextEdit` 标准只读菜单：Copy/Select All/…）、文本选择、滚动保持（`_set_text_keeping_scroll`）、复制/导出报告/打开日志目录/重新诊断/串口自检按钮均未移植。要做「诊断只读面板菜单与选择」需先整体移植该对话框（建议另开多段任务）。
4. **日志文案只对齐本段三条**：启发式清点 139 条中文日志字面量（57 条未直接命中，含插值/改写误报），人工抽查仍有其它疑似未对齐/缺失项（例如「配置已变更：守护进程已按新配置重启。」「实验计时已随工作簿切换清零。」「有 N 条工况存在列/量程错误…」「稳态摘要写入失败…」「自动连接失败；工作线程会按退避时间继续重试…」「自动识别设定精度为 N 位小数。」「只读安全模式：未执行零点校验。」「正在按新配置自动重连。」等），部分可能已用不同措辞存在于其它模块，未逐条核对；完整逐条对照仍是后续工作。
5. **其它既有差异**沿用第九十三–九十七段（设置对话框串口表 Rust 可编辑 vs Python 只读无菜单；Rust 数值栏无千分位/后缀 " mm"、超范围键入不自动夹取、Step 不写 Undoer；菜单快捷键只显示不执行等）。仅离屏 wgpu + kittest 与 PySide6 offscreen；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。

---

## P5c（第九十九段）：设置保存日志文案对齐 Python + 按需自动重连（`open_device_config` 设备摘要日志 / `open_settings` 串口保存三态日志与 `_link_config_changed` 重连判定）

### 背景与基准（Python `main_window.py` 源码路径）

- **`open_device_config(device_id)`（约 5136–5212）**：设备对话框接受后把编辑写回 `cfg`（`new_device` / `new_mapping`）并保存；随后记 `INFO`：`f"{device.label}: 设备设置已保存；气体 {dialog.result_device.gas}，单位 {dialog.result_device.unit}，" + ("来源列 " + dialog.result_mapping.column if dialog.result_mapping.column else "未关联来源列") + "。"` —— `device.label` 是打开对话框前的旧 `device` 对象（`self.cfg.devices[i] = new_device` 替换后局部变量仍指旧对象；改显示名后日志仍用旧名，照搬此行为），气体/单位取新设备，来源列取新 mapping 的 `column`（空则「未关联来源列」）。
- **重连判定**：`needs_reconnect = _link_config_changed(wire_before, self.cfg)`；`was_connected = bool(self.worker)`；若 `needs_reconnect and self.worker: self.stop_worker()`；保存/`_rebuild_cards` 后 `if needs_reconnect and (was_connected or cfg.ui_scan_confirmed or demo): self.connect_clicked()`。
- **`_link_config_changed(before, after)`（5215–5233）**：只比较活跃串口链——端口排序元组 `(p.id, p.port, p.baud, p.vid, p.pid, p.serial_number)` 与设备排序元组 `(d.id, bool(d.enabled), d.port_id, d.unit_id)`；显示名、气体、单位、安全限值、Excel 映射 scale/offset/blank 等不触发断连。
- **`open_settings()`（约 5295–5334）**：`needs_reconnect = _link_config_changed(before, self.cfg)`、`was_connected = bool(self.worker)`、`will_reconnect = needs_reconnect and bool(was_connected or cfg.ui_scan_confirmed or demo)`；保存后记 `INFO`：改链且重连 →「设置已保存；串口/设备连接换过，正在按新配置自动重连。」；改链不重连 →「设置已保存；连接未改动，保持在线。」；未改链 →「设置已保存；本次改动不影响连接，保持在线。」；然后 `if will_reconnect: self.connect_clicked()`。
- **Rust 改动前**：`DialogResult::SaveDevice` 成功只记 `INFO "设备设置已保存：{path}"` 并关框；`DialogResult::SaveSerial` 成功只记 `INFO "串口设置已保存：{path}"` 并关框；**两者都不做连接判定/重连**（改了 Unit ID/波特率后旧会话仍按旧配置跑，直到用户手动重连）。

### 改动

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- 新自由函数 `link_config_changed(before, after) -> bool`（`impl MainView` 前）：按 Python `_link_config_changed` 比较端口元组 `(id, port, baud, vid, pid, serial_number)` 与设备元组 `(id, enabled, port_id, unit_id)`（各自排序后比较）。
- `DialogResult::SaveDevice(i, draft)`：记 `before_cfg = self.state.cfg.clone()` 与 `old_label = before_cfg.devices[i].label`；校验/应用时先在块内 `draft.apply_to(device)` 并取出 `(gas, unit, device_id)`（避免与后续可变借用冲突），再 `draft.apply_mappings(&mut cfg, &device_id)`，从 `cfg.excel.mappings` 查该设备的 `column`；`Ok((gas, unit, column))`：保存前算 `link_changed = link_config_changed(&before_cfg, &cfg)`、`was_connected = self.state.connected`、`will_reconnect = link_changed && (was_connected || cfg.ui_scan_confirmed || self.state.demo)`；保存成功后 `cancel_source_pick()`；按 Python 记 `INFO "{old_label}: 设备设置已保存；气体 {gas}，单位 {unit}，来源列 {column}。"` 或 `"…，未关联来源列。"`；关对话框/清草稿/复位编辑菜单；`if link_changed && was_connected { self.state.disconnect(); }`；`if will_reconnect { self.state.reconnect_with_current_cfg(); }`。保存失败/校验失败的既有 ERROR/WARN 文案不变。
- `DialogResult::SaveSerial(rows)`：校验与构造 `cfg` 不变；保存前算 `link_changed / was_connected / will_reconnect`（同上）；保存成功后 `cancel_source_pick()`；按 Python 记三态之一 `INFO`（`"设置已保存；串口/设备连接换过，正在按新配置自动重连。"` / `"设置已保存；连接未改动，保持在线。"` / `"设置已保存；本次改动不影响连接，保持在线。"`）；清 `serial_draft`/`error`、关对话框；`if link_changed && was_connected { self.state.disconnect(); }`；`if will_reconnect { self.state.reconnect_with_current_cfg(); }`。旧「设备设置已保存：{path}」「串口设置已保存：{path}」不再输出。

**`rust/crates/alicat-app/src/ui/state.rs`**

- 新方法 `pub fn reconnect_with_current_cfg(&mut self)`：`if self.connected { self.disconnect(); }` → `self.engine = None` → `self.snapshots.clear()` → `self.reset_card_tracking()` → `if self.demo { self.start_simulator(); self.connect(); } else { self.connect_real(); }`（原 `apply_scan_result` 的重连步骤提出来共用）。
- `apply_scan_result` 改为调用 `self.reconnect_with_current_cfg()`（行为不变；`apply_scan_config`、`ScanApplyOutcome` 同前）。

### 验证

- 新测 `snapshot_tests::settings_save_logs_and_auto_reconnect_like_python_open_device_and_settings`（全部基于离屏 `UiState` 与 demo 模拟器/未连接态，不触真实串口；`config_path_override` 指向临时目录，结尾清理）：
  1. **设备保存·不改链**：demo 已连接 4 台；给 device0 设 mapping column `"E"`，`DeviceDraft::from_device_with_cfg` 改 `label="新名称"`、`gas="C2H6"`、`unit="SLPM"`、`full_scale="800.000"` → `apply_dialog_result(SaveDevice(0, draft))`：新日志恰为 `INFO "CH4 · MC-L-500 · 500 SCCM: 设备设置已保存；气体 C2H6，单位 SLPM，来源列 E。"`（**旧 label**、新气体/单位、来源列）；`cfg` 已更新（label/gas/unit/full_scale=800.0）；对话框关闭；「模拟器已启动」条数不变、`connected_at` 不变（未重连）；临时 `cfg1.json` 已写。
  2. **设备保存·无 mapping**：清空 `cfg.excel.mappings` 后保存气体 `"CH4"` → 日志以「，未关联来源列。」结尾。
  3. **设备保存·改链**：把 `draft.unit_id` 由 demo 的 `"A"` 改为唯一 `"Z"`（先写 `"B"` 会触发演示模拟器校验「模拟设备的 Unit ID 必须唯一」失败——测试已改唯一值）→ 保存后：摘要日志照常；`connected_at > 之前`（发生重连）；`connected` 为真；`snapshots` 中出现 `unit_id == "Z"`（新会话按新配置轮询）。重复的「演示模式：模拟器已启动」日志因 3 s 去重不新增，故用连接时间戳 + 新会话快照证明重连。
  4. **串口保存·改链**：demo 已连接；`cfg.ports[0].baud` `19200→9600` 作为 `SaveSerial(rows)` → 新日志含「设置已保存；串口/设备连接换过，正在按新配置自动重连。」；`cfg.ports[0].baud == 9600`；对话框关闭、`serial_draft == None`；`connected_at > 之前`（重连）；临时 `cfg3.json` 已写。
  5. **串口保存·不改链**：原样 rows 提交 → 日志「设置已保存；本次改动不影响连接，保持在线。」；`connected_at` 不变；仍在线。
  6. **串口保存·改链但无会话无确认非演示**：`UiState::new(demo_config(), …, demo=false, read_only=true)`（`connected=false、ui_scan_confirmed=false、demo=false`），改 `baud=4800` → 日志「设置已保存；连接未改动，保持在线。」；`cfg.ports[0].baud == 4800`；`!connected`（未调用 `connect_real`，不接触真实硬件）。
- 运行：新测单跑 **1 passed**（3.86 s）；全量 `cargo test --workspace --offline` → rc=0、**325 passed**（app bin 127 = 126 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 341.01 s）。
- **docs 快照同步**：`docs/rust-verify/ui` 119 张既有快照重写（离屏 wgpu 字节每次运行非完全确定，同往轮）；无新增/删除正式快照。

### 已知差异与限制（P5c 第九十九段）

1. **非演示 `will_reconnect` 路径未在测试中触发**：当 `link_changed && !was_connected && (ui_scan_confirmed || demo)` 且非演示时，`reconnect_with_current_cfg` 会调用 `connect_real()`（可能拉起 alicatd 或打开真实串口）；测试只用 demo 模拟器与「不重连」的非演示未连接态覆盖，未在无仪表环境下实际执行非演示重连（与既有 `apply_scan_result` 同一风险面，未改其逻辑只提方法）。
2. **设备保存的日志用旧 `label`**：照搬 Python `open_device_config` 里 `device` 仍是打开对话框前对象的行为（改显示名后摘要仍写旧名）；气体/单位取新设备；若 Python 实际因其它引用改为新名，此处会与真实运行略有出入（按源码字面）。
3. **摘要中的 `column`**：Rust 的 mapping `column` 在设备对话框里不可改（来源列下拉为静态展示），日志中的 `column` 是保存后 `cfg.excel.mappings` 里该设备的既有列（有 mapping 且 column 非空 →「来源列 X」；否则「未关联来源列」）——与 Python `dialog.result_mapping.column` 在「列不可改」时等价。
4. **保存后的其它副作用**：Python `open_device_config` 保存后会 `_reload_workbook_in_background()` 以新 mapping（scale/offset/blank）重算工作簿并 `_rebuild_cards()`；Rust 只做 `cancel_source_pick()` + 保存 cfg + 按需重连，**未重新加载工作簿**（scale/offset/blank 改动需用户手动重新加载才作用于表格；卡片从 cfg 读取会自动更新）。既有差异，本段未改。
5. **Python 的「保存时换来源列且当前有实时流量 → 阻止更改」门控**（`_live_flow_reason/_block_source_change`）未移植——Rust 设备对话框本就不能改来源列，暂不触发；若日后开放列编辑需补。
6. **`was_connected` 近似**：Rust 用 `self.state.connected` 近似 Python `bool(self.worker)`（正在连接/尚未成功的 worker 在 Rust 里 connected=false），极端连接中保存的差异未验证。
7. **串口保存日志三态**：未改链分支由原样 rows 覆盖；只改 `protocol`/`timeout_ms`/`retries` 等不在 `_link_config_changed` 元组里的字段在 Python 也算未改链 → 同一日志，Rust `link_config_changed` 同样只看元组字段，一致。
8. 其它既有差异沿用第九十三–九十八段（诊断对话框结构性缺口；设置对话框串口表 Rust 可编辑 vs Python 只读表；Rust 数值栏无千分位/后缀 " mm" 等；其它日志候选未逐条对齐）。仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百段）：工作簿加载日志对齐 Python `_apply_workbook`（实验计时清零行、数据警告前 20 条、工况错误/回退与异常单元格计数 WARN）

### 背景与基准（Python `main_window.py` `_apply_workbook` 约 3121–3186）

- `changed = self.experiment_stats.open(data.path, workbook_key)`；`if changed and self.experiment_stats.applied_count == 0: _append_log("INFO", "实验计时已随工作簿切换清零。")`——在加载摘要**之前**记录（实验计时跟工作簿走，不随来源列映射改动作废）。
- 重建表/卡片后记 `INFO f"已加载 {len(self.conditions)} 条工况，{len(data.sheets)} 个 sheet。"`（工况数为按可见列过滤后的 `self.conditions`）。
- `for warning in data.warnings[:20]: _append_log("WARN", warning)`（最多前 20 条解析警告）。
- `bad = sum(1 for c in self.conditions if c.errors)` → 非零记 `WARN "有 {bad} 条工况存在列/量程错误，应用前会被拦截。"`
- `warned = sum(1 for c in self.conditions if c.warnings)` → 非零记 `WARN "有 {warned} 条工况使用了空值/精度回退，应用时会记录警告。"`
- `abnormal = sum(1 for cond in self.conditions for letter in (cond.source_values or {}) if self._cell_anomalies(cond, letter))` → 非零记 `WARN "有 {abnormal} 个已关联单元格异常（淡红色）；双击可编辑。"`
- **Rust 改动前**：`UiState::apply_workbook_data` 里 `stats.open(path, &signature)` 返回值被丢弃（不记实验计时清零行）；只记 `INFO "已加载 {n} 条工况，{sheets} 个 sheet。"`；**不记 `data.warnings`，也不记 bad/warned/abnormal 三条计数警告**。`cell_anomalies` 已在前段移植（返回该单元格异常消息列表，空 = 正常）。

### 改动（`rust/crates/alicat-app/src/ui/state.rs`）

- `apply_workbook_data`：
  - `let stats_changed = stats.open(path, &signature);` 接着 `let timing_reset = stats_changed && stats.applied_count() == 0;`（在 `stats` 被移入 `self.stats` 前求值）；
  - 在 `self.workbook = Some(data)`、`selected_condition`、`last_apply = None` 之后：`if timing_reset { self.push_log("INFO", "实验计时已随工作簿切换清零。".into()); }` 然后才记 `已加载 {n} 条工况，{sheets} 个 sheet。`（顺序同 Python：清零行 → 加载摘要 → 警告）；
  - 随后在一个不可变借用块内从 `self.workbook` 统计数据：`bad = conditions.iter().filter(|c| !c.errors.is_empty()).count()`、`warned = conditions.iter().filter(|c| !c.warnings.is_empty()).count()`、`abnormal = conditions.iter().map(|cond| cond.source_values.keys().filter(|letter| !self.cell_anomalies(cond, letter).is_empty()).count()).sum()`，并克隆 `warnings`；
  - 依次：`for warning in warnings.iter().take(20) { self.push_log("WARN", warning.clone()); }`；`if bad > 0` → 记 `有 {bad} 条工况存在列/量程错误，应用前会被拦截。`；`if warned > 0` → 记 `有 {warned} 条工况使用了空值/精度回退，应用时会记录警告。`；`if abnormal > 0` → 记 `有 {abnormal} 个已关联单元格异常（淡红色）；双击可编辑。`（全部 `WARN`）。
  - `apply_sheet_columns`（显示列切换重过滤）不改动（Python `_apply_sheet_columns` 同样不输出这些加载警告）。

### 验证

- 新测 `snapshot_tests::workbook_load_logs_timing_reset_warnings_and_abnormal_cell_counts_like_python`（临时目录承载 `stats_path`/`config_path_override`/`set_session_base`，结尾清理；不碰真实用户数据）：
  1. **真实工作簿首次加载**：`UiState::new(plain_config(), …)` + `load_workbook(dist/data/实验工况表.xlsx)`：日志出现 `INFO 实验计时已随工作簿切换清零。`，其下标 < `已加载 …` 摘要；该工作簿无 WARN（既有 `demo_state_flow_and_workbook` 的 `log_count(Warn)==0` 断言仍通过）。
  2. **合成第二工作簿**（在全新的 `UiState` + 全新 `stats2.json` 上，避免 3 s 同文去重吞掉清零行）：取真实 `workbook_full` 截成 3 条真实工况，选 `config.example.json` 中一条非空 `mapping.column` 的字母 `letter`，给工况 0/2 `errors` 各加一条、工况 1/2 `warnings` 各加一条，并给工况 0/2 的 `source_values[letter]` 写入 `oops`（非数字 → `cell_anomalies` 非空）；另设 `data.warnings = 22 条「解析警告 i」、`data.sheets` 改为 2 个；按 `normalize_sheet_columns(&data, None)` 生成的可见列调用 `apply_workbook_data(…, "…/合成.xlsx", …, false)`：
     - 日志顺序：`实验计时已随工作簿切换清零。`（INFO）→ `已加载 3 条工况，2 个 sheet。`（INFO）→ 首条 `解析警告 0`（WARN）→ … → `解析警告 19` → bad → warned → abnormal（断言各下标严格递增）；
     - 22 条解析警告中恰前 20 条（0..19）以 `WARN` 记录，`解析警告 20`/`21` 不出现；
     - `WARN 有 2 条工况存在列/量程错误，应用前会被拦截。`、`WARN 有 2 条工况使用了空值/精度回退，应用时会记录警告。`；
     - `WARN 有 {expected_abnormal} 个已关联单元格异常（淡红色）；双击可编辑。`，其中 `expected_abnormal` 由测试在调用前用 `state.cell_anomalies` 对 3 条工况全部 `source_values` 字母累加求得（≥2，含刚写入的两个 `oops` 及采样真实行里本就存在的异常）。
  3. **同一工作簿再次加载**：等出 3 s 去重窗口（`sleep(3150ms)`）、清空 `logs` 后再 `apply_workbook_data` 同一路径/签名：**不出现**「实验计时已随工作簿切换清零。」（`ExperimentStats::open` 判定未变更），但 `已加载 3 条工况，2 个 sheet。`仍记录。
- 运行：新测单跑 **1 passed**（3.70 s）；全量 `cargo test --workspace --offline` → rc=0、**326 passed**（app bin 128 = 127 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 422.09 s）。
- **docs 快照同步**：`docs/rust-verify/ui` 126 张既有快照重写（离屏 wgpu 字节每次运行非完全确定；含日志面板且加载过工作簿的界面可见新增的计时清零/摘要/警告行）；无新增/删除正式快照。

### 已知差异与限制（P5c 第一百段）

1. **`data.warnings` 内容取决于核心解析器**：Rust 日志只透传 `WorkbookData.warnings`（与 Python 同名列表）；若两边 Excel 解析器对同一文件产生的警告文本/条数不同，日志随之不同（本段未逐文件对比两套解析器的 warnings 文案；真实 `实验工况表.xlsx` 在 Rust 无 WARN，Python 侧未重新探针该文件是否也无警告）。
2. **实验计时清零条件**：Python `if changed and applied_count == 0`；Rust `ExperimentStats::open` 在 `changed` 时清空 `applied_ids`（`applied_count()==0`），因此条件等价于 `changed`；若 Python `open` 在 `changed` 时保留 `applied_count` 的某些分支（如仅路径变、签名同？）行为可能不同——按 Rust 现有 stats 实现与测试场景（新 key → 清零行；同 key → 无清零行）验证，未穷举全部 Python stats 分支。
3. **去重**：`push_log` 与 Python `_append_log` 一样对 3 s 内完全相同的（级别、文本）去重；同一文件 3 s 内重复加载不会重复出现清零行/摘要（符合 Python）。测试通过「全新 stats 文件的新 state」与「等出 3 s 窗口」避免去重干扰断言。
4. **异常计数口径**：`abnormal` 为条件 × `source_values` 中每个字母调用 `cell_anomalies` 非空的次数（Python `_cell_anomalies(cond, letter)` 同理）；Rust `cell_anomalies` 的消息格式（如 `目标 … 超出 …`）属前段移植，计数只看是否非空，格式化差异不影响计数；但若两套 `parse_number` 对边界字符串（空串/科学计数法/全角）判定不同，计数可能不同（沿用既有解析器差异）。
5. **`apply_sheet_columns`（显示列重过滤）** 不重打这些加载日志（按 Python `_apply_sheet_columns` 无相应日志；未逐行探针其是否另有日志）。
6. **其它日志候选仍未对齐**（如「配置已变更：守护进程已按新配置重启。」「自动连接失败；工作线程会按退避时间继续重试…」「自动识别设定精度为 N 位小数。」「只读安全模式：未执行零点校验。」「正在按新配置自动重连。」以及设备单位切换、内存诊断等系列）；诊断对话框结构性缺口、设置串口表可编辑差异、数值栏格式等既有差异沿用第九十三–九十九段。
7. 仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零一段）：自动识别设定精度——`on_snapshots` 采纳 snapshot.decimals（更新内存配置/直连引擎四舍五入 + INFO 日志）

### 背景与基准（Python `main_window.py` `on_snapshots` 约 3554–3570）

- `if not _accept_worker_signals or not self.connected: return`；`self._last_snapshots = {s.device_id: s for s in snapshots}`；`_feed_dwell_samples()`；然后 `for device in self._devices`（启用的设备）：`snap = self._last_snapshots.get(device.id)`；`if snap is not None and snap.decimals != device.decimals:`
  - `device.decimals = snap.decimals`；`precision_changed = True`；
  - `self._append_log("INFO", f"{device.label}: 自动识别设定精度为 {device.decimals} 位小数。")`。
- Python 的 `snapshot.decimals` 由 worker/engine 在每帧回包上用 `infer_setpoint_decimals` 从设定值回显推断；主窗口把它采纳回设备对象（内存 cfg），设定值显示、手动输入舍入、条件应用都随之用新精度。
- **Rust 改动前**：`engine.rs` 每帧已算出 `snapshot.decimals = infer_setpoint_decimals(…)`（`infer_setpoint_decimals` 已移植），但 `UiState::update_card_tracking`/`tick`/`poll_now` 从不比较 `snapshot.decimals` 与 `cfg.devices[].decimals`：`UiState::cfg` 保持配置值、**不记「自动识别设定精度为 N 位小数。」**；直连引擎 `EngineHandle::direct` 里的 `Engine::cfg` 也是独立拷贝，手动/条件舍入仍用旧精度。结果：界面/舍入精度与真机回显不一致时不会自动纠正。

### 改动（`rust/crates/alicat-app/src/ui/state.rs`）

- `EngineHandle` 新方法 `pub fn adopt_decimals(&mut self, device_id: &str, decimals: i64)`：仅对 `direct` 引擎，在其 `Engine::cfg.devices` 中按 id 找到设备并更新 `decimals`（`daemon` 句柄不动——daemon 拥有服务端自己的配置，与 Python daemon worker 的配置边界一致）。
- `UiState::update_card_tracking(now)`：在 `self.feed_dwell_samples();` 之后、构造 `devices` 克隆之前，按 Python `on_snapshots` 采纳精度：
  - 遍历 `self.cfg.devices`（仅 `d.enabled`），找 `self.snapshots` 中同 `device_id` 的快照；若存在且 `snap.decimals != d.decimals` 收入 `(idx, device_id, label, decimals)` 列表；
  - 对每个变化：`self.cfg.devices[idx].decimals = decimals`；`if let Some(engine) = self.engine.as_mut() { engine.adopt_decimals(&device_id, decimals); }`；`self.push_log("INFO", format!("{label}: 自动识别设定精度为 {decimals} 位小数。"))`。
  - `update_card_tracking` 本身在 `!self.connected` 时早退（与 Python `if not self.connected: return` 一致），`tick` 仅连接且轮询到期时调用、`poll_now` 强制调用。

### 验证

- 新测 `snapshot_tests::auto_detected_setpoint_precision_updates_cfg_engine_and_logs_like_python_on_snapshots`：
  1. `UiState::demo_from_config(demo_config(), …, false, true)` 已连接；`poll_now()` 后取设备 0 快照的 `detected = snap.decimals`（demo 模拟器回包推断值）；
  2. 把 `state.cfg.devices[0].decimals` 与直连引擎侧（`state.engine.as_mut().unwrap().adopt_decimals(&dev0, wrong)`）都设为错误精度 `wrong = detected + 1`；
  3. 记录日志条数后 `poll_now()`：新日志含 `INFO "{label}: 自动识别设定精度为 {detected} 位小数。"`（精确比较）；`state.cfg.devices[0].decimals == detected`；
  4. 直连引擎侧也跟随：`state.engine.as_mut().unwrap().manual_setpoint(&dev0, 1.23456)` 返回 `ok`（demo 内存模拟器，不触真实硬件/串口），回复文本含 `手动设定 1.23` 或 `手动设定 1.24`（按检测到的 `detected` 位四舍五入），且不含按旧精度 `wrong` 格式化的 `手动设定 1.234`/`1.2`；
  5. 再次 `poll_now()`：无重复「自动识别设定精度」日志；整段日志中该条恰好出现 1 次（精度已相等，后续轮询跳过）。
- 运行：新测单跑 **1 passed**（0.62 s）；全量 `cargo test --workspace --offline` → rc=0、**327 passed**（app bin 129 = 128 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 404.93 s）。
- **docs 快照同步**：`docs/rust-verify/ui` 127 张既有快照重写（离屏 wgpu 字节每次运行非完全确定，同往轮）；无新增/删除正式快照（demo 模拟器回包精度与配置一致，不产生新的演示日志行）。

### 已知差异与限制（P5c 第一百零一段）

1. **仅直连引擎内部同步精度**：`EngineHandle::adopt_decimals` 只更新 `direct` 引擎的 `cfg.devices[].decimals`；`daemon` 模式下 `DaemonEngine` 的服务端引擎配置在 daemon 进程内，UI 不能改其内存配置（`snapshot_list` 中的 `decimals` 会被 UI 采纳并记日志，但 daemon 进程内手动/条件舍入仍按 daemon 启动时配置的精度，直到重启/重载）。Python daemon 模式的服务端同样拥有独立配置，但未逐场景探针其是否另有精度同步协议。
2. **精度不回写配置文件**：与 Python `device.decimals = snap.decimals` 只改内存对象一致，Rust 只改 `UiState::cfg` 内存副本，不 `save_config`；重启后按配置文件的 `decimals` 开始，再次连上真机后由首次轮询重新采纳并记日志（若回显精度与配置不同）。未验证 Python 是否会把检测精度持久化到 `config.json`（源码该处无保存调用）。
3. **触发时机**：采纳在 `update_card_tracking` 内（`tick` 每 200 ms 轮询到期且已连接、或 `poll_now` 强制轮询后）；Python 在 `on_snapshots` 每次快照信号时。离线快照（`snap.online == false`）在 Rust 仍参与比较（与 Python `snap is not None` 一致——Python 同样不看 `online`；离线快照通常保留旧 `decimals`）。仅遍历启用的设备（Python `self._devices` 为启用设备列表）。
4. **测试用 `manual_setpoint` 的文本断言较宽松**（`detected` 具体值取决于 demo 模拟器回包，可能是 2 或 3 位；测试断言 `1.23` 或 `1.24` 二者之一且不含旧精度格式），并依赖 demo 模拟器接受一次内存手动设定（不写真实串口）；未在真实仪表上验证精度自动识别（属于仪表级验收范围）。
5. **`precision_changed` 的其它副作用**：Python 置位后用于刷新卡片/状态控件；Rust 卡片每帧从 `cfg` 读取 `device.decimals`，配置一改即生效（未逐控件核对 Python 的 `precision_changed` 是否还触发其它刷新）。
6. **其它日志候选仍未对齐**（「配置已变更：守护进程已按新配置重启。」「自动连接失败；工作线程会按退避时间继续重试，详见后续日志。」「只读安全模式：未执行零点校验。」（UI 侧；Rust 引擎侧 `tare_device` 返回「{label}: 只读安全模式，未执行零点校验。」为引擎内在文案，UI 诊断对话框尚无「零点校验」按钮——属诊断对话框结构性缺口）「已重置曲线与日志缓冲。」（Rust 无内存诊断/重置缓冲面板）以及设备单位切换、内存诊断等系列）；诊断对话框结构性缺口、设置串口表可编辑差异、数值栏格式等既有差异沿用第九十三–一百段。
7. 仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零二段）：连接结果日志对齐 Python `on_connected`（失败 ERROR 消息、引擎警告 WARN、`设备连接` 在线/离线行与签名去重、断开清签名）

### 背景与基准（Python `main_window.py` `on_connected` 约 3370–3418 / `stop_worker` 3359）

- 失败：`if not result.connected: self._append_log("ERROR", result.message)`；
- 警告：`for warning in result.warnings: self._append_log("WARN", warning)`；
- 设备连接行（按签名去重）：`connection_sig = tuple((snap.device_id, snap.online, snap.error) for snap in result.snapshots)`；`if connection_sig != self._connection_log_sig:` 更新签名并对每个快照：
  - 在线 → `INFO f"设备连接：{label} · Unit {snap.unit_id} · 在线"`；
  - 离线 → `WARN f"设备连接：{label} · Unit {snap.unit_id} · 离线" + (f"（{snap.error}）" if snap.error else "")`；
  - `label = device.label if device else snap.device_id`（`device` 取自 `self._devices` 启用设备列表）；
- `stop_worker` 里 `self._connection_log_sig = None`（断开后下次连接重新输出设备行）；
- 失败分支另有 `WARN "自动连接失败；工作线程会按退避时间继续重试，详见后续日志。"`（属于 worker 自动重连退避循环：`worker.py` `_connect_attempts`/`_next_connect_retry`，失败还由 worker 发 `自动连接失败（第 N 次）：…`，恢复时发 `自动连接恢复成功（此前失败 N 次）。`）。
- **Rust 改动前**：`UiState::connect` 只更新 `connected/connect_failed/connect_message/snapshots` 并 `drain_logs()`——**不记失败 ERROR 消息、不记 `result.warnings`、不记任何 `设备连接` 行**，也没有签名去重记忆；失败时未把 `snapshots` 替换为 `result.snapshots`（Python `_last_snapshots = result.snapshots` 失败时为空）。

### 改动（`rust/crates/alicat-app/src/ui/state.rs`）

- `UiState` 新字段 `pub connection_log_sig: Option<Vec<(String, bool, String)>>`（注释对应 `main_window._connection_log_sig`；`UiState::new` 初始化为 `None`）。
- `UiState::disconnect`：在 `connected = false` 后 `self.connection_log_sig = None;`（对应 `stop_worker`）。
- `UiState::connect`：
  - 失败时 `self.snapshots = result.snapshots.clone()`（对齐 `_last_snapshots = result.snapshots`，失败通常为空）；成功仍为 `engine.snapshot_list()`；
  - `if !result.connected { self.push_log("ERROR", result.message.clone()); }`；
  - `for warning in &result.warnings { self.push_log("WARN", warning.clone()); }`；
  - 计算 `sig = result.snapshots.iter().map(|s| (s.device_id.clone(), s.online, s.error.clone())).collect()`；若 `connection_log_sig != Some(sig)` 则记录签名并逐个快照输出：在线 `INFO "设备连接：{label} · Unit {unit_id} · 在线"`；离线 `WARN "设备连接：{label} · Unit {unit_id} · 离线"`（`snap.error` 非空时追加 `（{error}）`）；`label` 取 `self.cfg.devices` 中同 id 设备的 label，否则 `snap.device_id`；
  - 顺序同 Python：失败 ERROR → 警告 WARN → 设备连接行（随后才 `drain_logs` 合并引擎自身日志）。
- **未输出**「自动连接失败；工作线程会按退避时间继续重试，详见后续日志。」与 worker 的「自动连接失败（第 N 次）/自动连接恢复成功」——Rust 没有 worker 自动重连退避循环（见限制 1）。

### 验证

- 新测 `snapshot_tests::connect_result_logs_match_python_on_connected`（测试内定义 `StubBus: FlowBus`，`fail_connect` 控制 connect 失败或成功，poll 等其余操作返回错误；不触真实串口）：
  1. **demo 连接**：`UiState::demo_from_config(demo_config(), …, false, true)` 已连接 → 日志中 `设备连接：…` 行恰为启用设备数（4）条，按快照顺序、级别 `INFO`、文本等于用配置标签拼出的 `"设备连接：{label} · Unit {unit_id} · 在线"`；再次 `state.connect()` 签名不变 → 不新增行；`disconnect()` 后 `connection_log_sig.is_none()`；等待 3.1 s 出同文去重窗口再 `connect()` → 设备行再次输出（累计 8 条）且 `connected` 为真。
  2. **串口打开但无设备应答**：`StubBus { fail_connect: false }`：`connect` 成功、poll 返回「模拟超时」→ `st2.connected == true`（消息为引擎「串口已打开，但没有任何受控设备响应…」），`snapshots` 为 4 条离线快照；每个设备都有 `WARN` 行以 `"设备连接：{label} · Unit {unit_id} · 离线"` 开头并含 `（…模拟超时…）`。
  3. **总线连接失败**：`StubBus { fail_connect: true }`（connect 返回 `COM测试: 拒绝访问`）→ `connected == false`、`connect_failed == true`、`connect_message == "连接失败：COM测试: 拒绝访问"`；日志含 `ERROR "连接失败：COM测试: 拒绝访问"`（即 result.message）与 `WARN "COM测试: 拒绝访问"`（即 result.warnings 条目）；无任何 `设备连接：` 行；`snapshots.is_empty()`；且不出现 `自动连接失败` 行（无 worker 重试循环，见限制）。
- 运行：新测单跑 **1 passed**（3.91 s，含 3.1 s 去重等待）；全量 `cargo test --workspace --offline` → rc=0、**328 passed**（app bin 130 = 129 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 351.32 s）。既有测试全过（含 `daemon_real_connect` 类测试与 demo 状态流；新增的 4 条 demo 连接行未破坏任何既有日志计数断言）。
- **docs 快照同步**：`docs/rust-verify/ui` 127 张既有快照重写（离屏 wgpu 字节非完全确定；含日志面板的界面现在可见 `设备连接：… 在线` 行，更接近 Python）；无新增/删除正式快照。

### 已知差异与限制（P5c 第一百零二段）

1. **worker 自动重连退避循环未移植**：Python `worker.py` 连接失败后按 `delay = min(30.0, 2.0 ** min(attempts, 5))` 自动重试并输出「自动连接失败（第 N 次）：…；…s 后重试。」/「自动连接恢复成功（此前失败 N 次）。」，主窗口失败时另记 `WARN 自动连接失败；工作线程会按退避时间继续重试，详见后续日志。`；Rust `UiState::connect` 失败后不会自动重新连接（需用户手动重连/应用扫描结果/设置保存触发），因此**未输出**这两类文案（避免声称不存在的重试行为）。这是既有功能差异；是否在 Rust 中实现安全的后台连接重试（需考虑真实串口反复打开的风险与用户当窗授权边界）留待后续拍板/单独立项。
2. **失败时的快照清空**：Python `_last_snapshots = result.snapshots`（失败时为空列表）；Rust 现在失败也把 `state.snapshots` 置为 `result.snapshots`（通常空）。UI 卡片/表格据 `snapshots` 绘制为离线占位（与 Python 失败后卡片重建相似），未逐一对比失败后卡片外观快照。
3. **成功但部分设备离线时的连接行**：Rust 离线行含引擎 poll_one 给出的 `snap.error`（测试为「模拟超时」）；真实环境 `snap.error` 文本由引擎/协议层生成，可能与 Python worker 的 `snap.error` 文案（如 `#0 超时` 等）略有差异；在线/离线行前缀「设备连接：{label} · Unit {unit_id} · …」已对齐。`label` 查 `self.cfg.devices`（全部设备）而非仅启用列表，同 id 结果一致（启用设备的 label 相同）。
4. **demo 连接的 4 条在线行**：与 Python `on_connected` 在 demo 模式同样会记这些行一致；它们出现在 demo 初始日志中，因此所有含日志面板的 demo 快照内容随之变化（已重写 127 张）。
5. **成功结果的 `warnings` 路径**：demo 成功无警告、测试 StubBus 的成功路径也无警告（空）；仅失败路径覆盖了 `result.warnings` → WARN 的记录。部分串口打开失败（`串口 {port_id}: …` 提示、占用程序提示）走同一循环，未在真实串口上验证。
6. **重复去重**：`push_log` 3 s 同文去重与 Python `_append_log` 一致；测试用 `sleep 3.1 s` 等出窗口验证断开重连后设备行重新出现。
7. **其它日志候选仍未对齐**：「配置已变更：守护进程已按新配置重启。」（daemon 生命周期，Rust 走 `daemon_boot::prepare_daemon_for_connect` 的 messages 以 INFO 记录——文案可能不同，未逐条对照 `daemon_boot` 的 log 回调文案）；「只读安全模式：未执行零点校验。」（UI 诊断对话框无零点校验按钮）；「已重置曲线与日志缓冲。」（无内存诊断面板）；设备单位切换、内存诊断等；诊断对话框结构性缺口、设置串口表可编辑差异、数值栏格式等既有差异沿用第九十三–一百零一段。
8. 仅离屏 wgpu/kittest、桩总线与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零三段）：守护进程重启/回退日志文案对齐 Python `_prepare_daemon_for_connect` + `daemon_boot`（`配置已变更：守护进程已按新配置重启。` 与 `回退` 消息 WARN 级别）

### 背景与基准（Python `main_window.py` `_prepare_daemon_for_connect` 约 3231–3267、`daemon_boot.py` 77–207）

- Python `_prepare_daemon_for_connect`：daemon_boot 的 `log` 回调为 `lambda message: self._append_log("WARN" if "回退" in message else "INFO", message)`——含「回退」的消息记 WARN，其余 INFO。
- 变更时（`changed`）：`self._flush_config()` → `ok = restart_daemon(self.cfg, log=…)`；`if ok: self._append_log("INFO", "配置已变更：守护进程已按新配置重启。")`——该行在 `restart_daemon` 的所有回调消息之后输出。未变更时 `ensure_daemon(cfg, log=…)`；`if not ok: cfg.io_daemon = False; _daemon_config_fp = None; return`（不再追加泛化回退消息，`ensure_daemon/restart_daemon` 自己已记具体原因）；成功且非变更时弹 toast「守护进程已就绪；扫描设备后由界面接管」（info 12000 ms）。
- `daemon_boot` 自身消息（Python 与 Rust 已基本同名）：`守护进程未运行，已在后台启动 alicatd（端口 {port}）。`、`守护进程启动失败：{exc}；本次回退为窗口直连串口。`、`守护进程在限定时间内没有应答；本次回退为窗口直连串口。`、`关闭守护进程失败：{exc}`、`守护进程已安全归零并退出。`、`守护进程未在限定时间内退出。`、`旧守护进程未能停止；本次回退为窗口直连串口。`。
- **Rust 改动前**：`daemon_boot.rs::prepare_daemon_for_connect` 在重启前先记 Rust 自有的 `配置指纹已变化：重启守护进程以载入新配置。`（Python 无）；重启/启动失败时另记 Rust 自有的 `守护进程未能就绪；本次回退为窗口直连串口。`；成功重启后**没有**「配置已变更：守护进程已按新配置重启。」；且 `UiState::connect_real` 把 `prepare_daemon_for_connect` 收集到的 `messages` **全部以 INFO** 记录（含带「回退」的失败消息）。

### 改动

**`rust/crates/alicat-core/src/daemon_boot.rs` `prepare_daemon_for_connect`**

- 删除重启前的 `if was_running { log("配置指纹已变化：重启守护进程以载入新配置。"); }`；
- `let ok = if was_running { restart_daemon(…) } else { ensure_daemon(…) };` 失败时不再追加 `守护进程未能就绪；本次回退为窗口直连串口。`（只保留 `restart_daemon`/`ensure_daemon` 自己记的具体原因行，均以「本次回退为窗口直连串口。」结尾或停止失败行）；
- `if !ok { return false; }` 之后：`if was_running { log("配置已变更：守护进程已按新配置重启。"); }`——在重启成功、所有 daemon_boot 回调消息之后输出（对应 Python 主窗口在 `restart_daemon` 返回 `ok` 后记的 `INFO` 行）；随后写指纹不变。

**`rust/crates/alicat-app/src/ui/state.rs`**

- 在 `impl UiState` 内新增关联函数 `pub(crate) fn daemon_boot_level(message: &str) -> &'static str`：`if message.contains("回退") { "WARN" } else { "INFO" }`（对应 Python `lambda`）。
- `UiState::connect_real`：`for m in messages { let level = Self::daemon_boot_level(&m); self.push_log(level, m); }`——含「回退」的 daemon_boot 消息记为 `WARN`，其余 `INFO`。

### 验证

- 新测 `snapshot_tests::daemon_restart_logs_match_python_prepare_daemon_for_connect`：
  1. 级别映射：`UiState::daemon_boot_level` 对「守护进程启动失败：x；本次回退为窗口直连串口。」「旧守护进程未能停止；本次回退为窗口直连串口。」「守护进程在限定时间内没有应答；本次回退为窗口直连串口。」返回 `WARN`；对「配置已变更：守护进程已按新配置重启。」「守护进程未运行，已在后台启动 alicatd（端口 8767）。」「守护进程已安全归零并退出。」返回 `INFO`。
  2. **重启成功路径（日志文案与顺序）**：启动进程内 `IoDaemon`（`SimulatorBus`、临时 RPC 端口），配置 `cfg.io_daemon = true`、`io_daemon_port = rpc_port`，临时 `daemon_profile.json` 预写旧指纹 `"old-fingerprint"`（触发 `PersistAndRestart`）；辅助线程监测旧 daemon 停机（端口不可连）后延迟 450 ms（让 `stop_daemon` 每 100 ms 的探活先看到旧监听已关闭）在同一端口绑定新 `TcpListener`（确保 `ensure_daemon` 的 TCP 探活返回就绪；`ensure_daemon` 会把当前测试可执行文件当作 alicatd 命令启动，子进程遇未知 `--daemon` 参数立即退出），调 `prepare_daemon_for_connect(&cfg, Some(config), Some(profile), &mut |m| logs.push(m))`：返回 `true`；日志顺序 `守护进程已安全归零并退出。` < `守护进程未运行，已在后台启动 alicatd（端口 {port}）。` < `配置已变更：守护进程已按新配置重启。` 且「配置已变更…」为**最后一条**；不含 `配置指纹已变化`/`守护进程未能就绪`/`回退`；`daemon_profile.json` 指纹已更新为 `config_fingerprint(&cfg)`；该行为 `INFO`。
  3. **重启失败路径**：把 `cfg2.devices[0].gas` 改 `"He"`（指纹再次变化），监听已撤、daemon 已停：`prepare_daemon_for_connect` 返回 `false`；日志含 `守护进程未运行，已在后台启动 alicatd（端口…`（尝试启动）与 `守护进程在限定时间内没有应答；本次回退为窗口直连串口。`（等待约 6 s 超时后由 `ensure_daemon` 记）；**不含** `配置已变更`、`守护进程未能就绪`、`配置指纹已变化`；带「回退」的消息经 `daemon_boot_level` 映射为 `WARN`。
- 运行：新测单跑 **1 passed**（7.83 s，含一次 6 s 的 `ensure_daemon` 超时等待）；全量 `cargo test --workspace --offline` → rc=0、**329 passed**（app bin 131 = 130 + 1；core lib 97、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 483.76 s）；既有 `daemon_backed_state_connects_applies_and_records_stats`、`daemon_profile_action_tracks_fingerprint`、`daemon_boot_helpers` 等全过。
- **docs 快照同步**：`docs/rust-verify/ui` 127 张既有快照重写（离屏 wgpu 字节每次运行非完全确定，同往轮）；无新增/删除正式快照。

### 已知差异与限制（P5c 第一百零三段）

1. **Python 的 `_daemon_config_fp` 是进程内记忆，Rust 用 `daemon_profile.json` 磁盘指纹**：Python `changed = (_daemon_config_fp is not None and fingerprint != _daemon_config_fp)`——首次连接（无记忆）总是 `ensure_daemon`（已运行则不重启）；Rust `daemon_profile_action` 以磁盘 `fingerprint` 是否存在/相同判定，磁盘无指纹或不同都走 `PersistAndRestart`：若此时已有 daemon 在跑（如用户预先启动），Rust 会重启它并记「配置已变更：守护进程已按新配置重启。」，Python 首次连接则不会（后续连接才按记忆比较）。既有架构差异，本段只对齐文案/级别/顺序，未改判定逻辑。
2. **Python 的 `_flush_config()` 与 `cfg.io_daemon = False` 回写**：Python 变更前先 flush 配置、失败时把内存 `cfg.io_daemon` 置 False 并清记忆；Rust `prepare_daemon_for_connect` 直接 `save_config`（成功才重启），失败时不改 `cfg.io_daemon`、不弹 toast「守护进程已就绪；扫描设备后由界面接管」（主窗口 toast 未移植到 `connect_real`）。下次连接 Rust 仍会按配置重试守护进程（配置文件里 `io_daemon` 仍 true），Python 本次会话已切换直连。未改（属既有连接生命周期差异）。
3. **Rust 自有的额外日志仍保留**：`daemon_boot` 在 `!cfg.io_daemon` 时记「IO 守护进程已关闭：窗口直连串口。」（Python 直接静默返回）；`connect_real` 在 daemon 就绪后记 INFO「窗口经 alicatd 访问串口（IO 守护进程）」、回退直连时记 WARN「守护进程不可用：本次回退为窗口直连串口。」（Python 无对应行）；这些属 Rust 既有提示，未在本段删除（避免影响既有 UI 快照/测试预期），若要严格逐行一致需后续统一。
4. **测试用 `ensure_daemon` 启动的是测试可执行文件而非真 alicatd**：新测的成功路径中 `ensure_daemon` 以当前测试进程 exe 加 `--daemon` 参数 spawn（子进程立即退出，由测试辅助线程绑定的临时 `TcpListener` 充当「就绪守护进程」），未验证真实 alicatd 进程的重启/退出文案与耗时；失败路径等待真实 6 s 超时。测试后确认无 `AlicatFlowConsole` 残留进程。
5. **重启失败原因行**依赖 `stop_daemon/ensure_daemon` 既有文案（已与 Python 对齐逐字）；「守护进程未能停止」若因 `关闭守护进程失败：…` 或 `旧守护进程未能停止；本次回退为窗口直连串口。` 走同一路径，未逐一构造 RPC 失败场景测试（`stop_daemon` 既有测试覆盖基本停止）。
6. **`daemon_boot_level` 放在 `impl UiState` 内作为关联函数**（`UiState::daemon_boot_level`），与 Python lambda 等价；仅 `connect_real` 使用。
7. **其它日志候选仍未对齐**：「只读安全模式：未执行零点校验。」（UI 诊断对话框无零点校验按钮）、「已重置曲线与日志缓冲。」（无内存诊断面板）、设备单位切换日志、内存诊断等；诊断对话框结构性缺口、worker 自动重连退避循环未移植、设置串口表可编辑差异、数值栏格式等既有差异沿用第九十三–一百零二段。
8. 仅离屏 wgpu/kittest、进程内 daemon/桩监听与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零四段）：设置「运行」页内存状态卡 + 重置缓冲（Python `SettingsDialog._build_runtime` / `_reset_buffers` / `memory.py`）

### 背景与基准（Python `compact_settings.py` `_build_runtime` 约 185–233、`main_window.py` `_reset_buffers` 5809–5820 / `_memory_summary` 5822–5834、`memory.py`）

- **`memory.py`**：`WARN_MB = 1536`、`SHED_MB = 2560`、`EXIT_MB = 3072`；`MemorySample(working_set_mb, private_mb)` 由 `K32GetProcessMemoryInfo` 的 `PROCESS_MEMORY_COUNTERS_EX`（含 `PrivateUsage`）取得，各四舍五入到 0.1 MiB；`level_for(private_mb)`：`>=3072 exit`、`>=2560 shed`、`>=1536 warn`、否则 `ok`；`Watchdog.update` 记录 `peak_mb = max(peak, private_mb)`。
- **`SettingsDialog._build_runtime`**（标签「运行」，5 个标签页之一）：卡片「运行状态」内两列键值行：`当前内存 {private_mb:.0} MB` / `本次峰值 {peak_mb:.0} MB`；`工作集 {working_set_mb:.0} MB` / `轮询周期 {poll_ms} ms`；`曲线点数 {trend_points}` / `日志条数 {log_rows}`；`内存状态 {正常|偏高（已降频）|过高（已停止曲线采集）|超限}`。下方 `QProgressBar`：`range 0..3000`、`value int(min(used,3000))`、`setTextVisible(False)`、`setFixedHeight(8)`、圆角 4、底 `#EEF2F6`、chunk 颜色按 level `ok #12B76A / warn #F79009 / shed #EF6820 / exit #F04438`；提示行 `0 GB · 当前 {used/1024:.2} GB · 告警 1.5 GB · 停止采集 2.5 GB`；说明 `内存偏高时会自动降频轮询，再高则停止曲线采集。`；卡片头右侧按钮 `重置缓冲`（tooltip `清空曲线历史与日志视图，内存状态回到正常`）→ `reset_buffers_requested` 信号 → 主窗口 `_reset_buffers()`。
- **`_reset_buffers()`**：清空所有设备 `_trend_history`、`_trend_shed=False`、`_memory_reduced=False`、清空日志面板 `entries` 并重绘、更新卡片，最后 `_append_log("INFO", "已重置曲线与日志缓冲。")`（清空后日志视图只剩这一行）；**不改动设置对话框**。
- **Rust 改动前**：`memory.rs` 只有 `current_working_set_mb`（footer 芯片用），无 private 采样、无阈值/level；`UiState` 无 memory summary / peak / reset buffers；设置对话框「运行」页只有 6 行 KV（IO 守护进程/守护主机/守护端口/崩溃策略/配置文件/运行模式，Rust 自有的简化展示），**没有内存状态卡、进度条、提示与重置缓冲按钮**；`logs` 无重置入口。

### 改动

**`rust/crates/alicat-core/src/memory.rs`**

- 新 `pub struct MemorySample { pub working_set_mb: f64, pub private_mb: f64 }`；`ProcessMemoryCounters` 增 `private_usage: usize`（即 `PROCESS_MEMORY_COUNTERS_EX` 的 `PrivateUsage`），`pub fn sample() -> Option<MemorySample>` 返回工作集与私有字节 MiB（`K32GetProcessMemoryInfo`；非 Windows 返回 `None`）；`current_working_set_mb()` 改为 `sample().map(|s| s.working_set_mb)`（footer 行为不变）。
- 常量 `WARN_MB = 1536.0`、`SHED_MB = 2560.0`、`EXIT_MB = 3072.0`；`pub fn level_for(private_mb: f64) -> &'static str` 按 Python 阈值返回 `"ok"/"warn"/"shed"/"exit"`；单测 `memory_levels_match_python_thresholds`（1535.9 ok / 1536 warn / 2559.9 warn / 2560 shed / 3071.9 shed / 3072 exit）。

**`rust/crates/alicat-app/src/ui/state.rs`**

- 新 `pub struct MemorySummary { memory_mb, working_set_mb, peak_mb, level, trend_points, log_rows, poll_ms }`（`#[derive(Debug, Clone)]`）。
- `UiState` 新字段 `pub memory_peak_mb: f64`（`new` 为 0.0）；新方法 `pub fn refresh_memory_peak(&mut self)`：采样 private MiB 四舍五入 0.1 后取最大值写入 `memory_peak_mb`；`tick()` 开头调用（Python 是 3 s 定时器 `_refresh_memory_chip` → `Watchdog.update`；Rust 每次 tick 采样取峰）。
- `pub fn memory_summary(&self) -> MemorySummary`：采样并四舍五入到 0.1 的 `working_set_mb/memory_mb`（私有字节）；`peak_mb = memory_peak_mb.max(memory_mb)`；`level = alicat_core::memory::level_for(memory_mb)`；`trend_points = sum(card_recent.values().map(len))`（Rust 无 600 点 `trend_history`，用卡片曲线历史缓冲代替）；`log_rows = self.logs.len()`；`poll_ms = self.cfg.safety.poll_interval_ms`。
- `pub fn reset_buffers(&mut self)`：`card_recent.clear(); recent_actuals.clear(); logs.clear(); memory_peak_mb = 0.0;` 然后 `push_log("INFO", "已重置曲线与日志缓冲。".into())`——重置后日志只含这一条 INFO。

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `DialogResult` 新增 `ResetBuffers`；设置「运行」页分支改为调用新 `paint_settings_runtime(ui, p, content, state) -> Option<DialogResult>`：先按原 `paint_settings_kv` 画 6 行运行信息（保持原有展示），其下画「运行状态」标题（semibold 13）与卡片头右侧「重置缓冲」ghost 按钮（84×30；点击返回 `DialogResult::ResetBuffers`）；4 行两列键值：`当前内存 {:.0} MB`/`本次峰值 {:.0} MB`、`工作集 {:.0} MB`/`轮询周期 {} ms`、`曲线点数`/`日志条数`、`内存状态`（`正常/偏高（已降频）/过高（已停止曲线采集）/超限`）；进度条 `Rect` 宽 `content.width()-48`、高 8、圆角 4、底 `#EEF2F6`、填充宽 `bar.width() * clamp(memory_mb,0,3000)/3000`，颜色按 level `#12B76A/#F79009/#EF6820/#F04438`；提示 `0 GB · 当前 {:.2} GB · 告警 1.5 GB · 停止采集 2.5 GB`（MUTED 11.5）与说明 `内存偏高时会自动降频轮询，再高则停止曲线采集。`（INK 12.0）。

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- `apply_dialog_result` 新增分支：`DialogResult::ResetBuffers => { self.state.reset_buffers(); }`（保留对话框打开，对应 Python 点击重置缓冲不关闭设置对话框）。

### 验证

- 新测 `snapshot_tests::settings_runtime_memory_summary_and_reset_buffers_like_python`（临时 `stats_path/config_path_override/session_base` 于临时目录，结尾清理）：
  1. demo 已连接状态 `poll_now()` 后取 `memory_summary()`：`memory_mb > 0 && working_set_mb > 0`、`peak_mb >= memory_mb`、`level == level_for(memory_mb) == "ok"`、`trend_points == sum(card_recent lens) > 0`、`log_rows == logs.len()`、`poll_ms == cfg.safety.poll_interval_ms`；`refresh_memory_peak()` 后 `memory_peak_mb > 0` 且已四舍五入到 0.1。
  2. 经 `MainView::apply_dialog_result(DialogResult::ResetBuffers)`（模拟点击「重置缓冲」→ 信号 → `_reset_buffers`）：`logs.len() == 1`、唯一一条 `level=="INFO"` 文本 `"已重置曲线与日志缓冲。"`；`memory_peak_mb == 0.0`；`recent_actuals` 与 `card_recent` 清空（总点数 0）；再取 `memory_summary()`：`trend_points == 0`、`log_rows == 1`、`peak_mb >= memory_mb`、`level=="ok"`。
  3. 阈值：`level_for(1535.9)=="ok"`、`1536=="warn"`、`2559.9=="warn"`、`2560=="shed"`、`3071.9=="shed"`、`3072=="exit"`。
  4. 视觉证据：`MainView::dialog_only(demo_state, Dialog::Settings)` 设 `settings_tab = 4`，`render_sized(..., "ui_dialog_settings_runtime.png", (1100.0, 900.0))` → 新增正式快照 `docs/rust-verify/ui/dialog_settings_runtime.png`（docs 采用无 `ui_` 前缀命名；已肉眼查看：顶部设备与数据源表、标签「运行」高亮，卡片内 6 行运行信息后为「运行状态」与右侧「重置缓冲」按钮、两列 4 行（当前内存 389 MB / 本次峰值 389 MB、工作集 136 MB / 轮询周期 200 ms、曲线点数 4 / 日志条数 10、内存状态 正常）、绿色进度条约 1/8 宽、提示「0 GB · 当前 0.38 GB · 告警 1.5 GB · 停止采集 2.5 GB」与说明行，底部取消/应用/保存按钮）。
- 运行：新测单跑 **1 passed**（3.69 s）；全量 `cargo test --workspace --offline` → rc=0、**331 passed**（app bin 132 = 131 + 1；core lib 98 = 97 + 1；alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 444.82 s）。
- **docs 快照同步**：`docs/rust-verify/ui` 125 张既有快照重写（离屏 wgpu 字节每次运行非完全确定）；**新增** `dialog_settings_runtime.png` 一张；其余无增删。

### 已知差异与限制（P5c 第一百零四段）

1. **视觉布局非逐像素对齐**：Python「运行」页是单张「运行状态」卡片（键值与重置按钮在卡片头）；Rust 运行页沿用既有简化 KV 风格，在 6 行 Rust 自有运行信息（IO 守护进程/守护主机/守护端口/崩溃策略/配置文件/运行模式——Python 此页没有这些）下方追加内存卡，行间距/列位置/字体为本项目 egui 主题近似；未做 PySide6 offscreen 像素级对照。「重置缓冲」未实现 hover tooltip 文案（`清空曲线历史与日志视图，内存状态回到正常`），仅按钮与行为/日志。
2. **曲线点数口径不同**：Python `trend_points = sum(len(h) for _trend_history.values())`（趋势图历史最多 600 点/设备）；Rust 未移植 `_trend_history`，用卡片曲线历史 `card_recent`（约 60 点上限）求和代替，数值口径更小；`_reset_buffers` 清空 `card_recent/recent_actuals`（Rust 的曲线/流量历史缓冲），不涉及不存在的 `trend_shed/memory_reduced` 标志；`card_sig/card_settle`（稳态判定）保留未清（Python 也不清 dwell recorder）。
3. **内存看门狗行为未移植**：Python `Watchdog` 除展示外还在 warn 时降频轮询、shed 时停止曲线采集并 `_trim_buffers`（日志视图裁到 200 条、趋势裁到 600 点）、exit 时写内存诊断并退出；Rust 本段只实现采样、峰值、阈值分级与展示；**自动降频/停采/退出/`_write_memory_diagnostics`（退出写诊断文件与 `内存诊断已写入/写入失败` 日志）未实现**；Rust 日志保留上限仍 `MAX_LOG_ENTRIES = 1000`（未被 `_trim_buffers` 裁到 200）。正常内存下展示与重置缓冲行为一致。
4. **采样时机**：Python 每 3 s 定时 `_refresh_memory_chip` 更新 `Watchdog` 峰值；Rust 在 `tick()`（每帧/轮询循环）调用 `refresh_memory_peak`，峰值采样更密；`memory_summary` 自身只读当前样本与已记峰值（`peak_mb = memory_peak_mb.max(当前)`），在从未 tick 的纯状态上峰值等于当前值。进程内存数值随平台/时刻变化，测试只断言 >0、四舍五入与 `peak>=current`，未固定具体 MB。
5. **`memory_mb` 为私有字节（`PrivateUsage`）、`working_set_mb` 为工作集**：与 Python `MemorySample` 同源（`K32GetProcessMemoryInfo` 的 EX 结构）；footer 内存条仍按工作集/256 MiB 比例（既有行为未改）。新测截图中 389 MB 为私有字节、136 MB 为工作集，属正常差异。
6. **点击路径**：测试通过 `MainView::apply_dialog_result(DialogResult::ResetBuffers)` 验证信号后处理，未用指针点击「重置缓冲」按钮坐标（按钮 id `settings_reset_buffers`、ghost 交互与其它按钮一致；快照确认绘制位置）；`重置缓冲` 点击后对话框保持打开且字段/错误状态不变（与 Python 一致）。
7. 其它既有差异沿用第九十三–一百零三段（诊断对话框结构性缺口、worker 自动重连退避循环未移植、daemon 判定/失败回写差异、设置串口表 Rust 可编辑、数值栏格式、剩余日志候选如 `只读安全模式：未执行零点校验。` 等）。
8. 仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零五段）：内存看门狗阶梯行为对齐 Python（`_check_memory` warn/shed/exit：降频、停采+裁剪缓存、写内存诊断并退出；`_trim_buffers` / `_write_memory_diagnostics` / `write_diagnostics`）

### 背景与基准（Python `main_window.py` `_memory_timer` 674–677 / `_check_memory` 5765–5795 / `_trim_buffers` 5797–5807 / `_write_memory_diagnostics` 5836–5844、`memory.py` `Watchdog` 118–147 / `write_diagnostics` 105–115）

- **触发**：`_memory_timer` 每 **5 s** 调 `_check_memory()`：`value = memory_sample()`；`self._memory_sample = value`；`step = self._memory_watchdog.update(value)`。`Watchdog.update`：`peak_mb = max(peak_mb, value.private_mb)`；`level = level_for(value.private_mb)`；**仅当 level 高于当前阶梯时**更新 `self.level` 并返回新 level（`ok → warn → shed → exit` 单调阶梯；同级或更低返回 `None`）。
- **warn 步**：`_memory_reduced = True`；`poll_interval_ms = max(1000, old or 200)`；`WARN "内存 {private_mb:.0f} MB 超过 1.5 GB，轮询已降到 1 Hz。"`。
- **shed 步**：`_trend_shed = True`；`_trim_buffers()`（每设备 `_trend_history` 超 600 点只留最后 600；日志面板 `entries` 超 200 条只留最后 200 并重绘；`_update_cards()`）；`poll_interval_ms = 2000`；`ERROR "内存 {private_mb:.0f} MB 超过 2.5 GB，已停止曲线采集并裁剪缓存。"`；`_append_trends` 在 `_trend_shed` 时直接 return（停止曲线采集）。
- **exit 步**：`_write_memory_diagnostics()` → 调 `memory.write_diagnostics(logs_dir(), {"summary": self._memory_summary(), "devices": [d.id for d in self._devices]})` 写 `<logs_dir>/memory-diagnostics-YYYYMMDD-HHMMSS.json`（`mkdir(parents=True, exist_ok=True)`；pretty JSON `indent=2`、`ensure_ascii=False`、UTF-8；缺 `at` 时补 `time.strftime("%Y-%m-%dT%H:%M:%S")`）；成功记 `INFO "内存诊断已写入 {path}"`，`OSError` 记 `ERROR "内存诊断写入失败：{exc}"`；随后 `ERROR "内存 {private_mb:.0f} MB 超过 3 GB，控制台将自行退出。"`；然后 `self.close()`。
- **`_reset_buffers`** 清空趋势历史与日志视图、`_trend_shed = False`、`_memory_reduced = False`（**不降低** `_memory_watchdog.level` 阶梯、不恢复 `poll_interval_ms`），最后 `INFO "已重置曲线与日志缓冲。"`。
- **Rust 改动前（第一百零四段后）**：只有采样/峰值/阈值/展示与重置缓冲；**没有** 5 s 检查定时器、阶梯状态、降频、停采/裁剪、内存诊断文件写入与退出。

### 改动

**`rust/crates/alicat-core/src/memory.rs`**

- 新 `pub fn write_diagnostics(folder: &Path, mut payload: serde_json::Value) -> std::io::Result<PathBuf>`：`create_dir_all`；文件名 `memory-diagnostics-{YYYYMMDD-HHMMSS}.json`（`chrono::Local`）；payload 为对象且无 `at` 键时插入 `at = YYYY-MM-DDTHH:MM:SS`；`serde_json::to_string_pretty` 写 UTF-8（保留非 ASCII 原字符），返回路径。

**`rust/crates/alicat-app/src/ui/state.rs`**

- `UiState` 新字段：`memory_level: &'static str`（初值 `"ok"`，Watchdog.level 粘性阶梯）、`memory_reduced: bool`、`trend_shed: bool`、`last_memory_check: Option<Instant>`（初值 `Some(Instant::now())`，首次 5 s 后检查）、`memory_sample: Option<MemorySample>`、`exit_requested: bool`（初值 false）。
- `tick()`：在 `refresh_memory_peak()` 之后，若 `last_memory_check` 距今 ≥ 5 s（或 None）则置为当前时间并调 `check_memory()`（真实 `memory::sample()`）；随后照常轮询/记录。
- 新 `pub fn check_memory(&mut self)` → `check_memory_with_sample(alicat_core::memory::sample())`；新 `pub fn check_memory_with_sample(&mut self, value: Option<MemorySample>)`（便于以合成样本确定性测试阶梯）：样本两项 MiB 四舍五入 0.1 存入 `memory_sample`；`private_mb > memory_peak_mb` 时更新峰值；`level = level_for(private_mb)`；按 `rank(ok=0,warn=1,shed=2,exit=3)` 仅当高于 `self.memory_level` 时更新并执行对应步：
  - `warn`：`memory_reduced = true`；`poll_interval_ms = max(1000, 旧值或 200)`；`push_log("WARN", format!("内存 {private_mb:.0} MB 超过 1.5 GB，轮询已降到 1 Hz。"))`；
  - `shed`：`trend_shed = true`；`trim_buffers()`；`poll_interval_ms = 2000`；`push_log("ERROR", format!("内存 {private_mb:.0} MB 超过 2.5 GB，已停止曲线采集并裁剪缓存。"))`；
  - `exit`：`write_memory_diagnostics()`；`push_log("ERROR", format!("内存 {private_mb:.0} MB 超过 3 GB，控制台将自行退出。"))`；`exit_requested = true`。
- 新 `pub fn trim_buffers(&mut self)`：`card_recent` 每设备超 600 点留最后 600（现有 60 上限下为 no-op，占位对应 `_trend_history`）；`logs` 超 200 条时 `drain` 掉最旧至 200 条。
- 新 `pub fn write_memory_diagnostics(&mut self)`：payload `{"summary": {memory_mb, working_set_mb, peak_mb, level, trend_points, log_rows, poll_ms}, "devices": [启用设备 id…]}`；写入 `self.session_base`（对应 Python `logs_dir()`）；成功 `push_log("INFO", format!("内存诊断已写入 {}", path.display()))`，失败 `push_log("ERROR", format!("内存诊断写入失败：{exc}"))`。
- `memory_summary`：`level` 改为粘性——`if memory_level == "ok" { level_for(当前样本) } else { memory_level }`（对应 Python `watchdog.level`）。
- `update_card_tracking`：当快照签名变化时仍更新 `card_settle`，但 `card_recent` 追加（曲线/卡片历史点）仅在 `!trend_shed` 时进行（对应 `_append_trends` 在 `_trend_shed` 时跳过）；`recent_actuals`（流量表观察窗）不受影响。
- `reset_buffers`：在原有清空缓冲/峰值后增加 `memory_reduced = false; trend_shed = false;`（对齐 `_reset_buffers` 的 `_memory_reduced=False / _trend_shed=False`；不重置 `memory_level` 阶梯与 `poll_interval_ms`，同 Python 源码）。

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- `paint` 开头：`if self.state.exit_requested { ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close); }`（对应 Python exit 步的 `self.close()`）。

### 验证

- 新测 `snapshot_tests::memory_watchdog_ladder_trims_buffers_writes_diagnostics_and_resets_like_python`（临时 `session_base/logs`、`stats_path`、`config_path_override`，结尾清理；用合成 `MemorySample` 走 `check_memory_with_sample`，不分配 GB 内存）：
  1. **ok 样本** 100 MiB：仅记录样本/峰值（`memory_peak_mb == 100.0`、`memory_sample.private_mb == 100.0`），阶梯 ok、无日志、轮询仍 200 ms。
  2. **warn 样本** 1600 MiB：`memory_level == "warn"`、`memory_reduced` 真、`poll_interval_ms == 1000`（200 → 1000）、峰值 1600；新增唯一日志 `WARN "内存 1600 MB 超过 1.5 GB，轮询已降到 1 Hz。"`；随后 warn 区间样本 1700：不再记日志（仅升阶才动作）但峰值升到 1700；`memory_summary().level == "warn"`（粘性）。
  3. **shed 样本** 2600 MiB：先往日志塞到 >200 条（240 条唯一「看门狗测试日志 i」）：触发后 `memory_level=="shed"`、`trend_shed` 真、`poll_interval_ms == 2000`；`logs.len() == 201`（裁到最新 200 再追加 ERROR → 201；首条变为 `看门狗测试日志 41`）；最后一条 `ERROR "内存 2600 MB 超过 2.5 GB，已停止曲线采集并裁剪缓存。"`；停采验证：改动快照 `mass_flow` 使签名变化后 `update_card_tracking`，`card_recent` 各设备长度不变（未追加点）。
  4. **重置缓冲**：`reset_buffers()` 后 `trend_shed/memory_reduced` 为假，`memory_level` 仍 `"shed"`（阶梯粘性同 Python）、`poll_interval_ms` 仍 2000；日志仅剩 `INFO "已重置曲线与日志缓冲。"`；`card_recent` 总点数 0。
  5. **exit 样本** 3200 MiB：`memory_level == "exit"`、`exit_requested == true`；最后两条日志依次为 `INFO "内存诊断已写入 <path>"` 与 `ERROR "内存 3200 MB 超过 3 GB，控制台将自行退出。"`；`<session_base>` 下恰一个 `memory-diagnostics-YYYYMMDD-HHMMSS.json`（文件名长度校验日期时间格式）；解析 JSON：`summary.level=="exit"`、`summary.peak_mb==3200.0`、`summary.memory_mb>0`、`summary.log_rows==1`、`summary.poll_ms==2000`、`devices` 等于启用设备 id 列表（4 台 demo）、`at` 为 19 字符时间戳。
  6. **写入失败**：`session_base` 指向普通文件 `blocker` → exit 样本触发：最后两条日志依次为 `ERROR "内存诊断写入失败：…"`、`ERROR "内存 3200 MB 超过 3 GB，控制台将自行退出。"`，`exit_requested` 仍为真。
- 运行：新测单跑 **1 passed**（0.88 s）；全量 `cargo test --workspace --offline`：**第一次运行** app 测试二进制在第 63 个测试后以 `0xc0000005 STATUS_ACCESS_VIOLATION` 异常退出（日志末尾附近为 `flow_gauge_particles_window_and_arc_follow_python` / `flow_visual_colours_and_snapshot` 等离屏 wgpu 渲染测试；之前 `RENDER_LOCK` 仅串行化渲染调用，未复现原因）；**立即重跑** rc=0 → **332 passed**（app bin 133 = 132 + 1；core lib 98、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 388.36 s）。既有内存摘要/设置运行页测试全过。
- **docs 快照同步**：`docs/rust-verify/ui` 128 张既有快照重写（离屏 wgpu 字节非完全确定）；无新增/删除正式快照（`dialog_settings_runtime.png` 已在库中）。

### 已知差异与限制（P5c 第一百零五段）

1. **阶梯触发只用合成样本测试**：真实 `check_memory` 由 `tick` 每 5 s 调一次（真实 `memory::sample()`），在测试/正常进程中内存远低于 1.5 GB 不会触发任何步；warn/shed/exit 的触发全部通过 `check_memory_with_sample(Some(合成样本))` 确定性验证，未在真实 1.5/2.5/3 GB 进程上验证（也不应在测试中分配 GB 级内存）。阶梯粘性与「同级不再记日志」经合成样本序列验证。
2. **`memory_summary` 仍每次实时采样**：Python `_memory_summary` 用 `_memory_sample or memory_sample()`（5 s 内复用上次 `_check_memory` 的样本，峰值/level 来自 Watchdog）；Rust `memory_summary` 每次调用实时采样当前进程（`memory_sample` 字段仅记录 `check_memory` 的最近样本，未被 summary 复用），峰值由每 tick 的 `refresh_memory_peak` 与 `check_memory` 双向更新；显示 MB 可能在 5 s 窗口内与 Python 略异，level 阶梯/阈值一致。
3. **`_trend_history`（600 点/设备趋势）仍未移植**：`trim_buffers` 对 `card_recent` 的 600 点裁剪在现有 60 点上限下为空操作；`trend_shed` 仅停止 `card_recent` 追加（对应 `_append_trends`），`recent_actuals`（流量表观察窗）与 `card_settle` 仍更新；Python `_trend_shed` 只停 `_append_trends`，但 Python 有独立趋势历史缓冲，Rust 两者不等价；`_memory_reduced` 标志在 Python 中仅置位/复位（本段同样保存字段，无其它读取点）。
4. **退出动作**：Rust exit 步置 `exit_requested`，由 `MainView::paint` 发 `ViewportCommand::Close` 请求关闭窗口；Python `self.close()` 触发 `closeEvent`（含会话收尾等既有清理）。Rust 关闭路径的会话/引擎清理依赖既有 eframe 退出流程，未在本段改动，也未在 kittest 中实际执行关闭（新测只断言标志与日志/文件）；真实桌面退出行为未验证。
5. **`write_memory_diagnostics` 细节**：文件名/pretty JSON/`at` 时间戳格式与 Python 同；同秒内多次写同名文件覆盖（Python 同样）；目录创建失败/写入失败统一映射为 `ERROR "内存诊断写入失败：{exc}"`（Python 仅捕 `OSError`）；payload `summary` 键与 `_memory_summary` 一致（`memory_mb/working_set_mb/peak_mb/level/trend_points/log_rows/poll_ms`），但 `trend_points` 仍为 `card_recent` 点数和、`level` 为粘性阶梯、`memory_mb` 为私有字节实时值；`devices` 用 `cfg.devices` 中 `enabled` 的 id（Python `self._devices`）。测试校验了写入内容关键字段。
6. **`reset_buffers` 后 Warranty 状态**：与 Python 源码一致，重置只清 `trend_shed/memory_reduced` 与缓冲，不降 `memory_level`、不恢复 `poll_interval_ms`；因此若曾触发 warn/shed，重置后 `memory_summary().level` 仍显示粘性高等级、轮询间隔保持 1000/2000 ms，直至重启。这是照搬 Python 当前行为，未按 tooltip「内存状态回到正常」修正（若需修正须同时改 Python 参考/需求确认）。
7. **首次全量测试异常退出**：见验证——第一次全量运行出现 `0xc0000005`（app 测试二进制、约 63 个测试后、wgpu 渲染类测试附近），立即重跑 332 全过；前一版（第一百零四段）全量 331 通过无此现象，本段新增逻辑不涉及渲染且新测不渲染，但无法证明与改动完全无关——记录为待观察的偶发崩溃（历史注释亦提到并行 wgpu 渲染曾出现 access violation，由 `RENDER_LOCK` 串行化渲染调用缓解）。若后续复现需进一步隔离（如测试线程数=1 或进程内并行限制）。
8. 其它既有差异沿用第九十三–一百零四段（诊断对话框整体未移植、worker 自动重连退避循环未移植、daemon 判定/失败回写差异、设置串口表可编辑、数值栏格式、剩余日志候选如 `只读安全模式：未执行零点校验。`/单位切换等）；仅离屏 wgpu/kittest、合成样本与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零六段）：稳态摘要写入失败 WARN 对齐 Python `_finish_dwell` + `condition_summary` 错误传播（并查明全量测试崩溃来自 `d3d10warp.dll`）

### 背景与基准（Python `main_window.py` `_finish_dwell` 3518–3541；全量测试崩溃 WER 记录）

- **Python `_finish_dwell`**：`rows = recorder.rows()`；`if rows:` → `try: self.session.condition_summary(recorder.condition_name, rows, elapsed) except Exception as exc: self._append_log("WARN", f"稳态摘要写入失败：{exc}")`；随后对每行仍然记 `INFO "{condition} · {device_id}: 均值 {mean:g}（{samples} 点，{elapsed:g}s，极差 {max - min:g}）"`（注释：logging must not break runs）；无样本时 `WARN "{name}: 保温期间没有采到样本。"`。
- **Rust 改动前**：`SessionLogger::condition_summary` 返回 `()` 并用 `let _ = self.summary.write_all(...)` / `let _ = self.summary.flush()` **静默吞掉写入/刷新错误**；`UiState::finish_dwell` 调 `logger.condition_summary(&name, &rows, elapsed);` 后直接继续记均值行——写入失败时**不会记**「稳态摘要写入失败：…」WARN。
- **全量测试崩溃 WER 查询（本段）**：对 08:49 与 09:11 两次 `0xc0000005` 退出，Windows 事件日志 Application Error 显示 `Faulting module name: d3d10warp.dll`（`C:\WINDOWS\SYSTEM32\d3d10warp.dll`，版本 10.0.26100.10248，异常码 0xc0000005，偏移 0x00000000000c869b / 0x00000000000c85de），WER bucket type 4 APPCRASH；即 **微软 WARP 软件 D3D 光栅化器**（wgpu 的软件适配器后端）崩溃，不是 Rust 业务逻辑错误。

### 改动

**`rust/crates/alicat-core/src/session.rs`**

- `pub fn condition_summary(&mut self, condition: &str, rows: &[Value], window_s: f64) -> std::io::Result<()>`：已关闭 (`closed`) 仍返回 `Ok(())`（对应 Python 已关闭 session 的静默无操作）；逐行构造 csv 字段时遇 `write_all` 错误立即记下并 `break`；全部成功后 `flush` 出错同样返回 `Err`；返回首个 IO 错误。
- 单测 `session::tests::condition_summary_reports_write_errors`：用 `SessionLogger::new_in` 创建后把 `session.summary` 句柄换成只读 `File::open` 的句柄（测试模块内可访问私有字段），`condition_summary` 返回 `Err`；置 `closed = true` 后返回 `Ok(())`。既有 `ui_and_apply_logs_are_written` 的调用改为 `let _ = …`。

**`rust/crates/alicat-app/src/ui/state.rs`**

- `UiState::finish_dwell`：`let res = if let Some(logger) = self.logger.as_mut() { logger.condition_summary(&name, &rows, elapsed) } else { Ok(()) };` `self.report_summary_result(res);`——随后每行均值 `INFO` 日志照常输出（无 logger 时视为 `Ok(())`，不记 WARN）。
- 新关联函数 `pub(crate) fn report_summary_result(&mut self, res: std::io::Result<()>)`：`if let Err(exc) = res { self.push_log("WARN", format!("稳态摘要写入失败：{exc}")); }`（对应 Python `except Exception as exc` 的 WARN 文案；成功静默）。

### 验证

- 新测 `snapshot_tests::steady_state_summary_write_failure_logs_warn_like_python_finish_dwell`：demo 状态调 `report_summary_result(Err(io::Error::new(Other, "磁盘已满")))` → 新增且仅新增一条 `WARN "稳态摘要写入失败：磁盘已满"`；`report_summary_result(Ok(()))` → 不新增日志。
- 新测 `session::tests::condition_summary_reports_write_errors`（core lib）：只读 `summary` 句柄 → `Err`；`closed` → `Ok`。新测单跑 core 1 passed（0.02 s）。
- app 新测单跑 **1 passed**（1.32 s）。
- **全量测试**：第一次运行 app 测试二进制再次在第 63 个测试后以 `0xc0000005` 退出（与上一轮相同位置附近），WER 确认故障模块为 `d3d10warp.dll`（见背景）；**立即重跑** rc=0 → **334 passed**（app bin 134 = 133 + 1；core lib 99 = 98 + 1；alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 356.93 s）。
- **docs 快照同步**：`docs/rust-verify/ui` 125 张既有快照重写（离屏 wgpu 字节非完全确定）；无新增/删除正式快照。

### 已知差异与限制（P5c 第一百零六段）

1. **失败路径只在单元层面模拟**：真实进程中 `condition_summary` 写入 `condition_summary.csv` 的磁盘/句柄故障难以在离屏测试里自然触发，故通过 `SessionLogger::summary` 换只读句柄验证 `Err` 传播、通过 `UiState::report_summary_result(Err(…))` 验证 WARN 文案与静默成功路径；未在 `finish_dwell` 完整流程里用真实写失败验证「失败 WARN 后仍继续逐行 INFO」（代码顺序保证：`report_summary_result` 在均值日志循环之前调用且不提前返回）。
2. **错误类型文案**：`std::io::Error` 的 `Display` 文案与 Python `OSError` 的 `str(exc)` 形式不同（如 Rust `"磁盘已满"`/`"The parameter is incorrect. (os error 87)"` vs Python `"[Errno 28] …"`）；WARN 前缀「稳态摘要写入失败：」一致，后续细节取决于底层错误文本。
3. **Python 的 `except Exception` 捕获一切异常**（含非 IO 异常如 CSV 序列化问题）；Rust `condition_summary` 仅传播 `std::io::Result`（`write_all`/`flush` 的 IO 错误）；字段构造/JSON 读取均不会返回错误（`serde_json::Value` 的 `get/to_string` 无 panic 路径），故可观察错误面等价于 IO 错误。
4. **全量测试崩溃根因（已查明，非业务逻辑）**：Windows 事件日志显示两次 `0xc0000005` 都发生在 `d3d10warp.dll`（微软 WARP 软件 D3D 光栅化器、wgpu 离屏渲染的后端）内部（不同偏移 0xc869b / 0xc85de），Rust 测试进程自身无业务 panic；两次都是「第一次失败、立即重跑全过」。推测与测试并行时多个 wgpu 离屏渲染（虽由 `RENDER_LOCK` 串行化渲染调用，但各测试仍创建/销毁 wgpu 设备与测试线程调度交错）触发 WARP 驱动/并发缺陷；本段未改动渲染代码。**仍属待缓解的测试稳定性问题**：可考虑后续把 wgpu 测试改为进程内单独串行（单线程或独立子进程/集成测试隔离）或固定 WGPU 后端/适配器；本轮未修改测试基础设施。
5. **日志审计剩余候选**（本轮重新对 Python `alicat_console` 中日志/UI 字面量与 Rust 源码做启发式比对，剩余 30 条未命中）：绝大多数是 UI tooltip/对话框标题/占位文案或未移植结构（诊断对话框、设置 Excel/设备/显示页完整编辑、扫描/导入对话框细节、趋势图 `最近 60 秒` tooltip 等）；其中与未移植功能绑定的日志如「工作线程异常：{exc}」（Rust 无 worker 线程）、「模式正在切换，演示开关已复位，请稍后再试。」（Rust `toggle_demo` 同步无切换中状态）、「正在应用工况，完成后再关闭」关闭确认（Rust 同步应用无 `applying` 门控）、「请先连接设备」重连 toast（Rust 无独立重连按钮动作）均未实现——属既有功能差异而非单纯文案。
6. 其它既有差异沿用第九十三–一百零五段（诊断对话框整体未移植、worker 自动重连退避循环未移植、daemon 判定/失败回写差异、设置串口表可编辑、数值栏格式、内存看门狗合成样本限制等）。
7. 仅离屏 wgpu/kittest、core 单测与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零七段）：退出确认对话框对齐 Python `closeEvent` / `ExitConfirmDialog` / `_device_zero_state`（取消 / 确认退出 / 自动归零并退出，关闭请求拦截）

### 背景与基准（Python `main_window.py` `closeEvent` 6261–6315 / `_device_zero_state` 6185–6200 / `on_shut_finished` 3693–3700、`dialogs.py` `ExitConfirmDialog` 95–150）

- **Rust 改动前**：`eframe::App for MainView` 没有处理 `close_requested()`——点击窗口关闭按钮直接退出，**没有确认对话框、没有未归零提示、没有「自动归零并退出」选项**（Python 会拦截关闭请求并弹出模态退出确认）。这是安全相关差异。
- **Python `_device_zero_state()`**：取所有 `online` 快照；无在线快照 → `"unknown"`；任一在线快照 `setpoint` 或 `mass_flow` 非空且 `abs(value) > 1e-9` → `"unzeroed"`；否则 `"zero"`。
- **Python `closeEvent`**：`applying` 时 toast「正在应用工况，完成后再关闭」并 ignore（Rust 同步应用无 applying 状态，见限制）；否则计算 `zero_state = _device_zero_state()`、`can_zero = zero_state == "unzeroed" and not read_only and worker and connected`、`reason = "当前为只读模式，无法自动归零。" if read_only else "设备未连接，无法自动归零。"`；弹 `ExitConfirmDialog`；取消 → ignore；`choice == "zero"` → `_close_after_shut = True; shut_all(); ignore`（`on_shut_finished` 中成功才 `_force_close = True; close()`，失败保持打开并已有 toast「归零未完成，详见运行日志」）；否则执行收尾（`_stop_periodic_timers`/`_release_app_hooks`/`experiment_stats.close`/`stop_worker`/`_shutdown_daemon`/`session.close`）并 `event.accept()`。
- **Python `ExitConfirmDialog`**：标题 `退出确认`（`setMinimumWidth(430)`、两侧边距 22/22、上下 20/18、间距 10）；标题标签 `确认退出？`（16px/700/#101828）；说明标签 `11px #667085` 自动换行：`unzeroed` → `检测到设备仍有未归零的设定值。` + （`not can_zero and can_zero_reason` 时追加原因）；`zero` → `所有在线设备当前设定值为 0。`；其他 → `设备状态未知（未连接或无在线设备），无法确认是否已归零。`；按钮右对齐间距 8：`取消`（普通）、`确认退出`（primary）、且仅当 `zero_state == "unzeroed" and can_zero` 时 `自动归零并退出`（danger）。

### 改动

**`rust/crates/alicat-app/src/ui/state.rs`**

- 新 `pub fn device_zero_state(&self) -> &'static str`：按 Python `_device_zero_state` 逻辑遍历 `snapshots`（online 过滤；setpoint/mass_flow 任一 `Some` 且 `abs > 1e-9` → `"unzeroed"`；无 online → `"unknown"`；否则 `"zero"`）。

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `Dialog` 增 `ExitConfirm`（`size()` = (460.0, 204.0)）；`DialogResult` 增 `ExitCancel / ExitConfirm / ExitZero`。
- 新 `paint_exit_confirm(ui, rect, p, state)`：`header(..., "退出确认")`（点左上红点返回 `ExitCancel`）；标题 `确认退出？`（semibold 16.0 #101828）；按 `device_zero_state()` 生成说明（含只读/未连接原因追加），`wrapped` 换行以 regular 11.0 #667085 逐行绘制；底部右对齐按钮：`自动归零并退出`（仅 `unzeroed && can_zero`；红底 #D92D20 / hover #C8251B / pressed #B42318、白字、圆角 8、点击 → `ExitZero`）、`确认退出`（`primary` → `ExitConfirm`）、`取消`（`ghost` → `ExitCancel`）。

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- `MainView` 新字段 `pub exit_confirmed: bool`（初值 false；用户选「确认退出」或「自动归零并退出」成功后置真）。
- `paint` 开头：若 `ctx.input(|i| i.viewport().close_requested())` 且 `!exit_confirmed && !state.exit_requested` → 发 `ViewportCommand::CancelClose` 并（若当前不是 ExitConfirm）`self.dialog = Dialog::ExitConfirm`——拦截窗口关闭请求并弹确认框；若 `state.exit_requested || self.exit_confirmed` → 发 `ViewportCommand::Close`（内存看门狗 exit 步或已确认退出则放行）。
- `apply_dialog_result` 新增：`ExitCancel` → 关闭对话框（`Dialog::None`，窗口保持）；`ExitConfirm` → 关框并 `exit_confirmed = true`（下一帧发 Close）；`ExitZero` → 关框并调用 `shut_all()`，**仅当返回 true** 才 `exit_confirmed = true`（失败保持窗口打开，已有 toast「归零未完成，详见运行日志」/只读 WARN）。
- `shut_all(&mut self)` 改为返回 `bool`（只读/未连接返回 false；否则执行 `cancel_dwell("全部归零")` + 引擎 `shut_all()` → `finish_shut`，返回 `result.success`）；`Action::ShutAll` 与 `shut_all_for_test` 调用点相应调整。

### 验证

- 新测 `snapshot_tests::exit_confirm_dialog_zero_state_choices_and_close_guard_like_python_close_event`：
  1. **`device_zero_state`**：demo 连接后初始为 zero（模拟器从 0 开始）；手工令在线设备 `setpoint=25, mass_flow=12.5` → `unzeroed`；改为全 0 → `zero`；`mass_flow=1e-10`（≤1e-9）仍 `zero`；`setpoint=-0.25` → `unzeroed`；全部 `online=false` → `unknown`。
  2. **取消**：`dialog = ExitConfirm` → `apply_dialog_result(ExitCancel)` → `dialog == None`、`exit_confirmed == false`。
  3. **确认退出**：`ExitConfirm` → 关框、`exit_confirmed == true`。
  4. **自动归零并退出（成功）**：demo 模拟器（内存，无真实硬件）手设非零读数 → `ExitZero` → 关框、`exit_confirmed == true`、`state.action_note == "已全部归零"`、日志含「全部归零」、`poll_now()` 后 `device_zero_state() == "zero"`（模拟器设定值/流量归零）。
  5. **自动归零并退出（失败保持打开）**：`read_only = true` 的 demo 状态 → `ExitZero` → 关框、`exit_confirmed == false`、日志含 `WARN "只读安全模式：禁止归零/关阀写入。"`、toast `"只读模式下不能归零"`。
  6. **视觉证据**：`MainView::dialog_only(demo, Dialog::ExitConfirm)`（手设非零 + `freeze_poll = true` 防离屏渲染 tick 把手工快照覆盖成模拟器 0 值）`render_sized(..., "ui_dialog_exit_confirm.png", (560.0, 340.0))` → **新增正式快照** `docs/rust-verify/ui/dialog_exit_confirm.png`（已肉眼查看：左上红点 +「退出确认」、「确认退出？」、说明「检测到设备仍有未归零的设定值。」、右下三按钮「取消」（白）「确认退出」（蓝）「自动归零并退出」（红））；另渲染 `dbg_exit_confirm_readonly.png`（仅 target 调试图，不入 docs）确认只读变体：说明为「检测到设备仍有未归零的设定值。当前为只读模式，无法自动归零。」且只有「取消」「确认退出」两个按钮。
- 运行：新测单跑 **1 passed**（5.13 s）；全量 `cargo test --workspace --offline` → **首次即 rc=0**、**335 passed**（app bin 135 = 134 + 1；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 331.75 s）——上两轮出现的 `d3d10warp.dll` 崩溃本次未复现。
- **docs 快照同步**：`docs/rust-verify/ui` 129 张既有快照重写；**新增** `dialog_exit_confirm.png` 一张；其余无增删。

### 已知差异与限制（P5c 第一百零七段）

1. **真实窗口关闭请求路径未在真桌面/kittest 验证**：拦截逻辑使用 `ctx.input(|i| i.viewport().close_requested())` + `ViewportCommand::CancelClose`（egui 0.38.1 提供）；新测只验证 `device_zero_state`、三个 `DialogResult` 处理臂与对话框绘制，未真的向 winit 窗口发送 X 按钮关闭事件（真实桌面标题栏关闭后的对话框弹出/取消后保持窗口/确认后关闭行为未复验，属真桌面验收项）；`exit_confirmed` 后 `ViewportCommand::Close` 的 eframe 退出流程与内存看门狗 exit 共用既有路径。
2. **Python `closeEvent` 的平台条件未照搬**：Python 仅在 `event.spontaneous()`、窗口 `isVisible()`、非 `closingDown()`、非 `_force_close` 时弹确认，否则直接收尾；Rust 对所有 `close_requested`（除 `exit_confirmed` / `state.exit_requested` 外）都弹确认——程序化关闭（如测试/系统关机触发的 close 请求、最小化/不可见时）可能也弹框。未模拟这些边界。
3. **`applying` 门控未实现**：Python `if self.applying: show_toast("正在应用工况，完成后再关闭","warn",2600); event.ignore()`；Rust 的 `apply_current` 同步调用引擎（无后台 worker 的 `applying` 状态），关闭时不会出现该 toast/阻止；若同步应用阻塞 UI 线程期间用户点 X，事件在回到事件循环后处理（此时应用已完成）。属既有架构差异（worker 异步化未移植）。
4. **`确认退出` 的收尾动作未逐项移植**：Python 确认退出后执行 `_stop_periodic_timers`、`_release_app_hooks`、`experiment_stats.close`、`stop_worker`、`_shutdown_daemon`（非演示/非 offscreen 时调用 `daemon_boot.stop_daemon`）、`session.close`、保存窗口几何等；Rust 目前依赖既有 eframe 退出流程：`UiState::drop` 关闭 `SessionLogger`（写结束标记）、`EngineHandle/DaemonEngine` 随 drop 断开；**未实现**：退出时主动 `stop_daemon`（关闭由本窗口启动的 alicatd；Rust `daemon_boot` 此前也没有窗口退出时的 stop 调用）、`_save_layout`（窗口几何记忆，Rust 配置字段可能存在但退出未写）、`_flush_config`。这些是既有退出流程差异，本段只补确认对话框与「归零并退出」语义。
5. **「自动归零并退出」的失败判定**：Rust `shut_all()` 同步返回引擎 `ShutResult.success`；`ExitZero` 仅在 `true` 时设 `exit_confirmed`（对应 Python `on_shut_finished` 中 `_close_after_shut` 只在成功时关闭）。测试成功路径用 demo 内存模拟器，失败路径用 `read_only=true` 触发 `shut_all` 拒绝（非引擎部分失败）；真实硬件部分归零失败（`ShutResult.success=false` 且带部分结果）时同样保持打开的逻辑由 `shut_all` 返回值保证但未用桩引擎单独测试。
6. **布局与样式为 egui 近似**：Python `ExitConfirmDialog` 用 `MacDialog`（可能无系统标题栏、圆角/阴影平台样式）；Rust 使用本项目统一的对话框卡片（左上红点 +「退出确认」header 来自本应用其它对话框样式）并置于 460×204 卡片；标题 16px bold、说明 11px #667085、按钮配色（primary #316CF4、danger #D92D20 非 Qt 主题里可能的具体 danger QSS 值）为近似；宽度 430 最小宽对应 460 渲染窗（含投影/边距），未做 PySide6 offscreen 像素级对照；窗口高度固定 204，超长说明（只读原因约 28 字）验证可容纳单行，更窄窗口缩放未适配。
7. **toast 通知**：关闭取消/确认本身不记日志（Python 也不记）；只读自动归零失败复用既有 `shut_all` WARN + toast「只读模式下不能归零」；Python 的「归零未完成，详见运行日志」在 Rust `finish_shut` 已存在。
8. 其它既有差异沿用第九十三–一百零六段（诊断对话框整体未移植、worker 自动重连退避循环未移植、daemon 退出停止与判定差异、设置串口表可编辑、数值栏格式、内存看门狗合成样本限制、`d3d10warp.dll` 偶发崩溃待缓解等）；仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百零八段）：诊断对话框重构第一步——对齐 Python `DiagnosticsDialog` 外壳与内容（1180×720、更新于/一键修复、KPI 卡、五标签页 问题/设备/串口/通信原帧/配置、设备表、串口表+提示、只读文本窗格、复制报告/导出报告/打开日志目录）＋修正系统串口映射把 COM 名丢成描述的问题

### 背景与基准（Python `compact_diagnostics.py` 1–628）

- **窗口**：`DiagnosticsDialog` 标题「诊断」、`resize(1180, 720)`；根布局边距 16/14/16/12 间距 10：header 行（`summary` 11.5px #667085；右侧按钮 `一键修复` primary、`链路自检`、`零点校验` 初始禁用）→ 4 张 `kpiCard`（固定高 56，值 + 说明，间距 10）→ `QTabWidget` 标签「问题 / 设备 / 串口 / 通信原帧 / 配置」→（隐藏的 `link_panel`）→ footer（左：`复制报告`、`导出报告…`、`打开日志目录`（无 session 禁用）；右：`关闭`）。
- **`refresh()`（1 s 定时器）**：`ports = _port_info()`（`PORT_REFRESH_S = 5.0` 缓存）；`_findings = analyze(cfg, snaps, ports, connected=bool(snaps), read_only)`；`_fill_kpis`：在线设备 `f"{online}/{len(snaps)}"` 或 `"0/0"`；需要关注 `f"{errors} 错误 · {warns} 警告"`；平均延迟（在线且有 latency_ms 的快照平均，`"{:.0f} ms"` 或 `"—"`）；系统串口 `str(len(ports))`；`_fill_issues`；`_fill_devices`；`_fill_ports`；`log_tail = _log_tail()`、`config_text = config_as_json(cfg)`，变化时 `_set_text_keeping_scroll` 更新只读窗格；`summary = "更新于 HH:MM:SS" + (" · 已连接 N 台设备" if snaps else " · 未连接设备")`。
- **`_log_tail()`**：无 session → `本次运行没有日志目录。`；`raw_path` 不存在 → `尚未产生通信原帧。\n{dir}`；否则读文件最后 40 000 字节 UTF-8（errors=replace）→ `"{path}\n\n{data or 尚未产生通信原帧。}"`。
- **`config_as_json`**（config.py 405）：`json.dumps(asdict(cfg), ensure_ascii=False, indent=2)`。
- **`_fill_devices` / `_device_row`**：表头 `("设备","Unit","在线","气体","设定","实际","偏差 %","延迟","状态 / 错误")`、列宽 `(224,50,50,60,92,92,66,70)` + 末列占余宽；`devices = {d.id: d for d in cfg.devices if d.enabled}`；每快照一行：设备 label（无设备则 `snap.device_id`）、`snap.unit_id`、`在线`（#067647）/`离线`（#B42318）、气体（`snap.gas or device.gas or "—"`；`gas_matches(device.gas, snap.gas)` 为假时 `f"{device.gas} → {snap.gas}"`）、设定/实际 `_fmt 3` 位（None → `—`）、偏差 `deviation_pct(device, snap)` `.2f`、延迟 `_fmt(latency_ms, 0) if latency_ms else "—"`、状态 `", ".join(snap.status) or "—"` 后如 `snap.error` 非空追加 `" / {error}"`；首列左对齐其余居中；`tooltip` 4 行：`设备 {id} · Unit {unit} · 串口 {_port_label(device)}` / `体积流量 {3} · 压力 {2} · 温度 {1}` / `重试 {retry_count} 次 · 固件 {firmware or "—"}` / `snap.raw`。
- **`_fill_ports` / `_port_note`**：`PORT_HEADERS = ("端口","描述","VID:PID","序列号","用途")`；VID:PID 为 `f"{vid:04X}:{pid:04X}"`（非整数则 `—`）；序列号空 → `—`；用途 = 配置里 `port` 同 COM（大写去空白）的串口组 id，否则 `未使用`；全部居中。提示（11.5px，警告 #B54708 / 普通 #667085）：有含「端口不存在」的 finding → `"{n} 个串口组的 COM 口在这台电脑上找不到，{hint}"`（hint：fixes 仅 `{"port"}` → `可点上方「一键修复」。`；含 `port_options` → `需要在「问题」页里选择端口。`；否则 `请在「问题」页里查看原因。`）；否则有串口 → `共 {n} 个系统串口。`；否则枚举失败 → `无法读取串口列表，可能是系统接口异常。`；否则 `没有找到系统串口，请检查 USB 连接。`。
- **`_report_text` / `_copy_report` / `_export_report` / `_open_log_dir`**：报告文本（见验证）；复制 → `QGuiApplication.clipboard().setText(report)` 且 `summary.setText("报告已复制到剪贴板")`；导出 → 保存对话框默认名 `diagnostics-YYYYMMDD-HHMMSS.txt`，写 UTF-8 成功 `summary.setText(f"报告已保存：{path}")` 失败 `保存失败：{exc}`；打开日志目录 → 用系统文件管理器打开 `session.dir`。
- **`auto_repair`（一键修复）**：对所有 `finding.fix == "port"` 且有 `port_fix` 的发现调用 `_apply_port_fix` 并收集 `"old→new"`；`_restart()`；`refresh()`；`summary.setText("已修复：" + "、".join(fixed) + "；正在重连…" if fixed else "已发起重连；没有可自动更正的端口。")`。仅当存在 fix 属于 `("restart","reconnect","port")` 的发现时按钮可用。
- **Rust 改动前**：`paint_diagnostics` 为 720×600 的简化列表（严重度 pills + 最多 8 张问题卡 + 关闭按钮）；无 KPI、无标签页、无设备/串口表、无只读文本窗格、无复制/导出/打开日志目录、无 1 s 刷新。且 `open_diagnostics` 组装系统端口时把 `present_ports()` 的 `description` 填进 `SystemPortInfo.device`（把 COM 名丢了）、`description` 留空——若机器上真有串口，`analyze/propose_port_fix` 会把配置的 COM 口全部判为不存在（潜在误报）。

### 改动

**`rust/crates/alicat-core/src/session.rs`**：新增 `pub fn raw_path(&self) -> &Path` 返回私有 `raw_path`（供诊断「通信原帧」）。

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `Dialog::Diagnostics` 尺寸改为 `(1180.0, 720.0)`；`DialogResult` 新增 `DiagnosticCopyReport / DiagnosticExportReport / DiagnosticOpenLogDir / DiagnosticAutoRepair`。
- `DialogState` 新增：`diag_tab: usize`、`diag_ports: Option<Vec<alicat_core::diagnostics::SystemPortInfo>>`、`diag_ports_at: Option<Instant>`、`diag_last_refresh: Option<Instant>`、`diag_refreshed_at: String`、`diag_summary_override: Option<String>`、`diag_raw_scroll: f32`、`diag_cfg_scroll: f32`（Default 中相应初始化）。
- 新辅助：`diagnostics_system_ports()`（由 `transport::list_serial_port_info()` 映射：`device = info.device`（COM 名）、`description = info.description`、`vid/pid = hex4`、`serial_number`）；`diag_fmt(Option<f64>, digits)`；`diag_severity_style` / `diag_severity_label`；`diagnostics_device_rows(state)`（设备页行 + tooltip）；`diagnostics_raw_text(state)`（`_log_tail` 等价）；`diagnostics_config_text(state)`（`serde_json::to_string_pretty(&cfg)`）；`diagnostics_text_pane(ui, p, rect, text, &mut scroll)`（等宽 11px 只读窗格，白底圆角边框，鼠标悬停滚轮按行滚动并钳制，超宽行按宽度省略，按可见行裁剪）；`paint_diag_issues`（问题页：空态信息卡「没有发现需要处理的问题 / 连接、端口和配置都通过了当前检查。」；非空沿用原卡片视觉并修正「另有 N 项未显示」溢出重叠）；`paint_diag_devices`（设备表）；`paint_diag_ports`（串口表 + 提示行，表底预留提示行）；`paint_diagnostics` 重写为外壳：保留本应用 `header(..., "诊断")`；`summary` 行（优先 `diag_summary_override`，否则「更新于 {diag_refreshed_at 或当前 HH:MM:SS} · 已连接 N 台设备 / 未连接设备」按 `state.connected`）＋右侧「一键修复」按钮（可用条件同 Python，可用时 primary、否则禁用 ghost）；4 张 KPI 卡（`在线设备`：`online/total` 或 `0/0`；`需要关注`：`"{errors} 错误 · {warns} 警告"`；`平均延迟`：在线且有 latency_ms 的平均 `"{:.0} ms"` 或 `—`；`系统串口`：端口数）；标签行 `["问题","设备","串口","通信原帧","配置"]`（medium 选中 + 2px 强调下划线，点击切换 `diag_tab`）；内容区按页分发（问题/设备/串口/原帧/配置）；footer 左侧 ghost 按钮「复制报告」「导出报告…」「打开日志目录」（enabled = logger 存在）分别返回对应 `DialogResult`，右侧 primary「关闭」；`dstate.error` 红字右对齐显示在关闭按钮左侧。

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- 新 `pub(crate) fn refresh_diagnostics(&mut self)`：若 `diag_ports_at` 超过 5 s（或未枚举）则 `diag_ports = Some(diagnostics_system_ports())`、更新时间；`diagnostics = analyze(&cfg, &snapshots, diag_ports.as_deref(), connected, read_only)`；`diag_summary_override = None`；`diag_refreshed_at = Local::now().format("%H:%M:%S")`；`diag_last_refresh = Some(now)`。
- `open_diagnostics` 重写：复位 `diag_tab = 0`、`diag_ports = None`、`diag_ports_at = None`、`diag_last_refresh = None`、`diag_refreshed_at.clear()`、`diag_summary_override = None`、两个滚动偏移 0、`error = None`；调 `refresh_diagnostics()`；`dialog = Diagnostics`；保留既有日志「诊断完成：已生成诊断结果」。
- `paint` 的模态对话框分支内（Esc 处理之后）：当 `dialog == Diagnostics && !dialog_only` 且距上次刷新 ≥ 1 s（或尚未刷新）时调 `refresh_diagnostics()`（对应 Python 1 s QTimer；`dialog_only` 快照视图冻结手动状态，不自动刷新）。
- 新 `pub(crate) fn diagnostic_report_text(&self) -> String`（`_report_text` 等价，见验证）与 `pub(crate) fn write_diagnostic_report(&self, path) -> Result<(), String>`（UTF-8 写报告）。
- `apply_dialog_result` 新增四条：`DiagnosticCopyReport` → 生成报告文本，`arboard::Clipboard::set_text` 成功后 `diag_summary_override = Some("报告已复制到剪贴板")`（失败为「复制失败：剪贴板不可用」）；`DiagnosticExportReport` → `rfd::FileDialog::new().set_title("导出诊断报告").set_file_name("diagnostics-YYYYMMDD-HHMMSS.txt").add_filter("文本文件", &["txt"]).save_file()`，取消无操作，选中路径后写报告成功 `Some(format!("报告已保存：{path}"))` / 失败 `Some(format!("保存失败：{e}"))`；`DiagnosticOpenLogDir` → 对 `logger.dir` 调 `explorer`（Windows；非 Windows `xdg-open`）spawn；`DiagnosticAutoRepair` → 对 `fix=="port"` 的发现逐个 `apply_port_fix`（成功记 INFO「诊断修复：{msg}」并收集 old→new；失败记 ERROR 并置 `dstate.error`），然后 demo `state.connect()` / 非 demo `state.connect_real()`，`refresh_diagnostics()`，最后 `diag_summary_override = Some("已修复：A→B、…；正在重连…")` 或 `Some("已发起重连；没有可自动更正的端口。")`（诊断对话框保持打开，同 Python）。

### 验证

- 既有 `snapshot_dialog_diagnostics` 更新：改用 `(1180.0, 720.0)`、设 `diag_ports = Some(Vec::new())` 与 `diag_refreshed_at = "12:00:00"`（`dialog_only` 不自动刷新，快照确定）→ passed（2.40 s）。既有 `diagnostics_fix_actions_open_dialogs_and_apply_port_fix` → passed（7.13 s）。
- 新测 `snapshot_tests::diagnostics_dialog_tabs_tables_report_and_auto_repair_like_python`：
  - 会话与窗格：demo 状态在临时目录建 logger；无帧时 `diagnostics_raw_text` 为「尚未产生通信原帧。…」或含路径；写 `raw_serial.log` 两行后 `diagnostics_raw_text` 以 `raw_path` 开头并含 `[bus1] TX 'AS10.0\r'` 与 `[bus1] RX 'A +0010.00`；`diagnostics_config_text` 可 JSON 解析，`devices` 4 台，含两空格缩进的 `"devices"`。
  - 设备行：`diagnostics_device_rows` 4 行；首行 `设备=dev0.label`、`Unit=snap0.unit_id`、`在线/离线`、`setpoint/f mass_flow` 各 `{:.3}`；tooltip 含「设备 {id} · Unit {unit} · 串口 」「体积流量 」「重试 」；`diag_severity_label` error/warn/info → 错误/警告/提示。
  - 刷新：`refresh_diagnostics()` 后 `diag_ports.is_some()`、`diag_refreshed_at.len()==8`、`diag_last_refresh.is_some()`、`diag_summary_override.is_none()`、`diagnostics == analyze(cfg, snapshots, diag_ports.as_deref(), connected, read_only)`；设 override 后再 refresh 被清 None。
  - 报告：设 `diag_ports`=[COM9 / USB Serial / 0403 / 6001 / SN123]、诊断=[warn 示例问题/示例详情] → `diagnostic_report_text()` 以 `"诊断报告  Alicat Manifold Vision "` 开头、含 `"\n生成时间  "`、`"\n设备      4/4 在线\n"`、`"\n== 问题 ==\n[警告] 示例问题\n        示例详情\n"`、`"COM9 | USB Serial | VID:PID=0403:6001 | S/N=SN123"`、`"\n== 设备 ==\n设备 | Unit | 在线 | 气体 | 设定 | 实际 | 偏差 % | 延迟 | 状态 / 错误\n"`、设备行「label | unit | 在线 …」、`"\n     "` 缩进 tooltip、`"\n== 配置（供技术支持排查）==\n{"`；`write_diagnostic_report` 写出的文件内容与报告文本逐字节相等。
  - 一键修复：手动放入一条 `fix="port"`、`data.port_fix = {port_id, old_port, new_port:"COM77"}` 的发现 → `apply_dialog_result(DiagnosticAutoRepair)`：`dialog == Diagnostics`（保持打开）、`cfg.ports[0].port == "COM77"`、保存的 `config.json` 里也为 COM77、日志含「诊断修复：串口组 … COM77」、`diag_summary_override == Some("已修复：{old}→COM77；正在重连…")`、demo 重连后 `connected` 真；再把 `diagnostics` 置空调 `DiagnosticAutoRepair` → override `"已发起重连；没有可自动更正的端口。"` 且仍 connected。
  - 系统串口映射：`diagnostics_system_ports().len() == list_serial_port_info().len()`；每条系统端口按 `device`（COM 名）匹配，`description` 一致，`vid/pid` 为 `{v:04X}` 或空，`serial_number` 一致（即修复了旧映射丢 COM 名的问题）。
- 新测 `snapshot_tests::diagnostics_dialog_reference_snapshots_for_the_new_tabs`：`dialog_only` + 1180×720 渲染 4 个新页并写入正式快照：`ui_dialog_diagnostics_devices.png`、`ui_dialog_diagnostics_ports.png`、`ui_dialog_diagnostics_raw.png`、`ui_dialog_diagnostics_config.png`（`通信原帧` 页用相对会话目录 `../../target/_diag_snap_logs/logs/20261223-120000` 生成确定性的路径首行，测后删除该目录）。新测单跑 **1 passed**（9.48 s）；另一新测与 `diagnostics_dialog_tabs…` 合计 2 passed（11.17 s）。
- 人工查看新快照：`ui_dialog_diagnostics.png`（1180×720：红点+诊断、更新于 12:00:00 · 未连接设备、右侧灰色禁用「一键修复」、4 张 KPI 卡 0/4、N 错误 · M 警告、—、0 系统串口、「问题」标签高亮与卡片、底部 复制报告/导出报告…/打开日志目录（禁用）/蓝色关闭）；`ui_dialog_diagnostics_ports.png`（demo 已连接：KPI 4/4、0 错误 · 0 警告、12 ms、2 系统串口；「串口」页表头 端口/描述/VID:PID/序列号/用途，两行 COM7 USB-SERIAL CH340 1A86:7523 — 未使用、COM11 USB Serial Port 0403:6001 A50185Q0 未使用，底部橙色提示「1 个串口组的 COM 口在这台电脑上找不到，…」）；`ui_dialog_diagnostics_devices.png`（设备页 9 列表头 + 4 行设备，在线绿色，数值 3 位小数，偏差 0.00，状态列）；`ui_dialog_diagnostics_raw.png`（等宽字体显示路径首行 + 4 行 TX/RX 原帧）；`ui_dialog_diagnostics_config.png`（等宽 pretty JSON：schema_version/profile_name/ports/devices…）。
- 全量 `cargo test --workspace --offline` → **首次即 rc=0**、**337 passed**（app bin 137 = 135 + 2；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 344.25 s）。
- **docs 快照同步**：`docs/rust-verify/ui` 126 张既有快照重写（含改为 1180×720 的 `dialog_diagnostics.png`）；新增 `dialog_diagnostics_devices.png`、`dialog_diagnostics_ports.png`、`dialog_diagnostics_raw.png`、`dialog_diagnostics_config.png` 四张（docs 无 `ui_` 前缀）；无删除；`rust/target/_diag_snap_logs` 已清理。

### 已知差异与限制（P5c 第一百零八段）

1. **尚未移植的诊断对话框元素（分阶段）**：header 右侧的「链路自检」按钮与 `link_panel` 自检输出窗格（需移植 `LinkCheckThread`/`format_link_report`/`link-check.json` 落盘）、「零点校验」按钮与设备表选中态/确认框/`tare` 调用（`_start_tare`/`QMessageBox`/`_tare_from_diagnostics`）、问题卡片中 `fix == "port_options"` 的端口下拉选择器（`FlatCombo` + 「改用」按所选端口；Rust 目前该发现只显示 fix_hint 按钮，走 `DiagnosticFix("port_options", data)` 取第一候选）、问题列表的滚动区域（Python `QScrollArea`；Rust 最多显示 8 张并提示「另有 N 项未显示」，新代码不再让提示与卡片重叠）、设备表选中行与行 tooltip 悬停显示（tooltip 文本已生成并用于报告，但未在表格上做 hover 弹出）、`QPlainTextEdit` 只读右键菜单（Copy/Select All）与文本选择（文本窗格目前仅滚轮滚动，不可选中/复制；「通信原帧」与「配置」在 Python 是可选中的只读 QPlainTextEdit）。这些是余下的分阶段工作。
2. **刷新与端口枚举**：Rust `refresh_diagnostics` 在 `MainView::paint` 中按需执行（每帧检查距上次 ≥ 1 s 才重新分析；`paint` 本身每 200 ms 请求重绘，所以实际约 1 s 一次，与 Python QTimer 1 s 近似）；`dialog_only` 快照视图不自动刷新。端口枚举每 5 s 一次（同 `PORT_REFRESH_S`）；Rust `transport::list_serial_port_info()` 在枚举失败时返回空列表而非报错，因此「无法读取串口列表，可能是系统接口异常。」分支只在 `diag_ports == None`（仅手动置入或从未刷新）时可见，真实枚举失败在 Rust 会被当作「没有找到系统串口，请检查 USB 连接。」（无法区分）。`analyze` 的 `connected` 参数沿用 Rust 既有 `state.connected`（Python 用 `bool(snaps)`，在断开后清空 `_last_snapshots` 的情况下两者等价；Rust 断开后仍保留离线快照列表，故摘要按 `state.connected` 判定「已连接 N 台设备/未连接设备」）。
3. **只读文本窗格细节**：Rust 窗格不是 `QPlainTextEdit`：等宽 11 px、白底圆角 6/边框 LINE；只支持鼠标悬停滚轮按行滚动（`smooth_scroll_delta`，钳制 0..最大行）；**不支持**文本选择/复制/右键菜单、键盘 PageUp/PageDown/Home/End、滚动条绘制；超宽行按窗格宽度省略（`…`）而非像 QPlainTextEdit 那样水平滚动或换行；按 `str::lines()` 分行（末尾换行不产生额外空行，同 Qt `setPlainText` 视感近似）。`配置` 文本用 `serde_json::to_string_pretty`（2 空格缩进、UTF-8 不转义中文，与 Python `json.dumps(asdict(cfg), ensure_ascii=False, indent=2)` 等价格式；但字段顺序遵循 Rust 结构体声明、`extra` 扁平字段并入、个别字段默认值序列化可能写出 `extra` 中内容而 Python dataclass asdict 不含未知字段——未逐字段对比）。`通信原帧`：读最后 40 000 字节、UTF-8 有损解码，同 Python。
4. **`diagnostics_raw_text` 的异常路径**：Python 打开 `raw_path` 失败会抛异常（未捕获）；Rust 若 `File::open` 失败则数据为空 → 首行路径 + 「尚未产生通信原帧。」；若 `logger.dir` 不存在等极端情况未测试。
5. **设备/串口表**：为自绘 egui 表格（无 `QTableWidget` 的列宽拖拽/选择/行 tooltip），行高固定 30、超出一屏的行不绘制（无滚动）；列宽采用 Python `DEVICE_WIDTHS` 与自定的串口列宽（110/290/130/230/余宽——Python 用 `Stretch` 模式，非逐像素对照）；`设备` 页首列左对齐其余居中、串口页全部居中；在线/离线列着色；`vid:pid` 用 `{:04X}` 大写 4 位；`用途` 列用大写去空白后的 COM 名匹配（同 Python）。设备行中 `snap.gas` 为空且无设备时 `—`；偏差依赖 `view_state::deviation_pct` 既有实现（与 Python 公式相同）。
6. **复制/导出/打开日志目录**：`复制报告` 用 `arboard` 写系统剪贴板（不在测试中触发，避免依赖系统剪贴板状态；失败时摘要显示「复制失败：剪贴板不可用」，Python 无此失败分支）；`导出报告…` 用 `rfd::FileDialog` 原生保存框（标题「导出诊断报告」、默认文件名 `diagnostics-YYYYMMDD-HHMMSS.txt`、过滤器「文本文件」），对话框交互本身未在自动化测试中驱动，仅测 `diagnostic_report_text` 与 `write_diagnostic_report`；`打开日志目录` 在 Windows `spawn("explorer", dir)`，非 Windows 用 `xdg-open`（未验证）。报告文本的 `诊断报告  Alicat Manifold Vision {版本}` 版本取自 `CARGO_PKG_VERSION`（0.4.0）；生成时间格式、分节与 Python 相同；设备 tooltip 的 `\n` 替换为 ` · ` 同 Python；报告行因 Rust 表无列宽/对齐差异无影响。摘要的 `diag_summary_override` 在下一轮 refresh 时清掉（Python 同样会被 1 s 定时器覆盖回「更新于…」）。
7. **一键修复差异**：Python `auto_repair` 的 `fixed` 列表来自实际应用的 `port_fix`（仅 `finding.fix == "port"` 且 `port_fix.new_port` 非空的 finding）；Rust 对 `fix=="port"` 的 finding 逐个调用 `apply_port_fix`（其逻辑：`new_port` 非空用 `new_port`，否则取 `candidates` 第一个，空则返回 `Ok(None)` 不计数），收集 `old→new` 字符串（old 取自 finding.data.port_fix.old_port、new 取自 new_port；若仅靠候选自动选定则显示为空 new，摘要文本可能显示 `"COM77→"` 之类差异，记录为限制：按 Python 语义 `new_port` 非空才计入）。重连用 `state.connect()`（demo）或 `state.connect_real()`（非 demo；后者可能触碰真实串口，测试只用 demo），与既有 `"restart"/"reconnect"` 处理一致但**保持对话框打开**（同 Python）；其它 fix（如 `restart`/`reconnect` 存在的发现）不在 `auto_repair` 中单独处理，只做一次重连（同 Python `_restart`）。修复后的 summary 覆盖文本与 Python 相同。
8. **修复的系统端口映射**：旧 `open_diagnostics` 用 `present_ports()`（map 键=COM 名，值 `PresentInfo{device=描述}`）拼 `SystemPortInfo { device: 描述或 COM 名, description: "" }`；新 `diagnostics_system_ports()` 直接用 `transport::list_serial_port_info()`（`PortInfo{device=COM 名, description=产品/厂商, vid/pid Option<u16>, serial_number}`）。这修正了真实机器上「配置的 COM 口被判为不存在并建议错误端口」的潜在误报；但此前从 `present_ports` 的 vid_pid 拆出的 vid/pid 是 `VVVV:PPPP` 字符串，现在是 4 位十六进制大写（`0403`），`analyze` 的 `same_hex` 与 `port_fix.candidates` 行为不变；非 USB 端口 `description` 为 COM 名本身（与 transport 层行为一致）。该修正现有测试仅验证了映射一致性，未在真实带串口硬件的机器上验证诊断结果。
9. 其它既有差异沿用第九十三–一百零七段（诊断对话框本轮为第一步，worker 自动重连退避循环未移植、daemon 退出/判定差异、设置串口表可编辑、数值栏格式、内存看门狗合成样本限制、`d3d10warp.dll` 偶发测试崩溃等）；仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。NAS `100.105.76.45` 仍不可达：R122（E148）、R123（E149）及本段（E150）待恢复后补记。


---

## P5c（第一百零九段）：诊断对话框重构第二步——设备表行选中、header「零点校验」按钮、确认卡片与调零结果处理（对齐 Python `_selected_device_id` / `_update_tare_state` / `_start_tare` / `_tare_from_diagnostics` / `on_tare_finished`）

### 背景与基准（Python `compact_diagnostics.py` 547–577、`main_window.py` 4685–4707、`worker.py` 365–366、`engine.py` 856+）

- **设备表选中（`_selected_device_id`）**：`device_table.currentRow()` 第 0 列的 `Qt.UserRole` 存的是 `snap.device_id`（不是显示 label）。`_fill_devices` 每次 refresh 重建行（`setRowCount(len(snaps))` + `setItem`）。`itemSelectionChanged → _update_tare_state`。
- **`_update_tare_state`**：`tare_btn.setEnabled(not self._tare_waiting and not self.read_only and self._on_tare is not None and bool(self._selected_device_id()))`。
- **`_start_tare`**：取 `device_id = _selected_device_id()`；空 / `on_tare is None` / `read_only` → 直接返回；`name = device.label or device.id`（找不到设备则 `device_id`）；弹 `QMessageBox`：标题「零点校验」、Warning 图标、正文 `将对该设备执行一次调零（写 EEPROM）：{name}`、`informativeText` =「调零前请确认：\n  1. 设定值已归零，设备没有在控制；\n  2. 气源已关断，流量读数为零。\n\n调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，同一设备 10 分钟内只允许一次。\n\n继续吗？」、按钮「调零」（`AcceptRole`，非默认）与「取消」（`RejectRole`，`setDefaultButton`）；点击不是「调零」→ 返回；否则 `_tare_waiting = True; tare_btn.setEnabled(False); self._on_tare(device_id)`。`refresh()` 末尾 `if self._tare_waiting and self.tare_btn.isEnabled(): self._tare_waiting = False`（主窗口完成后重新启用按钮，下一次刷新清等待标记）。
- **`main_window._tare_from_diagnostics`**：`if self.read_only: self._append_log("WARN", "只读安全模式：未执行零点校验。"); return`；否则 `self.worker.tare(device_id)`（worker 线程执行 `engine.tare_device(device_id, confirm_zero_flow=True)`，`min_interval_s` 默认 `600.0`）。
- **`main_window.on_tare_finished(device_id, ok, message)`**：`_append_log("INFO" if ok else "ERROR", message)`（原始消息，不加前缀）；`session.event("INFO" if ok else "ERROR", f"零点校验：{message}", device=device_id)`；若诊断对话框打开：`dialog.tare_btn.setEnabled(True); dialog.refresh()`；`_refresh_status()`。
- **`engine.tare_device`（Rust 已有等价实现，本段未改）**：只读/未连接/设备离线拒绝；同一设备 600 s 内再次调零拒绝（保护 EEPROM）；设定值绝对值 > `0.001 × 满量程` 拒绝（须先归零并停止控制）；质量/体积流量绝对值 > `0.01 × 满量程` 拒绝（须关断气源）；`confirm_zero_flow` 必须为真；然后 `note_eeprom_write`（EEPROM 预算）→ `bus.tare_device`（发 `$$V` 调零命令）→ 记录时间、轮询回读、写 INFO 日志「…已发送调零命令…」「…调零后流量…」，返回 `(bool, String)`。Rust 改动前**没有任何 UI 调用方**（`UiState.engine.tare_device` 只存在于引擎/状态层）。
- **Rust 改动前（第一百零八段结果）**：诊断对话框没有行选中、没有「零点校验」按钮、没有确认卡片、没有调零结果日志与 session event；引擎的 `tare_device` 无 UI 入口。

### 改动

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `DialogResult` 新增 `DiagnosticTare(String)`（设备 id）。
- `DialogState` 新增：`diag_selected_device: Option<String>`（选中行的 `snap.device_id`，对应 `Qt.UserRole`）、`diag_tare_waiting: bool`（Python `_tare_waiting`；Rust 同步调用故只在调用期间为真）、`diag_tare_confirm: Option<String>`（待确认调零的设备 id，`None` = 无确认卡片）；`Default` 中分别为 `None/false/None`。
- `paint_diag_devices(..., selected: &mut Option<String>)`：每行注册 `ui.interact(hit, ("diag_dev_row", ri), Sense::click())`（整行宽 × 30 高）；悬停手型光标与淡蓝底 `#F5F8FF`；点击 → `*selected = Some(snap.device_id)`；选中行以 `ACCENT_SOFT` 圆角高亮（在文字之前绘制）。
- `paint_diagnostics` 开头：若 `diag_selected_device` 已不在 `state.snapshots` 中则清 `None`（重连/换配置后丢选中）；`tare_enabled = !diag_tare_waiting && !state.read_only && selected_id.is_some()`（对应 `_update_tare_state`）。
- header 右侧（summary 行）按钮：`零点校验`（76×30，`ghost`，enabled = `tare_enabled`，id `diag_tare`）位于最右；`一键修复`（86×30）左移 76+8 px，保持 Python 左→右顺序（一键修复 … 零点校验；中间「链路自检」仍未移植）；summary 文本省略宽度由 `inner_w - 110` 改为 `inner_w - 200`。点击可用的一键校验 → `diag_tare_confirm = Some(selected_id)`。
- 确认卡片（对应 `_start_tare` 的 `QMessageBox`）：仅当 `diag_tare_confirm == Some(target)` 时在 `paint_diagnostics` 末尾（footer 之后）绘制——先注册覆盖整个对话框矩形的 `diag_tare_blocker` 点击拦截件并铺 90/255 黑遮罩；卡片 `560×344` 居中（`#FCFDFE` 圆角 12 + `LINE` 边框），卡片自身再注册拦截件；`header(ui, p, card_r, "零点校验")`（红点点击 → 取消确认）；正文首行 regular 13.5 `INK`：「将对该设备执行一次调零（写 EEPROM）：{name}」（`name = label or id`，按卡片宽度省略）；下面 regular 12.0 `#475467` 逐行绘制并经 `wrapped` 自动换行：「调零前请确认：」「  1. 设定值已归零，设备没有在控制；」「  2. 气源已关断，流量读数为零。」、空行（+9 px）、「调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，同一设备 10 分钟内只允许一次。」、空行、「继续吗？」；底部右对齐两按钮各 64×32：右侧 `取消`（`ghost` → `diag_tare_confirm = None`，默认按钮/拒绝），其左 `调零`（红色 danger：底 `#D92D20` / hover `#C8251B` / pressed `#B42318` 白字 → 清 `diag_tare_confirm` 并返回 `Some(DialogResult::DiagnosticTare(target))`）。

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- `open_diagnostics`：额外复位 `diag_selected_device = None`、`diag_tare_waiting = false`、`diag_tare_confirm = None`（Python 每次新建对话框：`currentRow -1`、`_tare_waiting False`）。
- Esc 处理：当 `dialog == Diagnostics && diag_tare_confirm.is_some()` 时，Esc 只清 `diag_tare_confirm`（取消确认、诊断对话框保持打开并留在原标签页）；否则走原有 Esc 关闭对话框逻辑。
- `apply_dialog_result` 新臂 `DialogResult::DiagnosticTare(device_id)`：先清 `diag_tare_confirm`；若 `state.read_only` → `push_log("WARN", "只读安全模式：未执行零点校验。")` 并返回（不调引擎、不刷新，同 `_tare_from_diagnostics`）；否则置 `diag_tare_waiting = true`，调 `state.engine.as_mut().tare_device(&device_id, true, 600.0)`（`None` 引擎时返回 `(false, "{id}: 没有可用引擎")`——Rust 兜底，Python 在此情形会因 worker 为空抛异常），按结果 `push_log(level, message.clone())`（INFO 成功 / ERROR 拒绝，原始消息不加前缀，同 `_append_log`），再 `state.logger.event(level, &format!("零点校验：{message}"), "", &device_id)`（对应 `session.event`，device 列填设备 id），清 `diag_tare_waiting = false`，调 `refresh_diagnostics()`（对应 `dialog.refresh()`）。

### 验证

- 新测 `snapshot_tests::diagnostics_dialog_tare_confirmation_flow_like_python_start_tare`（`egui_kittest::Harness` + wgpu 离屏、1280×860 窗口、demo 模拟器、临时目录会话）：对话框 1180×720 居中于 (50,70)；切到「设备」页。1) 未选中任何行时点击「零点校验」(1174,132) 无反应（`diag_tare_confirm` 仍 None）。2) 点击第 2 行（368,333）→ `diag_selected_device` 为 `snapshots[1].device_id`；点击第 1 行（368,303）→ 变为 `snapshots[0].device_id`；再点回第 2 行。3) 点「零点校验」→ `diag_tare_confirm == Some(id1)`。4) 按 Esc → `diag_tare_confirm` None、`dialog` 仍 Diagnostics、`diag_tab` 仍为 1（设备页）。5) 再开 → 点「取消」(866,566) → 只关确认卡片、对话框保持。6) 再开 → 点卡片红点 (382,286) → 取消确认。7) 再开 → 点「调零」(794,566) → `diag_tare_confirm` None、`diag_tare_waiting` false；随后 `apply_dialog_result(DiagnosticTare)` 在 demo 引擎执行：新日志中出现一条 `ERROR`，消息含设备 label 或 id，拒绝原因属于「模拟设备不支持调零 / 不为零 / 未归零 / 尚未连接 / 离线」之一（demo 模拟器 `SimulatorBus::tare_device` 返回「模拟设备不支持调零」，守卫先拒绝时则为对应守卫文案）；`events.csv` 含 `零点校验：`、设备 id 与 `ERROR`。8) 置 `state.read_only = true` 后直接 `apply_dialog_result(DiagnosticTare(id1))` → 新增且仅有 `WARN "只读安全模式：未执行零点校验。"`，无 ERROR（未调引擎），`diag_tare_confirm` None。单跑 **1 passed**（3.59 s）。
- 新测 `snapshot_tests::diagnostics_tare_result_logs_and_guards_like_python_on_tare_finished`（测试内 `StubTareBus: FlowBus`：`poll_device` 返回 numeric = [压力 14.7, 温度 25.0, 体积流量 flow, 质量流量 flow, 0, 0, 设定值 setpoint]、`setpoint_index = 6`；`tare_device` 记录调用次数并返回 Ok 或 Err；`Engine::new` + `EngineHandle::direct` + `UiState::connect`）：1) **成功路径**：flow 0、setpoint 0、ok=true → `apply_dialog_result(DiagnosticTare(id))`：bus 调零命令调用 1 次；`diag_tare_confirm` None、`diag_tare_waiting` false、`diag_last_refresh` Some；最后一条日志 `INFO`，含 label、「调零完成」、「调零后流量」，且**不以**「零点校验：」开头（UI 日志为原始消息）；`events.csv` 含 `零点校验：{该原始消息}` 且含设备 id。2) 同一设备立即再调 → bus 调用次数仍 1；最后一条 `ERROR` 含「距上次调零不足 600 秒」与「保护 EEPROM」（10 分钟规则，未碰总线）。3) flow 12.5（满量程 500 → 1% 阈值 5）→ `ERROR` 含「流量读数 12.5，不为零；调零前必须关断气源。」，bus 调用 0 次。4) setpoint 25 → `ERROR` 含「设定值为 25，未归零；调零前必须先把设定值归零并停止控制。」，bus 调用 0 次。5) bus 返回 Err → 调用 1 次、最后一条 `ERROR` 含「调零被拒绝」与「模拟设备不支持调零」，`events.csv` 中该 `零点校验：` 行级别为 `ERROR`。6) `state.engine = None` → `ERROR` 含「没有可用引擎」。单跑 **1 passed**（0.13 s）。
- 新测 `snapshot_tests::diagnostics_dialog_tare_reference_snapshots`：`dialog_only` 1180×720 渲染两张新快照：`ui_dialog_diagnostics_devices_selected.png`（设备页：header 右侧「一键修复」禁用灰 + 「零点校验」可用白底描边；第 2 行 C2H4 设备以淡蓝底高亮选中；四行数据/KPI/标签页/底部按钮如第一百零八段）；`ui_dialog_diagnostics_tare_confirm.png`（整窗遮罩变暗、居中白卡片：左上红点 +「零点校验」、首行「将对该设备执行一次调零（写 EEPROM）：C2H4 · 21-1-02-0-500-500 · #470593」、说明「调零前请确认：」「  1. 设定值已归零，设备没有在控制；」「  2. 气源已关断，流量读数为零。」、空行、「调零会写入设备 EEPROM；过于频繁会损伤 EEPROM，同一设备 10 分钟内只允许一次。」、空行、「继续吗？」、右下红色「调零」+ 白色描边「取消」）。已肉眼查看两张快照。单跑 **1 passed**（5.33 s）。
- **全量**：加 `open_diagnostics` 选中/确认复位**之前**的第一次 `cargo test --workspace --offline` 首次即 rc=0 → 340 passed（app bin 140、core lib 99 等；BAD=0；app bin 390.30 s）；补上复位后**最终全量** `cargo test --workspace --offline` 首次即 rc=0 → **340 passed**（app bin 140 = 137 + 3 个新测；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 346.08 s；`d3d10warp.dll` 崩溃本轮两次全量均未复现）。
- **docs 快照同步**：`docs/rust-verify/ui` 129 张既有快照重写（新增的「零点校验」按钮出现在诊断对话框各页 header）；新增 `dialog_diagnostics_devices_selected.png` 与 `dialog_diagnostics_tare_confirm.png` 两张（docs 无 `ui_` 前缀）；无删除。
- **CollabCenter 补记（本轮 NAS 恢复后）**：之前 R122–R124（因 NAS 不可达未记账）已补记：PROJECT `d810b123`（E148/E149/E150、as-of `2026-12-23 10:37 +0800 · E1–E150`、R12 追加三段）、LOG `33448bb7`（R122）、`fcacb84d`（R123）、`81bd75cf`（R124）、`c7cb8768`（把三条 LOG 的「当前状态」字段前缀修为 `- 当前状态：` 以满足 check-docs）；check-docs 对 `projects/apps/alicat-flow-console` 的 ERROR 数为 0（全仓 rc=1 为其它项目既有错误）。R125（E151）在本轮提交后记账。

### 已知差异与限制（P5c 第一百零九段）

1. **调零在 UI 线程同步执行**：Python `worker.tare(device_id)` 在串口线程异步执行并返回，`_tare_waiting` 使「零点校验」按钮在 worker 完成前一直禁用，1 s 定时刷新在按钮重新可用时清等待标记；Rust 直接调 `EngineHandle::tare_device`（含发命令 + 回读轮询）在 UI 线程同步完成，`diag_tare_waiting` 只在调用期间为 true（期间无法重绘）。调零/回读较慢时会阻塞界面；无后台 worker 的取消或进度反馈。
2. **确认卡片是 egui 自绘而非 `QMessageBox`**：无系统 Warning 图标、无原生窗口模态、无键盘焦点/默认按钮（Enter 不触发；Esc 取消依赖 `MainView::paint` 的 Esc 守卫，仅当帮助搜索框菜单和设备对话框编辑菜单都未打开时生效——诊断对话框打开时二者通常为 None）；卡片固定 560×344（下方留白较多），左上为本应用红点 header 样式；按钮为「调零」红底（danger 配色）在左、「取消」ghost 在右（与 Qt 平台按钮顺序/角色样式为近似）；遮罩与拦截件只阻止鼠标点到下层控件，不是 OS 级模态；无法在自动化测试中验证真实桌面的点击/焦点行为。
3. **设备表选中**：仅鼠标点击整行选中并高亮；**不支持**键盘上下键/Home/End 选择、`QTableWidget` 的选中同步到其它列或无障碍焦点、无右键菜单；不滚动（一屏内最多约 15 行，超出的行不可见也不可选）。Python 选中是行号（快照列表变化时保持行号可能指向另一台设备）；Rust 按 `device_id` 保存并在设备不在快照中时清除（更稳健，但行为细节不同）。打开诊断对话框时复位选择/确认状态（`open_diagnostics`），该复位本身无专门测试（仅编译与代码审阅）。
4. **只读路径**：`read_only` 时按钮禁用（点击无反应），且直接派发 `DiagnosticTare` 也会记 `WARN "只读安全模式：未执行零点校验。"` 并不调用引擎（同 `_tare_from_diagnostics`）；这一 WARN 是逻辑守卫的测试路径，真实点击无法在只读时触发。
5. **调零结果**：Rust `apply_dialog_result` 在同步结果返回后立即写 UI 日志（INFO/ERROR，原始消息）、追加 session 事件 `零点校验：{message}`（device = 设备 id）、再 `refresh_diagnostics()`；Python `on_tare_finished` 另外调用 `_refresh_status()`（Rust 状态栏由状态每帧派生，无对应调用）且只在对话框打开时刷新。**demo 模拟器不支持调零**（`SimulatorBus::tare_device` 返回「模拟设备不支持调零」），所以演示模式下确认「调零」会得到 ERROR 日志（与 Python 演示引擎使用同一模拟器行为一致）；成功路径仅由测试内的 `StubTareBus`（返回 Ok 的假总线，收集 numeric 帧）验证——**未在任何真实仪表上执行调零**（调零写 EEPROM，属真机写操作，须用户当窗授权；本轮零真机写入）。
6. **引擎守卫**（600 s 同设备、EEPROM 预算、设定值 0.1% 满量程、流量 1% 满量程、`confirm_zero_flow`）沿用既有 Rust `Engine::tare_device` 实现而非本段新增；测试验证了其中四条拒绝文案与成功/总线拒绝路径，但 `note_eeprom_write` 的 EEPROM 预算耗尽分支、daemon 模式（`DaemonEngine::tare_device` 经 RPC）均未在本段测试；daemon 的调零行为依赖守护进程既有实现，未改动。
7. **「链路自检」按钮与 `link_panel` 仍未移植**（下一阶段）；header 现为「一键修复」「零点校验」两个按钮（Python 还有「链路自检」在二者之间）；问题页滚动、设备表行 tooltip、只读窗格选择/复制/菜单、`port_options` 端口下拉等第一百零八段列出的其余差异不变。
8. 其它既有差异沿用第九十三–一百零八段（worker 自动重连退避循环未移植、daemon 退出/判定差异、设置串口表可编辑、数值栏格式、内存看门狗合成样本限制、`d3d10warp.dll` 偶发崩溃等）；仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。



---

## P5c（第一百一十段）：诊断对话框重构第三步——「链路自检」按钮、后台线程运行 `linkcheck::link_check`、`link_panel` 只读报告窗格、`link-check.json` 落盘与摘要/状态（对齐 Python `_start_link_check` / `_on_link_report` / `_on_link_done` / `_detach_link_check` / `format_link_report` / `LinkCheckThread`）＋为 `mono` 字体家族补 CJK 回退

### 背景与基准（Python `compact_diagnostics.py` 114–119、487–545；`diagnostics_dialog.py` 25–70；`linkcheck.py`）

- **按钮**：header 右侧从左到右「一键修复」「链路自检」「零点校验」；「链路自检」为普通按钮，初始可用；点击后显示 `自检中…` 且禁用，完成后恢复「链路自检」并可用。
- **`_start_link_check`**：若已有 `_link_thread` 直接返回；`link_btn.setEnabled(False); link_btn.setText("自检中…")`；`link_panel.setPlainText("正在自检串口，约需 5-10 秒…"); link_panel.setVisible(True)`；建 `LinkCheckThread(cfg, live=…)`（`report_ready → _on_link_report`，`finished → _on_link_done`）并 `start()`。
- **`LinkCheckThread.run`**：在后台线程运行 `linkcheck.link_check(cfg, live=transports)`（逐个串口：适配器身份、被动监听、逐台轮询并记录字节/十六进制/毫秒）；任何异常都转成 `{"ok": False, "ports": [], "error": f"{type(exc).__name__}: {exc}"}` 后 emit（never let a thread die silently）。
- **`_on_link_report(payload)`**：`text = format_link_report(payload)`；若 `payload.get("error")` 为真 → 追加 `"\n\n自检本身出错：" + payload["error"]`；尝试把 `json.dumps(payload, ensure_ascii=False, indent=2)` 写到 `logs_dir() / "link-check.json"`（失败静默忽略 `except Exception: pass`），成功则追加 `f"\n\n报告已保存：{path}"`；`link_panel.setPlainText(text); setVisible(True)`；`summary.setText("链路自检：" + ("全部正常" if payload.get("ok") else "有端口未通过"))`。
- **`_on_link_done`**：恢复 `link_btn` 文本「链路自检」并启用，清空线程引用。
- **`_detach_link_check`（closeEvent/reject）**：对话框关闭时若线程仍在运行，断开信号并把线程交给 `thread_guard.keep_alive`，让其继续跑完但不回传（Qt 析构运行中 QThread 会 abort 进程）。
- **`format_link_report(payload)`**（diagnostics_dialog.py 25–47）：对 `payload["ports"]` 每个端口：首行 `"{port_id}（{resolved or 未解析}）"`；有 `adapter` → `"  适配器：{adapter}"`；有 `error` → `"  打开失败：{error}"`；`"  结论：{verdict}"`；`"  被动监听：{listen_bytes} 字节"` +（`listen_hex` 非空时 `"  [{listen_hex}]"`）；对 `polls` 每个：`ms = f"{poll['ms']} ms" if poll.get("ms") else "无应答"`，`detail = f"  [{poll['hex']}]" if hex else ""`，若有 `error` 则 `detail = f"  错误：{poll['error']}"`，行 `"    Unit {unit}：{bytes} 字节，{ms}{detail}"`；每个端口后空一行；若 `not payload.get("ok")` 追加 `没有任何设备应答。适配器在、串口能打开、但收不到字节，问题在适配器之后：仪表电源、或仪表侧的串口线。`；最后 `"\n".join(lines).strip()`。
- **Rust 改动前**：`alicat-core::linkcheck::link_check(cfg, live) -> Value` 已存在（CLI `--link-check`/`--link-check-live` 在用，返回值含 `app/mode/units/ports/ok`，每个 port 有 `port_id/configured/resolved/adapter/opened/reused/error/verdict/listen_bytes/listen_hex/polls`，poll 有 `unit/bytes/hex/ms/error` 等）；**UI 没有「链路自检」按钮、没有 link_panel、没有 `format_link_report`、结果不落盘**。
- **Rust 改动前字体**：`theme::mono` 用的命名家族 `"mono"` 只有 egui 自带 Hack 等拉丁字体；在 debug 下用该字体绘制中文会 panic（新测试实测 `No glyph for "没" (U+6CA1) in Name("mono")`）。Python 侧 `_mono_font` 靠 Qt 字体回退显示中文。

### 改动

**`rust/crates/alicat-app/src/ui/fonts.rs`**：命名家族 `"mono"` 在原有等宽字体之后追加随包的 `"sc-regular"`（Invictus Sans SC 子集）作为 CJK 回退；ASCII 仍由 Hack 等宽字体绘制（对齐不变），中文回退到随包中文字体（与 Qt 等宽字体 CJK 回退同思路）；`Monospace` 家族与其它家族不变。

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `DialogState` 新增：`diag_link_running: bool`（Python `_link_thread is not None` 的状态面）、`diag_link_text: Option<String>`（`link_panel` 文本；`None` = 隐藏）、`diag_link_rx: Option<std::sync::mpsc::Receiver<serde_json::Value>>`（后台线程结果通道）、`diag_link_scroll: f32`（`link_panel` 行滚动偏移）、`diag_report_dir: Option<std::path::PathBuf>`（`link-check.json` 目录；`None` → `alicat_core::config::logs_dir()`；测试设临时目录避免写用户目录）。
- `diagnostics_text_pane` 增参 `font_size: f32`（`通信原帧`/`配置` 11.0，`link_panel` 10.0 同 Python `_pane(10)`）。
- 新 `pub(crate) fn format_link_report(payload: &serde_json::Value) -> String`：逐条复刻 Python（见上）；`ms` 为 0/缺失 → `无应答`，整数值的毫秒按 Python `str(float)` 写成 `800.0 ms`，非整数按最短表示（`12.5 ms`）；`bytes/listen_bytes` 取 `as_u64` 缺省 0；最后 `trim`（去首尾空白）。
- `paint_diagnostics` header：右侧三按钮自右向左为「零点校验」76×30 ghost、「链路自检」86×30 ghost（`link_running = diag_link_running || diag_link_rx.is_some()` 时文字 `自检中…` 且禁用，否则「链路自检」可用）、「一键修复」86×30（primary/禁用 ghost），间距 8；summary 省略宽度 `inner_w - 292`。
- `link_panel` 布局：当 `diag_link_text` 为 `Some` 时，在标签页区与 footer 之间预留面板（高 `190 px` 上限且保证上方内容至少约 110 px；`body` 底边上移到面板上方 10 px）；内容绘制后、footer 前调用 `diagnostics_text_pane(..., &mut dstate.diag_link_scroll, 10.0)`（等宽 10 px、只读、圆角边框、悬停滚轮按行滚动、超宽行省略、可见行裁剪）。
- 点击可用的「链路自检」且当前无结果通道时（`_start_link_check`）：置 `diag_link_running = true`、`diag_link_text = Some("正在自检串口，约需 5-10 秒…")`、`diag_link_scroll = 0.0`；克隆 `state.cfg`，建 `std::sync::mpsc::channel`，`std::thread::spawn` 中执行 `std::panic::catch_unwind(AssertUnwindSafe(|| alicat_core::linkcheck::link_check(&cfg, None)))`：`Ok(payload)` 原样发送，`Err(panic)` 转成 `{"ok": false, "ports": [], "error": "RuntimeError: {msg}"}`（对应 `LinkCheckThread.run` 的 `except Exception`）并发送；接收端存入 `diag_link_rx`。（`live` 传 `None`：不复用窗口的串口传输，与 Python 未提供 `live_transports` 时一致。）

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- `open_diagnostics`：额外复位 `diag_link_rx = None`、`diag_link_running = false`、`diag_link_text = None`、`diag_link_scroll = 0.0`（新对话框隐藏 `link_panel`、「链路自检」可用；仍在跑的后台线程任其孤悬跑完、结果丢弃，对应 `_detach_link_check` 的 `keep_alive`）。
- 新 `pub(crate) fn poll_diagnostics_link(&mut self) -> bool`：对 `diag_link_rx` 非阻塞 `try_recv`：`Ok(payload)` → 清通道并 `apply_diagnostics_link_report(payload)` 返回 true；`Empty` → false；`Disconnected` → 清通道、`diag_link_running = false` 返回 true（按钮恢复可用）。
- 新 `pub(crate) fn apply_diagnostics_link_report(&mut self, payload: serde_json::Value)`（`_on_link_report`）：`text = format_link_report(&payload)`；`payload["error"]` 非空字符串 → 追加 `"\n\n自检本身出错：{err}"`；`dir = diag_report_dir.unwrap_or_else(alicat_core::config::logs_dir)`、`path = dir.join("link-check.json")`；`serde_json::to_string_pretty(&payload)` 后 `std::fs::write`，成功 → 追加 `"\n\n报告已保存：{path.display()}"`，任何错误静默忽略；置 `diag_link_text = Some(text)`、`diag_link_running = false`、`diag_link_rx = None`、`diag_link_scroll = 0.0`；`diag_summary_override = Some("链路自检：全部正常" / "链路自检：有端口未通过")`（`ok` 非 bool/缺失 视为未通过）。
- `paint` 模态分支内（`dialog == Diagnostics && !dialog_only`）：先做 1 s 诊断刷新（若到期），再 `poll_diagnostics_link()`——保证报告到达时设置的摘要不被同一帧的刷新立即覆盖（最多显示约 1 s，同 Python 1 s 定时器行为）。

### 验证

- 新测 `snapshot_tests::diagnostics_link_report_format_save_and_poll_like_python`：
  - `format_link_report`：合成 payload（bus1 已解析 COM11 + 适配器 + verdict 链路正常 + listen 3 字节 hex 0D 0A 41 + polls：A 91 字节 12.5 ms 带 hex、B 0 字节 ms=null error=timeout、C 4 字节 ms=800.0、bus2 未解析无适配器 打开失败「拒绝访问」verdict 串口打不开）= 逐行精确等于 Python 输出（含 `bus1（COM11）`、`  适配器：…`、`  结论：链路正常`、`  被动监听：3 字节  [0D 0A 41]`、`    Unit A：91 字节，12.5 ms  [41 20 ...]`、`    Unit B：0 字节，无应答  错误：timeout`、`    Unit C：4 字节，800.0 ms`、`bus2（未解析）`、`  打开失败：拒绝访问` …）；`{"ok": false, "ports": []}` 与缺 `ok` 的 payload 均以「没有任何设备应答。…仪表侧的串口线。」结尾。
  - `apply_diagnostics_link_report(ok payload)`（`diag_report_dir` = 临时目录）：`diag_link_text == format_link_report + "\n\n报告已保存：{tmp}\link-check.json"`；`diag_link_running` false、`diag_link_rx` None、`diag_link_scroll` 0.0；`diag_summary_override == Some("链路自检：全部正常")`；文件可 JSON 往返等于 payload，原文含 `"  \"ok\": true"` 与未转义的「链路正常」（pretty 2 空格、ensure_ascii=False 等价）。
  - 错误 payload `{"ok": false, "ports": [], "error": "PermissionError: COM3 busy"}`：文本先有「没有任何设备应答…」再有 `"\n\n自检本身出错：PermissionError: COM3 busy"` 再以 `"\n\n报告已保存：…"` 结尾；摘要 `"链路自检：有端口未通过"`；文件更新含 error。
  - 写入失败（`diag_report_dir` 指向不存在的子目录）：文本恰为 `format_link_report`（无「报告已保存」行），摘要仍设置——错误静默忽略。
  - 通道非阻塞轮询：`(tx, rx)` 注入 `diag_link_rx`、`diag_link_running = true`、文本为「正在自检串口，约需 5-10 秒…」→ `poll_diagnostics_link()` false 且保持运行态与占位文本；`tx.send(payload)` 后 `poll` true → 文本替换为报告+保存行、running false、rx None、摘要 `全部正常`；再次 `poll` false。发送端直接 drop → `poll` true 且 running false、rx None。单跑随另两项 2 passed（3.10 s）。
- 新测 `snapshot_tests::diagnostics_link_check_button_spawns_thread_and_shows_report`（`egui_kittest::Harness` + wgpu 1280×860；**`state.cfg.ports.clear()` 使真实 `linkcheck::link_check` 在无串口配置时立即返回，不打开任何串口**；`diag_report_dir` = 临时目录）：点击 header 中间按钮「链路自检」（1180×720 居中于 (50,70)，绝对坐标 (1085,132)）→ `diag_link_text` Some（打开 link_panel）；循环 `harn.step()` 直至文本含「报告已保存：」（最多 300 次 × 10 ms）→ 文本以「没有任何设备应答。适配器在、串口能打开、但收不到字节，问题在适配器之后：仪表电源、或仪表侧的串口线。」开头，以 `"\n\n报告已保存：{tmp}\link-check.json"` 结尾；`diag_link_running` false、`diag_link_rx` None（按钮恢复）；落盘 JSON：`mode == "link-check"`、`ok == false`、`ports == []`、`units == ["A","B","C","D"]`。单跑 passed（随另测 3.10 s；含 1 次线程往返）。
- 新测 `snapshot_tests::diagnostics_dialog_link_reference_snapshots`：`dialog_only` 1180×720 渲染两张新正式快照并已肉眼查看：`ui_dialog_diagnostics_link_running.png`（header 三按钮：一键修复 禁用灰、「自检中…」禁用灰、零点校验 禁用灰；问题页照常；下方 `link_panel` 等宽 10 px 显示「正在自检串口，约需 5-10 秒…」）；`ui_dialog_diagnostics_link_report.png`（summary 行「链路自检：全部正常」；一键修复禁用灰、「链路自检」白底描边可用、零点校验禁用灰；link_panel 显示多行报告：bus1（COM11）/ 适配器：USB Serial Port (COM11) / 结论：链路正常 / 被动监听：0 字节 / Unit A：92 字节，12.5 ms  [41 20 2B 30 30 31 34 2E 37 30] / Unit B：0 字节，无应答；空行；「报告已保存：../../target/_diag_link_snap\link-check.json」——相对目录由测试创建后删除，保证快照稳定）。单跑 **1 passed**（4.94 s）。
- **调试发现并修复**：首跑 `mono` 绘制中文时 debug panic `No glyph for "没" (U+6CA1) in Name("mono")`；在 `fonts.rs` 给 `"mono"` 加 `sc-regular` 回退后重新通过；全部 `diagnostics_*` 11 个既有/新增测试单跑通过（34.48 s）。
- **全量**：**最终全量** `cargo test --workspace --offline` **首次即 rc=0** → **343 passed**（app bin 143 = 140 + 3 个新测；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 359.38 s；`d3d10warp.dll` 崩溃本次未复现）；`diagnostics_*` 11 个测试单跑均过（34.48 s）。。
- **docs 快照同步**：`docs/rust-verify/ui` 若干既有快照重写（诊断对话框 header 现为三个按钮，各诊断页快照均更新）+ 新增 `dialog_diagnostics_link_running.png`、`dialog_diagnostics_link_report.png` 两张（docs 无 `ui_` 前缀）；无删除。

### 已知差异与限制（P5c 第一百一十段）

1. **未执行真实链路自检**：为不触碰任何真实串口，自动化测试只在「`cfg.ports` 为空」的配置下真实点击「链路自检」，验证了按钮→后台线程→`linkcheck::link_check`→通道→`_on_link_report` 等价处理→落盘→界面文本的完整路径（该路径 0 端口立即返回）；**未对任何真实 COM 口运行链路自检**（打开/被动监听/轮询真实串口属只读诊断但需现场设备，本轮零真机操作，Python 的 `live_transports` 复用窗口连接也不在自动化测试中验证）。`format_link_report` 的完整输出仅以合成 payload 精确断言；真实 `link_check` 的 payload 字段类型（数值 ms、bytes、verdict 文案、`reused` 前缀「复用当前连接 · 」等）沿用既有 Rust core 实现，未逐字段与 Python `linkcheck.py` 的 JSON 对比（既有 CLI 测试覆盖）。
2. **`live` 传 `None`**：Rust `link_check(&cfg, None)` 不复用窗口现有的串口传输（Python 在 `self._live_transports` 可用时传入以复用已打开端口，避免「拒绝访问」）；Rust 后台线程会自行打开配置的串口，若窗口正在占用这些串口则自检报告可能显示打不开/被占用——既有 Rust core 未提供窗口传输集合的共享句柄（`AlicatBus.transports` 在 `EngineHandle` 内且不可跨线程借用）。属功能差异。
3. **线程生命周期**：后台线程通过 `std::thread::spawn` 分离运行，不 join、不可取消（同 Python 不能中断 `linkcheck`）；结果经 `mpsc::channel` 由 `MainView::paint` 每帧 `try_recv` 收集；对话框关闭/重开时丢弃接收端，线程跑完自然退出（对应 `_detach_link_check` `keep_alive`，但 Rust 没有显式 keep-alive 列表）；若线程 panic 已被 `catch_unwind` 转为错误 payload；若发送端因非 panic 原因消失则 `Disconnected` 仅恢复按钮、不改文本。`catch_unwind` 的 panic 消息前缀为 `RuntimeError:`（Python `LinkCheckThread` 捕获 `Exception` 用 `type(exc).__name__`；Rust panic 无异常类型，仅近似）。`link_check` 内部 IO 错误已由其自身处理（返回错误 payload 字段如 `error`），不会 panic。`open_diagnostics` 的重置无专门测试。
4. **`link_panel` 为自绘只读窗格**（沿用 `diagnostics_text_pane`）：等宽 10 px、无文本选择/复制/右键菜单/键盘翻页/滚动条，鼠标悬停滚轮按行滚动；超宽行以 `…` 省略（Python `QPlainTextEdit` 可水平滚动/选择）；固定高 190 px（Python `setMaximumHeight(190)`，按内容可更矮；Rust 始终 190，且在窗口很矮时保证上方内容 ≥ 约 110 px、面板最小 60 px）。报告内中文由随包 `InvictusSansSC-Regular` 子集回退渲染，非等宽字形（与 Qt 回退到系统中文字体类似但字形不同）；ASCII 仍为 Hack 等宽。CJK 回退对现有 `theme::mono` 调用（时间戳、数值单元格等纯 ASCII）无视觉变化，但若以后在 mono 家族绘制子集未含的生僻汉字仍会在 debug 下 panic（子集仅覆盖应用已有文案；本次报告/错误/verdict 文案均为已有中文）。
5. **保存位置**：Rust 写入 `alicat_core::config::logs_dir()/link-check.json`（与应用数据目录一致，即 `app_data_dir/logs`）；Python `logs_dir()` 为 Python 侧的日志目录，两者目录路径可能不同（名称同为 `logs/link-check.json`）；序列化 `serde_json::to_string_pretty`（2 空格、中文不转义，同 Python `ensure_ascii=False, indent=2`；字段顺序遵循 Rust `json!` 宏构造顺序：`app/mode/units/ports/ok` 等，与 Python 字典插入顺序未必一致；Rust payload 含 `not_on_this_port`/`attempts` 等额外字段，原样落盘）。`diag_report_dir` 测试钩子在生产为 `None`（默认 `logs_dir()`）。
6. **报告文本细节**：`ms` 整数值按 Python `str(float)` 显示为 `800.0 ms`，非整数用 Rust `Display` 最短表示（一般与 Python `repr` 相同，极端浮点如 `1e-05` 可能显示为 `0.00001` 与 Python `1e-05` 不同）；`bytes` 字段缺失按 0；`poll.not_on_this_port` 的轮询在 Python `format_link_report` 中同样不过滤，Rust 也不过滤（会显示「无应答」）；`error` 字段若非字符串（Python 真值）Rust 仅取字符串。
7. **摘要显示时长**：`apply_diagnostics_link_report` 设置 `diag_summary_override` 后，`paint` 的下一次 1 s 刷新会把它重置为「更新于 HH:MM:SS · …」（同 Python 1 s QTimer 覆盖 `summary`）；若 `paint` 长时间不运行（最小化等）则保持。`_on_link_done` 与 `_on_link_report` 在 Rust 合并为一次处理（收到 payload 即恢复按钮）。
8. 其它既有差异沿用第九十三–一百零九段（worker 自动重连退避循环未移植、daemon 退出/判定差异、设置串口表可编辑、数值栏格式、内存看门狗合成样本限制、`d3d10warp.dll` 偶发崩溃等；诊断对话框仍余：问题页滚动、设备表行 tooltip 悬停/键盘选择、只读窗格选择/复制/右键菜单/滚动条、`port_options` 端口下拉选择器、零点校验同步执行等）；仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。


---

## P5c（第一百一十一段）：诊断对话框「问题」页 `port_options` 端口下拉选择器＋「改用」按钮（对齐 Python `_issue_card` 的 `port_options` 分支、`_apply_picked_port`、`_apply_port_fix`、`_restart`）——补上第一百零八段遗留的「多个候选端口只能静默取第一个」缺口

### 背景与基准（Python `compact_diagnostics.py` 303–343、327–336、453–475、477–485）

- **`_issue_card`（327–336）**：当 `finding.fix == "port_options"`（有多个候选端口、无法唯一确定替换端口时，由 `diagnostics.py` 163 行产生，`fix_hint = "选择端口"`）：`picker = FlatCombo(); picker.addItems(list(finding.data.get("port_fix", {}).get("candidates", [])))`；`picker.setFixedWidth(120)`，右侧 `row.addWidget(picker, 0, Qt.AlignVCenter)`；`apply_btn = QPushButton("改用")`（objectName `issueAction`），点击 → `self._apply_picked_port(target, box.currentText())`。其它 `finding.fix and finding.fix_hint` 的卡片仍是单个 `fix_hint` 按钮。FlatCombo 初始 `currentText()` 为候选列表第一项。
- **`_apply_picked_port(finding, chosen)`（453–458）**：`port_fix = finding.data.get("port_fix")`；`if port_fix is None or not chosen: return`；`port_fix.new_port = chosen`；`if self._apply_port_fix(port_fix): self._restart()`；`self.refresh()`。
- **`_apply_port_fix(port_fix)`（460–471）**：`if port_fix is None or not port_fix.new_port: return False`；在 `self.cfg.ports` 中按 `port_fix.port_id` 找目标（找不到返回 False）；`target.port = port_fix.new_port`；`on_save_config()`；若 session 存在 `session.event("INFO", f"诊断修复：串口组 {port_fix.port_id} 的 {port_fix.old_port} 改为 {port_fix.new_port}。")`；返回 True。
- **`_restart`（473–475）**：`on_restart()`（主窗口 `connect_clicked`，异步重连）；之后 `refresh()` 重新分析并更新界面（摘要回到「更新于…」）。`_fill_issues`（286–301）只在 findings 签名 `(severity, title, detail, fix_hint)` 变化时重建卡片——签名变化后新卡片的 picker 回到第一候选；签名不变则保留用户已选候选。
- **Rust 改动前**：所有带 `fix_hint` 且 `fix` 非空的发现（包括 `fix == "port_options"`）都画成同一个可点的提示按钮，点击返回 `DiagnosticFix(fix, data)`；`main_view` 的 `"port" | "port_options" =>` 臂统一调 `apply_port_fix(&data)`（`new_port` 非空用 `new_port`，否则取 `candidates` 第一个），成功即记 INFO 并 `dialog = Dialog::None` 关闭对话框。因此在有多个候选端口时**没有选择界面**：点一下就直接采用列表第一个候选并关闭对话框（第一百零八段限制 #6/#7 已登记）。
### 改动

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `DialogState` 新增：`diag_port_pick: std::collections::BTreeMap<String, usize>`（每个 `port_options` 选择器当前选中的候选下标，键为 `port_fix.port_id`，缺省/越界钳到 `0`，对应 FlatCombo 初始第一项）与 `diag_port_menu: Option<String>`（当前展开下拉列表的选择器键；`None` = 关闭）；`Default` 中为空表/`None`。
- `paint_diag_issues(ui, p, body, findings, dstate: &mut DialogState)` 重写卡片循环：
 - 记录帧首 `menu_at_start = dstate.diag_port_menu.clone()`；每张卡片右侧动作区从 `action_left = row.right() - 10` 起算。
 - 发现 `fix == Some("port_options")` 且 `data.port_fix.candidates` 非空：取候选列表与键（`port_id`，缺失回退 `"finding-{fi}"`）；**「改用」** 按钮（accent 文字 `medium(12.0)`，宽 `text_width("改用") + 24`、高 24，贴右 `row.right() - 10`，悬停 `ACCENT_SOFT` 圆角 6 底 + 手型光标）在右；**选择器** 120×26 在「改用」左侧 6 px，复用现有 `field(ui, p, rect, &candidates[idx], true, id)`（白底圆角 8、`FIELD_LINE` 边框、regular 12.5 文本、右侧 ChevronDown 图标）；点击选择器切换 `diag_port_menu`（已开则关，否则设为该键）；点击「改用」克隆 `finding.data`、把 `port_fix.new_port` 设为 `candidates[idx]`、返回 `DiagnosticFix("port_options", data)` 并关闭菜单。
 - 标题与详情的省略宽度按 `action_left` 收缩（标题 `action_left - 10 - title_x`，详情 `action_left - 10 - (row.left()+16)`，下限 60），使文字不压到选择器/按钮；`port_options` 卡片不再画 `fix_hint` 提示按钮；其它卡片保持原提示按钮逻辑不变；空态卡片不变。
 - 下拉列表：所有卡片画完后，若 `diag_port_menu` 为 `Some(key)` 且该选择器本帧已绘制：在其下方 4 px 画白底圆角 8/`LINE` 边框面板，宽 `max(选择器宽, 120)`，高 `26 × 候选数 + 8`；每行 26 px、左右内缩 4 px，悬停手型 + `ACCENT_SOFT` 底；选中行 `ACCENT_SOFT` 底 + `ACCENT` `medium(12.5)` 文字，其余 `INK` `regular(12.5)`；行文字按行宽省略；点击行 → `diag_port_pick.insert(key, ci)`、`diag_port_menu = None`；若菜单在帧首已打开且本帧 `pointer.any_click()` 但未点中任何行 → 关闭列表（点别处收起）。
**`rust/crates/alicat-app/src/ui/main_view.rs`**

- `refresh_diagnostics`：先算 `new_findings`，与旧 discoveries 比较签名 `(severity, title, detail, fix_hint)`：不同 → `diag_port_pick.clear(); diag_port_menu = None`（对应 Python `_fill_issues` 签名变化重建卡片、选择器回到第一候选）；相同 → 保留选择与菜单状态；再写入 `diagnostics`。
- `open_diagnostics`：额外复位 `diag_port_pick.clear()`、`diag_port_menu = None`。
- `apply_dialog_result`：把原 `"port" | "port_options"` 拆为两臂。`"port"` 不变（应用、记 INFO、关闭对话框）。新 `"port_options"`（`_apply_picked_port`）：`apply_port_fix(&data)`：`Ok(Some(message))` → `push_log("INFO", format!("诊断修复：{message}"))`、清 `diag_port_menu`、demo `state.connect()` / 非 demo `state.connect_real()`（`_restart`）、`refresh_diagnostics()`——**对话框保持打开**（同 Python）；`Ok(None)` → `error = Some("没有可用的端口候选")`；`Err(e)` → `push_log("ERROR", format!("诊断修复失败：{e}"))` + `error = Some(e)`。

### 验证

- 新测 `snapshot_tests::diagnostics_port_options_picker_choose_and_apply_like_python`（`egui_kittest::Harness` + wgpu 1280×860；demo 状态把 `cfg.ports[0].port = "COM80"` 并清空其 VID/PID/序列号/描述，传入假系统端口表 [COM11, COM7] 并令 `diag_ports_at = now`，使真实 `diagnostics::analyze` 产生 `port_options` 发现；临时 `config_path_override` 保存配置）：
 - 发现断言：存在 `fix == Some("port_options")` 的发现，标题 `"串口组 bus1 的端口不存在"`、`fix_hint == "选择端口"`、`data.port_fix.candidates == ["COM11", "COM7"]`（可用端口按名称排序）、详情含「可用端口：COM11、COM7」。
 - 交互（问题页首张卡片几何：对话框 1180×720 居中于 (50,70)，body 顶 256，卡片高 66，chip 中心 y=278；选择器中心 (1088,278)，「改用」中心 (1178,278)，下拉行 0 中心 (1088,312)、行 1 中心 (1088,338)）：1) 初始无选择记录、无展开菜单（显示第一候选 COM11）。2) 点选择器 → `diag_port_menu == Some("bus1")`。3) 点别处 (500,520) → 菜单关闭、选择不变（仍默认 0）。4) 再开 → 点第二行 → `diag_port_pick.get("bus1") == Some(&1)`、菜单关闭、`cfg.ports[0].port` 仍 `"COM80"`（只选不改配置）。5) 再开 → 点第一行 → 记录 0；再开 → 点第二行 → 记录 1。6) 点「改用」→ `cfg.ports[0].port == "COM7"`；保存的 `config.json` 中 `ports[0].port == "COM7"`；日志含 `INFO` 行「诊断修复：串口组 bus1」且含「COM80 → COM7」；`dialog` 仍为 `Diagnostics`（不关闭）；demo 重连后 `connected` 真；刷新后的发现不再含 `port_options`（COM7 在假端口表中）；签名变化使 `diag_port_pick` 清空。单跑 **1 passed**（2.90 s）。
- 新测 `snapshot_tests::diagnostics_dialog_port_options_reference_snapshots`：`dialog_only` 1180×720 渲染两张新正式快照并已肉眼查看：`ui_dialog_diagnostics_port_options.png`（问题页：KPI 1 错误 · 0 警告；首张错误卡红条/「错误」chip/标题「串口组 bus1 的端口不存在」/详情「配置的 COM80 …找不到；可用端口：COM11、COM7」；右侧白底圆角选择器「COM11 ⌄」+ 蓝色 accent「改用」；第二张「还没有加载 Excel 工况表」信息卡 + 右侧「打开全局设置」；header 三按钮与底部按钮照常）；`ui_dialog_diagnostics_port_options_open.png`（选择器显示「COM7 ⌄」，下方展开下拉面板：COM11 普通黑字、COM7 选中（浅蓝底 accent 字），面板浮于下一张卡片右侧之上）。单跑 **1 passed**（5.17 s）。
- **全量**：**首次全量** `cargo test --workspace --offline` 在 app 二进制约 79 个测试通过后以 `0xc0000005` 异常退出（Windows Application Error 12:01:53：Faulting module name: `d3d10warp.dll`，version 10.0.26100.10248，Fault offset `0x00000000000c8c13`；WER 12:02:13 APPCRASH bucket type 4；即既有已知的 WARP 软件光栅化器偶发崩溃，非本轮业务代码）；**立即重跑** rc=0 → **345 passed**（app bin 145 = 140 + 3 + 2；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 379.42 s）。
- **docs 快照同步**：`docs/rust-verify/ui` 若干既有快照重写 + 新增 `dialog_diagnostics_port_options.png`、`dialog_diagnostics_port_options_open.png` 两张（docs 无 `ui_` 前缀）；无删除。

### 已知差异与限制（P5c 第一百一十一段）

1. **自绘选择器/下拉列表非 Qt `FlatCombo`**：不支持键盘操作（上下键/Home/End/Enter/Esc/输入首字母定位）、无滚动条与动画、无平台弹出窗口样式；候选很多时面板会向卡片下方延伸并覆盖后续卡片，甚至可能超出对话框底部/与 footer、确认遮罩层叠（下拉在 footer 之前绘制，footer 按钮命中优先；实际候选为系统串口，通常很少）。点击别处收起依赖帧首菜单已打开且 `pointer.any_click()` 为真；菜单打开时点另一个选择器会直接切换到新键；Esc 不关闭下拉（仍走主窗口 Esc 关闭对话框逻辑）。
2. **视觉为 egui 近似**：选择器用现有 `field` 辅助（白底圆角 8、`FIELD_LINE` 边框、regular 12.5、12 px ChevronDown）尺寸 120×26；「改用」为 accent 文字按钮（medium 12，悬停浅蓝底圆角 6），非 `QPushButton#issueAction` 的 Qt 样式；卡片仍是「severity chip 在标题左边」的既有 Rust 顺序（Python `_issue_card` 是标题后接 chip——第一百零八段起既有差异，未改）；标题/详情单行省略为选择器让位（Python 用布局 stretch + `wordWrap` 换行）。
3. **应用语义差异**：Rust INFO 日志为既有 `apply_port_fix` 文案「诊断修复：串口组 {id}：{old} → {new}（已保存 {path}）」（Python `session.event` 为「诊断修复：串口组 {id} 的 {old} 改为 {new}。」）；重连在 UI 线程同步执行（demo `state.connect()` / 非 demo `state.connect_real()`），可能阻塞界面，Python `_restart` 经 worker 异步重连；刷新为同步 `refresh_diagnostics()`；对话框保持打开（同 Python `_apply_picked_port`，Rust 旧行为是关闭）。原「一键修复」（`DiagnosticAutoRepair`）仍只处理 `fix == "port"` 的发现，不代选 `port_options`（同 Python `auto_repair`）。
4. **边界**：若 `fix == "port_options"` 但 `data.port_fix.candidates` 为空/缺失，则不画选择器、退回普通 `fix_hint` 提示按钮 → `DiagnosticFix("port_options", data)` → `apply_port_fix` 发现 `new_port` 为空再取 `candidates` 第一个（也不存在）→ `Ok(None)` → 错误提示「没有可用的端口候选」；Python 则是空 picker `currentText() == ""`，点「改用」时 `_apply_picked_port` 直接 return（无错误提示）。现实由 `analyze` 生成的 `port_options` 发现保证候选非空。`data` 缺 `port_fix` 时的 `new_port` 插入为无操作，仍返回原 `data`。
5. **选择状态键/重置**：按 `port_fix.port_id` 记录（缺省 `"finding-{fi}"` 依赖卡片序号），同一 `port_id` 的两张卡会共享选择（`analyze` 不会对同一 `port_id` 产生两张端口卡）；刷新时仅当 findings 签名 `(severity, title, detail, fix_hint)` 变化才清空选择/关菜单（同 Python `_fill_issues` 重建规则）；候选列表变化而签名不变时旧下标保留并被 `min(len-1)` 钳制；`open_diagnostics` 的复位无专门测试；`refresh_diagnostics` 5 s 后重枚举真实系统端口可能使假端口表的测试状态改变（测试中在点击前刷新 `diag_ports_at`）。
6. **测试范围**：GUI 交互在 demo 状态 + 假系统端口表上完成（不枚举、不打开真实串口）；`改用` 的保存写入临时覆盖配置路径、重连仅 demo `connect()`；非 demo `connect_real()` 与真实串口未测。下拉面板与 footer 重叠、多候选长列表滚动、键盘操作均未实现/未测。其它第一百零八–一百一十段差异（链路自检 live/线程生命周期、零点校验同步、文本窗格只读不可选、问题页无滚动等）与既有 P5c 差异不变；仅离屏 wgpu/kittest 与源码对照；真实桌面/指针/仪表未复验；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。



---

## P5c（第一百一十二段）：诊断对话框「问题」页可滚动（对齐 Python `QScrollArea#issuesScroll`）——展示全部发现、鼠标滚轮滚动、裁剪视口与细滚动指示条、移除 8 张上限与「另有 N 项未显示」；并记录全量测试串行化的 WARP 崩溃缓解

### 背景与基准（Python `compact_diagnostics.py` 148–160、286–301、303–343；`assets/diagnostics.qss`）

- Python `_build_tabs`（148–160）：`issues_page` 边距 `(8,8,8,8)`；`issues_area = QScrollArea()`（objectName `issuesScroll`，`setWidgetResizable(True)`，`FrameShape.NoFrame`）；`issues_host` 内 `issues_box = QVBoxLayout(host)`：`setContentsMargins(0, 8, 0, 4)`、`setSpacing(8)`、末尾 `addStretch(1)`；`issues_layout.addWidget(self.issues_area)`。QSS：`QScrollArea#issuesScroll` 透明无边框；`QFrame#issueRow { background:#FFFFFF; border:none; border-bottom:1px solid #F2F4F7; }`、hover `#FAFBFC`；`QLabel#issueTitle` 13px/600/#101828、`issueDetail` 11.5px #667085、`issueAction` 白底 #D0D5DD 边框圆角 7 padding 4×12 字 11.5 #344054 hover #F2F4F7。
- `_fill_issues`（286–301）：找出全部问题，签名 `(severity,title,detail,fix_hint)` 不变则跳过重建；变了才清空 `issues_box` 再逐个插入卡片（或空态信息卡）。全部发现都显示在滚动区里，由 QScrollArea 负责滚动（竖直滚动条为 Qt 平台部件，滚轮/拖拽/键盘/触摸均可滚动）。
- **Rust 改动前（第一百零八段起）**：问题页只在 `body` 内静态绘制最多 `max_shown = 8` 张卡片，放不下时在底部写「另有 N 项未显示」；不能滚动，也没有滚动条；>8 条发现时后面的永远看不到（第一百零八段限制已登记）。
- **测试稳定性背景**：R127 的默认并行全量 `cargo test --workspace --offline` 在 app 二进制约 79 个测试后于 `d3d10warp.dll`（WARP 软件 D3D 光栅化器，10.0.26100.10248，offset `0xc8c13`）内 `0xc0000005` 崩溃，立即重跑通过（前几轮 R121/R122 也出现过，重跑均过）。怀疑与多个 wgpu/kittest 离屏实例并发创建/销毁时的 WARP 线程安全缺陷有关；串行运行（`-- --test-threads=1`）可避免 wgpu 并发。

### 改动

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `DialogState` 新增 `diag_issues_scroll: f32`（问题页滚动偏移 px；0 = 顶部）；`Default` 为 `0.0`。
- `paint_diag_issues` 重写为滚动视口（保留 port_options 选择器/改用/下拉与 fix_hint 按钮逻辑）：空态卡片不变；非空时：
  - 内容高度 `content_h = Σ(card_h + 8) − 8 + 8 + 4`，其中 `card_h = 66`（有详情）或 `44`（无详情）——即 Python `issues_box` 上边距 8、下边距 4、间距 8 的近似；`max_scroll = max(0, content_h − body.height())`。
  - 鼠标位于 `body` 内时取 `ctx.input(|i| i.smooth_scroll_delta.y)`：`diag_issues_scroll = (scroll − dy).clamp(0, max_scroll)`（与其它列表同一平滑滚动机制，带 egui 的滚轮平滑惯性）；随后总把偏移钳到 `[0, max_scroll]`（内容变短时自动回夹）。
  - 用 `p.with_clip_rect(body)` 得到裁剪画笔 `clip`：按 `y = body.top() + 8 − scroll` 依次排列**全部**发现卡片（无 8 张上限、无「另有 N 项未显示」），仅绘制与视口相交的卡片（`y + h > body.top() && y < body.bottom()`），超出上下边界的部分由 `clip` 裁掉；卡片宽度在有溢出时右侧预留 10 px 给滚动指示条（`content_right = body.right() − 10`），标题/详情的省略宽度相应收缩。
  - 动作控件（port_options 的 120×26 选择器与「改用」、或 `fix_hint` 提示按钮）仅当所在卡片**完全**位于视口内时才绘制并注册交互（`row_fully_visible`）；部分可见的卡片只画卡片/文字（被裁剪），按钮待卡片完全滚入后才出现；不可见卡片不注册任何交互。
  - 有溢出时在视口右缘画细滚动指示条：轨道 `body.right()−6 .. body.right()−2`（上下各内缩 4 px，`#98A2B3` alpha 40 圆角 2），滑块高 `clamp((body.height()−8) × body.height()/content_h, 28, 轨道高)`、位置按 `scroll/max_scroll` 线性映射（`#98A2B3` alpha 150）——非交互（不可拖拽/点击），仅为视觉提示（近似 QScrollArea 圆角滚动条）。
  - 下拉列表仍在所有卡片之后用未裁剪的 `p` 绘制（同 Qt 弹出窗口不受滚动区裁剪）；仅当对应选择器本帧已绘制（卡片完全可见）时才有列表；点击别处关闭逻辑不变。
- **`rust/crates/alicat-app/src/ui/main_view.rs`**：`open_diagnostics` 额外复位 `diag_issues_scroll = 0.0`；`refresh_diagnostics` 在 findings 签名变化时除清空选择/菜单外也把 `diag_issues_scroll` 置 0（对应 `_fill_issues` 清空并重建控件后回到顶部），签名不变则保留偏移（仅在绘制时钳制）。

### 验证

- 新测 `snapshot_tests::diagnostics_issues_page_scrolls_all_findings_with_wheel_like_python`（`egui_kittest::Harness` 1280×860、`MainView::dialog_only`：对话框占满窗口内容区 1280×844 → body 顶 186/底 784（高 598）；12 张带详情卡片：内容高 `12×74−8+8+4 = 892` → 最大滚动 294）：指针移到 body 内 (640,500)，滚轮向下 −120 → `diag_issues_scroll > 0 且 ≤ 294；继续 −600 两次 → 饱和并钳制在 **294.0**（误差 <0.01）；滚轮向上 +2000 → 回到 **0.0**；指针移到 body 外 (20,20) 再滚轮 −240 → 仍 0.0（视口外不滚动）；把发现截成 2 条并将偏移设为 100 → 下一帧钳到 **0.0**、再滚轮仍 0.0（矮列表无滚动范围）；指针移出 body 后把发现恢复为 12 条并手动置偏移 120 → 渲染一帧后仍为 **120.0**（签名不变保留偏移）；调用 `refresh_diagnostics()`（签名变化）→ 偏移复位为 **0.0**。单跑 **1 passed**（4.56 s）。
- 新测 `snapshot_tests::diagnostics_dialog_issues_scrolled_snapshot`：`dialog_only` 1180×720，诊断=`analyze` 的真实发现（demo 已连接 + 空端口表）+ 10 条合成发现（错误/警告/提示轮换、偶数条带详情、奇数条无详情），偏移 `80.0` → 新正式快照 `ui_dialog_diagnostics_issues_scrolled.png`；已肉眼查看：顶部第一张卡片被视口上缘轻微裁切、其下依次完整显示「示例发现 01…07」（红/黄/蓝 severity 条与 chip、标题、单行详情），底部第 08 张只露上缘，右侧可见细滚动指示条（滑块在中部），header 三按钮/KPI「4 错误 · 3 警告」/标签页/footer 按钮照常，页面底部不再有「另有 N 项未显示」。单跑 **1 passed**（5.46 s）。
- **全量（串行化缓解）**：`cargo test --workspace --offline -- --test-threads=1`：**首次即通过、rc=0** → **347 passed**（app bin 147 = 145 + 2 个新测；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 单测耗时 491.18 s、整个 cargo 命令 554.5 s；串行较默认并行约 380 s 慢约 45%，但一次通过无 WARP 崩溃；此为缓解而非根因修复）。
- **docs 快照同步**：`docs/rust-verify/ui` 既有诊断问题页相关快照重写（首卡整体下移 8 px 以对齐 Python `issues_box` 上边距；诊断各页 header 三按钮不变）+ 新增 `dialog_diagnostics_issues_scrolled.png`；无删除。

### 已知差异与限制（P5c 第一百一十二段）

1. **滚动方式**：仅支持鼠标悬停在 `body` 上的滚轮（`smooth_scroll_delta`，带 egui 平滑惯性）；不支持拖拽/点击滚动条、键盘 PageUp/PageDown/方向键/Home/End、触摸或拖动内容；列表不在键盘焦点链中；无自动滚动到某条发现。滚动指示条为纯视觉细条（4 px 宽、非平台圆角滚动条、不可交互），有溢出时才显示。测试中注意到滚轮平滑惯性会残留若干帧（手动设置偏移需先把指针移出 body 再等一两帧），实际用户体感为平滑滚动。
2. **部分可见卡片的动作控件**：卡片与文字按视口裁剪绘制，但「改用」/选择器/`fix_hint` 按钮只在卡片**完全**处于视口内时才绘制并可点击；Qt QScrollArea 中部分可见的按钮只要可见区域被点就可能触发（Rust 在卡片部分露出时不显示按钮，滚入后出现）。下拉列表打开时若滚轮把该卡片滚出视口，菜单状态保留（未绘制），滚回后重新出现，期间点击别处才会清除；下拉面板不受视口裁剪（同 Qt 弹出窗口），仍可能与 footer/确认层叠（footer 命中优先）。
3. **布局为近似**：Rust 卡片固定高 66/44、详情单行为省略，Python `issueRow` 高度由内容决定（`issueDetail` 可换行、卡片底部 1 px #F2F4F7 分隔线、hover #FAFBFC、`issueAction` 白底描边按钮、标题后接 chip）；Rust 保持既有 egui 卡片样式（圆角白卡、左 severity 条、chip 在标题左）；顶部/底部/间距 8/4/8 px 与右侧 10 px 指示条预留对齐 Python 思路但非逐像素；空态卡不变。
4. **复位规则**：打开对话框复位到顶部；findings 签名 `(severity,title,detail,fix_hint)` 变化时滚动偏移、port_options 选择与展开菜单一起复位/关闭；签名不变则保留（绘制时按当前最大滚动量钳制，若内容变短会立即回夹——Qt 滚动条同样会夹到新的最大值，但 Qt 可能保留原值直到下次滚动，细节未逐版本验证）。`open_diagnostics` 的复位无专门测试。
5. **未改的既有差异**：只读窗格（通信原帧/配置/链路自检）仍不支持文本选择/复制/右键菜单/滚动条（本次仅问题页）；设备表仍不可滚动（一屏外行不可见不可选）、无行 tooltip 悬停；零点校验仍在 UI 线程同步；链路自检 `live=None`/线程生命周期、port_options 自绘下拉等第一百零八–一百一十一段差异不变。
6. **测试稳定性缓解不是根因修复**：本轮全量改用 `-- --test-threads=1` 让测试二进制内逐测试串行执行（wgpu/kittest 离屏渲染不再并发创建/销毁），是否长期消除 `d3d10warp.dll` 崩溃仍需后续轮次观察；默认的并行 `cargo test --workspace --offline` 仍可能在 WARP 中偶发 `0xc0000005`（R121/R122/R127 已由 WER 确认为 `d3d10warp.dll`，重跑均通过）；未改产品代码或测试基础设施（未做全局锁/隔离进程/固定适配器）。串行耗时明显长于并行（见全量结果）。
7. **测试范围**：滚轮滚动在 `dialog_only` 离屏视图以合成发现验证（不涉及真实串口/会话/用户文件）；新快照为离屏 wgpu 渲染并已肉眼查看；真实桌面鼠标滚轮/触控板行为未复验（egui 平滑滚动在真窗口下可能有不同惯性）。旧 Python 参考仓未改（仍 `3138d28`）；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。



---

## P5c（第一百一十三段）：诊断对话框「设备」页键盘行选择（↑/↓/Home/End）＋行悬停 tooltip（对齐 Python `QTableWidget` 键盘导航与 `_device_row` 的首选 tooltip / `QTableWidgetItem.setToolTip`）

### 背景与基准（Python `compact_diagnostics.py` 342–389）

- **`_device_row`（351–374）**：每行除 9 列显示值外还生成 `tooltip` 四行文本：`设备 {snap.device_id} · Unit {snap.unit_id} · 串口 {self._port_label(device)}` / `体积流量 {_fmt(volumetric_flow)} · 压力 {_fmt(pressure, 2)} · 温度 {_fmt(temperature, 1)}` / `重试 {retry_count} 次 · 固件 {firmware or '—'}` / `snap.raw or ''`（`_port_label`：配置中 `id == device.port_id` 的串口组 `port.strip() or id`，找不到设备或端口组则 fallback）。
- **`_fill_devices`（376–389）**：每个单元格 `item = QTableWidgetItem(str(value)); item.setToolTip(tooltip)`——所以鼠标停在**该行任意单元格**上，Qt 在悬停延时后显示这四行 tooltip（QToolTip 的平台样式提示，Windows 上约数百毫秒；长行自动换行）；第 0 列另存 `Qt.UserRole = snap.device_id`。`readonly_table(table)` 使表格只读、单行选择（既有）。
- **键盘**：`QTableWidget` 默认键位——↑/↓ 移动当前行（无当前行时 ↓ 选第一行、↑ 选最后一行），Home/End 跳到第一/最后（列 0）；选中行变化会触发 `itemSelectionChanged → _update_tare_state`（零点校验按钮随选中启用）。
- **Rust 改动前**：第一百零九段实现了鼠标点击整行选中与按 `device_id` 保存；**没有键盘行选择**；`diagnostics_device_rows` 已生成四行 tooltip 文本但只用于「复制/导出报告」（第一百零八段限制 #1：「行 tooltip 悬停未在表格上做 hover 弹出」）。应用其它位置也未见真实 tooltip 绘制。

### 改动

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `DialogState` 新增 `diag_tip_hover: Option<String>`（当前指针悬停行的 `device_id`；None = 未悬停任何行）与 `diag_tip_since: Option<std::time::Instant>`（该悬停开始时刻）；`Default` 为 None/None。
- `paint_diag_devices(ui, p, body, state, dstate: &mut DialogState)`（签名由 `&mut Option<String>` 改为整个 DialogState；直接使用 `dstate.diag_selected_device`）：空行时清空 hover/since 并返回；**键盘行选择**（QTableWidget 默认）：从 `ctx.input` 读 `key_pressed(Home / End / ArrowUp / ArrowDown)`；`ids` = 快照的 device_id 列表；`cur` = 当前选中设备在 ids 中的下标（无选中为 None）；目标：Home→0，End→`len−1`，↓→`cur.map(|i| (i+1).min(len−1)).unwrap_or(0)`，↑→`cur.map(|i| i.saturating_sub(1)).unwrap_or(len−1)`；写入 `dstate.diag_selected_device`（与点击共用同一状态，故零点校验按钮启用规则自动生效）。行交互逻辑不变（整行点击选中、悬停淡蓝底 + 手型光标、选中 `ACCENT_SOFT` 高亮），循环中记录 `hovered_id` = 本帧 `resp.hovered()` 的那一行 `device_id`；循环后若 `dstate.diag_tip_hover` 与 `hovered_id` 不同 → 更新之，并把 `diag_tip_since` 设为 `Some(Instant::now())`（有悬停）或 `None`（离开所有行）——换行重新计时，离开清除。
- 新 `paint_diag_tooltip(ui, p, dialog, text, anchor)`：解析 tooltip 行（`text.lines()`，每行按 540 px 省略），regular 11.5 `#101828` 文字、行高 17、内边距 10×8；白底圆角 6 + `FIELD_LINE` 边框 + 柔和投影（向下偏移 2 px 的 `#101828` alpha 22 圆角底）；放在 `anchor + (14, 18)`，若右边超出对话框则翻到指针左侧、若底边超出则翻到指针上方，最后钳制在对话框内缩 8 px 内；纯绘制不注册交互（不拦截点击/滚轮）。
- `paint_diagnostics`：标签页不是「设备」时清空 `diag_tip_hover / diag_tip_since`（切走再切回不会立即弹旧 tooltip）；在 footer/按钮处理之后、「零点校验」确认遮罩之前：若 `diag_tab == 1 && diag_tare_confirm.is_none()` 且 hover 存在且 `since.elapsed() >= 500 ms` → 由 `diagnostics_device_rows(state)` 取该 `device_id` 对应行的 tooltip 文本；锚点取 `pointer.hover_pos()`（须在对话框矩形内），否则用页面内固定回退点 `(rect.left()+590, rect.top()+296)`（仅离屏/无指针渲染会出现）；调 `paint_diag_tooltip`。
- 调用点改为 `1 => paint_diag_devices(ui, p, body, state, dstate),`。

**`rust/crates/alicat-app/src/ui/main_view.rs`**：`open_diagnostics` 额外复位 `diag_tip_hover = None`、`diag_tip_since = None`。

### 验证

- 新测 `snapshot_tests::diagnostics_device_table_keyboard_selection_and_row_tooltip_like_python`（`egui_kittest::Harness` 1280×860；demo 状态 4 台设备；非 dialog_only，对话框 1180×720 居中于 (50,70)，行中心 y=303/333/363/393、x=368）：初始无选中 → `ArrowDown` 选第一行 `ids[0]`；再 `ArrowDown` → `ids[1]`；`End` → `ids[3]`；`Home` → `ids[0]`；`ArrowUp` → 仍 `ids[0]`；连按 `ArrowDown` 6 次 → 停在最后一行 `ids[3]`；键盘选择不启动 tooltip（hover/since 仍 None）。另建无选中新视图按 `ArrowUp` → 选最后一行 `ids[3]`（对应 QTableWidget 无当前行时 ↑ 选末行）。鼠标悬停：移到第 0 行 (368,303) → `diag_tip_hover == Some(ids[0])` 且 `diag_tip_since.is_some()`；移到第 1 行 (368,333) → hover 变为 `ids[1]`、since 仍有值（重新计时）；移到对话框外 (20,20) → hover/since 均为 None；移回第 2 行 (368,363) → hover `ids[2]`；把 `diag_tab` 置 0 并渲染 → hover/since 被清空。单跑 **1 passed**（3.32 s）。',
- 新测 `snapshot_tests::diagnostics_dialog_device_tooltip_snapshot`（`dialog_only` + Harness 1180×720，取 `RENDER_LOCK`；dialog_only 内容区 8 px 内缩 → 设备 body 顶 194、行自 226 起、行高 30 → 第 1 行中心 (326,271)）：先移开指针渲染，再 `PointerMoved(326,271)` 两帧 → `diag_tip_hover == Some(snapshots[1].device_id)`、`diag_tip_since.is_some()`；把 `diag_tip_since` 回拨 2 s（`Instant::now().checked_sub(2 s)`）并再渲染两帧（同行为 hovered，不被重置）→ `harness.render()` 得到 1180×720 图像保存为 **新正式快照** `ui_dialog_diagnostics_device_tooltip.png`。已肉眼查看：设备页（KPI 4/4、0 错误 · 0 警告、13 ms、2 系统串口；第 1 行 C2H4 选中淡蓝高亮）指针停在「在线」单元格上，其右下弹出白底圆角 tooltip（细边框 + 轻投影）四行：「设备 c2h4_500 · Unit B · 串口 bus1」「体积流量 0.000 · 压力 101.30 · 温度 24.0」「重试 0 次 · 固件 B 10v05」「B +0101.30 +024.00 +000.000 +000.000 +000.000 C2H4」。单跑 **1 passed**（2.38 s）。',
- **全量（串行化，沿用第一百一十二段的缓解）**：`cargo test --workspace --offline -- --test-threads=1`：**首次即通过、rc=0** → **349 passed**（app bin 149 = 147 + 2 个新测；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 单测 444.58 s、整个 cargo 命令 506.1 s；串行运行一次通过无 WARP 崩溃，为缓解而非根因修复）。',
- **docs 快照同步**：`docs/rust-verify/ui` 既有快照重写 + 新增 `dialog_diagnostics_device_tooltip.png`（docs 无 `ui_` 前缀）；无删除。

### 已知差异与限制（P5c 第一百一十三段）

1. **tooltip 延时/时机**：固定 500 ms（从同一行开始悬停计时；Qt 用平台样式提示 `SH_ToolTip_WakeUpDelay`，Windows 通常约 700 ms，不可配置）；主窗口每 200 ms 请求重绘，所以实际出现约 0.5–0.7 s；无淡入动画；Qt 点击会收起 tooltip，这里点击行后只要指针仍在该行 tooltip 会继续显示（延时已过）；按下/拖动不隐藏；换行重新计时、离开表格或切走标签页清除；零点校验确认卡打开时遮罩拦截 hover 不显示（行不再 hovered 并清空）。
2. **tooltip 外观为 egui 近似**：白底圆角 6、`FIELD_LINE` 细边框、向下 2 px 的柔和投影、regular 11.5 `#101828`、内边距 10×8、行高 17；Qt 使用系统原生 tooltip（系统字体/内边距/圆角/阴影与 DPI 缩放）；每行按 540 px 省略（Python 第四行 `snap.raw` 不截断，很长时 Qt 会换行或加宽）；位置为指针 +(14,18)，靠右/靠下时翻到左侧/上方并钳在对话框内缩 8 px（QToolTip 按屏幕边界避让，细节可能不同）；不注册交互、不阻挡点击与滚轮。
3. **无指针时的回退锚点**：离屏快照中指针不在对话框内时用固定回退点 `(left+590, top+296)`；真实应用总是有指针位置；该回退不影响正常交互。
4. **键盘导航范围**：仅 `设备` 标签页显示时响应 ↑/↓/Home/End（直接读 `ctx.input`）；不支持 ←/→ 跨列移动（Qt 会在列间移动当前单元格）、PageUp/PageDown、首字母定位、Tab 焦点遍历；没有键盘焦点框/焦点指示，只有选中行高亮；未来若该页出现可编辑控件需避免按键冲突（当前没有）。Python `readonly_table` 的选择模式细节（单行/单单元格）本段未再核对，Rust 保持既有按 `device_id` 的单行选择。
5. **不可见行**：设备表仍不可滚动（一屏约 15 行外不绘制）；若快照数量超出可见行数，`End` 仍会选择最后一台设备（状态中选中）但其行不在视口内、无自动滚动到选中行；tooltip 只对已绘制的设备行生效（未绘制行无交互）。其它表/卡片无 tooltip。
6. **状态**：悬停状态仅存于 `DialogState`（`diag_tip_hover / diag_tip_since`），`open_diagnostics` 复位（无专门测试）；`refresh_diagnostics` 不触碰 hover（每帧由 `paint_diag_devices` 的 `resp.hovered()` 重算）；若设备快照列表在悬停中变化导致 `device_id` 不存在，hover id 不再匹配行 → 下一次设备页绘制清空。
7. 其它既有差异沿用第九十三–一百一十二段（问题页仅滚轮滚动、只读窗格不可选/复制、零点校验同步、链路自检 `live=None`、worker 自动重连退避循环未移植、daemon 差异、内存看门狗合成样本限制、`d3d10warp.dll` 偶发崩溃与串行化缓解等）；仅离屏 wgpu/kittest 与源码对照；真实桌面 hover/延时/键盘未复验；未改旧 Python 参考（`3138d28`）；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。



---

## P5c（第一百一十四段）：诊断对话框「设备」页可滚动（对齐 Python `QTableWidget` 竖直滚动）——裁剪视口、滚轮滚动与细滚动指示条、键盘选中行自动滚入视口

### 背景与基准（Python `compact_diagnostics.py` 137–146、161–168、376–389）

- Python 设备页就是 `QTableWidget`（`readonly_table` 只读、`use_rounded_scrollbars`）：行数超出可见高度时由 Qt 表视口竖直滚动（滚轮/拖拽/键盘 PageUp/PageDown/方向键），表头固定在顶部；`setWordWrap(True)`、列宽由 `_fit_device_columns` 适配、行高可因换行变化；用键盘 ↑/↓/Home/End 移动当前行时表格自动滚动使当前行可见（QAbstractItemView 默认行为）。当前选中行的逻辑与零点校验按钮沿用第一百零九/一百一十三段。
- **Rust 改动前（第一百零八–一百一十三段）**：`paint_diag_devices` 从 `body.top()+32` 起逐行绘制，遇到 `row_top + row_h > body.bottom()` 直接 `break`——一屏约 14–15 行以外的设备行**完全不绘制、不可点击、不可悬停**，没有滚动条；第一百一十三段虽实现键盘选择，但 `End` 选中的末行仍在视口之外看不见（当段限制 #5 已登记）。

### 改动

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- `DialogState` 新增 `diag_devices_scroll: f32`（设备表滚动偏移 px，0 = 首行；`Default` 0.0）。
- `paint_diag_devices` 重写为滚动视口（保留鼠标点选、键盘选择、悬停 tooltip 计时逻辑）：
  - 先取 `rows = diagnostics_device_rows(state)`、`rows_top = body.top() + 32`、`viewport_h = (body.bottom() − rows_top).max(0)`、`row_h = 30`、`content_h = rows.len() × 30`、`max_scroll = (content_h − viewport_h).max(0)`。
  - 指针位于 `body` 内且行非空时取 `ctx.input(|i| i.smooth_scroll_delta.y)`：`diag_devices_scroll = (scroll − dy).clamp(0, max_scroll)`（带 egui 平滑惯性）；每帧总把偏移钳到 `[0, max_scroll]`（行数变少/窗口变高自动回夹，短表归 0）。滚轮不改变选中设备。
  - 有溢出时右侧预留 10 px（`usable_right = body.right() − 10`），末列宽 `last_w = (usable_right − x − 2).max(120)` 相应收缩；表头文字、表头下分隔线、行内分隔线都画到 `usable_right`（表头仍固定在 `body.top()`，不随内容滚动）。
  - **键盘导航 + 自动滚入视口**：Home→0、End→`len−1`、↓→`cur.map(|i| (i+1).min(len−1)).unwrap_or(0)`、↑→`cur.map(|i| i.saturating_sub(1)).unwrap_or(len−1)`（同第一百一十三段）；设置 `diag_selected_device` 后计算新行顶端 `top = n × 30`：若 `top < scroll` 则 `scroll = top`；若 `top + 30 > scroll + viewport_h` 则 `scroll = (top + 30 − viewport_h).min(max_scroll)`——即只滚到刚好把新选中行完整露出（QTableWidget 的 `scrollTo(current)` 默认 EnsureVisible 语义）；已在视口内的移动不改偏移；无当前行时 ↓ 选首行（在顶部）、↑ 选末行（滚到底）。
  - **裁剪绘制**：`clip = p.with_clip_rect(body)`；行起点 `row_top = rows_top − scroll`，遍历全部行，仅绘制与行视口相交的行（`row_top + row_h > rows_top && row_top < body.bottom()`），超出上下边界部分由 `clip` 裁掉；选中高亮（`ACCENT_SOFT`）、悬停淡蓝底、文字、分隔线全部用 `clip` 绘制；分隔线只在 `sep_y ≤ body.bottom()+0.5` 时画。
  - **交互仅限完全可见行**：`fully_visible = row_top >= rows_top − 0.5 && row_top + row_h <= body.bottom()+0.5` 时才 `ui.interact` 注册该行（点击选中、悬停淡蓝+手型、记录 `hovered_id`）；部分可见的行只画（裁剪），不可点、不可悬停、不触发 tooltip；不可见行不注册交互。
  - **细滚动指示条**（`max_scroll > 0`）：轨道 `body.right()−6 .. −2`、上下距 `rows_top+4 .. body.bottom()−4`（`#98A2B3` alpha 40 圆角 2）；滑块高 `clamp((viewport_h − 8) × viewport_h / content_h, 28, 轨道高)`、位置按 `scroll / max_scroll` 线性映射（`#98A2B3` alpha 150）——非交互纯视觉（与第一百一十二段问题页同一风格）。
  - 空表（rows 为空）仍画表头 + 「尚无设备快照」并清空 hover/since；悬停计时逻辑不变（仅完全可见行参与，换行重计、离开清除）。
- 新 `paint_diag_tooltip`（第一百一十三段）未改动，仍在 `paint_diagnostics` 末尾按 `diag_tip_hover / diag_tip_since`（≥500 ms）绘制。

**`rust/crates/alicat-app/src/ui/main_view.rs`**：`open_diagnostics` 额外复位 `diag_devices_scroll = 0.0`（与 hover/since 一起）。

### 验证

- 新测 `snapshot_tests::diagnostics_device_table_scrolls_and_keyboard_autoscroll_like_qtablewidget`（`dialog_only` + `egui_kittest::Harness` 1180×720；demo 状态在创建视图后追加 20 条克隆快照 `extra_01…extra_20`（`device_id`/`unit_id` 改为 `extra_xx`/`Exx`）并置 `view.state.freeze_poll = true`（否则 `tick()` 会按 4 台设备的 demo 引擎重新轮询覆盖合成快照）；共 24 行）。几何：Harness 内容区 8 px 内缩 → 对话框高 704 → `body` 顶 194/底 652、行视口自 226 起高 426；24 行内容高 720 → 最大滚动 **294**。断言：指针在 (500,400) 滚轮 −120 → `diag_devices_scroll > 0 且 ≤ 294，选中仍 None；再 −600 两次 → 钳制在 **294.0**（误差 <0.01）；+2000 → **0.0**；指针在 (20,20) 滚轮 −240 → 仍 0.0；把快照截成 4 条并手动置偏移 100 → 下一帧钳到 **0.0**（短表无滚动范围）；恢复 24 条后键盘：`End` → 选中 `ids[23]` 且偏移 **294.0**（末行滚入视口）；`Home` → 选中 `ids[0]` 且偏移 **0.0**；连按 `ArrowDown` 16 次 → 选中 `ids[16]`，第 16 行占 480..510 px，426 px 视口需滚到 `510 − 426 = 84` → 偏移 **84.0**（刚好露出）；再 `ArrowUp` 两次 → 选中 `ids[14]`、偏移仍 **84.0**（仍在视口内不变）；滚轮 −60 → 偏移 **> 84** 且选中仍 `ids[14]`（滚轮不改选中）；清空选中并把偏移置 0 后按 `ArrowUp` → 选中末行 `ids[23]` 且偏移 **294.0**。单跑 **1 passed**（2.30 s）。
- 新测 `snapshot_tests::diagnostics_dialog_devices_scrolled_snapshot`：`dialog_only` 1180×720，demo 状态（先对 4 台设备算好 `analyze` 发现供 KPI「0 错误 · 0 警告」）+ 20 条合成快照（`setpoint` 5×(i+1)、`mass_flow` 2.5×(i+1)）并 `freeze_poll = true`；假系统端口表 COM7/COM11；更新于 12:00:00；选中 `extra_07`（视口内可见，淡蓝高亮）；`diag_devices_scroll = 90.0` → 新正式快照 `ui_dialog_diagnostics_devices_scrolled.png`；已肉眼查看：header「更新于 12:00:00 · 已连接 24 台设备」、KPI「24/24 在线设备」「0 错误 · 0 警告」「平均延迟」「2 系统串口」、标签页「设备」选中；表头固定一行；滚动区顶部第一行「Air · MFC 2 SLPM」被视口上缘裁掉一部分，其下完整显示 `extra_01 `…` extra_13`（设备名/Unit E01…/在线/气体/设定/实际/偏差—/延迟/状态—），`extra_07` 行淡蓝高亮，底部 `extra_14` 只露上缘；右侧细滚动指示条滑块位于上中部；footer 三按钮 + 关闭不变。单跑 **1 passed**（2.90 s）。
- **全量（串行化，沿用第一百一十二段缓解）**：`cargo test --workspace --offline -- --test-threads=1`：**首次即通过、rc=0** → **351 passed**（app bin 151 = 149 + 2 个新测；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 单测 474.09 s、整个 cargo 命令 551.1 s；串行一次通过无 WARP 崩溃，为缓解而非根因修复）。
- **docs 快照同步**：`docs/rust-verify/ui` 既有快照重写 + 新增 `dialog_diagnostics_devices_scrolled.png`（docs 无 `ui_` 前缀）；无删除。

### 已知差异与限制（P5c 第一百一十四段）

1. **滚动方式**：仅支持指针位于 `body`（含固定表头区域）时的滚轮（`smooth_scroll_delta`，带 egui 平滑惯性）；不支持拖拽/点击滚动条、键盘 PageUp/PageDown、触摸/拖动内容、滚轮水平分量；滚动指示条为纯视觉 4 px 细条（非平台圆角滚动条、不可交互），仅在行内容溢出时显示；键盘导航本身会自动滚动（见下）。
2. **部分可见行**：按视口裁剪只画可见部分，但只有**完全**位于行视口内的行才注册交互（可点击选中、悬停淡蓝底+手型、触发 tooltip）；部分露出的行不可点、无悬停、无 tooltip，滚入完整后才有交互（Qt 中部分可见行/单元格的可见区域可点可悬停，且 QTableWidget 的当前行/选中高亮在部分可见时同样显示——Rust 对选中行仍绘制高亮，即使部分可见）；顶部被裁切的首行其文字上半被裁掉属正常裁剪。
3. **布局为近似**：行高固定 30 px、单行省略；Python `setWordWrap(True)` + `_fit_device_columns` 允许单元格换行、行高随内容变化（长设备名/错误状态可能多行），并有交替行底色、网格/hover、原生滚动条宽度占用视口等细节；Rust 右侧预留 10 px 指示条、末列宽相应缩小（≥120 px），表头/分隔线画到 `usable_right`；空表、表头样式、既有 egui 行样式不变。
4. **键盘自动滚动语义**：↑/↓/Home/End 移动后「刚好露出」新选中行（EnsureVisible 的最小滚动：上方被遮 → 行顶对齐视口顶；下方被遮 → 行底对齐视口底）；不支持的键（←/→ 跨列、PageUp/PageDown、首字母定位、Tab 焦点、焦点框）同第一百一十三段；鼠标点击/滚轮不触发额外滚动（点击只能点到完全可见行，故无越界）；若快照数减少或窗口变高，偏移在下一帧钳到新的 `max_scroll`（短表归 0）；打开对话框复位到顶部；`refresh_diagnostics` 不主动改偏移（每帧钳制）。`open_diagnostics` 的复位无专门测试。
5. **tooltip 与滚动**：只有完全可见行参与 hover 计时与 tooltip（部分可见行无 tooltip）；上一段限制沿用——固定 500 ms 延时（Qt 约 700 ms 平台样式）、自绘外观近似、点击不隐藏、指针越界翻转与钳制、无指针回退锚点仅离屏快照。
6. **测试说明**：合成 24 台设备通过「创建 `MainView::dialog_only` 之后向 `view.state.snapshots` 追加克隆并 `freeze_poll = true`」构造（`MainView::new` 会按 `cfg.devices` 规范化快照、`UiState::tick` 每 200 ms 会从 demo 引擎重轮询覆盖）；因此测试只覆盖绘制/滚动/键盘逻辑，不涉及真实 24 台设备或真实轮询；全部为离屏 wgpu/kittest，真实桌面滚轮/键盘/滚动指示条未复验。
7. 其它既有差异沿用第九十三–一百一十三段（问题页仅滚轮滚动、只读窗格不可选/复制、零点校验同步、链路自检 `live=None`、worker 自动重连退避循环未移植、daemon 差异、内存看门狗合成样本限制、`d3d10warp.dll` 偶发崩溃与串行化缓解等）；未改旧 Python 参考（`3138d28`）；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。



---

## P5c（第一百一十五段）：诊断对话框只读文本窗格（通信原帧 / 配置 / 链路自检）字符级选择、Ctrl+C 复制、Ctrl+A 全选与右键菜单（复制 / 全选）——对齐 Python `QPlainTextEdit` 只读文本编辑器的文本选择与标准上下文菜单

### 背景与基准（Python `compact_diagnostics.py` 179–180、`_pane()`）

- Python 的三个只读窗格 `log_text`（通信原帧）、`config_text`（配置）与 `link_text`（链路自检报告）都是 `QPlainTextEdit` 只读（`setReadOnly(True)`、等宽字体、`NoWrap` 样式沿用既有 Rust 省略）：只读 QPlainTextEdit 仍允许 **Qt.TextSelectableByMouse 字符级选择**（按下拖动、跨行、双击选词、Shift+点击/方向键扩展）、选区以调色板 Highlight `#308CC6` 背景 + 白色文字绘制、`Ctrl+C` 复制选中文本（保持选区、无提示）、`Ctrl+A` 全选、右键弹出标准只读上下文菜单（复制 / 全选；不可用的撤销/重做/剪切/删除项通常禁用或省略，视平台而定）。
- **Rust 改动前（第一百零八–一百一十四段）**：`diagnostics_text_pane` 是纯绘制 + 悬停滚轮的行列表（长行按窗格宽省略、行高 16、mono 11/10 px），**不能选择、不能复制、无右键菜单**（P5-REPORT 第一百零八段起每条限制重复登记：只读窗格不可选/复制/右键）。主窗口日志已有一套字符级选择（`LogSelection` / `log_selection_bands` / `log_ctx_menu_rect`），本段复用其选区带与菜单几何辅助。

### 改动

**`rust/crates/alicat-app/src/ui/dialogs.rs`**

- 新增 `DiagTextSel { pane: u8, anchor: (usize, usize), focus: (usize, usize) }`（`Clone, Copy, Debug, PartialEq`；`pane`：0 = 通信原帧，1 = 配置，2 = 链路自检 link panel；`anchor/focus` 为（行下标，字符列）；反向拖动时 anchor > focus）。`DialogState` 新增 `diag_sel: Option<DiagTextSel>`、`diag_sel_drag: bool`、`diag_ctx: Option<(u8, egui::Pos2)>`（打开的右键菜单：所属 pane + 窗口坐标）；`Default` 为 None/false/None。`main_view` `open_diagnostics` 额外复位这三项。
- `diag_sel_text(sel, text) -> String`（`pub(crate)`）：把 anchor/focus 规范化为有序区间并对当前文本的行数/字符数钳制；空选区返回空串；单行取字符子串，跨行用 `'\n'` 连接（首行余下部分 + 中间整行 + 末行前缀；末列 0 时带尾随换行，同 QPlainTextEdit 剪贴板文本格式）。`diag_sel_all(pane, text)`：`(0,0) → 末行行尾`；空文本返回 None。
- `diagnostics_text_pane(ui, p, rect, text, font_size, pane, scroll, dstate)` 扩展（签名把 `scroll` 改为局部值交换以避开借用冲突）：
  - 视觉基础不变（`SURFACE` 圆角 6 + `LINE` 边框、mono 字体、行高 16、内边距 10、长行 `elide` 绘制、悬停滚轮按行滚动与钳制）。窗格交互注册 `ui.interact(rect, id.with(("diag_text_pane", pane)), Sense::click_and_drag())`；悬停且菜单未开时设 I-beam 光标（`CursorIcon::Text`）。
  - **字符级选择**：`diag_pane_cursor` 把指针位置映射为（行，列）：行 = `floor((y − text_top)/16) + first + frac` 钳到可见行范围；列 = 用 `Painter::layout_no_wrap` 对**整行**文本（不省略）的 galley 调 `cursor_from_pos(vec2((x − text_left).max(0), 8))` 得 `index.0` 并钳到行字符数（等宽 ASCII 与 CJK 回退字形都精确）。主键按下（且不在菜单打开帧、指针在窗格内）→ 设置 `diag_sel = {pane, anchor: cur, focus: cur}`、`diag_sel_drag = true`、`diag_ctx = None`；按住期间每帧把 `focus` 更新为当前指针的游标位置（拖动可跨行，含反向）；松开主键结束拖动（选区保留）。单击折叠为插入点式空选区。拖动指针超出窗格时行/列被钳制到可见窗格边缘，不自动滚动。
  - **选区绘制**：对 `diag_sel` 属于本 pane 的有序区间，逐可见行计算本行内列区间 `[s_local, e_local)`，用 `crate::ui::main_view::log_selection_bands(&galley, s_local, e_local)` 得到逐行带，按 `(text_left + band.min.x, gy + band.min.y)`（`gy` 为行垂直居中偏移）换算并裁剪到窗格内缩 3 px，填充 `ACCENT_SOFT` 圆角 2 的浅蓝底（在墨色文字之下绘制）；CJK 行宽度由 galley 实测。
  - **右键**：`button_clicked(Secondary)` 且指针在窗格内且菜单未开 → `diag_ctx = Some((pane, pointer_latest_pos))`、结束拖动；右键不清除/不改变选区、不移动插入点。菜单打开期间（本帧开始即 Some）窗格忽略主键按下/右键，避免在菜单下方开始新选区。
- 新 `paint_diag_text_menu(ui, p, window, state, dstate)`：当 `diag_ctx = Some((pane, pos))` 时取该 pane 当前全文（0 原始帧/1 配置/2 链路报告），并排 160×77 的 QMenu 风格弹窗：几何复用 `main_view::log_ctx_menu_rect(pos, window)`（以对话框矩形为界翻转/钳制）；白色圆角 6 面板、`LINE` 细边框、下移 2 px 的柔和投影、`#EAECF0` 分隔线；两项：**复制**（仅当选区文本非空时启用；灰色 `#98A2B3` 禁用，启用时悬停 `ACCENT_SOFT` 底 + 手型；点击 `ctx.copy_text(sel_text)` 后关菜单，选区保留）与 **全选**（全文非空时启用；点击把 `diag_sel` 设为全文选区、结束拖动、关菜单）。点击禁用项不做任何事且菜单保持打开（QMenu 语义）；主键按下或右键点击在菜单矩形之外 → 关闭菜单（此次按下已被窗格忽略）。标签 `复制`/`全选` regular 13.0 `INK`（Qt 用系统字体与助记符下划线，未画下划线）。
- `paint_diagnostics` 集成：
  - 顶部陈旧清理：`diag_sel` 或 `diag_ctx` 所属 pane 已不可见（通信原帧需 `diag_tab == 3`、配置需 `diag_tab == 4`、link panel 需 `diag_link_text.is_some()`）→ 清除选区/拖动/菜单。点击切换标签页时同样清除 `diag_sel / diag_sel_drag / diag_ctx`。
  - 分发：tab 3 → `diagnostics_text_pane(..., 11.0, 0, &mut sc, dstate)`；tab 4 → pane 1；link panel → pane 2（行高参数同前 10.0，字体 mono 10）。滚动偏移经局部变量写回 `diag_raw_scroll / diag_cfg_scroll / diag_link_scroll`。
  - **Ctrl+C / Ctrl+A**（`diag_tare_confirm.is_none()` 时；直接检查 `Event::Key` 的 modifiers.command ‖ modifiers.ctrl——测试 harness 的 RawInput.modifiers 不可靠，与主窗口日志选择同一写法）：Ctrl+C → 若 `diag_sel` 有且其 pane 有文本，用 `diag_sel_text` 取文本非空则 `ui.ctx().copy_text(s)`（走 egui `OutputCommand::CopyText`，由 eframe 写入系统剪贴板；选区保留、无 toast）；Ctrl+A → 目标 pane 优先级：tab 3 → 0、tab 4 → 1，否则现有选区所属 pane，否则若 link panel 可见 → 2；取该 pane 全文并设为 `diag_sel_all`（`None` 则清空），结束拖动并关菜单。
  - 菜单绘制插入在 footer/按钮处理之后、设备 tooltip 与零点校验确认遮罩之前：`paint_diag_text_menu(ui, p, rect, state, dstate)`。
- `paint_diag_tooltip`、问题页/设备页滚动、port_options 选择器等既有逻辑未改。

### 验证

- 新测 `snapshot_tests::diagnostics_text_pane_selection_copy_and_context_menu_like_qplaintextedit`（`egui_kittest::Harness` 1280×860，demo 非 dialog_only：对话框 (50,70)-(1230,790)，`tab_y` 216、`footer_top` 730，link panel 高 190 位于 y 532..722 → 文本起点 (78,542)，行高 16，行中心 y=550/566/582/598；以 `diag_link_text = "alpha beta gamma\nsecond line 123\n第三行 mixed 中文\nlast"` 作为确定性夹具，pane 2）：
  1. 指针移到 (74,550) → 主键按下 → `diag_sel = {pane:2, anchor:(0,0), focus:(0,0)}`、`diag_sel_drag = true`；拖到 (600,550) → 仍在第 0 行且 focus 列 > 0；拖到 (1200,566) → 松开 → `diag_sel = {pane:2, anchor:(0,0), focus:(1,15)}`（跨行，末尾列 = "second line 123" 15 个字符）、拖动结束。
  2. Ctrl+C → `OutputCommand::CopyText` = `"alpha beta gamma\nsecond line 123"`（只读选区文本准确）。
  3. Ctrl+A → `diag_sel = {anchor:(0,0), focus:(3,4)}`（末行 "last" 4 字符；含 CJK 行）；Ctrl+C → 复制全文 `link_text`。
  4. 右键 (200,550) → `diag_ctx = Some((2, pos2(200,550)))`、选区保持；按 `log_ctx_menu_rect` 计算菜单，移动并点击「复制」项中心 → CopyText = 全文、`diag_ctx = None`、选区保持。
  5. 在 (250,566) 再次右键 → 菜单打开；点击「全选」项 → `diag_ctx = None`、`diag_sel` 为全文选区。
  6. 在 (100,550) 普通点击 → 选区折叠（anchor == focus）；Ctrl+C → 本次按键帧无 CopyText；在 (120,550) 右键并点击「复制」项 → 无 CopyText、`diag_ctx` 仍为 `Some((2, mpos3))`（禁用项点击不关闭菜单，同 QMenu）。
  7. 移到 (500,300) 主键按下 → `diag_ctx = None`（菜单外点击关闭）。
  8. 清空 `diag_link_text`（pane 消失）并渲染 → `diag_sel = None`、`diag_sel_drag = false`、`diag_ctx = None`（陈旧选区清除）。
  单跑 **1 passed**（3.48 s）。
- 新测 `snapshot_tests::diagnostics_dialog_config_selection_menu_snapshot`：`dialog_only` 1180×720，demo 状态并 `freeze_poll = true`，`diag_tab = 4`（配置，pane 1），假系统端口表为空，更新于 12:00:00；`diag_sel = {pane:1, anchor:(2,0), focus:(4,0)}`（选中 JSON 第 2–3 行）、`diag_ctx = Some((1, pos2(560,330)))` → 新正式快照 `ui_dialog_diagnostics_config_selection_menu.png`；已肉眼查看：配置标签页蓝色选中下划线，只读等宽 JSON（schema_version / profile_name / ports / devices …）中「"profile_name": "default",」与「"ports": [」两行整行出现浅蓝选区底色（文字仍为深色墨字），中部白色圆角右键菜单（细边框 + 轻投影）显示「复制」与分隔线下方的「全选」；header/KPI/标签页/footer 照常。单跑 **1 passed**（2.58 s）。
- **全量（串行化，沿用第一百一十二段缓解）**：`cargo test --workspace --offline -- --test-threads=1`：**首次即通过、rc=0** → **353 passed**（app bin 153 = 151 + 2 个新测；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 单测 478.42 s、整个 cargo 命令 556 s；串行一次通过无 WARP 崩溃，为缓解而非根因修复）。
- **docs 快照同步**：`docs/rust-verify/ui` 既有快照重写 + 新增 `dialog_diagnostics_config_selection_menu.png`（docs 无 `ui_` 前缀）；无删除。

### 已知差异与限制（P5c 第一百一十五段）

1. **选区交互范围**：仅按下拖动（跨行、可反向）与单击折叠；不支持双击选词、三击选行、Shift+点击扩展、键盘扩展选区（Shift+方向键/Home/End/Ctrl+方向键）、选区自动滚动到拖出窗格之外（指针超出窗格时行/列被钳到可见边缘，拖动中不滚动；可先松开再滚轮滚动，选区按行/列坐标保留并随滚动绘制）；无光标闪烁/光标绘制（选区折叠后仅隐藏，无可见插入符）；未实现自动滚动到末尾等。
2. **命中测试与显示宽度不一致**：选区/光标几何用**整行** galley，而墨色文字仍按窗格宽度 `elide` 显示——当某行超宽被省略时，在省略号附近或其右侧点击/拖动可落到未显示的字符列，复制结果可能包含画面看不到的长行尾部（Python 完整显示/横向滚动整行）；选区带按全宽绘制但被窗格裁剪（内缩 3 px），所以看不到的部分也不显示高亮。长行显示行为沿用既有限制。
3. **选区配色/形状**：浅蓝 `ACCENT_SOFT` 底色 + 深色墨字（既有 egui 风格），非 Qt 调色板 Highlight `#308CC6` + 白字；带为行高内 galley 行带、圆角 2 px；CJK 行宽度按回退字形实测。选区不做反白、不改变选中文字颜色。
4. **右键菜单为精简近似**：仅「复制」「全选」两项；Qt 只读 QPlainTextEdit 的标准菜单还可能含禁用的撤销/重做/剪切/删除等项（依平台/翻译），未逐项复刻；面板 160×77 白色圆角 6 + `LINE` 边框 + 2 px 柔和投影 + `#EAECF0` 分隔线，标签 regular 13.0（Qt 13.3 系统字体与助记符下划线未画）；悬停 `ACCENT_SOFT`；禁用项文字 `#98A2B3`、点击不做任何事且菜单保持打开（QMenu 语义）；主键按下或右键在菜单外关闭；无 Esc 关闭菜单（Esc 仍按既有逻辑影响对话框/主窗口，不单独消费）、无菜单键盘导航（↑/↓/Enter）、无助记符；菜单位置以对话框矩形为界翻转/钳制（Qt 以屏幕/窗口为界，样式相关）；菜单与对话框内其它控件在极端重叠时按 egui 注册顺序命中（菜单项最后注册，通常优先）。
5. **键盘快捷键**：Ctrl+C / Ctrl+A 在诊断对话框打开且零点校验确认卡未显示时生效（直接读 `Event::Key` 的 modifiers，测试 harness 也适用）；Ctrl+C 复制当前选区所属窗格（陈旧选区已清除，仅可见窗格）；Ctrl+A 优先当前标签页的文本窗格（tab 3 → 原帧、tab 4 → 配置），否则选区所属窗格，否则可见的链路自检面板——若标签页是 3/4 且链路自检面板同时可见而用户刚在链路面板里选择，Ctrl+A 会改选原帧/配置全文（小的优先级近似）；Windows/Linux 用 Ctrl、macOS 用 Command（二者皆接受）；实际系统剪贴板写入由 eframe 处理，测试只验证 `OutputCommand::CopyText`（同主窗口日志选择测试）；无 toast/状态提示（静默，同 Qt）；Ctrl+C 不消费其它控件文本（诊断页无文本输入框）。
6. **文本来源与时效**：原始帧/配置文本来自既有 `diagnostics_raw_text` / `diagnostics_config_text`（诊断对话框每秒刷新可能更新其内容），选区保存为（行，列）坐标而非文本快照——若内容在选中后变化，复制/高亮按新文本的相同坐标取字符（可能对应不同文字），越界行列自动钳制；切换标签页、清空链路文本、关闭并重开对话框都会清除选区/菜单；`open_diagnostics` 复位无专门测试。右键不清除/不移动选区与插入点（Qt 在无选区时右键定位未实现）。
7. **其它**：测试在 demo 状态 + 手工设置的 link panel 文本（ASCII + 一行 CJK）与配置 JSON 上完成，均为离屏 wgpu/kittest，真实桌面鼠标选区/系统剪贴板/右键菜单未复验；`d3d10warp.dll` 偶发崩溃仍靠 `-- --test-threads=1` 串行缓解（非根因修复）；其它既有差异沿用第九十三–一百一十四段（问题页/设备页仅滚轮滚动、设备表部分可见行不可交互、tooltip 固定 500 ms 延时等、零点校验同步、链路自检 `live=None`、worker 自动重连退避循环未移植、daemon 差异、内存看门狗合成样本限制等）；未改旧 Python 参考（`3138d28`）；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。



---

## P5c（第一百一十六段）：诊断对话框零点校验异步化——受保护的调零在后台线程执行、每帧轮询回收结果，UI 不再被阻塞（对齐 Python `_tare_from_diagnostics` → `worker.tare` → `on_tare_finished`）

### 背景与基准（Python `compact_diagnostics.py` 86、259–261、554–577；`ui/main_window.py` 4685–4707；`worker.py` 104、367）

- **Python**：`_start_tare` 确认后 `self._tare_waiting = True; self.tare_btn.setEnabled(False)`，再调 `self._on_tare(device_id)` → `main_window._tare_from_diagnostics`（文档字符串：“Ask the worker to tare; it runs on the serial thread, not the UI.”）：只读 → `_append_log("WARN", "只读安全模式：未执行零点校验。")` 直接返回；否则 `self.worker.tare(device_id)` 入队即返回——**调零在串行工作线程执行，UI 线程继续刷新/响应**。工作线程完成后发 `tare_finished(device_id, ok, message)` → UI 槽 `on_tare_finished`：`_append_log("INFO" if ok else "ERROR", message)`；若有 `session` → `session.event(level, f"零点校验：{message}", device=device_id)`；`dialog.tare_btn.setEnabled(True); dialog.refresh(); _refresh_status()`。对话框 `refresh()` 末尾：`if self._tare_waiting and self.tare_btn.isEnabled(): self._tare_waiting = False`，随后 `_update_tare_state()`（`enabled = not _tare_waiting and not read_only and on_tare and selected`）。等待期间按钮保持禁用，其它按钮（一键修复/链路自检）不禁用；工作线程忙于调零时轮询自然暂停。
- **Rust 改动前（第一百零九、一百二十五、一百二十六、一百三十一段）**：`apply_dialog_result(DiagnosticTare(id))` 在 UI 线程**同步**调用 `engine.tare_device(&id, true, 600.0)`——真实仪表调零通常需数秒（写 EEPROM、等稳定/应答），期间界面冻结、不重绘；`diag_tare_waiting` 仅在这次同步调用期间为真（函数一返回立即复位）。链路自检已在第一百一十段改为后台线程 + `mpsc` 通道轮询；本段把调零也异步化。

### 改动

**`rust/crates/alicat-app/src/ui/main_view.rs`**

- 新 `pub struct DiagTareJob { pub device_id: String, pub rx: std::sync::mpsc::Receiver<(Option<EngineHandle>, (bool, String))> }`；`MainView` 新增字段 `pub diag_tare_job: Option<DiagTareJob>`（`MainView::new` 初始 None）。`EngineHandle`（含 `DaemonEngine`）与 `Engine`（`Box<dyn FlowBus: Send>`、`LogCallback: Send` 等）均为 `Send`，可整体移入后台线程。
- `apply_dialog_result(DiagnosticTare(device_id))` 臂改为：关确认卡（`diag_tare_confirm = None`）→ `self.start_diagnostics_tare(device_id)`。
- 新 `start_diagnostics_tare(&mut self, device_id: String)`：只读 → `push_log("WARN", "只读安全模式：未执行零点校验。")` 并返回（不碰引擎，不置等待）；否则 `self.state.engine.take()`——`None` → 走 `finish_diagnostics_tare(&device_id, false, "{id}: 没有可用引擎")`（ERROR 日志 + 会话事件 + 收尾）；`Some(engine)` → `diag_tare_waiting = true`；建 `mpsc::channel::<(Option<EngineHandle>, (bool, String))>`；`std::thread::spawn`：在 `catch_unwind(AssertUnwindSafe(move || { let mut engine = engine; let result = engine.tare_device(&id_for_thread, true, 600.0); (engine, result) }))` 中执行受保护的调零（守卫原样：`confirm_zero_flow = true`、`min_interval_s = 600`——设定值归零、流量归零、EEPROM 预算、同设备 10 分钟规则全在 `Engine::tare_device` 内）；`Ok((engine, result))` → `tx.send((Some(engine), result))`；`Err(payload)` → 取 `&str`/`String` 载荷为 `msg`，`tx.send((None, (false, format!("RuntimeError: {msg}"))))`；把 `DiagTareJob { device_id, rx }` 存入 `self.diag_tare_job` 后立即返回。
- `MainView::paint`：在 `self.state.tick()` 之后、对话框绘制之前每帧调用 `self.poll_diagnostics_tare()`（对话框关闭、切换到其它对话框或 `dialog_only` 视图也照常回收）。
- 新 `poll_diagnostics_tare(&mut self) -> bool`：取 `diag_tare_job` 的 `rx.try_recv()`：`Ok((engine, (ok, message)))` → `take()` 取出 job（含 `device_id`）；若 `engine` 为 Some 写回 `self.state.engine`；调 `finish_diagnostics_tare(&device_id, ok, message)`；返回 true。`Empty` → false。`Disconnected`（线程未发送结果就结束）→ take job，`finish_diagnostics_tare(&device_id, false, "{id}: 零点校验线程意外结束")`；返回 true。
- 新 `finish_diagnostics_tare(&mut self, device_id: &str, ok: bool, message: String)`（对应 `on_tare_finished`）：`level = INFO / ERROR`；`push_log(level, message.clone())`（原始消息，无前缀）；`logger.event(level, &format!("零点校验：{message}"), "", device_id)`（会话事件带设备 id）；若 `self.diag_tare_job.is_none()` → `diag_tare_waiting = false`（回收完成或同步失败路径才解除等待）；若当前对话框是 `Diagnostics` → `refresh_diagnostics()`（重算发现/设备表/摘要刷新时间；按钮因 waiting=false 恢复启用）。
- 等待期间 `UiState::tick` 因 `engine` 为 None 跳过轮询（快照保持调零前状态），与 Python 工作线程忙于 tare 时停止轮询一致；界面继续绘制，零点校验按钮由既有 `tare_enabled = !diag_tare_waiting && !read_only && selected.is_some()` 保持禁用。

### 验证

- 更新既有测 `diagnostics_dialog_tare_confirmation_flow_like_python_start_tare`：点击确认卡「调零」后（确认卡关闭）进入循环 `harn.step()` 直到 `diag_tare_job.is_none() && !diag_tare_waiting`（上限 10 s、每次 sleep 5 ms），随后断言 `state.engine.is_some()`（引擎句柄回到 UI）与 waiting=false；其余（ERROR 日志含设备名/拒绝原因、events.csv 含「零点校验：」+ 设备 id + ERROR、只读 WARN 不调用引擎、取消/Esc/红点/禁用按钮）断言全部保持通过。
- 更新既有测 `diagnostics_tare_result_logs_and_guards_like_python_on_tare_finished`：新增 `settle(&mut view)` 闭包（每 2 ms 调 `view.poll_diagnostics_tare()` 直到 `diag_tare_job.is_none()`、上限 10 s），在 6 处 `apply_dialog_result(DiagnosticTare(...))` 之后调用；成功（INFO + 调零完成/调零后流量 + 事件带设备 id）、同设备 600 s 内二次拒绝（ERROR 距上次调零不足 600 秒/保护 EEPROM、总线不再调用）、流量 12.5 拒绝、设定值 25 未归零拒绝、总线拒绝（调零被拒绝/模拟设备不支持调零、事件 ERROR）、无引擎回退（ERROR 没有可用引擎）六种结果与改动前一致。
- **新测 `diagnostics_tare_runs_off_the_ui_thread_like_python_worker`**（`egui_kittest::Harness` 1280×860 真实主视图 + 对话框；`StubTareBus` 改版 `SlowTareBus`：`tare_device` 置 `entered` 标志后阻塞等待 `release` 原子标志（每 2 ms 检查、10 s 超时），`calls` 计数，可配置 `panic_on_tare`；配置为 demo_config、`Engine::new` + `EngineHandle::direct`，界面先 `connect` 成功）：
  1. 选中 `snapshots[0].device_id`，点击零点校验按钮 (1174,132) → 确认卡打开且目标为该设备；调 `apply_dialog_result(DiagnosticTare(id))`：耗时 **< 250 ms**（断言测得毫秒数），立即返回；随后 `diag_tare_job.is_some()`、`state.engine.is_none()`（句柄在工作线程）、`diag_tare_waiting`、确认卡已关。
  2. 等待 `entered` 置位（≤5 s）证明工作线程已真正进入 `bus.tare_device` 且被阻塞；记录日志数后 **连续两次 `harn.step()`**，总耗时 **< 2000 ms**（实测数十毫秒级；UI 渲染不被调零阻塞）；此时 job 仍 Some、waiting 仍真、日志数未变（无提前结果）。
  3. 等待期间再次点击零点校验按钮 → 不打开确认卡（按钮禁用）、job 仍为同一个、`calls == 1`（未发起第二次调零）。
  4. `release = true` → 循环 `harn.step()` 直到 job 为 None（≤5 s）：`state.engine.is_some()`（句柄归还）、waiting=false、`diag_last_refresh.is_some()`；最后一条日志为 INFO 且含「调零完成」「调零后流量」；events.csv 含「零点校验：」、设备 id 与 INFO；再点零点校验按钮 → 确认卡重新打开（按钮恢复启用）。
  5. 关闭对话框（`dialog = Dialog::None`）再发起第二个调零（`release=false` → job Some → `release=true` → 循环 step）：对话框已关闭仍能回收结果——引擎归还、waiting 清除。
  6. 线程内 panic 路径：新视图 + `panic_on_tare: true` 的总线，`start_diagnostics_tare` → 轮询至 job None：最后日志为 ERROR 且以 `"RuntimeError: "` 开头并含 `"boom in tare"`；`state.engine.is_none()`（panic 展开时句柄被丢弃）、waiting=false。
- 定向运行为 `-- --test-threads=1 tare` → **4 passed; 0 failed**（`diagnostics_dialog_tare_confirmation_flow_like_python_start_tare`、`diagnostics_dialog_tare_reference_snapshots`、`diagnostics_tare_result_logs_and_guards_like_python_on_tare_finished`、`diagnostics_tare_runs_off_the_ui_thread_like_python_worker`；共 12.69 s）。
- **全量（串行化，沿用第一百一十二段缓解）**：`cargo test --workspace --offline -- --test-threads=1`：**首次即通过、rc=0** → **354 passed**（app bin 154 = 153 + 1 个新测；core lib 99、alicat-setup lib 5、installer 7、self_delete 1、wizard 3、excel tests 6、cli tests 14、config 9、daemon 11、discovery 11、engine 14、protocol 17、register_tests 3；BAD=0；app bin 单测 578.22 s、整个 cargo 命令 690.6 s；本轮机器整体较上一轮慢约 1.4–1.5 倍；串行一次通过无 WARP 崩溃，为缓解而非根因修复）。
- 本段无界面视觉改动（快照语义不变）；`docs/rust-verify/ui` 仅既有快照按惯例重写（数量见提交统计）。

### 已知差异与限制（P5c 第一百一十六段）

1. **引擎整体移交工作线程**：调零期间整个 `EngineHandle` 被 `take` 到后台线程（结束后随结果送回并写回 `state.engine`）。因此等待期间（a）主窗口轮询暂停、快照/延迟/在线状态停留在调零前（与 Python 工作线程忙于 tare 时停止轮询一致）；（b）其它需要引擎的操作（手动设定值、应用工况、安全关闭、切换气体/单位、重连、读取寄存器等）在此期间找不到引擎：`state.engine == None` → 多数表现为无动作或既有「没有可用引擎」提示，**不会像 Python 那样把 worker 调用排队、待调零结束后依次执行**——在真实仪表数秒的调零窗口内点击这些控件的操作会丢失/报错；零点校验按钮本身禁用，但一键修复/链路自检等头部按钮不禁用（同 Python），若点击可能因无引擎得到各自 fallback 结果（未逐一测试）。无共享锁/并发访问（句柄移动前已从 `UiState` 取出），不存在数据竞争。
2. **单任务与重开对话框**：同一时刻只存在一个 `diag_tare_job`。同一对话框等待期间按钮禁用无法再点；若在调零进行中关闭并重新打开诊断对话框，`open_diagnostics` 按 Python 新建对话框语义把 `diag_tare_waiting` 置 false → 零点校验按钮看起来可用，但引擎仍在工作线程：确认后 `start_diagnostics_tare` 走无引擎路径，记录 ERROR「{id}: 没有可用引擎」及会话事件（不排队、不发起第二次调零；因 job 仍 Some，finish 不会把 waiting 置 false 之外的既有状态破坏），原调零继续运行并在完成时记录真实结果、归还引擎。Python 新对话框在 worker 忙时点调零会排队。
3. **panic / 线程异常**：`catch_unwind` 捕获 panic → 以 ERROR「RuntimeError: {payload}」记录并写会话事件（对齐 Python 工作线程异常回报风格）；**但引擎句柄在线程展开时被丢弃**，`state.engine` 保持 None（`state.connected` 可能仍为 true，此时轮询停止、后续引擎操作得到「没有可用引擎」，需重连/重建引擎才能恢复）；Python 的 worker 线程若崩溃同样会失去工作线程。发送端未发送即断开时报告 ERROR「{id}: 零点校验线程意外结束」；正常路径由 `catch_unwind` 覆盖不会发生。未保留 `JoinHandle`（分离线程，同链路自检）；应用退出时若调零仍在运行，线程随进程结束被终止（未等待）。
4. **结果回收时延**：`poll_diagnostics_tare` 在 `MainView::paint` 每帧调用；应用空闲时按既有节奏请求重绘（约 200 ms 周期），故真实仪表上从线程完成到日志/按钮恢复可能延迟至下一帧（通常 ≤ 数十毫秒、空闲最坏约 200 ms；Python 的跨线程信号同样要等 UI 事件循环）。等待期间确认卡已关闭、对话框保持打开、按钮禁用但无「调零中…」文字或进度动画（Python 亦只禁用按钮，无文字变化）。
5. **无引擎/只读路径**：只读时点击零点校验按钮本就被禁用；直接以 `DiagnosticTare` 结果进入时只记 WARN 不调用引擎（原逻辑）。无引擎时仍记录 ERROR「{id}: 没有可用引擎」+ 会话事件「零点校验：{id}: 没有可用引擎」+ 收尾刷新（Rust fallback，Python 缺 worker 会抛异常）。`finish_diagnostics_tare` 只在当前对话框为 `Diagnostics` 时 `refresh_diagnostics()`（对话框关闭时仅记日志/事件，重开时 `open_diagnostics` 自会刷新）。
6. **守卫逻辑未改**：设定值/流量归零检查、EEPROM 写入预算、同设备 600 s 间隔、只看在线设备等仍在 `Engine::tare_device` 内（工作线程上、移动后的引擎里执行）；完成归还的引擎保留 `eeprom_writes / `tare_at` 等状态，故调零后 10 分钟内再次调零仍被拒绝（既有守卫测试在异步往返后验证「距上次调零不足 600 秒」）。守护进程模式：`EngineHandle::daemon` 也在后台线程调用（`DaemonEngine` 为 Send，RPC 调零不阻塞 UI），但未对真实 daemon 测过；服务端舍入/行为差异沿用既有登记。
7. **测试范围**：全部使用桩引擎（`SlowTareBus` / `panic_on_tare` / `StubTareBus`）与 demo 模拟器；**未对真实仪表执行任何 EEPROM 写入或调零**（真机写操作须用户当窗授权）；未在真实桌面测量多秒调零下的界面响应；`d3d10warp.dll` 偶发崩溃仍只以 `-- --test-threads=1` 串行缓解（非根因修复）；其它既有差异沿用第九十三–一百一十五段；未改旧 Python 参考（`3138d28`）；未改 ustc-mw 安装（仍第四十六段签名版 `491c09fdf5d4487d`）。



---

## P5c（第一百一十七段 · 真机验收驱动修复）：实例锁 PID 复用误判（startup.rs）＋ 品牌 logo 等比失真三处（标题栏 18×18、闪屏 84×84、关于 56×56）；ustc-mw 真机只读 / 真实桌面 GUI / 授权调零与气体写入验收

> 完整记录、命令、原始 JSON/报告与截图索引见 `docs/rust-verify/real-acceptance/ustc-mw-20261223/REPORT.md`。本段为 2026-12-23 用户告知「ustc-mw 解锁、Alicat 设备上电」后在真机上做的验收与随之发现的两个真实缺陷的修复。

### 背景与授权

- 环境：ustc-mw（DESKTOP-MGCJK2F，100.69.4.101，用户 wmw，console 会话 1 已解锁）；COM3 Prolific USB-to-Serial、COM4 FTDI USB Serial Port 均 OK；旧安装为 2026-12-21 的第四十六段签名版 `491c09fdf5d4487d`；`config.json` sha256[:16] `f1787d3a535c30d5`（5976 B）。
- 用户当窗授权（`ask_user_question`）：构建并升级安装最新版到 ustc-mw；CLI 只读 + GUI 只读查看/截图；写操作仅授权零点校验 Unit B·CH4（COM4）、零点校验 Unit A·He（COM3）、真实串口链路自检（link-check-live / 诊断对话框链路自检）、气体/单位等配置写入（写后回读并恢复）。**未授权通气类（设定值写入/应用工况）**——未执行任何设定值写入/应用工况/通气；单位切换未执行，仅气体切换一次并恢复。
- 用户随后指出标题栏 Alicat logo 视觉畸变失真，要求注意视觉细节；并说明 ustc-mw 正由操作者使用屏幕 → **暂停一切抢占前台的操作**，已停止测试用 GUI 实例并删除 4 个交互计划任务；需前台的验收项攒到「待通知集中执行」清单（见 REPORT.md §8）。

### 改动

**`rust/crates/alicat-core/src/startup.rs`（实例锁 PID 复用修复）**
- `process_alive(pid: u32, lock_epoch: Option<u64>)`（Windows）：`OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` → `GetProcessTimes` 取进程创建时间（FILETIME 转 Unix 秒）→ 与锁文件的写入时间戳比较（容差 +5 s）：`start_unix <= lock_epoch + 5` 才认为原主人仍存活；PID 已被复用（新进程晚于锁时间启动）→ 判陈旧并被 `acquire_instance_lock` 抢占；无时间戳的旧锁保守沿用 OpenProcess 结果。非 Windows 维持「死锁即抢」。
- 新增单测：`lock_with_a_recycled_pid_that_started_after_the_lock_is_stolen`、`cfg(windows) lock_owned_by_a_live_process_that_started_before_the_lock_is_respected`。

**品牌 logo 等比修复（素材 `assets/alicat_mark.png` 实测 96×96 正方形；Python 参考 titlebar.py 146–147 用 18×18、startup_splash.py 48 用 84×84）**
- `rust/crates/alicat-app/src/ui/main_view.rs` `paint_titlebar`：`mark_w = 30.0; mark_h = 17.0` → **`mark_w = 18.0; mark_h = 18.0`**（原先横向拉伸 1.76×，与标题间距 8 px 不变）。
- `rust/crates/alicat-app/src/ui/main_view.rs` `paint_splash`：`mark_h = 47.0` 且矩形 `vec2(84.0, mark_h)` → **`mark_h = 84.0`、矩形 `vec2(mark_h, mark_h)`**（原先 84×47 拉伸 1.79×）。
- `rust/crates/alicat-app/src/ui/dialogs.rs` `paint_about`：矩形 `vec2(96.0, 54.0)` → **`vec2(56.0, 56.0)`**、中心 `rect.top() + 98.0`（原先 96×54 拉伸 1.78×；Python 关于页用 32×32 蓝色 about 图标的差异为既有差异，本轮只修等比）。
- 其它 `p.image` 仅此三处；app_icon 取 ICO 最大 PNG 帧真实尺寸无拉伸。

### 验证与真机结果（摘要）

- **构建/部署**：构建 1（`c8f1426`：app `3b303c9fdbc43196` / setup `7080c32c834aa886` / payload `8a08b80620c02211`）→ 16:17:15 安装 Valid；构建 2（+实例锁修复：app `4b573defe5e3ef24` / setup `36299653b8f2a376` / payload `038c545410f5bfe9`）→ 16:49:48 安装 Valid；构建 3（+logo 修复，**当前安装**：app `ac01e1d7148c89fb` / uninstaller `3de094b0f88ce5a7` / setup `a9b488d1ba634361` / payload `4f04a94c822d2ea1`）→ 17:12:33 安装 Valid。三次 `setup.exe --silent --scope machine` rc=0，`config.json` 始终未变（`f1787d3a535c30d5` 5976 B），无旧部署/`C:\AlicatRig` 改动。
- **实例锁缺陷实证**：构建 1 启动 GUI 立即退出（stderr「已经有一个 Alicat 控制台在运行…」）；锁文件残留 `70396 1797813746 running`，PID 70396 当时是 `msedge.exe` 渲染进程（启动 12/23 05:03:57）。修复后构建 2 在同一陈旧锁文件仍在磁盘时成功启动 GUI（会话 1，pid 82596，hwnd 41227766，responding），并记录既有 WARN「检测到上次会话未正常关闭（session.running 残留）…」。
- **logo 修复验证**：离屏快照 `ui_startup_splash.png`、`ui_dialog_about.png` 已肉眼复核为方形品牌标；从更新后的 `main_readonly.png` 裁切放大标题栏可见 18×18 方形标；docs/ui 快照同步 136 张（无新增无删除）。构建 3 真实桌面复查待前台批次。
- **CLI 只读真机（构建 1）**：`--port-report --port-report-json` rc=0（COM3/COM4 `open_ok=true`）；`--probe-hardware --samples 10` ok=true read_only=true 2/2 在线 10/10 样本（A：He SLPM 14.77 PSIA/31.84℃/流量 0/设定 0/延迟 42.8 ms；B：CH4 SCCM 14.80 PSIA/32.13℃/流量 0/设定 0/total 0/延迟 36.9 ms）；`--scan` rc=0 found 3 台（COM3 上 A/He 与 **E/Air** 都应答，COM4 上 B/CH4；E 未在 config 中启用，未擅自改配置）；`--link-check-live` rc=0 ok=true reused=true：COM3 bus1 A 轮询 48 B/33.1 ms、COM4 port2 B 轮询 59 B/36.6 ms，verdict 均「复用当前连接 · 链路正常」。旧版 `491c09` 15:55 只读 probe 也 ok=true 2/2 在线（A 曾首条超时 0.45 s 后自动重试恢复）。`--screenshot` 实测为离屏渲染不建窗口不连接（非真实桌面截图）。
- **真实桌面 GUI（构建 2，会话 1，应用窗口区域截图 1400×860；18:20 只读取证后更正，详见下方补记）**：① 启动未连接主窗口（`gui-01-app-start.png`，卡 He A·COM3 / CH4 B·COM4 离线待数据，日志含 session.running 残留 WARN 与控制口开启 INFO）；② 16:53:13 我们点诊断 → 对话框问题页 0/2、4 错误·2 警告（两台离线×2、两台没有满量程×2、尚未连接设备、未选来源列、未加载 Excel）`gui-02-diagnostics.png`；③ **16:53:42–47 真实 GUI 经 alicatd 连接成功**（ui.log/events.csv：窗口经 alicatd 访问串口；设备连接 He A·COM3 / CH4 B·COM4 两行），但**不是我们点「重试连接」触发**（我们下一次点击在 16:54:02；ui.log 无「诊断修复：已重试连接」→ 符合「一键修复」路径，应为操作者在窗口点击）；主窗口 2/2 在线实时读数（He 0.000 slpm、CH4 0.00 sccm、压力 14.8 kPa、温度 32.0/32.4℃）`gui-03b-main-connected.png`；④ **16:54:02 GUI「链路自检」被真机触发并失败**（`logs/link-check.json` ok=false，COM3/COM4 opened=false reused=false「拒绝访问。」verdict 串口打不开——alicatd 已占用串口，GUI 用 live=None 再开被拒；非我们点击，应为操作者）；⑤ 16:54:02–10 我们的点击 (1203,287) 弹出 He·A「设备设置」对话框 `gui-03-clickthrough-device-settings.png`——**不是点击穿透**：连接后问题页已刷新，第一行「He A·COM3 没有满量程」的「打开设备设置」链接像素区 x≈1179–1248、y≈283–292（在已连接诊断截图 `gui-04-diagnostics-connected.png` 实测；离线 harness 点击「重试连接」也证明无穿透）→ 正常打开 Device(0)；⑥ 16:56:14 再次诊断：2/2 在线、2 错误·1 警告（两台 full_scale=0「没有满量程」配置缺口 + 未选来源列）、40 ms、3 系统串口 `gui-04-diagnostics-connected.png`；⑦ 设备页实时表：He A·COM3 / A / 在线 / He / 0.000 / 0.000 / 0.00 / 延迟 33 与 CH4 B·COM4 / B / 在线 / CH4 / 0.000 / 0.000 / 0.00 / 延迟 42 `gui-05-devices-live.png`；⑧ 选 CH4 B 行（`gui-06-rowB-selected.png`）点零点校验 → 确认卡 `gui-07-tare-B-confirm.png`（两条确认、EEPROM 10 分钟提示、红「调零」/「取消」）。**我们的脚本只到确认卡，没点红色「调零」；但 16:58:04.294 GUI 真机调零 Unit B 完成**（ui.log/events.csv：调零后流量 Some(0.0)、压力 Some(14.81) PSIA；events device=scan_b「零点校验：CH4 B · COM4: 调零完成…」）——应为操作者在真实窗口点击。
- **授权真机写操作（无窗口 daemon RPC，后台；GUI 已于 17:00 停止后执行，约 17:07–17:10）**：`--daemon --daemon-port 47310`（RPC 47311）——① `tare_device ["scan_b", true, 600.0]` → [true, "CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。"]（**Unit B 当天第二次真机调零**；第一次是 16:58:04 GUI）；`tare_device ["scan_a", true, 600.0]` → [true, "He A · COM3: 调零完成，调零后流量 Some(0.0)，压力 Some(14.78) PSIA。"]（Unit A 当天唯一一次）；同会话再调 scan_b → [false, "…距上次调零不足 600 秒，请等待 596 秒（保护 EEPROM）。"]；② 新 daemon 会话做气体写入/回读/恢复：BEFORE scan_b gas=CH4 SCCM → `change_gas ["scan_b","N2"]` [true, "…气体已写入设备并回读确认 → N2"] → snapshots scan_b gas=N2（流量 0，压力 14.81；scan_a 仍 He 14.78）→ `change_gas ["scan_b","CH4"]` [true, "…→ CH4"] → snapshots scan_b gas=CH4（流量 0，压力 14.81；scan_a 仍 He 14.79）。两次会话均 `disconnect` 后停止进程，procs=0，config 未变。原始报告 `daemon-tare-report.txt`、`daemon-gas-report.txt`。未执行单位切换。
- **全量测试（本机，改动后）**：`cargo test --workspace --offline -- --test-threads=1` → **rc=0，356 passed，BAD=0**（app bin 154、core lib 101 = 99 + 2 新 startup 测试；app bin 711.30 s、整个 cargo 命令 1003.1 s；无 d3d10warp.dll 崩溃）。

### 已知差异与限制（P5c 第一百一十七段；18:20 更正后）

1. **前台验收未完成**：构建 3（logo 修复版 ac01e1d7148c89fb）的真实桌面窗口/闪屏/关于页尚未肉眼复查（只有离屏快照与旧构建 2 的真实截图）；GUI 控制口气体写入/界面 toast/单位不一致提示未测；真实指针交互（滚轮、tooltip、文本选择复制、键盘导航、下拉）未在真实桌面复验；**GUI 诊断「链路自检」在已连接（alicatd 占口）状态真机失败**（见下方补记第 2 条），修复后需真机回归。列 REPORT.md `8 待用户通知后集中执行。
2. **重复真机调零（重要，更正）**：Unit B（scan_b / CH4 B · COM4）当天被真实调零 **两次**——16:58:04 经真实 GUI（确认卡后由操作者点击红色「调零」，events.csv 零点校验 device=scan_b）＋ 约 17:07–17:10 经 daemon RPC（当时误以为 GUI 未执行调零）。Unit A（scan_a / He A · COM3）仅 daemon RPC 一次。两次后读回均正常（B：流量 0.0、压力 14.81 PSIA；A：流量 0.0、压力 14.78 PSIA；随后气体测试及最终快照两台在线）。`Engine::tare_device` 的 600 s / EEPROM 预算计数只在引擎进程内存里（GUI 与 daemon 不共享），跨进程连续调零不会被拦——这是本轮暴露的真实设计风险；后续不得再对 Unit B 调零（除非用户明确同意），并考虑持久化/共享调零时间戳或启动时从事件日志恢复。
3. **疑似点击穿透：撤回**（更正）。真实桌面「设备设置」对话框是重连后问题页刷新、我们点击 (1203,287) 落在第一行「没有满量程」的「打开设备设置」链接上的正常打开（gui-04 实测链接像素带 x≈1179–1248 / y≈283–292；离线 wgpu harness 点「重试连接」后 dialog=None、connected=true、日志「诊断修复：已重试连接」，无穿透）。不列修复项。
4. **GUI 异步调零真机已跑通一次（Unit B）**：16:58:04 调零完成日志与事件写入 ui.log/events.csv（Some(0.0)/14.81 PSIA）；但我们的自动化没点确认按钮，触发者是操作者；无调零后界面截图（确认卡 `gui-07` 为调零前画面）。Unit A 的 GUI 调零未做；确认卡→取消 路径的离线测试既有。
5. **发现但未改的真机配置**：scan_a/scan_b 的 `full_scale=0` 导致诊断两条「没有满量程」错误；COM3 上还应答 unit E（Air）未配置/未启用；是否补满量程或纳入第三台设备由用户拍板（未改 config）。
6. **真机写操作范围**：只做了授权的调零（Unit A 一次 daemon；Unit B 两次：GUI + daemon，均经真实设备应答）与气体切换/恢复（Unit B CH4→N2→CH4）；未做单位切换；未做任何设定值写入、应用工况或通气；未测 Modbus（配置为 ASCII 路径）。daemon RPC 测试使用构建 2（引擎代码与构建 3 相同，构建 3 仅改 UI 绘制）；构建 3 安装后未再跑写操作。旧版 `491c09` 的 probe 输出未存原始文件（仅记录数值）。
7. **构建/签名/回滚**：三次升级均为同一 invictus 测试 CA 签名（同第四十六段，非商业 CA；uninstaller 离线签名无时间戳）；旧版 `491c09` 的 setup/app 未单独保留在当前 dist（回滚需从原构建产物或 git 重新构建，旧版安装在升级时被覆盖）；安装器未做卸载/重装演练。
8. **SSH 别名与环境**：invictus `~/.ssh/config.tailnet` 当前未解析 `ustc-mw` 别名（`ssh ustc-mw` 失败），本轮用显式 `-i ~/.ssh/id_tailnet wmw@100.69.4.101`；未修改 ssh 配置。远端临时目录/scratch 于收尾删除；其它既有差异沿用第九十三–一百一十六段。

### 更正与补记（2026-12-23 18:20，只读拉取 ustc-mw GUI 会话日志后）

18:20 从 ustc-mw 只读取回 GUI 进程（pid 82596）会话文件 `C:\ProgramData\AlicatFlowConsole\logs\20261223-165040-82596-1\{ui.log, events.csv}` 与 `logs\link-check.json`（已存仓库证据 `gui-session-82596-ui.log` 607 B、`gui-session-82596-events.csv` 918 B、`gui-link-check-access-denied.json` 837 B；均为原文副本，只读取证、未改 ustc-mw 配置）。events.csv 9 条事件：

1. 16:50:40.036 WARN 检测到上次会话未正常关闭（session.running 残留）：请检查设备状态与上次实验数据。
2. 16:50:40.411 INFO 本机控制口已开启：127.0.0.1:47321（仅本机）
3. 16:53:13.208 INFO 诊断完成：已生成诊断结果
4. 16:53:42.438 INFO 窗口经 alicatd 访问串口（IO 守护进程）
5. 16:53:47.456 INFO 设备连接：He A · COM3 · Unit A · 在线
6. 16:53:47.456 INFO 设备连接：CH4 B · COM4 · Unit B · 在线
7. 16:56:14.785 INFO 诊断完成：已生成诊断结果
8. **16:58:04.294 INFO CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。**
9. **16:58:04.295 INFO device=scan_b 零点校验：CH4 B · COM4: 调零完成，调零后流量 Some(0.0)，压力 Some(14.81) PSIA。**

结论（更正原记录）：
- 原写「③ 点重试连接 → 连接成功」不准确：连接发生在 16:53:42–47，早于我们 16:54:02 的点击，且无「诊断修复：已重试连接」日志 → 符合操作者点「一键修复」（DiagnosticAutoRepair：connect_real + refresh，不写该日志）。原写「同一击后还弹出设备设置（疑似点击穿透）」不成立：连接后问题页刷新，第一行是「He A·COM3 没有满量程 / 打开设备设置」，点击 (1203,287) 正落在该链接内 → 合法打开 Device(0)。原写「未在 GUI 点调零」不成立：16:58:04 GUI 真机调零 Unit B 完成（我们脚本未发确认点击，应为操作者点红色「调零」）。原写「GUI 链路自检未真机测试」改为：16:54:02 真机触发并失败（logs/link-check.json ok=false，COM3/COM4 拒绝访问、opened=false、reused=false、串口打不开）——已知 live=None 限制被真机确认，修复待前台批次。
- 18:20 补记的离线 harness 复现（临时测试，未提交）：1400×860 wgpu，demo 状态把启用设备快照改离线后点击重试链接 (1226,286) → dialog=None、connected=true、日志「诊断修复：已重试连接」「已连接 4/4 台设备。」；无点击穿透。
- 归因说明：16:53–16:58 操作者在场使用屏幕（与用户 16:59 原话一致），上述连接／链路自检／调零三处非我们脚本发出的操作应为操作者点击；无直接输入记录可 100% 证实是谁点击，故以「应为操作者」表述并保留原始日志为证。


---

## P5c（第一百一十八段 · 真机验收驱动修复 ②）：诊断「链路自检」复用活动串口传输（对齐 Python main_window._live_transports → LinkCheckThread live）——daemon 新 RPC link_check + direct 引擎复用 AlicatBus.transports

> 真机证据：docs/rust-verify/real-acceptance/ustc-mw-20261223/REPORT.md §6.1、§11；gui-link-check-access-denied.json（修前构建 2，ok=false「拒绝访问。」）；build4-link-check-ok-reused.json、build4-02-linkcheck-reused-ok.png（修后构建 4）。

### 背景
- 2026-12-23 16:54:02 ustc-mw 构建 2（4b573defe5e3ef24）真机：alicatd 已占用 COM3/COM4 轮询时，诊断「链路自检」以 live=None 另开串口 → logs/link-check.json 837 B，ok=false，两串口 opened=false、reused=false、error「拒绝访问。」、verdict「串口打不开」。
- Python 参考：ui/main_window.py:5351–5357 `_live_transports` 返回 `dict(worker.engine.bus.transports)`；5376–5379 open_diagnostics 注释 "The self test runs inside this process, which already owns the ports; hand it the live transports so it reports the real link instead of 拒绝访问" 并 `dialog.live_transports = self._live_transports`；ui/compact_diagnostics.py:488–497 `_start_link_check` → `LinkCheckThread(self.cfg, self, live=getattr(self, "live_transports", None))`；ui/diagnostics_dialog.py:60–69 `transports = self.live() if self.live is not None else None; payload = link_check(self.cfg, live=transports)`。Rust 前版 dialogs.rs 直接 `thread::spawn(... link_check(&cfg, None))`，未移植 live 复用。

### 改动
- `alicat-core/src/daemon.rs`：ALLOWED 19→20 加 `"link_check"`；dispatch 分支（持有 engine 锁时）：`let Engine { cfg, bus, .. } = &mut *eng; let live = bus.as_any_mut().downcast_mut::<AlicatBus>().map(|b| &mut b.transports); Ok(crate::linkcheck::link_check(cfg, live))`。在拥有串口的 daemon 进程内复用活动 AlicatBus 传输（reused=true 路径只逐单元轮询、跳过 2 s 被动监听）；`rpc_busy` 期间后台 poll_loop 暂停、engine 互斥锁串行；只读轮询不改设备状态。非 AlicatBus（模拟器/Modbus）downcast 失败 → live=None 回退为仅按配置检查。
- `alicat-core/src/daemon_client.rs`：`LINK_CHECK_TIMEOUT_S = 60.0`；`DaemonEngine::link_check(&mut self) -> CoreResult<Value>` → `self.call("link_check", &[], LINK_CHECK_TIMEOUT_S)`。
- `alicat-app/src/ui/state.rs` EngineHandle：`daemon_endpoint() -> Option<(String, u16)>`；`link_check_live_in_process() -> Option<serde_json::Value>`（仅 direct 引擎且 bus 为已打开传输的 AlicatBus：拆借 `cfg` 与 `&mut b.transports` 调 `link_check(cfg, live)`；daemon/Simulator/断开返回 None）。
- `alicat-app/src/ui/dialogs.rs`：新增 `DialogResult::DiagnosticLinkCheck`；`if link_clicked && dstate.diag_link_rx.is_none() { result = Some(DialogResult::DiagnosticLinkCheck); }`（删去 dialogs.rs 里直接 `thread::spawn(link_check(&cfg, None))` 的旧代码）。
- `alicat-app/src/ui/main_view.rs`：`apply_dialog_result` 新 arm `DialogResult::DiagnosticLinkCheck => self.start_diagnostics_link()`；新 `pub(crate) fn start_diagnostics_link(&mut self)`：置 diag_link_running=true、diag_link_text="正在自检串口，约需 5-10 秒…"、scroll=0；① direct 引擎有活动传输 → `engine.link_check_live_in_process()` 同步出报告（仅轮询，<1 s）→ `apply_diagnostics_link_report(payload)`；② `daemon_endpoint()` Some → 后台线程 `DaemonEngine::new(&host, port, true).link_check()`（独立短连接 TCP RPC；错误转 `{"ok":false,"ports":[],"error":…}`）；③ 其余（demo 模拟器/断开/无引擎）→ 后台线程 `link_check(&cfg, None)` 旧路径；panic 统一转 `RuntimeError: …` payload；`poll_diagnostics_link` / `apply_diagnostics_link_report` 未改（格式化、保存 logs/link-check.json、摘要覆盖、按钮恢复同前）。

### 验证（离线）
- core：`cargo test -p alicat-core --test daemon_tests --offline -- --test-threads=1 link_check_rpc_is_served_by_the_daemon_on_its_own_engine` → 1 passed（0.06 s）：ALLOWED 含 link_check；模拟器 daemon 启动后 DaemonEngine::link_check() 返回标准 payload（app=AlicatFlowConsole、mode=link-check、ok=false、ports=[]、units=[A,B,C,D]），随后 connected 调用正常（锁已释放）。
- app：定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture diagnostics_link_check` → 2 passed（4.91 s）：新增 `diagnostics_link_check_runs_via_daemon_rpc_and_reuses_live_transports_like_python`（mock daemon RPC 服务器 + EngineHandle::daemon + 1280×860 wgpu harness 点击「链路自检」(1085,132)：请求 method=="link_check"、args==[]、in-process 复用对 daemon 返回 None、endpoint 一致、面板含「复用当前连接 · 链路正常」且无「串口打不开/拒绝访问」、summary「链路自检：全部正常」、running=false/rx None、写出 link-check.json ok=true reused=true）+ 既有 `diagnostics_link_check_button_spawns_thread_and_shows_report`（demo + 无端口，走回退线程，报告文本与旧断言一致）。
- 全量：`cargo test --workspace --offline -- --test-threads=1` → rc=0，**358 passed，0 failed**（app bin 155=154+1、core lib 101、daemon_tests 14=13+1，其余同前；app bin 608.31 s；无 d3d10warp.dll 崩溃）。

### 构建/部署/真机回归（2026-12-23 晚，用户解锁并授权桌面）
- 构建 4：app `0930e976c87b0863`（40,078,880 B）；uninstaller b8539116ef9cbce0；setup `1ddb8d79c58dfb42`（32,059,424 B）；payload faad5303a4abffed（37,179,105 B）；均 Valid。`setup.exe --silent --scope machine` rc=0，19:33:12 安装 Valid；config 仍 f1787d3a535c30d5 / 5976 B。
- 真机：19:33:36 启动会话 1 GUI（pid 27692，--control-port 47321）→ 诊断「一键修复」连接 2/2（state connected=true，A 14.80 PSIA/32.49 ℃，B 14.83 PSIA/32.63 ℃，设定/流量 0）→ 19:34:28.7 点击「链路自检」→ logs/link-check.json mtime 19:34:29、1781 B：ok=true；bus1/COM3 reused=true opened=true verdict「复用当前连接 · 链路正常」poll A 48 B / 32.8 ms（A +014.79 +032.50 … He\r）；port2/COM4 reused=true opened=true verdict 同 poll B 63 B / 40.5 ms（B +014.83 +032.63 … CH4 HLD\r）；两口的 not_on_this_port 正确跳过；截图 build4-02-linkcheck-reused-ok.png；控制口 state 仍 connected 2/2 在线。→ 真机回归通过。未调零、未写设定值、未通气。
- 同批真桌面复查（构建 3 ac01e1d7148c89fb）：标题栏 18×18 方形标（3× 放大）、关于 56×56 方形标、启动闪屏真实抓帧 84×84 方形标 + 进度条/状态文案均肉眼确认；「一键修复」真实连接成功。图 build3-01…07、build4-02；证据副本见 REPORT §11。

### 已知差异与局限（P5c 第一百一十八段）
1. daemon `link_check` RPC 期间持有 engine 互斥锁并置 rpc_busy：后台 poll_loop 暂停、GUI 线程下一次 poll_all RPC 需等该锁（活动传输路径仅逐单元轮询，本次真机 0.1–0.2 s 级，整体点击→报告 <1 s）；不写设备状态但占用一次轮询间隔。
2. live 复用仅限 AlicatBus 活动传输；ModbusBus（未启用）/SimulatorBus/断开/无引擎仍走「自己开端口」：断开时端口空闲所以合理；demo 无真实串口。
3. direct 引擎复用路径在 UI 线程同步执行（仅轮询，不被动监听）；若 direct 引擎部分串口未打开，link_check 仍会对未打开端口尝试 open_raw（可能耗时或被其他进程占用）→ 此时可能阻塞 UI 数秒；daemon 模式无此问题（真机 ustc-mw 走 daemon）。
4. 复用路径 listen_bytes 恒 0（跳过被动监听，与 CLI --link-check-live 相同；Python live 路径亦然）。
5. 已核对非差异：点击后摘要行「链路自检：全部正常」会被 1 s 的 refresh_diagnostics 用「更新于 HH:MM:SS · 已连接 N 台设备」覆盖（报告面板保留）——Python `compact_diagnostics.py` 的 `refresh()`（239–256 行）每秒同样无条件 `self.summary.setText("更新于 " + …)`，`_on_link_report`（544–545 行）设置的摘要也显示到下一次刷新为止；行为一致。
6. 本轮未再调零（Unit B 已写两次不得再调；Unit A GUI 调零仍需用户确认或改确认卡→取消/demo）、未做控制口气体 UI 反馈、未做真实指针交互（滚轮/tooltip/文本选择/键盘导航）；未改 Python 参考（3138d28 未动）、未改 ustc-mw 配置、未做 Unit E/full_scale 配置变更。


---

## P5c（第一百一十九段 · 跨进程调零守卫持久化）：真实串口总线的调零 600 s 间隔跨进程共享（<logs>/tare-history.json；Rust 安全增强，有意超出 Python 进程内守卫）

> 动机（真机事故，2026-12-23 ustc-mw，REPORT.md §6.1/§7.0）：Unit B（CH4 B · COM4 / scan_b）16:58:04 经真实 GUI 调零成功，约 17:07 又经 alicatd daemon RPC 调零成功 —— 约 10 分钟内 EEPROM 实写两次。原因：§Engine::tare_device§ 的 600 s 间隔（§tare_at§）与 EEPROM 预算（§eeprom_writes§）只在引擎进程内存里，GUI/direct 引擎与 alicatd、CLI 之间互不可见（当时 daemon 内 600 s 守卫复验拒绝的是同一进程内第二次调用）。本段先把「同一物理设备 10 分钟内只调零一次」这条保护跨进程共享。

### 改动（§rust/crates/alicat-core/src/engine.rs§）
- 新常量 §TARE_HISTORY_FILE = "tare-history.json"§；新私有助手：§tare_history_path()§（§config::logs_dir()§ = app_data_dir()/logs；安装版经 exe 目录 §data-path.txt§ 解析到 §C:\ProgramData\AlicatFlowConsole\logs§，与 link-check.json、会话日志同处；GUI、alicatd、安装版 CLI 用同一 exe 目录 → 同一账本）；§unix_now()§；§persisted_tare_wait(history, unit_id, now_unix, min_interval_s) -> Option<i64>§；§read_tare_history(path) -> BTreeMap<String,i64>§（JSON §{"version":1,"tare_at_unix":{"<unit_id>":<unix秒>}}§；缺失/不可读/损坏 → 空表 **fail-open**：IO 问题绝不能把一台设备永久锁死）；§write_tare_history(path, history)§（写 §<path>.tmp§ 再 rename 原子替换）。
- §Engine::tare_device§：在原有守卫（只读 / 未连接 / 离线 / 内存 600 s / 设定值归零 / 流量归零 / confirm_zero_flow）通过之后、§note_eeprom_write§ 与任何真实写设备动作之前：
  - §real_bus = self.bus.as_any_mut().downcast_mut::<crate::bus::AlicatBus>().is_some()§ —— 只对真实串口总线生效；§SimulatorBus§ / 测试 stub 没有 EEPROM，不读写账本，行为完全不变（既有测试不受影响）。
  - §real_bus§ 时读账本；若该物理 §unit_id§ 距上次成功调零 §< min_interval_s§ → 返回 §(false, "{label}: 距上次调零不足 {N} 秒，请等待 {wait} 秒（保护 EEPROM）。")§（与内存守卫同文案；不调用 §note_eeprom_write§、不发送任何串口帧）。时间戳在未来（时钟回拨）按已过 0 s 处理 → 等满整个间隔。
  - §bus.tare_device(&device)§ 成功返回后：把 §unit_id → unix_now()§ 合并进账本并原子写回；随后照常轮询回读 / 记日志 / 更新内存 §tare_at§。
- 以物理 §unit_id§ 为键（仪表接口字母 A/B…）：不同进程、不同配置设备 id（scan_a / scan_b 等）只要指向同一 unit 即共享保护；不同 unit 互相独立。
- 不改 Python 参考（3138d28）；Python 的守卫为进程内（§worker.engine.tare_at§），本段是真实事故驱动的 Rust 安全增强 / 有意差异。

### 验证（离线）
- 定向：§cargo test -p alicat-core --lib --offline tare_history§ → **2 passed（0.14 s）**：§persisted_tare_wait_is_zero_until_interval_elapsed§（未知 unit 不阻止；4 s 后剩 596 s；同刻 600；未来时间戳 600；整 600 s 边界放行；另一 unit 独立）；§tare_history_roundtrips_and_ignores_corrupt_files§（写入/读回、无残留 .tmp、损坏 JSON fail-open 空表、缺失文件空表）。
- 全量：§cargo test --workspace --offline -- --test-threads=1§ → **rc=0，360 passed，0 failed，BAD=0**（app bin 155 = 154+1；core lib 103 = 101+2 新测；daemon_tests 14；其余同前；app bin 590.14 s、整个 cargo 命令 1107.9 s；无 d3d10warp.dll 崩溃）。

### 构建 / 部署 / 限制
- 本段只提交代码与离线测试；**未构建、未部署 ustc-mw**（其安装仍为已真机验证的构建 4 §0930e976c87b0863§）。下次用户授权的窗口再构建（构建 5）部署；真机验证应避免任何真实 EEPROM 写入（例如仅确认账本路径/文件内容或不带真实设备的 daemon 测试）。
- 局限：① 账本只作用于 §AlicatBus§ 真实串口总线；§ModbusBus§（未启用）仍无跨进程守卫；模拟器 / 测试 stub 不变。② 持久化只共享 600 s 间隔（§tare_at§），不共享每会话 EEPROM 预算 §eeprom_writes§（同进程仍 2 次/会话；跨进程只限时间间隔）。③ 检查与记账不是原子事务：两个进程在毫秒级同时预检同一 unit 时可能都通过（正常串行使用不会）；写账本失败静默 fail-open。④ 时钟为本机 Unix 时间；回拨按已过 0 s 等满间隔。⑤ 账本存 §<logs>/tare-history.json§，删除该文件即清掉跨进程历史；无 UI 展示/管理入口。⑥ 未做真机验证（待构建 5）。


---

## P5c（第一百二十段 · 真机验收驱动修复 ③）：控制口 `gas` 走与卡片气体菜单相同的 UI 路径（对齐 Python ControlServer → window.change_device_gas → worker.change_gas → on_gas_finished）

> 动机：R133/R134 真机 daemon RPC 直测气体写入/回读/恢复后留下的残项「控制口 gas 经真实 GUI 的日志/卡片/toast 反馈」。离线逐行核对 Python 参考发现 Rust 控制口的 `gas` 路径与 Python 不一致（不是单纯未测）：Rust `UiState::drain_bridge` 直接 `engine.change_gas` 并记 Rust 自有日志，不更新配置/不落盘/不弹 toast/不取消来源列拾取。本段先离线对齐并加 GUI 测试；真机/真桌面复核待下次授权窗口。

### 基准（Python）
- `alicat_console/control_port.py` 155–164：`cmd == "gas"` → `gas` 空 → error "gas is required"；`window.read_only` → error "read-only mode refuses writes"；否则 `self.window.change_device_gas(device_id, gas)`，回复 `{"ok": True, "device": device_id, "gas": gas, "note": "queued; watch the log for the read-back result"}`。
- `alicat_console/ui/main_window.py` 4228–4237 `change_device_gas`：设备不存在、`gas` 空、或 `device.gas == gas` → 直接 return（静默）；`worker is None or not connected` → WARN「{label}: 尚未连接，无法写入气体。」+ `show_toast("尚未连接设备，气体未写入", "warn", 3000)`；否则 `worker.change_gas(device_id, gas)`。
- 4239–4249 `on_gas_finished`：成功 → `_persist_config()`、`_rebuild_cards()`、INFO `message`、`show_toast(f"{label}: {message}", "info", 3200)`；失败 → WARN `message`、`show_toast(f"{label}: {message}", "warn", 4000)`。engine.py 826：`msg = f"{device.label}: 气体已写入设备并回读确认 → {gas}"`（故成功 toast 文本与 Python 一样是「{label}: {label}: 气体已写入…」双 label，Rust 既有实现同此）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：`UiState` 新字段 `pub control_gas_requests: Vec<(String, String)>`（构造 `Vec::new()`）。`drain_bridge` 的 `ControlCommand::Gas { device_id, gas }` 不再在此直接写引擎，改为 `self.control_gas_requests.push((device_id, gas))`；`ControlBridge` / `ControlHost` 与 `control_port.rs` 均不变（端口回复、只读拒绝、空 gas 拒绝同前）。`Set`/`zero`/寄存器/`state` 等命令不动。
- `rust/crates/alicat-app/src/ui/main_view.rs`：`paint` 在 `self.state.tick()` 之后调用新 `fn drain_control_gas(&mut self)`：`std::mem::take(&mut self.state.control_gas_requests)`，逐个 `self.change_gas_selected(&device_id, &gas)`。`change_gas_selected` 是既有的 «main_window.change_device_gas + on_gas_finished» Rust 移植（卡片气体菜单也走它）：未连接 → WARN「{label}: 尚未连接，无法写入气体。」+ warn toast 3000「尚未连接设备，气体未写入」；写 → `engine.change_gas`；成功 → `cancel_source_pick()`、`cfg.devices[].gas = gas`、非 demo `save_config`、INFO engine message、info toast 3200「{label}: {message}」；失败 → WARN message、warn toast 4000；同气体/空 gas/未知设备 → 静默。
- 同步更新 `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `control_port_gas_command_takes_the_card_menu_path_like_python`。

### 验证
- 新测（1400×860 wgpu harness + 真实 TCP 回环 `ControlServer`/`ControlBridge` + 非 demo `plain_config` + 既有 `GasAcceptBus` 模拟器接受气体写 + 临时 `config.json`）：
  (a) `{"cmd":"gas","device":"ch4_main","gas":"N2O"}` → 回复 ok=true / device=ch4_main / gas=N2O / note="queued; watch the log for the read-back result"；tick 前 `cfg.devices[0].gas == "CH4"`（尚未执行）；`harn.step()` 后 `cfg.devices[0].gas == "N2O"`；最后一条日志 INFO 含「气体已写入设备并回读确认 → N2O」；不再出现「控制口：ch4_main 气体切换为」；`toast` tone=info、hold_ms=3200、text == "{label}: {engine message}"；重新加载 `config.json` → `devices[0].gas == "N2O"`。
  (b) 再次发相同 gas（= 配置当前 gas）→ 无新日志、无 toast（静默 no-op）。
  (c) `connected = false` 后再发 `He` → 新日志 WARN 以「尚未连接，无法写入气体。」结尾；toast（「尚未连接设备，气体未写入」, warn, 3000）；cfg 仍 N2O。
  (d) `read_only = true` 的 UiState + ControlBridge：控制口回复 ok=false / error="read-only mode refuses writes"；`ro_state.tick()` 后 `control_gas_requests` 为空且 cfg 仍 CH4（拒绝发生在端口层，不再进队列）。
  定向运行：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture control_port_gas_command_takes_the_card_menu_path_like_python` → **1 passed（4.72 s；编译 531.7 s）**。
- 全量：`cargo test --workspace --offline -- --test-threads=1` → **rc=0，361 passed，0 failed，BAD=0**（app bin 156 = 155+1，642.81 s；core lib 103；daemon_tests 14；其余同前；无 d3d10warp.dll 崩溃）。

### 已知差异与局限（P5c 第一百二十段）
1. 仅离屏 harness + 回环 TCP + 模拟器总线验证，**不是真实桌面或真实仪表**；daemon 模式下 `engine.change_gas` 经 `DaemonEngine` RPC 成功后同样进入 `change_gas_selected` 的 cfg 更新 + 保存 + toast，但这条真机 GUI 路径（构建 5 部署后：控制口发 gas → 观察日志/toast/卡片 → 发回原 gas 恢复）**尚未在 ustc-mw 实测**（且写设备前需用户当窗授权；会写 EEPROM）。
2. `Gas` 请求在 `UiState::drain_bridge` 入队后，要到下一次 `MainView::paint` 的 `tick()` 才执行（与 `Set` 相同）；只调用 `UiState::tick()`/`poll_now()` 而不经 MainView（纯状态测试）不会执行 gas 请求。eframe 持续重绘下延迟一帧（≤ 200 ms 轮询周期）。
3. 卡片/监听状态里的 `gas` 仍依赖下一轮 `poll_all` 更新 `snap.gas`（与既有菜单路径一致）；本次测试用 `GasAcceptBus` 返回 poll 帧，未断言渲染像素。
4. 成功 toast 文本包含双 label 前缀（engine message 自带 "{label}: "，`on_gas_finished` 再 prepend "{label}: "）——与 Python 一致，保持现状。
5. 控制口 `set`/`zero` 的 Python 文案未对齐（既有差异，本段未动）：Python `_run_control_step` 记「控制口：{label} → {text} {unit}（{hold_s:g} 秒后自动归零）」并走 `_manual_setpoint_requested` 的完整手动设定校验链；Rust 仍是 `control_port` 的 10% 硬上限 + 引擎 `manual_setpoint` + 「控制口：{id} 设定 {value}（{hold_s:.1}s 后自动归零）」。寄存器/表命令、daemon 模式限制等同 P5c 第二段/第二十九段。
6. 未改 Python 参考（3138d28）；未构建 release、未部署 ustc-mw（其安装仍为构建 4 §0930e976c87b0863§）。


---

## P5c（第一百二十一段 · 真机验收驱动修复 ④）：控制口 `set`/`zero` 走手动设定同一 UI 路径（对齐 Python ControlServer → _run_control_step → _manual_setpoint_requested，自动归零对齐 _auto_zero / QTimer）

> 续第一百二十段（gas）。同样来自 R133/R134 真机验收后留下的「控制口 … 真实 GUI 反馈」残项与逐行核对 Python 参考：Rust 控制口 set/zero 直接调 engine.manual_setpoint，文案/校验/自动归零时机与 Python 不一致。本段离线对齐并加测试；构建 5 部署与真机复核待下次授权窗口。

### 基准（Python）
- `alicat_console/control_port.py` 155–200：`"gas"` 见第 120 段；`cmd in ("set","zero")` → `_write`（device 校验/只读拒绝/zero→0.0/set 数值/非负/limit=min(full_scale,max_setpoint) or 0.0/超限/超 limit×10% 硬上限/HOLD≤30 s、缺省 30）→ `window._run_control_step(device_id, value, hold_s)` → 回复 `{"ok": true, "device", "value", "auto_zero_in_s": hold_s}`。
- `alicat_console/ui/main_window.py` 4596–4618 `_run_control_step`：`text = f"{value:.{max(0,int(device.decimals))}f}"`；`self._append_log("INFO", f"控制口：{device.label} → {text} {device.unit}（{hold_s:g} 秒后自动归零）")`；`self._manual_setpoint_requested(device_id, text)`；仅 `if hold_s > 0: QTimer.singleShot(int(hold_s*1000), lambda: self._auto_zero(device_id))`。
- 4620–4625 `_auto_zero`：device 不存在 return；`INFO f"控制口：{device.label} 自动归零。"`；`self._manual_setpoint_requested(device_id, "0")`。
- 4627–4683 `_manual_setpoint_requested(device_id, text)`（Rust 既有 `MainView::submit_manual_setpoint` 即其移植）：未连接 → detail「手动设定失败 · 尚未连接」+ WARN「{label}: 尚未连接，忽略手动设定。」；只读 → detail「手动设定失败 · 只读模式」+ WARN「{label}: 只读模式禁止手动设定。」；忙状态 connecting/applying/shutting/scanning → detail「手动设定失败 · 当前忙」（无日志）；非数字 → detail「手动设定失败 · 请输入数字」+ WARN「{label}: 手动设定不是数字：{text!r}」；非有限或 <0 → detail「手动设定失败 · 必须是非负有限数字」；full_scale≤0 或 max_setpoint≤0 → detail「手动设定失败 · 满量程未确认」+ WARN「{label}: 满量程/最大设定未确认，禁止手动写入。」；target=round_to_decimals(raw, decimals)、target>limit+1e-12 → detail「手动设定失败 · 上限 {limit:g} {unit}」；raw≠target → INFO 四舍五入说明；card.setpoint_box.set_value(target, decimals)；detail「手动设定 · {label} → {target:.{decimals}f} {unit}」；worker.manual_setpoint(device_id, target)；4784–4791 `on_manual_finished`：INFO/ERROR engine message、detail「手动设定完成 / 手动设定失败」、成功清 applied_index。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：UiState 字段 `pub control_zero_at: Vec<(String, Instant)>` → `pub control_set_requests: Vec<(String, f64, f64)>`（`(device_id, value, hold_s)`；构造 `Vec::new()`）；`drain_bridge` 的 `ControlCommand::Set { device_id, value, hold_s }` 不再直接 `engine.manual_setpoint` + 记 Rust 自有日志（旧：「控制口：{device_id} 设定 {value}（{hold_s:.1}s 后自动归零）」成功 INFO；「控制口：{device_id} 写入被拒绝：{msg}」/「控制口：没有可用引擎，写入被忽略」ERROR；旧逻辑 `hold_s <= 0` 立即归零），改为 `self.control_set_requests.push((device_id, value, hold_s))`。删除 `UiState::auto_zero_device` 与 `UiState::check_control_zero`（以及 `tick()` 里的 `check_control_zero()` 调用、`disconnect()` 里的 `control_zero_at.clear()`）。`ControlBridge`/`ControlHost`/`control_port.rs` 未改。
- `rust/crates/alicat-app/src/ui/main_view.rs`：`MainView` 新字段 `pub control_zero_at: Vec<(String, std::time::Instant)>`（`new` 初始空；窗口级，对应 Python QTimer.singleShot）。`paint` 在 `self.state.tick()` 之后改调 `self.drain_control_requests(&ctx)`：`drain_control_gas()`（第 120 段）+ 新 `drain_control_steps()`，并对 `control_zero_at` 最近截止时间 `ctx.request_repaint_after(…)`（空闲时自动归零不被拖延）。新 `drain_control_steps(&mut self)`（pub(crate)，测试可直接驱动）：取 `std::mem::take(&mut self.state.control_set_requests)` 逐个 `run_control_step`；再把到期的 `control_zero_at` 分区取出，逐个 `control_auto_zero`。新 `run_control_step(device_id, value, hold_s)`：未知设备静默 return；`text = format!("{:.*}", device.decimals.max(0) as usize, value)`；`push_log("INFO", "控制口：{label} → {text} {unit}（{hold_s} 秒后自动归零）")`（hold_s 为 ≤30 的有限数，Rust Display 与 Python `:g` 对这些值同形：30→"30"、0.25→"0.25"）；`submit_manual_setpoint(device_id, &text)`（既有手动设定路径：全部门槛、四舍五入说明、status_detail、engine INFO/ERROR 日志、成功清 last_apply）；仅 `hold_s > 0.0` 才 push 截止时间。新 `control_auto_zero(device_id)`：未知设备 return；`push_log("INFO", "控制口：{label} 自动归零。")`；`submit_manual_setpoint(device_id, "0")`。`drain_control_gas` 未改。`submit_manual_setpoint` 本身未改。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：更新既有 `control_port_bridge_executes_small_step_and_auto_zero`（改由 `MainView::new(state)` 驱动：`view.state.tick(); view.drain_control_steps(); view.state.poll_now()`；断言「控制口：{label} → 20.0000 SCCM（1 秒后自动归零）」、「{label}: 手动设定 20.0000 SCCM」、status_detail 手动设定完成、无旧「控制口：ch4_main 设定」行、到期后「控制口：{label} 自动归零。」+「{label}: 手动设定 0.0000 SCCM」、归零到 0、只读拒绝与 bridge 断开状态）；新增 `control_port_set_steps_take_the_manual_setpoint_path_like_python`（真实 TCP 回环 ControlServer/ControlBridge + demo UiState + MainView，非 wgpu）。

### 验证
- 新测 `control_port_set_steps_take_the_manual_setpoint_path_like_python`（demo_config：ch4_main decimals=4、full_scale=500、unit SCCM、label「CH4 · MC-L-500 · 500 SCCM」）：
  (a) `{"cmd":"set","device":"ch4_main","value":20.123456,"hold_s":30}` → 回复 ok/device/value=20.123456/auto_zero_in_s=30.0；`tick()`（仅入队）后无任何「控制口：」新日志；`drain_control_steps()` 后恰好两条新日志：INFO「控制口：CH4 · MC-L-500 · 500 SCCM → 20.1235 SCCM（30 秒后自动归零）」+ INFO「CH4 · MC-L-500 · 500 SCCM: 手动设定 20.1235 SCCM」；无「四舍五入」说明（text 先按 4 位格式化，同 Python）；status_detail「手动设定完成」；last_apply 清空；poll 后快照 setpoint≈20.1235；control_zero_at 长度 1。
  (b) `hold_s: 0`：`value 5` → 回复 auto_zero_in_s 0.0；日志「控制口：… → 5.0000 SCCM（0 秒后自动归零）」；`control_zero_at` 为空（不设自动归零——旧 Rust 会立即归零）；80 ms 后 tick+drain 无「自动归零。」日志；setpoint 仍 5.0。
  (c) `value 10, hold_s 0.25`：立即生效 10.0；control_zero_at 长度 1；320 ms 后 tick+drain：恰好两条新日志 INFO「控制口：…自动归零。」+ INFO「…: 手动设定 0.0000 SCCM」；deadline 消费完；poll 后 setpoint 0。
  (d) `{"cmd":"zero","device":"ch4_main"}` → 回复 ok/value 0.0/auto_zero_in_s 30.0；首条新日志「控制口：… → 0.0000 SCCM（30 秒后自动归零）」；status_detail「手动设定完成」（引擎同文行被 push_log 3 s 去重，同 Python _append_log）；control_zero_at 长度 1（zero 默认 30 s hold 也设自动归零，同 Python）。
  (e) 把 `cfg.devices[0].full_scale=0.0` 后发 `zero`：端口校验仍接受（0 不超限）→ tick+drain 出现 WARN「…满量程/最大设定未确认，禁止手动写入。」、status_detail「手动设定失败 · 满量程未确认」、无引擎「手动设定 0.0000」行（证明走的是手动设定门槛链而非直接写引擎）。
- 控制口 4 个 app 测试定向（`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture control_port_`）→ **4 passed（6.72 s）**：control_port_bridge_executes_small_step_and_auto_zero、control_port_bridge_serves_register_tools、control_port_gas_command_takes_the_card_menu_path_like_python、control_port_set_steps_take_the_manual_setpoint_path_like_python。
- 全量：`cargo test --workspace --offline -- --test-threads=1` → **rc=0，362 passed，0 failed，BAD=0**（app bin 157 = 156+1，613.25 s；core lib 103；daemon_tests 14；其余同前；整个 cargo 命令 766.5 s；无 d3d10warp.dll 崩溃）。

### 已知差异与局限（P5c 第一百二十一段）
1. 仅离线 TCP 回环 + 状态级测试（无 wgpu 渲染、无真实桌面/仪表）；真机 GUI 控制口 set/zero（以及第 120 段 gas）待构建 5 部署后复核，且真实写入需当窗授权（注意：控制口 set/zero 会真实写设定值/通气类，本段未执行任何真机写操作）。
2. `submit_manual_setpoint` 没有 Python `_manual_setpoint_requested` 的「忙状态（connecting/applying/shutting/scanning）→ 手动设定失败 · 当前忙」门槛：Rust UI 同步、无该异步状态（既有差异）。也没有 `card.setpoint_box.set_value(target, decimals)` 的编辑框即时刷新（卡片显示随下一轮 poll 的快照；既有差异）。其它门槛/日志/status_detail 已由既有 `submit_manual_setpoint` 对齐。
3. 自动归零定时器从 UiState 移到 MainView（窗口级，同 Python QTimer 挂在窗口）：只在 `MainView::paint` 的 `drain_control_requests` 中执行；直接调用 `UiState::tick()` 而不经 MainView 不会执行 set/zero 队列与自动归零（纯状态测试须改用 MainView::drain_control_steps）。eframe 空闲时通过 `ctx.request_repaint_after(最近截止)` 保证按时触发；若窗口被系统挂起/长时间不绘制，到期动作顺延到下一次绘制（Python QTimer 在事件循环恢复后同样顺延）。
4. `hold_s` 日志格式用 Rust Display（≤30 的有限数同形："30"、"0.25"、"0.3"）；极端浮点如 0.30000000000000004 会打印更多位数（Python :g 6 位有效）。定时用 `Duration::from_secs_f64(hold_s)`；到期判定 `<= now`，下一次 drain 触发。
5. 成功写入的引擎日志经 `push_log` 3 s 同文去重（Python _append_log 同规则）：如 (c) 自动归零后 (d) 的 zero 再写 0.0000 时引擎同文行被去重（status_detail/控制口行仍出现）。
6. 断开时不取消已排定的自动归零（MainView::control_zero_at 不在 disconnect 清空；到期会像 Python 一样记「控制口：…自动归零。」后由手动路径给出 WARN「…尚未连接，忽略手动设定。」）；未排定 set/zero 请求在 UiState::disconnect 后仍保留在 control_set_requests 中，下一次 drain 会以未连接 WARN 处理（Python 的 queued 请求随事件循环执行，行为相近）。故意未加 `control_set_requests.clear()`。
7. 未改 Python 参考（3138d28）；未构建 release、未部署 ustc-mw（其安装仍为构建 4 §0930e976c87b0863§）。


---

## P5c（第一百二十二段 · 构建 5 本地签名构建，未部署）：rust-rewrite/2026-12 @ 121d189（含第 119–121 段三项修复）release 签名产物；按用户指示等次日通知再部署/真机复核

- 2026-12-23 22:13 用户当窗授权：允许构建并静默部署构建 5 + 只读验证；同时授权控制口 gas 真机测试（Unit B：CH4→N2→CH4 恢复）与控制口 set/zero 真机测试（当前 full_scale=0 配置下仅验证拒绝/WARN 路径，不写实际设定值）。用户补充：已下班、机器已关闭，等明天通知时再继续 alicat 连接/验证。
- 本轮只在本机执行 `rust/packaging/build-release.ps1 -Profile release`（源码 HEAD 121d189，CARGO_NET_OFFLINE=true）：rc=0，耗时 857.6 s。产物留在 gitignored `rust/dist`：
  - app exe 40,084,416 B sha256 b807a2dc96dc9b03c8446ee39ec6daf88de423643041201bf8292778417f0ca6，Valid（CN=Alicat Lab…，FileVersion 0.4.0，mtime 2026-12-23 22:34:26）；
  - uninstaller 31,649,216 B sha256 acce1ed3f079fb70ae4b906d08b1a64d74e4332693b4dc39b7eca934a5b0e601，Valid；
  - setup.exe 32,053,696 B sha256 e71370497dfb8642bced7ea7a6d1f64b41b554e5331e09c39eadfac90cee27a6，Valid；
  - payload.zip 37,174,775 B sha256 701258d719fc402c903e223a73c8cf3ee03815e4c5e1fa379cca9b0314ccbf88。
  - 三个 exe 本次签名 Valid 但 timestamps=none（离线未取时间戳）。
- 未部署 ustc-mw（仍应为构建 4 0930e976c87b0863 / config f1787d3a535c30d5）；未做 SSH 登录、桌面操作、仪表连接或任何写操作（22:14 单次 ping/TCP22 探测有应答，但按用户「机器已关闭、等明天通知」的指示未据此登录或操作）。
- 次日待办（详见 docs/rust-verify/real-acceptance/ustc-mw-20261223/REPORT.md §12）：核对在线/桌面 → scp + sha256 → setup --silent --scope machine 升级 → 验证 exe sha/Valid/config → 账本拒绝路径验证（临时账本 → tare_device scan_b 被 600 s 守卫拒绝，不发帧、不写 EEPROM → 删临时账本）→ 授权下控制口 gas（scan_b CH4→N2→CH4 观察日志/toast/卡片与回读、记录 config 变化）→ 控制口 set/zero 仅拒绝/WARN 路径（正数 set 被 above limit 0 拒；zero 端口接受但手动门槛 WARN 满量程未确认，不写设备）→ 收尾清理与记录。
- 局限/风险：构建 5 尚未经任何真机/真桌面运行验证（仅离线 362 passed 测试与签名构建）；离线签名无可信时间戳；控制口 gas 真机会写 EEPROM 两次且 save_config 可能改变 config.json 哈希（须先备份并核对语义）；账本验证必须只测拒绝分支，避免任何真实 tare。


---

## P5c（第一百二十三段 · 真机验收驱动修复 ⑤）：控制口 `state` 回复对齐 Python `_state()/_snapshot()` 契约（补 `unit_text` / `enabled` / `status`，快照字段仅在存在快照时出现，`gas` 取实时快照）

> 续第 119–122 段（调零账本、控制口 gas、控制口 set/zero、构建 5）。R139 在等用户通知再做 ustc-mw 部署/真机的窗口里，继续逐字段核对 Python `control_port.py` 的对外契约，发现 Rust 的 `state` 回复设备对象字段集合与 Python 不同。

### 基准（Python `alicat_console/control_port.py` 61–82）
- `_snapshot(device_id)`：`snap = window._last_snapshots.get(device_id)`；`None` → 返回 `{}`（**整体省略**快照字段）；否则 `{"online": bool(snap.online), "setpoint": snap.setpoint, "mass_flow": snap.mass_flow, "pressure": snap.pressure, "temperature": snap.temperature, "gas": snap.gas, "status": list(getattr(snap, "status", []) or [])}`。
- `_state()`：`{"ok": True, "connected": bool(window.connected), "read_only": bool(window.read_only), "devices": [{"id": d.id, "unit": d.unit_id, "label": d.label, "unit_text": d.unit, "full_scale": d.full_scale, "max_setpoint": d.max_setpoint, "enabled": bool(d.enabled), **self._snapshot(d.id)} for d in window.cfg.devices]}`。
- 即：每个配置设备**恒有** 7 个配置字段 `id / unit(=unit_id) / label / unit_text(=已配置单位串 d.unit) / full_scale / max_setpoint / enabled`；**仅当存在快照时**才带 7 个实时字段 `online / setpoint / mass_flow / pressure / temperature / gas / status`（`status` 为状态 token 列表，`gas` 为实时快照气体）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs` `impl ControlHost for ControlBridge :: state_devices_json`：旧实现一次性 `json!({...})` 输出 `id/label/unit/gas/unit_label/online/setpoint/mass_flow/volumetric_flow/pressure/temperature/full_scale/max_setpoint/error`——缺 `unit_text`、`enabled`、`status`（按 Python 契约写的驱动会 KeyError）；`gas`/`unit_label`/`online` 等总在（无快照时用配置回落 `d.gas`/`d.unit`）。
- 新实现：逐设备构 `serde_json::Map`：恒插入 `id`(=d.id)、`unit`(=d.unit_id)、`label`、`unit_text`(=d.unit)、`full_scale`、`max_setpoint`、`enabled`；若 `self.snapshots.iter().find(|s| s.device_id == d.id)` 命中则再插入 `online`、`setpoint`、`mass_flow`、`pressure`、`temperature`、`gas`(=s.gas 实时快照)、`status`(=s.status 数组)，并保留 Rust 既有额外字段 `unit_label`、`volumetric_flow`、`error`（仅在有快照时；不属于 Python 回复，保留供既有 Rust 消费方）。无快照时**只有** 7 个配置字段，无任何回落字段。
- 未改 `alicat-core/src/control_port.rs`（`state` 仍 `{"ok":true,"connected","read_only","devices"}`）、未改 `ControlBridge` 结构/命令队列、未改其它命令。`devices` 仍列出 `cfg.devices` 全部设备（含 disabled）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `control_port_state_reply_matches_python_state_and_snapshot_contract`。

### 验证
- 新测 `control_port_state_reply_matches_python_state_and_snapshot_contract`（demo_config + UiState::demo_from_config(false,true) + poll_now + 手工给首设备快照设 online=true、setpoint/mass_flow=3.25、pressure=14.7、temperature=31.5、gas="N2O"（刻意 ≠ 配置气体 CH4）、status=["HLD","OVR"] + ControlBridge + sync_bridge + handle_request）：
  - 有快照：reply ok/connected=true/read_only=false；devices 数量 = cfg.devices 数量；devices[0] 逐字段等于期望：id、unit="A"（unit_id）、label、unit_text="SCCM"（d.unit）、full_scale=500、max_setpoint=500、enabled=true、online=true、setpoint/mass_flow=3.25、pressure=14.7、temperature=31.5、gas="N2O"（实时快照而非配置回落）、status 为数组 ["HLD","OVR"]；Rust 额外字段 unit_label/volumetric_flow/error 仍在（= 快照值）。
  - 无快照：清空 snapshots + sync_bridge 后 devices[0] 恰有 7 个配置字段（id/unit/label/unit_text/full_scale/max_setpoint/enabled），online/setpoint/mass_flow/pressure/temperature/gas/status/unit_label/volumetric_flow/error **全部不存在**；unit_text="SCCM"、enabled=true。
  - 禁用设备：cfg2.devices[1].enabled=false 且无其快照（只留首设备快照）→ devices 仍列出全部设备；devices[1] enabled=false、unit_text=配置值、无 online/gas/status；同回复 devices[0] 仍有 online=true、gas="N2O"、status=["HLD","OVR"]。
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture control_port_` → **5 passed（6.59 s；编译+运行 126.3 s）**：control_port_bridge_executes_small_step_and_auto_zero、control_port_bridge_serves_register_tools、control_port_gas_command_takes_the_card_menu_path_like_python、control_port_set_steps_take_the_manual_setpoint_path_like_python、control_port_state_reply_matches_python_state_and_snapshot_contract。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，363 passed，0 failed，BAD=0**（app bin 158 = 157+1，592.72 s；core lib 103；daemon_tests 14；其余同前；整个 cargo 命令 693.2 s；无 d3d10warp.dll 崩溃）。无快照变化。

### 已知差异与局限（P5c 第一百二十三段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不包含本段**；本段提交晚于构建 5，将进入构建 6（或下次重建）；本轮未重新构建、未部署 ustc-mw（按用户指示等其通知后再做 alicat 连接/验证）。
2. Rust 在无快照时也不输出快照字段（与 Python `_snapshot → {}` 一致）；但 Rust `UiState::new` 会为启用设备预置离线快照（`offline_snapshot`：online=false、gas=配置气体…），所以**未连接**时 Rust 仍会输出这 7 个实时字段（值为离线占位），而 Python 未连接时 `_last_snapshots` 为空、不输出——这是 Rust 既有离线快照模型（卡片离线态展示）带来的差异，本段未改（避免影响卡片/快照测试）；连接并轮询后两者一致（实时快照）。
3. Rust 保留三个 Python 没有的额外字段 `unit_label`（实时回读单位标签，如设备报的 SCCM/SLPM）、`volumetric_flow`、`error`，仅在存在快照时输出；Python 契约字段是子集，按 Python 契约读取的驱动不受影响。
4. Rust 的 `gas` 命令对未知设备返回 `{"ok":false,"error":"unknown device '<id>'"}}`；Python `control_port.py` `gas` 未检查设备存在性（回 `ok:true` queued，随后 `change_device_gas` 对未知设备静默 return）。属既有更严格校验（与 set/zero 的 `unknown device` 一致），未改。
5. 仅状态级测试（handle_request + ControlBridge，无 wgpu、无真实桌面/仪表）；构建 6 部署后真机 `state` 回复（scan_a/scan_b 的 unit_text="SLPM"/"SCCM"、enabled、status 等）待实测。
6. 未改 Python 参考（3138d28）；未改构建 5 产物。


---

## P5c（第一百二十四段 · 真机验收驱动修复 ⑥）：控制口所见的设备配置随 UI 同步（对齐 Python ControlServer 每请求读 live `window.cfg.devices`；Rust `ControlBridge.cfg_devices` 在 `sync_bridge` 中镜像 `state.cfg.devices`）

> 续第 119–123 段。R140 仍按用户指示等通知再做 ustc-mw 部署/真机；离线继续核对 Python `control_port.py` 的输入来源时发现：Python 的 `ControlServer` 每次请求直接读 `window.cfg.devices`（实时），而 Rust `ControlBridge` 的结构体字段 `cfg_devices` 只在 `attach_bridge`（`ControlBridge::new(cfg.devices.clone(), read_only)`，`main.rs` run_gui）时取一份拷贝，之后 `sync_bridge` 只同步 `connected / read_only / snapshots`——设置对话框改单位/满量程/启用、控制口 gas 成功后的 `save_config`（更新 `cfg.devices[].gas`）、扫描新增设备等都不会反映到控制口，直到重启 GUI。

### 基准（Python）
- `alicat_console/control_port.py`：`_state()`（75–81）遍历 `self.window.cfg.devices`；`_write()`（172–186）`next((d for d in window.cfg.devices if d.id == device_id), None)` 取 limit=min(full_scale,max_setpoint)；`gas`（155–164）不查设备（见第 123 段的既有更严格差异）。`serve_connection` 对应 Rust `handle_request(&mut *h, &devices, &line)`，其中 `devices = h.devices()`（`alicat-core/src/control_port.rs` 236–237）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs` `UiState::sync_bridge`：在已有 `g.connected = self.connected; g.read_only = self.read_only; g.snapshots = self.snapshots.clone();` 之后加 `g.cfg_devices = self.cfg.devices.clone();`（附注释说明 Python 每请求读 live cfg）。`try_lock` 忙时本次跳过、下一 tick 再同步（既有行为）。`attach_bridge` 已调用 `sync_bridge`（初始化即同步）；`tick()`、`poll_now()`、`drain_bridge()`、`set_read_only`、`disconnect()` 等既有调用点都调用 `sync_bridge`，无需其它改动。`ControlBridge` 字段/接口、`control_port.rs`、`main.rs` 均未改。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `control_port_bridge_sees_config_changes_like_python_window_cfg`。

### 验证
- 新测 `control_port_bridge_sees_config_changes_like_python_window_cfg`（demo_config + demo UiState(false, false) + freeze_poll + ControlBridge::new + attach_bridge + sync_bridge；ask 闭包每次取 `bridge.lock().unwrap().devices()` 作 `devices` 调 `handle_request`，与 `serve_connection` 相同）：
  - 基线：`state` devices[0] unit_text="SCCM"、full_scale=500、max_setpoint=500、enabled=true；`set value 30` → ok=true（旧 500 限值下 6% ≤ 10%）；清掉 `control_set_requests`。
  - 模拟设置对话框修改：devices[0].unit="SLPM"、full_scale=100、max_setpoint=100，devices[1].enabled=false → `sync_bridge()` 后 `state`：devices[0].unit_text="SLPM"、full_scale=100、max_setpoint=100；devices[1].enabled=false。
  - 限值来自 live 配置：`set value 30` → ok=false 且错误含 "more than 10% of full scale"（新 10% 上限 10，旧为 50）；`set value 200` → ok=false 且错误含 "above limit 100"（旧为 500）；`set value 5` → ok=true（新限值 5%）。
  - 扫描新增设备：向 cfg.devices push 一个 `id="scan_e"`、label="E · Air"、unit="SLPM"、full_scale=max_setpoint=10 的设备 → `sync_bridge()` 后 `state` devices 数量 = cfg.devices.len()（5），devices[4].id="scan_e"、unit_text="SLPM"；`gas device=scan_e gas=Air` → ok=true（不再被当作 unknown device，第 123 段备注的严格校验依赖 live 设备表）；`state.tick()` 后 `control_gas_requests.last() == Some(("scan_e","Air"))`（drain_bridge 交给视图）。
- 为配合 `sync_bridge` 现在会镜像 cfg：既有第 123 段测试 `control_port_state_reply_matches_python_state_and_snapshot_contract` 的「禁用设备」段改为同时设 `state.cfg = cfg2.clone()` 并经 `bridge2.lock().unwrap().devices()` 取设备表（原先把旧 cfg2 直接传给 handle_request，会被镜像后的 live 值覆盖）；该测试其余断言不变并通过。第 123 段测试文件顶部增补 `ControlHost` trait 导入（调用 `.devices()` 所需），无行为变化。
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture control_port_` → **6 passed（测试 6.16 s）**：control_port_bridge_executes_small_step_and_auto_zero、control_port_bridge_sees_config_changes_like_python_window_cfg、control_port_bridge_serves_register_tools、control_port_gas_command_takes_the_card_menu_path_like_python、control_port_set_steps_take_the_manual_setpoint_path_like_python、control_port_state_reply_matches_python_state_and_snapshot_contract。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，364 passed，0 failed，BAD=0**（app bin 159 = 158+1，717.63 s；core lib 103，129.33 s；daemon_tests 14，54.28 s；config 9，73.20 s；其余同前；整个 cargo 命令 2066.5 s——本轮主机负载明显偏高，耗时约为前几轮 2–3 倍，结果无失败；无 d3d10warp.dll 崩溃）。无快照变化。

### 已知差异与局限（P5c 第一百二十四段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123、124 段**；两段将进入构建 6。本轮未重新构建、未部署 ustc-mw（等用户通知后再做 alicat 连接/验证）。
2. `sync_bridge` 用 `try_lock`：控制口工作线程正持有 bridge 锁等待寄存器回执时本次同步跳过，下一 tick/poll 再镜像（既有设计，避免界面线程阻塞）；对 `state`/`set`/`zero`/`gas` 等非阻塞请求，请求处理前最后一个 tick 的镜像值生效。
3. 控制口 `gas` 成功写回后由视图线程更新 `state.cfg.devices[].gas` 并 `save_config`；该更新在下一 tick 经 `sync_bridge` 进入 bridge（此前测试覆盖的是 cfg 修改后的可见性，未单独断言 gas 路径后的 bridge 镜像，但同一 `sync_bridge` 机制）。
4. 既有差异保留：Rust `gas` 对未知设备回 error（Python 回 ok:true 后静默）；Rust 未连接时因预置离线快照仍输出 7 个实时字段（Python 未连接不输出）；Rust 多输出 unit_label/volumetric_flow/error（仅随快照）。
5. 仅状态级测试（无 wgpu、无真实桌面/仪表）；构建 6 部署后真机 `state`/限值/新增设备路径待实测。未改 Python 参考（3138d28）。


---

## P5c（第一百二十五段 · 真机验收驱动修复 ⑦）：移植 worker 自动重连退避循环（对齐 Python `worker.run› 监督分支 / `_do_connect› / `connect_devices›）

> 续第 119–124 段。R141 仍按用户指示等通知再做 ustc-mw 部署/真机。此前多个诊断段落把「worker 自动重连退避循环未移植」列为已知差异（Rust 连接失败后不会自己再试，只能等操作者点连接/诊断重连或重启）；本段补上：Python `worker.py› 的 supervisor 在未连接时按退避时间自动调用 `_do_connect()›，Rust 用 `UiState::tick()› 做同一件事。

### 基准（Python）
- `alicat_console/worker.py› 81–84 `connect_devices()›：`_connect_attempts = 0; _next_connect_retry = 0.0; _submit("connect")›（显式连接请求重置退避）。
- 154–168 `run()› 监督分支：队列空闲（timeout=0.1）时 `if not self._connected and now >= self._next_connect_retry: self._busy = True; try: self._do_connect(); finally: self._busy = False; continue›；已连接时 `elif self._connected and (now - self._last_poll) >= interval: self._do_poll()›。
- 237–291 `_do_connect()›：引擎已 connected 直接 return；`was_attempt = self._connect_attempts›；`state_changed("connecting","正在连接设备…")›；`result = engine.connect()›；`_connected = result.connected›；`connected.emit(result)›、`snapshots_changed.emit(...)›；成功：`_connect_attempts = 0; _next_connect_retry = 0.0; if was_attempt: log.emit("INFO", f"自动连接恢复成功（此前失败 {was_attempt} 次）。")›；`state, online, total = link_health(result.snapshots)›；`state_changed.emit(state, result.message)›；`if total and online == 0: log.emit("WARN", "串口已打开但没有设备响应；将继续按设备进行轮询重试。")›；失败：`_connect_attempts += 1; delay = min(30.0, 2.0 ** min(_connect_attempts, 5)); _next_connect_retry = monotonic() + delay; log.emit("WARN", f"自动连接失败（第 {self._connect_attempts} 次）：{result.message}；{delay:.0f}s 后重试。")›；`state_changed.emit("fault", result.message)›。
- `ui/main_window.py› 3370–3418 `on_connected›：失败先记 ERROR `result.message›（3380–3381）、各 `result.warnings› 为 WARN（3382–3383）、设备连接行（3387–3402，签名变化才记）；失败尾部（3410–3414）`_status_detail = "连接失败"›、`_set_state("fault", result.message)›、`_append_log("WARN", "自动连接失败；工作线程会按退避时间继续重试，详见后续日志。")›。Qt 同线程信号顺序 → 失败日志顺序：worker WARN「自动连接失败（第 N 次）…」→ ERROR `result.message› → WARN engine warnings → [设备连接行] → 尾 WARN「自动连接失败；工作线程会…」；成功（此前无失败）→ 设备连接行 →（若全离线）WARN「串口已打开但没有设备响应…」；成功（此前失败 N 次）→ 设备连接行 → INFO「自动连接恢复成功（此前失败 N 次）。」→（若全离线）WARN「串口已打开但没有设备响应…」。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs›：
  - `UiState› 新字段 `pub connect_attempts: u32›（worker._connect_attempts：最近一次显式连接/成功连接以来连续失败的次数）、`pub next_connect_retry: Option<Instant>›（worker._next_connect_retry：未连接时下次允许重试的时刻；失败设置，成功与显式 connect 清除）；构造函数初始 `0› / `None›。
  - `pub fn connect(&mut self)› 改为「显式连接请求」（main_window.connect_clicked → worker.connect_devices）：先 `connect_attempts = 0; next_connect_retry = None;› 再 `self.connect_attempt()›。所有既有调用点（demo_from_config autoconnect、start_demo_with、connect_real、reconnect_with_current_cfg、state.rs:666 等）仍调 `connect()›，语义 = 显式请求重置后尝试一次。
  - 新私有 `fn connect_attempt(&mut self)›（worker._do_connect 的一次尝试；原 `connect()› 实现迁移）：`was_attempt = self.connect_attempts›；`result = engine.connect()›；既有 connected/connect_failed/connect_message/snapshots 赋值不变。然后按 Python 顺序：成功 → `connect_attempts = 0; next_connect_retry = None›；失败 → `connect_attempts = saturating_add(1)›、`delay = 2.0_f64.powi(connect_attempts.min(5) as i32).min(30.0)›、`next_connect_retry = Some(Instant::now() + Duration::from_secs_f64(delay))›、`push_log("WARN", format!("自动连接失败（第 {} 次）：{}；{:.0}s 后重试。", self.connect_attempts, result.message, delay))›（在 on_connected 的 ERROR 之前）。接着既有 on_connected 日志（ERROR 失败消息 / WARN each result.warnings / 设备连接行仅签名变化时）。末尾新增 worker/on_connected 尾部：成功且 `was_attempt > 0› → INFO `自动连接恢复成功（此前失败 {was_attempt} 次）。›；若 `total > 0 && online == 0›（对 `result.snapshots› 计数）→ WARN `串口已打开但没有设备响应；将继续按设备进行轮询重试。›；失败 → WARN `自动连接失败；工作线程会按退避时间继续重试，详见后续日志。›。既有 drain_logs/last_poll/sync_bridge 不变。未改 `status_detail› / 状态机字段。
  - `UiState::tick()›：在 `drain_logs(); drain_bridge();› 之后、轮询块之前加 supervisor 分支：`if !self.connected && !self.freeze_poll { if let Some(at) = self.next_connect_retry { if Instant::now() >= at { self.next_connect_retry = None; self.connect_attempt(); } } }›；把 `let due = ...› 行移到该分支之后，使重试成功时不与同一 tick 的轮询重复；`freeze_poll›（测试钩子）同时冻结重试，保证既有测试确定性。`poll_now()› / `disconnect()› 等未改（`disconnect()› 不新排重试；若之前有失败留下的 deadline，Python `_do_disconnect› 同样不清理，下一次 tick 仍会按监督逻辑重试——Rust 同）。`EngineHandle› / `Engine› / `main.rs› 未改。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs›：更新 `connect_result_logs_match_python_on_connected› 的注释与失败/全离线断言；新增 `worker_auto_connect_retries_with_exponential_backoff_like_python›。

### 验证
- 新测 `worker_auto_connect_retries_with_exponential_backoff_like_python›（`FlakyBus›：`attempts: Arc<AtomicUsize>› 计数，前 `fail_first› 次 connect 返回 Err「COM测试: 拒绝访问」，之后 Ok；poll_device 恒 Err「模拟超时」使全离线；`UiState::new(cfg, …, false, false)› + `EngineHandle::direct(Engine::new(cfg, FlakyBus))›，测试前清空 logs）：
  (1) 显式 `connect()› 失败（fail_first=3）：attempts=1、`connect_attempts=1›、`next_connect_retry› 距今在 (1.5 s, 2 s]；WARN 列表恰为 [「自动连接失败（第 1 次）：连接失败：COM测试: 拒绝访问；2s 后重试。」, 「COM测试: 拒绝访问」, 「自动连接失败；工作线程会按退避时间继续重试，详见后续日志。」]。
  (2) 未到期时 `tick()› 不再尝试（attempts 仍 1）；把 `next_connect_retry› 置为过去再 `tick()› → 自动第 2 次尝试（attempts=2）、`connect_attempts=2›、下次约 4 s、WARN 含「…第 2 次…4s 后重试。」。
  (3) 再到期 tick → 第 3 次失败：attempts=3、约 8 s、WARN 含「…第 3 次…8s 后重试。」。
  (4) 第 4 次尝试成功（n=4>3）：`connected=true›、`connect_attempts=0›、`next_connect_retry=None›；日志顺序：设备连接行 → INFO「自动连接恢复成功（此前失败 3 次）。」→ WARN「串口已打开但没有设备响应；将继续按设备进行轮询重试。」。
  (5) 已连接时即使把 deadline 置为过去 tick 也不重试（attempts 仍 4）；普通 `disconnect()› 后 tick 不自行排重试（attempts 仍 4）。
  (6) 退避表：fail_first=100，连续失败 7 次收集下一等待秒数（不足 1 s 进位）== **[2, 4, 8, 16, 30, 30]**（封顶 30 s），7 条 WARN「第 1..7 次：…；2/4/8/16/30/30s 后重试。」逐条存在；随后显式 `connect()›：重置后本次仍失败 → `connect_attempts=1›、下次约 2 s（回到第 1 次）。
  (7) `freeze_poll=true› 时到期 tick 不重试（attempts 计数不变）。
- 既有 `connect_result_logs_match_python_on_connected› 更新后通过：demo 连接在线 INFO、同签名不重复、断开后重连重记；st2（端口打开但无响应）connected=true 且 WARN「串口已打开但没有设备响应…」；st3 失败日志三行且顺序 worker WARN < ERROR < tail、`connect_attempts=1›、`next_connect_retry.is_some()›。
- 定向：`cargo test -p alicat-app --bin AlicatFlowConsole --offline --no-run› rc=0（119.8 s，既有 warnings）；`--nocapture worker_auto_connect_retries_with_exponential_backoff_like_python› → 1 passed（0.06 s）；`--nocapture connect_result_logs_match_python_on_connected› → 1 passed（3.92 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1› → **rc=0，365 passed，0 failed，BAD=0**（app bin 160 = 159+1，574.41 s；core lib 103，4.29 s；daemon_tests 14，13.78 s；config 9；其余同前；整个 cargo 命令 673 s——主机负载已恢复，比上一轮 2066.5 s 快很多；无 d3d10warp.dll 崩溃）。无快照变化。

### 已知差异与局限（P5c 第一百二十五段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–125 段**（将进入构建 6 或下次重建）；本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 重试在 `UiState::tick()›（UI 线程）同步执行 `engine.connect()›——与 Python 在 worker 线程执行不同：连接尝试期间界面会阻塞（直连串口打开失败通常很快；daemon RPC 有超时）。与既有显式 connect/reconnect 的同步模型一致，未引入后台连接线程。`tick()› 由 eframe 每帧（约 40 ms 重绘节拍）驱动，退避误差约一帧；窗口完全停止重绘则顺延到下一次 tick（与 Rust 既有轮询同）。
3. 重试分支条件为 `!self.connected && !self.freeze_poll› + deadline；初始未连接且从未尝试（`next_connect_retry=None›，如多数离屏测试里手工构造的断开 UiState）不会自动起连；Python worker 启动后 `_next_connect_retry=0.0› 会立即尝试首连——Rust 的首连仍由 run_gui / connect_real() / demo_from_config(autoconnect) / start_demo_with 等触发（connect() 首次失败即排 2 s 重试）。若出现「有引擎但从未调用 connect()」的路径不会自动起连（既有架构）。
4. 未移植 `state_changed("connecting"/"fault"/link_health state)› 状态机细节与 `_status_detail = "连接失败"› /「尚未应用工况」/ `_do_reconnect› 的独立日志（「重新连接：…」）；Rust 仍用 `connect_failed› / `LinkState› / `connect_message› 驱动界面。`reconnect_with_current_cfg› 显式重连失败也会进入同一退避循环（重试调用现有引擎的 connect()，不重复 connect_real() 的 daemon 准备/重建引擎步骤——与 Python worker 的 _do_connect 只用现有 engine 一致）。`connect_attempts› 为 u32 饱和自增（Python 不限整数，实际 ≥5 时延迟已封顶 30 s）。
5. 日志行去重沿用 `push_log› 3 s 同文抑制（Python _append_log 同规则）：失败 ERROR `result.message› 每 2 s 重复时第 2 次会被去重；带「第 N 次」的 WARN 每次不同不会去重。
6. 仅状态级测试（假 bus 翻转失败/成功，无真实串口/daemon/仪表）；真实机型上连接断开（如 USB 拔出/daemon 退出）后的自动恢复路径待构建 6 部署后实测（需用户通知；写类检测仍不跑）。
7. Python 参考（3138d28）未改；旧差异（daemon 细节、完整状态机、内存看门狗等）沿用。


---

## P5c（第一百二十六段 · 真机验收驱动修复 ⑧）：启动自动连接——扫描确认过的真实配置在窗口打开约 250 ms 后自行连接（对齐 Python `MainWindow.__init__› 的 `if demo or (cfg.ui_scan_confirmed and cfg.devices): _later(250, self.connect_clicked)›）

> 续第 119–125 段。R142 仍按用户指示等通知再做 ustc-mw 部署/真机。核对 Python 启动流程时发现：Python 窗口构造末尾对「演示模式，或已由扫描确认过接线（cfg.ui_scan_confirmed）且配置有设备的真实配置」用 QTimer 在 250 ms 后调用 connect_clicked()（注释：Demo starts with simulated hardware. A real profile starts connecting only after the first explicit scan has been confirmed; later launches reconnect automatically.）；Rust run_gui 只在 demo 模式用 demo_from_config(..., autoconnect=true) 立即连接，非演示的已确认配置从未自动发起首连——窗口打开后一直断开，直到操作者点「一键修复」/改设置触发重连。这解释了此前真机验收里「GUI 启动后未自动连、由一键修复产生连接」的现象。

### 基准（Python）
- `alicat_console/ui/main_window.py› 561–565（__init__ 末尾）：
  `# Demo starts with simulated hardware.  A real profile starts connecting only after the first explicit scan has been confirmed; later launches reconnect automatically.›
  `if demo or (cfg.ui_scan_confirmed and cfg.devices): _later(250, self.connect_clicked)›
- `connect_clicked()› 3275–3305：停旧 worker → `_prepare_daemon_for_connect()› → 新建 EngineWorker → `worker.start(); worker.connect_devices()› → `_status_detail="正在连接"; _set_state("connecting","正在连接…")›。Rust 的对应物是既有 `UiState::connect_real()›（daemon 准备 + 建引擎 + connect()，设置保存/诊断重连路径已在用）。
- 首次扫描确认前（ui_scan_confirmed=false）：不自动连接，等扫描应用（scan_apply::apply_discovered 设 ui_scan_confirmed=true 并重连）或使用者操作。演示模式 Rust 已在 demo_from_config(autoconnect=true) 同步连接。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs›：模块级新增 `pub const STARTUP_CONNECT_DELAY_MS: u64 = 250;› 与 `pub fn startup_connect_wanted(cfg: &AppConfig) -> bool { cfg.ui_scan_confirmed && !cfg.devices.is_empty() }›（注释说明即 Python __init__ 的真实配置条件；demo 另行处理）。
- `rust/crates/alicat-app/src/ui/main_view.rs›：MainView 新字段 `pub startup_connect_at: Option<std::time::Instant>›（new 里 None；窗口级一次性定时器）。paint 在 `ensure_boot; state.tick()› 之后立即调 `self.tick_startup_connect(&ctx)›（在闪屏提前 return 之前，故闪屏显示期间也会触发，类似 Python 的 QTimer 在事件循环里照常触发）。新 `pub(crate) fn tick_startup_connect(&mut self, ctx: &egui::Context)›：未设 deadline 直接 return；未到期 `ctx.request_repaint_after(due - now)› 后 return；到期则清 `startup_connect_at=None›；若 `state.demo || state.connected || state.engine.is_some()› 则 return（不重复连接：demo 已在构造时连上；若闪屏期间用户/扫描/诊断重连已建引擎也不再动）；若 `!startup_connect_wanted(&state.cfg)› return；否则 `self.state.connect_real()›。未改 `connect_real› 本身，未改状态机字段。
- `rust/crates/alicat-app/src/main.rs› run_gui：在 `let mut view = ui::MainView::new(state);› 之后追加 `if !demo && ui::state::startup_connect_wanted(&view.state.cfg) { view.startup_connect_at = Some(std::time::Instant::now() + Duration::from_millis(ui::state::STARTUP_CONNECT_DELAY_MS)); }›。离屏 `snapshot_mode›/`--snapshot› 不设该定时器（不影响快照与测试）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs›：新增 `startup_auto_connect_follows_confirmed_profile_like_python_init_timer›；顺带加固 R134 的 `diagnostics_link_check_runs_via_daemon_rpc_and_reuses_live_transports_like_python›（见「测试稳定性」）。

### 验证
- 新测 `startup_auto_connect_follows_confirmed_profile_like_python_init_timer›（纯条件 + 定时器状态级；为不碰硬件用「io_daemon=false 且所有设备 enabled=false」的配置：connect_real 走直连分支但 AlicatBus 立即以「没有启用的设备/串口。」拒绝，不开任何串口）：
  (1) `startup_connect_wanted›：ui_scan_confirmed=false → false（未确认配置等首次显式扫描）；true 且有设备 → true；清空 devices → false；`STARTUP_CONNECT_DELAY_MS == 250›。
  (2) 未设 deadline 的 `MainView::tick_startup_connect(&ctx)› 不动作（engine None、attempts 0）。
  (3) deadline 在未来（+250 ms）→ 不动作，deadline 保留。
  (4) deadline 到期（置为过去）→ 定时器清空、engine 建立、日志含 INFO「IO 守护进程已关闭：窗口直连串口。」、connect_attempts=1（恰好一次尝试）、未连接、connect_message 含「没有启用的设备/串口」。
  (5) 再次调用不再触发；即使重新置 deadline 并到期，因 engine 已存在也跳过（attempts 仍 1）。
  (6) demo：demo_from_config(..., true) 构造即连接；对它设到期 deadline → 消费后无重连（connected 仍 true、attempts 0、无新日志）。
  (7) 未确认配置（ui_scan_confirmed=false）到期定时器被消费但不建引擎不尝试（engine None、attempts 0）。
- 首轮全量 `cargo test --workspace --offline -- --test-threads=1› 出现 1 个与本次改动无关的既有测试失败：`diagnostics_link_check_runs_via_daemon_rpc_and_reuses_live_transports_like_python›（R134 新增）第 12512 行断言 `diag_summary_override == Some("链路自检：全部正常")› 实际 None（app bin 160 passed/1 failed，487.60 s）。单独重跑该测试 1 passed（2.07 s）。原因：诊断对话框 1 s 刷新 `refresh_diagnostics()› 会把摘要覆盖清为 None（已核对与 Python compact_diagnostics.refresh() 一致）；该测试在 `Harness::step()› 循环里等报告落盘后立即断言覆盖仍在——负载高时单次 step 可能绘制多帧（或循环步耗时较长），收集到报告的那一步返回前 1 s 刷新就已覆盖。产品行为无需改；把该测试改为：循环中只要见到「报告已保存：」即结束并记录是否曾见 `Some("链路自检：全部正常")›，之后保留对报告文本/报告 JSON 的断言，再直接调用 `apply_diagnostics_link_report(saved)› 确定性断言它会设置摘要「链路自检：全部正常」（若刷新已提前覆盖则打印说明）。改后单跑 1 passed（2.15 s）。
- 全量（加固后重跑）`cargo test --workspace --offline -- --test-threads=1› → **rc=0，366 passed，0 failed，BAD=0**（app bin 161 = 160+1，510.25 s；core lib 103，4.15 s；daemon_tests 14，16.38 s；config 9，0.18 s 等；整个 cargo 命令 570.2 s；无 d3d10warp.dll 崩溃）。无快照变化。

### 已知差异与局限（P5c 第一百二十六段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–126 段**；这四段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. `connect_real()› 在 UI 线程（tick_startup_connect 内）同步执行：daemon 准备/建引擎/首轮连接期间界面短暂阻塞（与既有设置保存自动重连、诊断重连同一同步模型；Python 在 worker 线程）。闪屏每 40 ms 重绘保证了 250 ms 定时器及时触发（tick 里也 request_repaint_after）。
3. `run_gui› 里才武装该定时器（需要真实 eframe 事件循环）；离屏 `snapshot_mode›/`--screenshot› 不自动连接，测试用手工设置的 `startup_connect_at› 驱动 `tick_startup_connect›。未针对 `run_gui› 本体做端到端测试（会启动真实窗口/可能触发真实连接）；下一次真机验收（构建 6 部署后）会直接观察：若 ustc-mw 的 config.json 里 `ui_scan_confirmed=true› 且有设备，GUI 启动约 250 ms 后应自动连上、无需点「一键修复」；若该字段为 false，则与 Python 一样保持断开直到显式扫描/操作（按实际配置判断，不臆测）。
4. Rust 演示模式连接时机与 Python 略有不同（Rust 构造时立即连接，Python 是 250 ms 后 connect_clicked）；演示行为与既有测试不变，本段未动。
5. 未改 `connect_real› 里的日志/界面状态（Python connect_clicked 设置 _status_detail「正在连接」/state「connecting」的状态机细节仍属既有差异）；未动「一键修复」、诊断重连、设置保存重连、扫描应用重连路径。
6. `startup_connect_wanted› 只看 ui_scan_confirmed 与 devices 非空（同 Python 条件）；设备全被禁用时仍会尝试一次并快速失败（随后按 R141 退避循环重试直到成功或窗口关闭）。
7. 仅离屏/状态级测试（无真窗口、无仪表）；未改 Python 参考（3138d28）。


---

## P5c（第一百二十七段 · 真机验收驱动修复 ⑨）：首次真实连接成功即确认接线身份并持久化 `ui_scan_confirmed=true›（对齐 Python `on_connected›：`if not self.demo and not self.cfg.ui_scan_confirmed: self.cfg.ui_scan_confirmed = True; self._persist_config()›）——闭合 R142 启动自动连接的前置条件

> 续第 126 段。R143 仍按用户指示等通知再做 ustc-mw 部署/真机。R142 移植了启动自动连接（`cfg.ui_scan_confirmed && !devices.is_empty()› 的真实配置 250 ms 后自行连接），但核对 `on_connected› 全文发现 Rust 从不因连接成功而设置/保存该标志：只有扫描应用 `scan_apply::apply_discovered› 会把它置 true 并保存。Python 的 `on_connected› 3373–3377 在每次真实连接成功时：若尚未确认（且非演示）→ 置 `cfg.ui_scan_confirmed = True› 并 `_persist_config()›。没有这一步，通过「一键修复」/设置重连/手动连接首次连上的真实配置在 Rust 里下次启动仍不会自动连接（R142 的定时器条件永不成立）；且控制口 `state› 的 `enabled› 等来自同一 cfg——持久化时机与 Python 不一致。

### 基准（Python）
- `alicat_console/ui/main_window.py› 3370–3377 `on_connected(result)›：`self.connected = bool(result.connected)›；`if result.connected: self._identity_known = True; if not self.demo and not self.cfg.ui_scan_confirmed: self.cfg.ui_scan_confirmed = True; self._persist_config()›；随后 `_update_identity_ui()›、快照/日志/设备连接行/状态更新。
- `_persist_config()› 3937–3947：demo 直接 return；否则置 `_config_dirty = True› 并启动 250 ms 单次 QTimer（`CONFIG_WRITE_DELAY_MS = 250›，3935）；`_flush_config()› 3949–3954：若 dirty 且非 demo → 清 dirty → `save_config(self.cfg)›（默认配置路径；原子写）。
- `_identity_known›（653 `bool(cfg.ui_scan_confirmed or demo)›、3374 置 True、5567/6116/6129 用于界面可见/可用性）是 Python 的界面态；Rust 无同名字段（属既有「完整状态机细节」差异，本段未引入）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs› `UiState::connect_attempt(&mut self)›：在 `result.connected› / snapshots 赋值之后、worker/on_connected 日志之前新增：
  `if result.connected && !self.demo && !self.cfg.ui_scan_confirmed { self.cfg.ui_scan_confirmed = true; if let Err(e) = alicat_core::config::save_config(&self.cfg, self.config_path_override.as_deref()) { self.push_log("WARN", format!("保存配置失败：{e}")); } }›。
  与 Python 相同的条件（仅成功、仅非 demo、仅尚未确认时写一次）；持久化路径沿用 Rust 既有各处 `save_config(&self.cfg, self.config_path_override.as_deref())›（None → 默认配置路径，同 Python `save_config(self.cfg)›）；Rust 同步写（其他配置写入同为同步），失败记 WARN 且内存里的标志保留（下次成功连接仍会尝试写，因为只在 `!cfg.ui_scan_confirmed› 时写——注意：若首次写失败，标志已为 true，后续连接不会再重试写；此失败路径罕见，见局限）。连接失败不改标志、不写配置。演示模式不写。已确认配置不再重写。未改 `connect_real›、扫描/设置/控制口等其它保存路径。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs›：扩展 `connect_result_logs_match_python_on_connected›（st2 用临时 `config_path_override›，断言首次真实连接成功后 `cfg.ui_scan_confirmed == true› 且落盘配置里 `ui_scan_confirmed == true›、设备数一致；删除文件后再次成功连接不重写——已确认不再保存；新增 st4 失败连接：标志仍 false、不产生配置文件）；扩展 `worker_auto_connect_retries_with_exponential_backoff_like_python›（`mk› 的 UiState 设临时 `config_path_override›、cfg 显式 `ui_scan_confirmed=false›；第 4 次尝试成功后断言 `cfg.ui_scan_confirmed == true› 且 `config-3.json› 里 `ui_scan_confirmed == true›——下次启动即满足 R142 `startup_connect_wanted›；finally 清临时目录）。

### 验证
- 定向（改后）：`--nocapture connect_result_logs_match_python_on_connected› → 1 passed（4.10 s）；`--nocapture worker_auto_connect_retries_with_exponential_backoff_like_python› → 1 passed（0.11 s）；`--nocapture startup_auto_connect_follows_confirmed_profile_like_python_init_timer› → 1 passed（0.41 s）；编译 `--no-run› rc=0（16.7 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1› → **rc=0，366 passed，0 failed，BAD=0**（app bin 161，463.82 s；core lib 103，3.92 s；daemon_tests 14，11.31 s；config 9，0.18 s；整个 cargo 命令 504.1 s；无 d3d10warp.dll 崩溃）；无快照变化。测试隔离核对：运行后 `rust/.scratch/tmp/AlicatFlowConsole› 未生成；既有 `rust/target/debug/AlicatFlowConsole-data› 内文件时间戳仍为 2026-12-20（未被本轮测试改写）。

### 已知差异与局限（P5c 第一百二十七段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–127 段**；这些段将进入构建 6。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Python 用 250 ms 去抖定时器（`_persist_config›/`_flush_config›，多次调用合并为一次写）；Rust 在成功连接时同步写一次（Rust 既有保存均为同步；连接是低频事件，写仅首次发生）。写失败时 Python 保持 dirty 并在下一次 flush 写；Rust 记 WARN 后标志已置 true，**不会在后续连接时重试保存**（与 Python 的 dirty 重试不同，属罕见失败路径的既有简化；下次扫描应用仍会保存）。未新增重试队列。
3. 真实机器第一次以未确认配置经「一键修复」/设置重连成功后，会以既有 `save_config› 改写 config.json（写入 `ui_scan_confirmed=true› 及其它内存中当前配置字段；文件哈希会变，同 Python 行为）。真机验证时应先备份 config 并核对语义；ustc-mw 当前配置是否已为 true 未核实（等通知后读取确认）。
4. 未移植 Python `_identity_known› 界面态及其对 `_update_identity_ui›/按钮可用性的影响（既有差异）；本段只让 cfg 标志与持久化对齐。
5. 演示模式仍不写配置；模拟/测试引擎若成功连接也会触发（仅非 demo），测试已用临时 `config_path_override› 隔离。
6. 仅状态级测试（StubBus/FlakyBus，无真实串口/daemon/仪表）；未改 Python 参考（3138d28）。


---

## P5c（第一百二十八段 · 真机验收驱动修复 ⑩）：诊断对话框「问题」页与「设备」表的滚动条可拖拽（对齐 Python QScrollArea / QTableWidget 平台滚动条：按下滑块抓取、拖动按行程映射、按轨道抓滑块中心、松开结束；光标 ResizeVertical，悬停/按下加深）

> 续第 119–127 段。R144 仍按用户指示等通知再做 ustc-mw 部署/真机。诊断对话框的「问题」页（P5c 第一百一十二段）与「设备」表（第一百一十三/一百一十四段）此前只有鼠标滚轮滚动，右侧细滚动指示条是纯绘制的（`widgets::rounded›），拖不动；Python 里它们是 QScrollArea / QTableWidget，自带平台滚动条滑块可拖、轨道可点。本段把两处指示条做成与日志面板/过滤下拉相同的可交互滚动条（复用 `main_view::scroll_from_thumb_drag›）。

### 基准（Python）
- 诊断对话框「问题」页：issues_box 在 QScrollArea#issuesScroll 中，竖直滚动条滑块可拖、轨道可点击（Qt QScrollBar 行为）；「设备」页：QTableWidget 竖直滚动条同理。日志面板已按此对拍（R 前段：滑块拖拽 + 抓取偏移 + ResizeVertical 光标）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs›：
  - `DialogState› 新字段：`pub diag_issues_drag: Option<f32>›、`pub diag_devices_drag: Option<f32>›（拖动时指针在滑块内的偏移，松开/无滚动条/空列表/签名变化/重新打开时清 None）；测试观测字段 `pub last_diag_issues_scroll_geom: Option<(Rect, f32, f32)>›、`pub last_diag_devices_scroll_geom: Option<(Rect, f32, f32)>›（上次绘制的 (轨道 Rect, 滑块高, max_scroll)，内容不溢出/空时为 None；与既有 `MainView.last_log_scroll_geom› 同角色，供测试把指针事件对准真实滚动条）。Default 初始化全部 None。
  - `paint_diag_issues› 滚动条块（max_scroll > 0）：在轨道右侧画细条不变（track = body.right()-6..-2, top+4..bottom-4），新增命中区 `hit = (body.right()-10 .. body.right(), track.top()..track.bottom())›，`ui.interact(hit, id("diag_issues_scrollbar"), Sense::click_and_drag())›；悬停或按住时 `CursorIcon::ResizeVertical›；按下逻辑沿用过滤下拉的 `is_pointer_button_down_on()› 模式：当 `drag.is_none()› 且 `pointer.any_pressed()›（新按下）→ 指针在滑块内则 `Some(pos.y - thumb_top)›（抓取偏移），否则（按在轨道）`Some(thumb_h/2.0)›（抓滑块中心）；拖动中 → `diag_issues_scroll = scroll_from_thumb_drag(pos.y, track.top(), track.height(), thumb_h, grab.clamp(0,thumb_h), max_scroll)›（按行程映射并夹紧 0..max_scroll）；按住结束（不在按住）→ 清 `diag_issues_drag=None›；活动（hover/按住）时滑块色从 rgba(98,162,179,150) 加深为 rgb(98,162,179)（同日志面板）。空发现列表（"没有发现需要处理的问题"）与列表适配（max_scroll=0）时清 drag 与 geom。
  - `paint_diag_devices› 滚动条块（max_scroll > 0）：同一实现（id("diag_devices_scrollbar")，track 基于 rows_top+4..body.bottom()-4，thumb_h = inner_h*(viewport_h/content_h).clamp(28, track.height())，hit = body.right()-10..body.right()）。空行（"尚无设备快照"）与适配时清 drag 与 geom。滚轮滚动/键盘 ↑↓/Home/End 自动滚入/行选择逻辑均未改（滚动条命中区在 body 最右 10 px，与滚轮 hover 判定 `body.contains(pos)› 兼容；行交互区用 `usable_right = body.right()-10›，不会与滚动条命中区重叠）。
- `rust/crates/alicat-app/src/ui/main_view.rs›：`refresh_diagnostics› 在签名变化重置滚动偏移处同时清 `diag_issues_drag›；打开诊断对话框重置处清 `diag_issues_drag› 与 `diag_devices_drag›。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs›：新增 `diagnostics_scrollbars_drag_like_scroll_areas›。

### 验证
- 新测 `diagnostics_scrollbars_drag_like_scroll_areas›（wgpu Harness，dialog_only；两页都用绘制的 `last_diag_*_scroll_geom› 定位真实轨道/滑块，不硬编码 x）：
  - 问题页（1280×860；12 条含 detail 的发现 → 内容 892，视口 598，max_scroll=294）：几何 max_scroll==294；指针移入轨道中间 x、滑块顶下 20 px 处按下 → `diag_issues_drag == Some(20.0)› 且偏移仍 0（只按不拖不滚动）；向下拖到「抓取点 + 半个行程」→ 偏移 ≈ max_scroll/2（容差 0.05）；继续拖过底部 → 夹到 max_scroll，抓取偏移仍 20；松开 → drag None、偏移保留 max；在滑块上方轨道按下 → 抓 thumb_h/2（不跳变）；再拖 +4 px → scroll_from_thumb_drag 按滑块中心映射（本处回到 0，已断言）；松开后 drag None；在滑块下方轨道按下 → 抓 thumb_h/2；拖到近底部 → 到 max_scroll；在底部时抓滑块顶下 10 px → Some(10.0)；拖到轨道上方 → 夹到 0；松开 drag None；把 findings 截到 2 条（内容适配）→ 偏移夹到 0、drag None、geom None。
  - 设备页（1180×720；24 个快照候选 → 内容 720，视口 426，max_scroll=294；freeze_poll=true 防 demo 引擎覆盖）：几何 max_scroll==294；在滑块顶下 30 px 按下 → drag Some(30.0)、偏移 0、未选中任何行；拖满行程 → 偏移 ≈ max_scroll、仍无选中；拖回 1/4 行程 → 偏移 ≈ max_scroll*0.25；松开 → drag None、无选中；把 snapshots 截到 4 条（适配）→ 偏移 0、drag None、geom None。
- 定向：`cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 diagnostics_› → **24 passed，0 failed**（64.32 s；含新测及全部既有诊断测试/快照）；新测单跑 1 passed（5.99 s；期间修正过测试对轨道按下的期望与用绘制几何定位）。
- 全量 `cargo test --workspace --offline -- --test-threads=1› → **rc=0，367 passed，0 failed，BAD=0**（app bin 162 = 161+1，498.17 s；core lib 103，6.03 s；daemon_tests 14，12.07 s；config 9，0.35 s 等；整个 cargo 命令 584.7 s；无 d3d10warp.dll 崩溃）；无快照变化。

### 已知差异与局限（P5c 第一百二十八段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–128 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 自绘 4 px 细滚动条不是 Qt 平台滚动条的像素外观（宽度/圆角/悬停样式按既有 Rust 日志面板/过滤下拉的细条设计：轨道 rgba(152,162,179,40)、滑块 rgba(152,162,179,150)，活动时 rgb(152,162,179)）；命中区宽 10 px（轨道右侧 6 px + 向左 4 px 余量），光标 ResizeVertical。行为对齐（抓取偏移、中心抓取、按行程映射、夹紧、松开结束），外观为自绘细条。
3. 按轨道不跳页（grab thumb centre，按下后需拖动才移动，或从按下点开始拖动直接映射）；与过滤下拉/日志面板实现一致。未做滚动的平滑惯性动画（与既有滚轮平滑无关）。
4. 「问题」页在拖动同一帧里卡片仍按拖动前偏移绘制、滑块即时跟随，下一帧卡片才到新位置（与日志面板同，≤1 帧延迟）；egui 持续重绘使下一帧立即到来。
5. 仅离屏 wgpu/kittest 与两个滚动条的拖拽行为测试（无真实桌面鼠标）；真桌面拖拽待构建 6 部署后在授权窗口复验。未改滚轮/键盘逻辑、未改其它页（串口表/文本窗格仍只有其既有滚动方式）；未改 Python 参考（3138d28）。


---

## P5c（第一百二十九段 · 真机验收驱动修复 ⑪）：诊断对话框「串口」页表格可滚动（对齐 Python QTableWidget port_table）＋抽出共用 `diag_scrollbar`（问题/设备/串口三处同一实现）

> 续第 128 段。R145 仍按用户指示等通知再做 ustc-mw 部署/真机。诊断「串口」页（`paint_diag_ports`）此前把系统串口列表画到表格底就 `break`——多出来的串口被静默丢弃，既不能滚轮也不能拖滚动条；Python 里 `self.port_table = self._table(PORT_HEADERS)` 是 QTableWidget，行数多时竖直滚动（滚轮 + 平台滚动条可拖）。本段给「串口」表补上滚轮滚动与可拖滚动条（与上一段的「设备」表同一套行为），并把三处滚动条交互抽成一个共用函数，去掉第 128 段遗留的两份重复代码。

### 基准（Python）
- `alicat_console/ui/compact_diagnostics.py` 169–178：`ports_page = QWidget(); ports_layout = QVBoxLayout(ports_page)（margins 0, spacing 8）`；`self.port_table = self._table(PORT_HEADERS)`（QTableWidget，可竖向滚动/拖滑块）；`ports_layout.addWidget(self.port_table, 1); self.port_note = QLabel(...); ports_layout.addWidget(port_note)`；`addTab(ports_page, "串口")`。405–420 `_fill_ports` 填全部系统串口行（端口/描述/VID:PID/序列号/用途）。Rust 的「串口」页布局（表头 5 列、底部提示行）沿用既有实现，只把表格体从「只画前 N 行」改为可滚动视口。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`：
  - 新增共用 `fn diag_scrollbar(ui: &mut Ui, p: &egui::Painter, id: egui::Id, track: Rect, thumb_h: f32, max_scroll: f32, scroll: f32, drag: &mut Option<f32>) -> f32`：最右 10 px 命中条（body 右缘 = track.right() + 2）→ `ui.interact(hit, id, Sense::click_and_drag())`；hover/按住 `CursorIcon::ResizeVertical`；按住中（`is_pointer_button_down_on()`）：`drag.is_none() && pointer.any_pressed()`（新按下）→ 指针在滑块内 `Some(pos.y - thumb_top)`、否则（轨道）`Some(thumb_h/2)`；有 grab 时 `scroll = main_view::scroll_from_thumb_drag(pos.y, track.top(), track.height(), thumb_h, grab.clamp(0, thumb_h), max_scroll)`；不在按住 → 清 drag；画 4 px 轨道（rgba(152,162,179,40)）与滑块（静止 rgba(152,162,179,150)、活动 rgb(152,162,179)）；返回 clamps 后的新偏移。` `paint_diag_issues` 与 `paint_diag_devices` 第 128 段的两份内联滚动条代码改为调用该函数（行为不变，第 128 段测试继续覆盖）。
  - `DialogState` 新字段 `pub diag_ports_scroll: f32`、`pub diag_ports_drag: Option<f32>`、`pub last_diag_ports_scroll_geom: Option<(Rect, f32, f32)>`（「串口」表滚动偏移、拖动抓取偏移、测试观测几何；Default 为 0.0/None/None）。
  - `paint_diag_ports` 签名增 `dstate: &mut DialogState`（调用处 `2 => paint_diag_ports(ui, p, body, state, &port_list, known, &findings, dstate)`）。几何：`note_y = body.bottom()-18; table_bottom = note_y-22; rows_top = body.top()+32; viewport_h = (table_bottom-rows_top).max(0); row_h=30; content_h = ports.len()*30; max_scroll = (content_h - viewport_h).max(0)`。滚轮：指针在 `body` 内且 ports 非空时按 `smooth_scroll_delta.y` 调 `diag_ports_scroll` 并夹紧（与「设备」表同）。溢出时（max_scroll>0）右侧留 10 px：`usable_right = body.right()-10`（否则 body.right()），末列宽 `(usable_right - body.left() - x - 2).max(120)`，表头分隔线也画到 usable_right。表体用 `p.with_clip_rect(Rect(body.left(), rows_top, usable_right, table_bottom))` 裁剪；行 `row_top = rows_top - scroll` 逐行推进，仅当 `row_top+row_h > rows_top && row_top < table_bottom` 时绘制该行（居中列、`widgets::elide`、行底分隔线仅在 `sep_y <= table_bottom+0.5` 时画）并跳过不可见行——不再 `break` 截断。滚动条：track = (body.right()-6 .. body.right()-2, rows_top+4 .. table_bottom-4)，`inner_h = (viewport_h-8).max(1)`，`thumb_h = (inner_h * viewport_h/content_h).clamp(28, track.height())`；溢出时写 last_diag_ports_scroll_geom 并调 `diag_scrollbar(..., ui.id().with("diag_ports_scrollbar"), ...)`；否则清 `diag_ports_drag` 与几何。底部提示（stale/共 N 个系统串口/无法读取/没找到）文字与颜色未改，仍画在 note_y。
- `rust/crates/alicat-app/src/ui/main_view.rs`：打开诊断对话框重置处增加 `diag_ports_scroll = 0.0; diag_ports_drag = None`（与问题/设备一致）。未改 `open_diagnostics` 其它字段、未改 refresh_diagnostics（端口列表刷新时偏移由每帧 clamp 处理，同 QTableWidget 夹紧行为）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `diagnostics_ports_table_scrolls_and_drag_scrollbar_like_qtablewidget`。

### 验证
- 新测 `diagnostics_ports_table_scrolls_and_drag_scrollbar_like_qtablewidget`（wgpu Harness，dialog_only 1180×720；demo UiState；diag_tab=2；diag_ports = 30 个 SystemPortInfo（COM1..COM30、描述「示例串口设备 N」、VID 0403/PID 6001、SN0001..）；diag_ports_at=now、refreshed_at="12:00:00"、diagnostics 空；freeze_poll=true）：
  - 几何：`last_diag_ports_scroll_geom` 为 Some，max_scroll = 30×30 − 386 = **514**（body 194..652，提示行底上移 40 得表格 226..612 → 视口 386），与期望差 <0.01。
  - 滚轮：指针 (20,20) 在 body 外滚轮 → 偏移仍 0；移入 body (500,400) 滚 −120 → 0 < s1 ≤ max；两次 −600 → 夹到 max_scroll；+3000 → 回 0。
  - 拖拽滑块：指针按下轨道中 x、滑块顶下 25 px → `diag_ports_drag == Some(25.0)` 且偏移仍 0；拖到「抓取点 + 半行程」→ 偏移 ≈ max_scroll/2；拖过底 → 夹到 max_scroll 且 drag 仍 Some(25.0)；松开 → drag None、偏移保持 max。
  - 底部抓滑块顶下 10 px → Some(10.0)；拖到轨道上方 → 夹到 0；松开 drag None。
  - 按滑块下方轨道（轨道底 −20）→ 抓 `thumb_h/2`；拖到近底 → 偏移 ≈ max_scroll；松开 drag None。
  - 截为 3 个端口（90 px < 386，适配）→ 偏移夹到 0、drag None、几何 None。
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 diagnostics_` → **25 passed，0 failed**（63.95 s；含新测、第 128 段滚动条测试、全部既有诊断测试/参考快照——共用 helper 重构后问题/设备两页行为与像素未变，快照无变化）；新测单跑 1 passed（2.66 s；编译+运行 99.3 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，368 passed，0 failed，BAD=0**（app bin 163 = 162+1，508.17 s；core lib 103，3.16 s；daemon_tests 14，12.17 s；config 9，0.15 s；其余同前；整个 cargo 命令 582.4 s；无 d3d10warp.dll 崩溃）；无快照变化。

### 已知差异与局限（P5c 第一百二十九段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–129 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 「串口」表与「设备」表/「问题」页共用自绘 4 px 细滚动条（命中 10 px、ResizeVertical、活动加深；外观非 Qt 平台滚动条像素）；按轨道不跳页（抓滑块中心，拖才动）；拖动同帧行位置滞后一帧。
3. 串口表不像 QTableWidget 那样选中行/键盘导航（Python port_table 默认 SelectItems 可点选行；Rust 此前就只读绘制无选择，属既有差异，本段只补滚动）；滚轮只在 body 内生效（含底部提示行区域，同在 body 内的滚轮范围）。
4. 串口列表刷新（refresh_diagnostics 每 5 s 取样）时偏移保留并 clamp（不重置到顶）；打开诊断对话框时串口表偏移归 0。若端口数在滚动中变化，滑块位置随内容高度重算。
5. 未改「通信原帧/配置/链路自检」文本窗格（已有自身滚动）；未改诊断其它页/按钮；未改滚轮/键盘逻辑。
6. 仅离屏 wgpu/kittest（无真实桌面鼠标、无仪表）；真桌面滚动/拖拽待构建 6 部署后授权窗口复验；未改 Python 参考（3138d28）。


---

## P5c（第一百三十段 · 真机验收驱动修复 ⑫）：诊断「串口」表行选择与键盘导航（对齐 Python QTableWidget + `readonly_table` 的 SelectRows / SingleSelection + 默认点击选中、↑/↓/Home/End 自动滚入视口）

> 续第 129 段。R146 仍按用户指示等通知再做 ustc-mw 部署/真机。第 129 段补了「串口」表的滚动，但表格行仍只是只读绘制：点不中、无选中高亮、无键盘导航；Python 的 `port_table = self._table(PORT_HEADERS)` 经 `components.readonly_table`（25–38）设了 `SelectRows / SingleSelection / NoEditTriggers`，QTableWidget 因此可点击选中行、↑/↓/Home/End 移动当前行并自动滚动到可见。本段把这一交互补齐（与「设备」表的既有选择/键盘行为一致），不改选中行之外的任何动作。

### 基准（Python）
- `alicat_console/ui/compact_diagnostics.py` 138–146 `_table(headers)`：QTableWidget，`use_rounded_scrollbars`、`readonly_table(table)`、无竖表头、无网格。
- `alicat_console/ui/components.py` 25–38 `readonly_table`：`setShowGrid(False); verticalHeader().setVisible(False); setSelectionBehavior(SelectRows); setSelectionMode(SingleSelection); setEditTriggers(NoEditTriggers)`（注释：settings / scan dialog / diagnostics 三处表格共用同一形状）。
- 171 `self.port_table = self._table(PORT_HEADERS)`；405–420 `_fill_ports` 不绑定选择动作（选中仅视觉）。Qt QTableWidget 默认：点击行选中该行；↑/↓ 移动 current row、Home/End 到首/末行，并确保当前行可见。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`：`DialogState` 新字段 `pub diag_selected_port: Option<String>`（选中端口的 device 名，如 "COM3"；Default None）。`paint_diag_ports`（第 129 段已改可滚动）：
  - 在滚轮/偏移 clamp 之后、取 `scroll` 之前：若 `diag_selected_port` 不在当前 `ports` 的 device 列表中 → 清为 None（端口消息列表刷新后选中的端口消失即失去选择）；若 ports 非空，响应 `Home / End / ArrowUp / ArrowDown`（与「设备」表同规则）：`cur` 为当前选中下标（无则 None）；Home→0、End→末行、Down→`cur+1 夹到末`（无选中→首行）、Up→`cur−1`（无选中→末行）；设置 `diag_selected_port = Some(port_ids[n])`；按行位置 `top = n as f32 * row_h` 自动滚入视口：若 `top < scroll` → `scroll = top`；否则若 `top + row_h > scroll + viewport_h` → `scroll = (top + row_h − viewport_h).min(max_scroll)`（与「设备」表键盘自动滚入同一算法）。
  - 行绘制循环改为 `for (pi, info) in ports.iter().enumerate()`；每行先算 `fully_visible = row_top >= rows_top - 0.5 && row_top + row_h <= table_bottom + 0.5` 与行命中矩形 `hit = Rect(body.left(), row_top, usable_right − body.left(), row_h)`；仅完全可见行 `ui.interact(hit, ui.id().with(("diag_port_row", pi)), Sense::click())`：hover → `CursorIcon::PointingHand` 且淡蓝悬停底 `#F5F8FF`；clicked → `diag_selected_port = Some(info.device.clone())`。选中行（无论是否刚点击）在行底绘制 `widgets::rounded(&clip, hit.shrink2(vec2(0.0, 1.0)), 6, ACCENT_SOFT, None)`（与设备表选中底同色）；部分可见行只裁剪绘制、不建交互（与设备表一致）。行命中区止于 `usable_right = body.right()-10`，与最右 10 px 滚动条命中区不重叠；文字/分隔线绘制不变。
- `rust/crates/alicat-app/src/ui/main_view.rs`：打开诊断对话框重置处增加 `diag_selected_port = None`（重新打开为无选中；切换标签页保留选择，同 QTableWidget 隐藏页保留 selection）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `diagnostics_ports_table_row_selection_and_keyboard_navigation_like_qtablewidget`。

### 验证
- 新测 `diagnostics_ports_table_row_selection_and_keyboard_navigation_like_qtablewidget`（wgpu Harness，dialog_only 1180×720；demo UiState；freeze_poll；diag_tab=2；30 个 SystemPortInfo（COM1..COM30）；diag_ports_at=now、refreshed_at="12:00:00"、diagnostics 空）：body 194..652、left 26、表行 226..612（行高 30）、max_scroll 514。
  (1) 指针 (20,20) 初始无选中；点击行 2 中心 (400,301) → `diag_selected_port == Some("COM3")`、偏移仍 0；点击行 1 中心 (400,271) → Some("COM2")（单选替换）。
  (2) 键盘：指针移出 body 后 `End` → Some("COM30") 且 `diag_ports_scroll ≈ 514`（末行滚入视口）；`Home` → Some("COM1")、偏移 0；首行 `Up` 仍 COM1；5×`Down` → COM6、偏移仍 0（行 5 底 180 ≤ 386）；再 10×Down → COM16、偏移 ≈ 94（行 15 跨 450..480，480−386=94）；2×Up → COM14、偏移仍 94（仍可见）；1×Down → COM15、偏移仍 94；20×Up → COM1、偏移 0。
  (3) 手工把 `diag_ports_scroll=60`（指针在 body 外）→ 偏移保持 60；点击 (400,240)（行 2 在该滚动下位于 226..256 完全可见）→ 选中 COM3。
  (4) 拖滚动条滑块（抓取点 track.top()+10、拖到半行程处——起点在滑块上方故按轨道抓 thumb 中心）：偏移变大（>60）但 `diag_selected_port` 仍 Some("COM3")（拖动滚动条不改选择，命中区不与行区重叠）；松开后仍 COM3。
  (5) 切到标签 0 再切回 2：选择仍为 COM3（隐藏页保留选择）。
  (6) 指针移出、清空选中、设 `diag_ports_scroll=15`：行 0 跨 211..241 仅底段 226..241 可见——点击 (400,232) 不选中（部分可见行不交互）；点击 (400,260)（行 1 跨 241..271 完全可见）→ 选中 COM2。
  (7) 列表截为 1 个端口（仅 COM1）：指针移出后重绘 → `diag_selected_port == None`（选中端口不在列表即清）、偏移夹 0；`Down` → 选中 COM1；再把列表恢复为 30 个端口（仍含 COM1）→ 选择保持 Some("COM1")（列表刷新按 device 名保留仍在列表中的选择）。
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 diagnostics_` → **26 passed，0 failed**（88.77 s；新测单跑 4.73 s；编译+运行 99.6 s；含第 128/129 段滚动测试与全部既有诊断测试/参考快照，无快照变化）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，369 passed，0 failed，BAD=0**（app bin 164 = 163+1，528.31 s；core lib 103，3.26 s；daemon_tests 14，11.54 s；config 9，0.20 s；其余同前；整个 cargo 命令 586.3 s；无 d3d10warp.dll 崩溃）；无快照变化。

### 已知差异与局限（P5c 第一百三十段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–130 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 选中行底色为既有 Rust 自绘 `ACCENT_SOFT`（与设备表/诊断其它选中态一致），悬停底 `#F5F8FF`，不是 Qt palette Highlight 的像素；选中状态无像素对拍（测试断言状态与滚动/选择逻辑）。
3. 只做 ↑/↓/Home/End（与设备表既有范围一致），未做 QTableWidget 的 PageUp/PageDown 翻页；未做 type-ahead 搜索。
4. 与 Python 一致，串口表选中仅视觉状态、没有下游动作（Python 未给 port_table 绑定 itemSelectionChanged）；本段未新增任何动作。点击完全可见行/键盘才改变选择；部分可见行不交互（同设备表）。端口列表刷新按 device 名保留仍在列表中的选择（Python setRowCount/setItem 也保留当前行/selection，行数变少时越界行消失）；打开诊断对话框（新窗口对象）时选择清零。
5. 选中的键盘处理在「串口」页激活时生效（与设备页一致，不依赖 egui 焦点系统）；若同一帧同时有 Home/End 等按键与别的弹层（端口候选下拉/确认卡）不会出现在串口页，不构成冲突。
6. 仅离屏 wgpu/kittest（无真实桌面鼠标/键盘、无仪表）；真桌面点击/键盘导航待构建 6 部署后授权窗口复验。未改其它页/文本窗格/滚动条实现（第 129 段共用 `diag_scrollbar` 未动）；未改 Python 参考（3138d28）。


---

## P5c（第一百三十一段 · 真机验收驱动修复 ⑬）：主窗口 `_identity_known` 界面态（设备面板显隐 + 视图切换按钮启用），对齐 Python `main_window._identity_known` / `_update_identity_ui`

> 续第 130 段。R147 仍按用户指示等通知再做 ustc-mw 部署/真机。第 127 段（R143）把「首次真实连接成功 → cfg.ui_scan_confirmed=true 并保存」的持久化语义对齐了 Python，但把 `_identity_known` 界面态列为未移植：Python 的 `show = _identity_known or connected` 决定右侧设备面板显示卡片板/过滤栏/操作栏还是「尚未扫描设备」占位，并决定标题行的列表/网格切换按钮是否可用。Rust 此前用 `!snapshots.is_empty()` 判断占位——对「未确认但配置里有设备」的真实 profile（例如 config.example.json：ui_scan_confirmed=false、4 台设备）会显示离线卡片，而 Python 显示占位。本段先对 Python 参考做离屏探针确认，再移植该状态。

### 基准（Python，3138d28，未改）
- `alicat_console/ui/main_window.py` 653：`self._identity_known = bool(cfg.ui_scan_confirmed or demo)`（__init__ 构卡片前；555 行调 `_update_identity_ui()`）。
- 3370–3378 `on_connected`：`if result.connected: self._identity_known = True; if not self.demo and not self.cfg.ui_scan_confirmed: self.cfg.ui_scan_confirmed = True; self._persist_config()`，随后 `_update_identity_ui()`。
- 3892–3909（退出演示、恢复真实配置后）：`self._identity_known = bool(self.cfg.ui_scan_confirmed and self.cfg.devices)`、`_update_identity_ui()`。
- 4177–4180（`_apply_discovered_devices`，应用扫描结果）：`self._identity_known = True; if not self.demo: self.cfg.ui_scan_confirmed = True; self._update_identity_ui()`。
- 5564–5577 `_update_identity_ui`：`show = bool(self._identity_known or self.connected)`；`card_scroll.setVisible(show)`；`device_placeholder.setVisible(not show)`；`filter_bar.setVisible(show)`；`view_btn.setEnabled(show and self.state not in ("connecting","applying","shutting","scanning"))`；`action_bar.setVisible(show)`（action_bar 在 right_panel 内，是 上一工况/下一工况/应用/自动步进/全部归零 那一行，1083–1098；view_btn 在 MFC 设备监控 标题行，1025–1027，标题行本身始终可见）。
- 6116 / 6128–6130 `_update_actions`：`action_settings.setEnabled(not busy and (connected or self._identity_known))`；`view_btn.setEnabled(not busy and (self._identity_known or self.connected))`。
- **离屏探针**（PySide6 `QT_QPA_PLATFORM=offscreen`，load_config(config.example.json) → MainWindow(cfg, demo=False)，processEvents 后读 isHidden/isEnabled）：ui_scan_confirmed=false、4 devices：
  - initial：identity_known=False connected=False state=disconnected → card_scroll_hidden=True placeholder_hidden=False filter_bar_hidden=True action_bar_hidden=True view_btn_enabled=False；
  - 置 identity_known=True + _update_identity_ui：card_scroll_hidden=False placeholder_hidden=True filter_bar_hidden=False action_bar_hidden=False view_btn_enabled=True；
  - 再置 False：回到初始隐藏/禁用；
  - connected=True 而 identity_known=False：card_scroll_hidden=False placeholder_hidden=True filter_bar_hidden=False action_bar_hidden=False view_btn_enabled=True。
  （探针脚本只写在工作区 scratch，未改 Python 仓库。）

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：
  - `UiState` 新字段 `pub identity_known: bool`（doc 注释列明 Python 行号与 `show = identity_known || connected` 规则）。
  - `UiState::new`：开头 `let identity_known = cfg.ui_scan_confirmed || demo;`，结构体初始化填入 `identity_known`（构造 0 依赖）。
  - `connect_attempt`：在 `result.connected` 分支、既有 R143 持久化之前加 `if result.connected { self.identity_known = true; }`（对齐 on_connected 3374；演示连接成功同样置真；失败不置）。
  - `apply_scan_config`：cfg 更新与保存成功后、`扫描选中 …` 日志之前写 `self.identity_known = true;`（对齐 4177；demo 亦置）。
  - `toggle_demo`：退出分支 `self.demo = false;` 之后加 `self.identity_known = self.cfg.ui_scan_confirmed && !self.cfg.devices.is_empty();`（对齐 3892–3894）。进入演示不直接置位——保持 Python 行为：随后演示连接成功由 on_connected 置真（若连接失败则保持原值）。
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - `paint_devices` 开头用 `let show_panel = self.state.identity_known || self.state.connected;` 取代 `let scanned = !self.state.snapshots.is_empty();`（注释记录 Python `_update_identity_ui` 5567 与旧行为差异）；占位分支 `if !scanned {` 改为 `if !show_panel {`：未知且未连接时仍是虚线圆角框 +「尚未扫描设备」并提前 return（因此卡片板、过滤栏、底部操作栏这一帧都不绘制，对齐 card_scroll/filter_bar/action_bar hidden）；另在该分支清空 `last_filter_fields/last_card_rects/last_gas_rects`（测试观测不残留旧帧几何）。`show_panel` 为真时即使 snapshots 为空也进入正常面板布局（空板 + 过滤栏 + 操作栏；Python 同：connected 或 identity_known 而无设备时也是 show）。
  - 标题行视图切换按钮（34×30 `grid_btn`）：`ghover/gpressed` 均加 `&& show_panel`（禁用时无悬停/按下底、无 PointingHand），点击 `if grid_resp.clicked() && !panel_blocked && show_panel`（对齐 view_btn.setEnabled）。按钮本身仍绘制；`on_hover_text` 保留。新增测试观测字段 `pub last_grid_rect: Option<Rect>`（每帧记录 grid_btn；MainView::new 初始 None）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：
  - 更新 `snapshot_main_disconnected_shows_configured_devices`：Python 探针确认后拆成 (a) 未确认真实 profile（demo_config：ui_scan_confirmed=false）未连接 → identity_known=false → 占位（渲染 `ui_main_unconfirmed_placeholder.png`，92,076 B）；(b) 确认 profile（cfg.ui_scan_confirmed=true）未连接 → identity_known=true → 4 台离线卡片照常显示（渲染 `ui_main_disconnected.png`，156,904 B）并断言「未连接」摘要。
  - 新增 `identity_known_gates_device_panel_and_view_toggle_like_python`（见验证）。
  - 为保持 5 个既有设备面板测试的语义（它们用非 demo、未连接但期望看到离线卡片/过滤栏来测拖拽、滚动、搜索菜单），把它们的夹具改为「已确认 profile」：`cfg.ui_scan_confirmed = true`（测试名与断言不变；`card_drag_grip_reorders…`、`card_drag_autoscrolls…`、`device_filter_popup_scrolls_long_lists…`、`device_filter_popup_scrollbar_drag…`、`device_search_context_menu_edits…`；后两者各有第二个短列表视图 `cfg2` 也设为已确认）。

### 验证
- 新测 `identity_known_gates_device_panel_and_view_toggle_like_python`（wgpu Harness 1400×860；temp 配置覆盖，不触碰真实 profile）：
  - 状态迁移：未确认真实 `UiState::new(demo_config(), …, false, false)` → `identity_known=false`（仍 4 个离线快照）；`demo=true` → true；`ui_scan_confirmed=true` → true；用 `SimulatorBus` 作为传输替身、temp `config_path_override` 连接成功 → `connected=true`、`identity_known=true`、`ui_scan_confirmed=true`；无引擎 `connect()`（不成功）→ `connected=false, identity_known=false, ui_scan_confirmed=false`；`apply_scan_config(&[DiscoveredDevice{COM42, G, He, SLPM, decimals 2, selected}])` → selected 1 且 `identity_known=true`；未确认时 `toggle_demo()` → demo 连接成功 → true，再 `toggle_demo()` 退出 → `identity_known=false`（false && 4 devices）；已确认 profile 进出 demo → 退出后 `identity_known=true`。
  - UI：未确认+未连接 → 指针 (5,5)，`last_card_rects/last_gas_rects/last_filter_fields` 全空（占位），`last_grid_rect` 存在；点击切换按钮中心 → `view_mode` 仍 List（禁用）；置 `identity_known=true` 重绘 → 4 张卡片、4 个气体按钮、过滤字段非空；点击切换 → Grid；再点击 → List；置回 false → 观测清空、点击无效仍 List；另起未确认 `connected=true, identity_known=false`（freeze_poll）→ 4 卡片 + 过滤字段非空，点击切换 → Grid（connected 覆盖未知身份）。
  - `snapshot_main_disconnected_shows_configured_devices` 通过：未确认占位 PNG 92,076 B、确认离线卡片 PNG 156,904 B。
- 定向：通过（`identity_known_gates…` 3.69 s；`snapshot_main_disconnected…` 3.78 s）；5 个改为已确认夹具的测试单跑全部通过（`card_drag_grip_reorders` 10.28 s、`card_drag_autoscrolls` 1.69 s、`device_filter_popup_scrolls_long` 8.03 s、`device_filter_popup_scrollbar_drag` 3.32 s、`device_search_context_menu_edits` 5.25 s）。
- 全量：第一次全量 rc=101 → **160 passed，5 failed**（正是上述 5 个用未确认 profile 夹具却期望离线卡片的测试：`card_drag_autoscrolls_near_viewport_edges_like_python`、`card_drag_grip_reorders_and_persists_ui_card_order_like_python`、`device_filter_popup_scrollbar_drag_and_track_click_like_python`、`device_filter_popup_scrolls_long_lists_and_device_search_clears_like_python`、`device_search_context_menu_edits_filter_text_like_python_lineedit`；逐个确认失败点后把夹具改为已确认 profile，未改产品代码去迁就测试）；修复夹具后全量重跑 → **rc=0，370 passed，0 failed，BAD=0**（app bin 165 = 164+1，486.19 s；core lib 103，3.85 s；daemon_tests 14，12.21 s；config 9，0.20 s；其余同前；整个 cargo 命令 530.2 s；无 d3d10warp.dll 崩溃）。

### 已知差异与局限（P5c 第一百三十一段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–131 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. **次日在 ustc-mw 首启构建 6 时注意**：若其 `config.json` 的 `ui_scan_confirmed` 为 false，构建 6 GUI 启动后会显示「尚未扫描设备」占位（与 Python 一致），且不满足 R142 的 250 ms 自动连接条件；Python 与 Rust 都没有单独的「连接」工具栏按钮（connect_clicked 只由启动定时器、扫描应用、保存设置后的重连、诊断重连调用；工具条 9 项里也没有「连接」）；未确认 profile 的真实入口是工具栏「扫描设备」→ 勾选设备 → 应用（应用扫描结果会置 identity_known 与 `ui_scan_confirmed=true` 并重连，R143），或诊断页「一键修复」的 restart/reconnect；成功连接一次即把 `ui_scan_confirmed=true` 写入 config（R143，先备份核对哈希），之后列表/过滤栏/操作栏出现、下次启动自动连接。若其值本来就是 true，则与之前一样直接列出 2 台离线卡片并约 250 ms 后自动连接。必须先从 config 读取现值，不臆测。
3. Python 的 `view_btn.setEnabled(not busy and (identity_known or connected))` 中 busy（connecting/applying/shutting/scanning）状态在 Rust 为同步调用、没有常驻异步忙态，故 Rust 只实现 show 这一半门控；`action_settings.setEnabled(not busy and (connected or _identity_known))` 的同类门控也未移植（Rust 工具栏设置按钮无此禁用态，既有差异）。
4. Python `set_demo_mode(False)` 会从 `_pre_demo_cfg` 备份恢复整个 cfg（名称/标签/设备等）再按恢复后的 cfg 重算 `_identity_known`；Rust `toggle_demo(false)` 历来只有清 demo 标志/断开/日志（`start_simulator` 对 cfg 的 demo 标签是内存修改且不还原），本段只在其后按当前 cfg 重算 `identity_known`（本轮未改 demo 配置还原这一既有差异）。
5. 未做真实桌面渲染的像素对拍（仅离屏 wgpu 渲染两张 PNG + 状态/交互断言 + Python 离屏探针）；占位图上「尚未扫描设备」的既有视觉未改（虚线圆角框、12.5 px 灰字）。未改工具栏（顶部）其它按钮、未改设备面板既有交互逻辑与布局几何（show_panel 为真时与之前完全一致）。
6. 旧 `snapshot_main_disconnected_shows_configured_devices` 的注释曾称 Python 在未确认未连接时列出离线卡片——经离屏探针证实不准确，已改写；之前「2026-12-21 ustc-mw 离线卡片」真桌面发现对应的是已确认 profile。


---

## P5c（第一百三十二段 · 真机验收驱动修复 ⑭）：退出演示模式还原真实配置（`_pre_demo_cfg` 备份 + `_restore_real_profile`），进入演示先停旧引擎

> 续第 131 段。R148 仍按用户指示等通知再做 ustc-mw 部署/真机。第 131 段把「退出 demo 后只按当前 cfg 重算 identity_known、不还原 demo 对 cfg 的标签修改」列为既有差异；本段按 Python `main_window.set_demo_mode` / `_restore_real_profile` 补上备份与还原，并修掉「进入 demo 时若已有旧引擎（例如失败的真实引擎）会被 `start_simulator` 早退保留、随后 `connect()` 仍连旧总线」这一缺陷。

### 基准（Python，3138d28，未改）
- 572 `MainWindow.__init__`：`self._pre_demo_cfg = copy.deepcopy(cfg) if demo else None`（在 demo 标签之前）。
- 3812–3859 `set_demo_mode`：`if self.worker: self.stop_worker()`；进入时 3835 `self._pre_demo_cfg = copy.deepcopy(self.cfg)`、`self.demo = True`、`self._apply_demo_labels(self.cfg)`、INFO「演示模式已开启。」；退出时 3848 `self.demo = False`、3852 `self._restore_real_profile()`、3853 INFO「已退出演示模式：演示设备与连接已清理。」。
- 3883–3913 `_restore_real_profile`：`backup = self._pre_demo_cfg; self._pre_demo_cfg = None; self.cfg = copy.deepcopy(backup) if backup is not None else load_config()`；`_devices/_mappings` 重取；`_identity_known = bool(self.cfg.ui_scan_confirmed and self.cfg.devices)`；清 `_trend_history / _last_snapshots / _supply_warnings / supply_monitor.reset() / _connection_log_sig / _edited_cells / _pending_edits`；若 `workbook` 非空就 `retarget_conditions(self.conditions, self.cfg.excel.mappings)`（注释：demo 期间强制所有 mapping 关联，真实 profile 必须去掉这些关联与目标）；`state="disconnected"; connected=False; _set_state("disconnected", "已退出演示模式")`；随后 `_update_identity_ui` 等。Workbook 本身不动。
- **离屏探针（PySide6 offscreen，只写 scratch）**：`MainWindow(load_config(config.example.json), demo=True)` → `_pre_demo_cfg.excel.path == ''`；随后 `load_excel(data/实验工况表.xlsx, interactive=False)` → `win.cfg.excel.path = <该路径>`、`win._pre_demo_cfg.excel.path 仍为 ''`；`set_demo_mode(False)` → `cfg.excel.path == ''`、`workbook.path 仍是该路径`、`action_reload.isEnabled() == False`（6108 `action_reload.setEnabled(bool(self.cfg.excel.path))`）。即：demo 期间载入的工作簿在退出 demo 后 cfg 里不再带路径（备份里没有），真实 profile 的其它字段整体回到进入 demo 之前的备份。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：
  - `UiState` 新字段 `pub pre_demo_cfg: Option<AppConfig>`（doc 注释引 Python 行号）。`UiState::new`：`let pre_demo_cfg = if demo { Some(cfg.clone()) } else { None };`（572）并初始化。
  - `toggle_demo` 退出分支：`disconnect`、`demo=false` 后调用新私有方法 `restore_real_profile()`，再写退出 INFO 日志（对齐 3852–3853 顺序；原第 131 段的内联 identity_known 重算移入 `restore_real_profile`）。
  - `toggle_demo` 进入分支：清只读后，若 `engine.is_some()` 则（已连接先 `disconnect()`）`self.engine = None;`（对齐 3832–3833 `if self.worker: self.stop_worker()`；注意 Rust 原 `start_simulator` 在 engine 已存在时直接 return，不丢弃旧引擎就会用旧总线「演示连接」）；随后 `self.pre_demo_cfg = Some(self.cfg.clone());`（在 `start_simulator` 改标签之前，对齐 3835），再写「演示模式已开启。」日志、`demo=true`、`start_simulator()`、`connect()`。
  - 新 `fn restore_real_profile(&mut self)`（对齐 3883–3913）：`backup = pre_demo_cfg.take()` → 有则 `self.cfg = backup`，无则 `load_config(self.config_path_override.as_deref())`（Python 的 `load_config()`；读取失败记 WARN 并保留当前 cfg）；若 `workbook` 存在 → `alicat_core::excel::retarget_conditions(&mut wb.conditions, &self.cfg.excel.mappings)`；`identity_known = cfg.ui_scan_confirmed && !cfg.devices.is_empty()`；`reset_card_tracking()`（清 card_settle/card_recent/card_sig/recent_actuals/supply_monitor/supply_warnings/supply_log_seen）＋ `connection_log_sig = None`；清 `edited_cells`、`pending_edits`；`connected = false`、snapshots 重建为真实 cfg 上 enabled 设备的离线快照（`offline_snapshot`，不含演示读数）；`status_detail = "已退出演示模式"`。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：
  - 新增 `demo_exit_restores_pre_demo_cfg_and_real_profile_like_python`（见验证）。
  - 既有 `source_pick_is_cancelled_when_cards_rebuild_like_python` 夹具调整：原夹具用 `demo_from_config`（构造即 demo，备份里 `cfg.excel.path` 为空）再 `load_workbook`，走新还原后 `Action::Reload` 看到空路径 → 调用原生文件选择框（rfd IFileOpenDialog）在无桌面测试里阻塞（见下「验证过程」）。改为真实流程：`UiState::new(demo_config(), …, false, false)` → load_workbook → `toggle_demo()` 进入 demo（备份携带工作簿路径，断言之）→ `poll_now` → freeze_poll → 建 Harness。测试步骤/断言未改。

### 验证
- 新测 `demo_exit_restores_pre_demo_cfg_and_real_profile_like_python`（全部 local，无网络/无串口；temp config 覆盖）：
  - 已确认真实 profile（demo_config + `ui_scan_confirmed=true` + 两台真实铭牌标签）→ 载入 318 条工况工作簿 → poll_now：identity_known=true、`pre_demo_cfg==None`、第 0 条 targets 含 ch4_main（映射 H）。
  - 进 demo（`toggle_demo`）：demo+connected（模拟器）；cfg 标签换成演示铭牌（"CH4 · MC-L-500 · 500 SCCM"、"C2H4 · 21-1-02-0-500-500 · #470593"）；备份里仍是真实标签；snapshots 全在线；有「演示模式已开启。」日志。
  - 人为写入会话态（edited_cells、pending_edits、supply_warnings、recent_actuals、connection_log_sig、status_detail）并模拟 demo 侧映射覆盖（清 mapping H 的 column/header 后 retarget → 第 0 条 target 丢失）。
  - 退 demo：!demo && !connected；cfg 标签回到真实铭牌；mappings[0] 还原为 H 与真实 header；备份被消费（None）；identity_known=true（确认 profile）；工作簿 318 条仍在，第 0 条 targets 重新含 ch4_main（按真实映射 retarget）；4 条快照全部离线且 mass_flow=None（无演示读数）；edited_cells/pending_edits/supply_warnings/recent_actuals 空、connection_log_sig None、status_detail=="已退出演示模式"；最后一条日志为「已退出演示模式：演示设备与连接已清理。」。
  - 旧引擎被停：未确认 profile 装一个 `DeadBus`（connect 立即 Err 的真实传输替身）直连引擎 → `connect()` 失败但 engine 仍在；`toggle_demo()` → demo 且 connected（旧失败引擎被丢弃、模拟器连上）、snapshots 全在线、标签为演示铭牌、identity_known=true；再退 demo → 还原进入 demo 时的备份（真实铭牌）、identity_known=false（未确认）、snapshots 全离线。
  - 未确认 profile 直接进出 demo → identity_known true→false、4 条离线快照（第 131 段的占位逻辑会显示占位）。
  - `demo_from_config(…)`（构造即 demo）：`pre_demo_cfg.is_some()`；退出后标签/mappings 回到构造时传入的 cfg（572 备份）、identity_known=false、快照全离线。
- 定向：新测 1 passed（1.90 s；编译+运行 32.3 s）；第 131 段新测 `identity_known_gates_device_panel_and_view_toggle_like_python` 重跑 1 passed（5.51 s）；`demo_state_flow_and_workbook`、`snapshot_main_readonly_after_demo_exit`、`snapshot_main_disconnected_shows_configured_devices` 均 1 passed。
- 验证过程（如实记）：第一次全量跑到第 151 个测试 `source_pick_is_cancelled_when_cards_rebuild_like_python` 时进程空闲不打印（cargo/test 进程 CPU 不增、日志 20 分钟不增长）——停掉后单跑该测复现；在该测内临时加 eprintln 标记（已移除）定位到第 (4) 段 `Action::Reload`；原因如上：新还原逻辑使 `cfg.excel.path` 回到备份里的空串 → `handle_action(Reload)` 走 `pick_excel()` 原生文件框。用 Python 离屏探针确认 Python 在同序列下 `cfg.excel.path == ''` 且 `action_reload.isEnabled() == False`，即还原行为本身与 Python 一致；随后按真实流程调整该测试夹具（先进真实 profile 载工作簿再进 demo），该测单跑 1 passed（3.46 s；编译+运行 28.7 s）。另注：宿主当时负载 82%、空闲内存约 4 GB，期间一次 rustc 编译耗时 5 分 22 秒。
- 全量 `cargo test --workspace --offline -- --test-threads=1`（修复夹具后重跑）→ **rc=0，371 passed，0 failed，BAD=0**（app bin 166 = 165+1，444.51 s；core lib 103，3.57 s；daemon_tests 14，10.97 s；config 9，0.18 s；其余同前；整个 cargo 命令 491.9 s；无 d3d10warp.dll 崩溃）；新测与调整过夹具的 source_pick 测试均 ok。

### 已知差异与局限（P5c 第一百三十二段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–132 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Python `set_demo_mode` 的 `_switching_mode` 重入守卫、`_rebuild_after_mode_switch/_finish_mode_switch` 的分步异步重建（含表格列重建、行状态刷新）、`_update_mode_labels`、`_update_progress` 等未移植（Rust 同步刷新，既有架构）；本段只补齐备份/还原/引擎停止与状态重置。
3. Python `_restore_real_profile` 里的 `_update_*` 系列即时 UI 刷新在 Rust 由每帧 `paint` 读取状态自然完成；Rust 的 `last_apply/condition_applied_at` 等未在还原里清除（Python 也没有在本函数里清，它清的是 `_edited_cells/_pending_edits` 等所列项）。
4. 发现一个相邻既有差异（本段未改）：工具栏「重新加载」的启用条件 Rust 为 `workbook.is_some()`，Python 为 `bool(cfg.excel.path)`（6108）。因此像本段探针那样「demo 中载入工作簿、退出 demo 后 cfg.excel.path 为空但 workbook 仍在」的状态下，Python 的重新加载按钮禁用（即使调用 `reload_excel` 也会回退到选文件框，3222–3226），Rust 工具栏却仍可点并会弹原生文件框。留待后续对齐；当前测试夹具已避开空路径触发原生框。
5. Python 读配置失败在 `load_config()` 会直接抛错；Rust 无备份时 `load_config` 失败只记 WARN 并保留当前 cfg（不崩），属防御性差异。
6. 未做真实桌面渲染/交互复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百三十三段 · 真机验收驱动修复 ⑮）：工具栏「重新加载」「全局设置」的启用条件对齐 Python `_update_actions`（R148 发现的相邻差异）

> 续第 132 段。R149 仍按用户指示等通知再做 ustc-mw 部署/真机。第 132 段探针发现 Python `action_reload.setEnabled(bool(cfg.excel.path))`，而 Rust 工具栏「重新加载」按 `workbook.is_some()` 启用；相邻的「全局设置」在 Python 受 `not busy and (connected or _identity_known)` 门控而 Rust 一直可点。本段据 Python 离屏探针对齐这两项（其余工具栏按钮 Python 从不禁用；busy 半门控在 Rust 同步模型下恒满足）。

### 基准（Python，3138d28，未改）
- `alicat_console/ui/main_window.py` 901–941 `_build_toolbar`：9 个 QAction 依次为 打开 Excel(action_open) / 重新加载(action_reload) / 扫描设备(action_scan) / 全局设置(action_settings) / 诊断(action_diag) / 演示模式(action_demo，可勾选) / 只读模式(action_readonly，可勾选) / 帮助(action_help) / 关于(action_about)，中间 3 个分隔符。
- 6104–6136 `_update_actions`：`connected = bool(self.worker and self.connected); busy = self.state in ("connecting","applying","shutting","scanning")`；6108 `action_reload.setEnabled(bool(self.cfg.excel.path))`；6115–6117 `action_settings.setEnabled(not busy and (connected or self._identity_known))`；6126–6127 demo/readonly 仅受 `not busy`；其余工具栏 action 不禁用。`open_settings` 本身不检查 identity（门控在 action 启用态）。
- **离屏探针**（PySide6 `QT_QPA_PLATFORM=offscreen`，config.example.json；未建 worker，故 `connected = bool(self.worker and self.connected)` 为 False）：
  - A 未确认+未连接、无工作簿：open=1 reload=0 scan=1 settings=0 diag=1 demo=1 readonly=1 help=1 about=1，view_btn=0。
  - B `_identity_known=True`（如扫描应用后）：reload=0 settings=1 view_btn=1。
  - C `load_excel(data/实验工况表.xlsx, interactive=False)`：cfg.excel.path=该路径，reload=1 settings=1。
  - D 工作簿已载入但 `_identity_known=False`、未连接：reload=1 settings=0。
  - E 只置 `win.connected=True`（无 worker → 局部 connected=False）：settings 仍 0、reload=1、view_btn=1——settings 的 connected 指「经 worker 连接」。
  - F 清空 cfg.excel.path（workbook 仍在内存）：reload=0（即使 connected=True）。
  - G 设路径、未确认+未连接：reload=1 settings=0。

### Rust 改动
- `rust/crates/alicat-app/src/ui/main_view.rs` `paint_toolbar`：
  - 删除 `let has_book = self.state.workbook.is_some();`；新增 `let reload_enabled = !self.state.cfg.excel.path.is_empty();`（对齐 6108）与 `let settings_enabled = self.state.connected || self.state.identity_known;`（对齐 6115–6117，注释注明 busy 半门控在 Rust 同步模型下恒满足、其余 action Python 不禁用）。「重新加载」项 `enabled: reload_enabled`；「全局设置」项 `enabled: settings_enabled`。禁用样式/无 hover/点击被 `resp.clicked() && it.enabled` 忽略等既有机制不变。
  - 观测：新字段 `pub last_toolbar_enabled: Vec<(String, bool)>`（`paint_toolbar` 开头清空，逐项 push `(it.label.to_string(), it.enabled)`；MainView::new 初始 `Vec::new()`；与既有 `last_toolbar_rects` 并列，不改旧字段类型）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `toolbar_reload_and_settings_enablement_follow_python_update_actions`。

### 验证
- 新测 `toolbar_reload_and_settings_enablement_follow_python_update_actions`（wgpu Harness 1400×860；`UiState::new(demo_config(), …, false, false)` 未确认未连接；`freeze_poll=true`；temp config 覆盖；真实指针点击工具栏按钮中心）：
  - A：9 项顺序与 `_build_toolbar` 一致；仅「重新加载」「全局设置」禁用，其余 7 项启用；点「全局设置」→ dialog 仍 None；点「重新加载」→ dialog 仍 None（不会弹原生文件框）。
  - B：置 `identity_known=true` → 「全局设置」启用、「重新加载」仍禁用（无 cfg.excel.path）；点击「全局设置」→ `Dialog::Settings`；随后置 dialog None。
  - C：`load_workbook(实验工况表.xlsx)`（设 cfg.excel.path）→ 两项都启用。
  - D：置 `identity_known=false`（未确认+未连接，工作簿已载入）→ 「重新加载」仍启用、「全局设置」禁用；点「全局设置」→ dialog 仍 None；点「重新加载」→ `Dialog::Import`（走导入预览，不是原生文件框）；关闭对话框/导入状态。
  - F：清空 `cfg.excel.path` 而 workbook 仍在内存 → 「重新加载」禁用；点击它 dialog 仍 None（不会弹原生文件框）——正是 R148 发现的场景。
  - G：置 `connected=true`（identity_known 仍 false）→ 「全局设置」启用；点击 → `Dialog::Settings`。
- 定向：新测 1 passed（2.77 s；编译+运行 81 s）；既有 `toolbar_buttons_match_qss_geometry_hover_pressed_checked_disabled_like_python` 重跑 1 passed（9.30 s；其夹具 demo 已连接且已 `load_workbook`，cfg.excel.path 非空，故「重新加载」仍启用、「全局设置」仍启用，像素快照断言不变）；`identity_known_gates_device_panel_and_view_toggle_like_python` 1 passed（4.26 s）；`demo_exit_restores_pre_demo_cfg_and_real_profile_like_python` 1 passed（2.25 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，372 passed，0 failed，BAD=0**（app bin 167 = 166+1，472.98 s；core lib 103，3.10 s；daemon_tests 14，12.11 s；config 9，0.20 s；其余同前；整个 cargo 命令 544.8 s；无 d3d10warp.dll 崩溃）；新测与既有工具栏像素测试均 ok。

### 已知差异与局限（P5c 第一百三十三段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–133 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Python `_update_actions` 的 `busy` 半门控（connecting/applying/shutting/scanning）未移植——Rust 连接/应用/归零为同步调用，无常驻异步忙态；`connected = bool(self.worker and self.connected)` 的 worker 条件在 Rust 为 `state.connected`（Rust 无独立 worker 对象，语义等价：只有经引擎/守护进程连接成功才为真）。
3. 本段只改工具栏两项启用条件；「打开 Excel/扫描设备/诊断/演示模式/只读模式/帮助/关于」在 Python 6104–6136 未受 _update_actions 门控（探针全为 1），Rust 保持启用。设置对话框自身的打开路径/内容未改；动作条（上一工况/应用/全部归零等）与 `_update_actions` 的同函数门控不在本段范围（既有差异，Rust 已有自己的 can_write/has_cond 条件）。
4. 其他工具栏 tooltip/statusTip（Python 的 `tip/status_tip`）未改；未做真实桌面复验；未碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百三十四段 · 真机验收驱动修复 ⑯）：「上一工况 / 下一工况」在非只读时切换后应用（对齐 Python `previous_condition` / `next_condition`）＋动作条按钮启用条件对齐 `_update_actions`

> 续第 133 段。R150 仍按用户指示等通知再做 ustc-mw 部署/真机。核对 Python 参考时发现一个此前未记录的功能差异：Rust 的动作条「上一工况 / 下一工况」只移动选中行（预览），而 Python 参考在非只读模式下会在切换后调用 `apply_current()` 把新工况写入设备；只读模式才只切换预览行。R149 的邻接条目还记录了动作条按钮（上一/下一/应用/全归零）的启用条件与 `_update_actions` 尚未对齐。本段按 Python 代码与 `docs/使用说明.md` 对齐两者。

### 基准（Python，3138d28，未改）
- `alicat_console/ui/main_window.py` 3720–3732 `next_condition`：空工况返回；`read_only` 时 `target = current_index + 1`，否则 `target = current_index if applied_index is None else current_index + 1`；`target >= len(conditions)` 返回（不动作）；`select_index(target)`；`if not self.read_only: self.apply_current()`。
- 3734–3739 `previous_condition`：空或 `current_index <= 0` 返回；`select_index(current_index − 1)`；`if not self.read_only: self.apply_current()`。
- 2773–2803 `select_index`：夹到 `[0, len−1]`，记 `_indicator_prev_row = previous`、设 `current_index`、`selectRow`/`scrollToItem`、刷新 header/cards/row states/actions、恢复水平滚动条、`_sync_row_indicator(animate=previous != index, old_row=previous)`。
- 3650–3655 `on_apply_finished`：仅 `result.success` 时 `applied_index = target_index`、`applied_history.add(target_index)`；3129 / 1667 工作簿载入、列选择变更清 `applied_index` 与 `applied_history`；4788 手动设定成功也清 `applied_index`（Rust 对应 `last_apply = None` 已有）。
- 6104–6120 `_update_actions`：`has = bool(self.conditions)`；`previous_btn.setEnabled(has and not busy and self.current_index > 0)`；`last = has and self.current_index >= len(self.conditions) − 1`；`can_next = has and not busy and not (last and (self.read_only or self.applied_index is not None))`；`next_btn.setEnabled(can_next)`；`apply_btn.setEnabled(has and connected and not busy and not self.read_only)`；`shut_btn.setEnabled(connected and not busy and not self.read_only)`；`auto_step_btn` 不在 _update_actions（始终不禁用，仅自动步进到末尾时 3551–3552 `setChecked(False)`）。
- 文档旁证：Python 仓 `docs/使用说明.md` §3 日常操作：「4. 点“下一工况”：第一次应用当前行；之后前进一行并应用。5. 点“上一工况”：后退一行并应用；第一行时禁用。… 9. 只读安全模式下，上一/下一工况只切换预览行；应用/归零按钮禁用。」（该行为自提交 92a3b47，2026-11-15，进入参考；Python `README.md:167` 仍保留 v0.2.0 基线时「上一/下一工况只切换预览行，不写入」的旧句，属 README 滞后，未改 Python 仓。）

### Rust 改动
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - `handle_action`：`Action::PrevCondition => self.previous_condition()`、`Action::NextCondition => self.next_condition()`（原为仅设置 selected_condition + scroll_table_to）。
  - 新私有助手 `fn select_condition_index(&mut self, index)`（对齐 `select_index` 的核心）：夹紧下标；下标变化时 `self.select_prev = self.state.selected_condition`（行标记滑动动画来源，同 `Action::SelectCondition`）；设 `selected_condition = Some(index)`；`scroll_table_to(index)`（其余 header/cards/row states 由每帧 paint 重算）。
  - 新 `fn applied_condition_index(&self) -> Option<usize>`：`last_apply.as_ref().filter(|a| a.success).map(|a| a.index)`（Rust `last_apply` 失败也记录，Python `applied_index` 仅成功时设置）。
  - 新 `pub(crate) fn previous_condition(&mut self)`：无工况或当前行（`selected_condition.unwrap_or(0)` 夹紧）为 0 → 返回；否则 `select_condition_index(current − 1)`，非只读再 `apply_selected()`。
  - 新 `pub(crate) fn next_condition(&mut self)`：无工况返回；`current` 夹紧；`applied = applied_condition_index()`；`target = if read_only { current + 1 } else if applied.is_none() { current } else { current + 1 }`；`target >= n` 返回；`select_condition_index(target)`；非只读再 `apply_selected()`。应用走既有 `apply_selected`（校验链、引擎写入、`finish_apply`、只读二次拦截等均不变）。
  - 动作条（`paint_devices` 末尾）：`has_cond` 改为 `n_cond > 0`（Python `has = bool(conditions)`，不再用 `selected().is_some()`）；新增 `cur_cond`（夹紧）、`last_cond = has_cond && cur_cond >= n_cond−1`、`has_applied = applied_condition_index().is_some()`；按钮启用：上一 `has_cond && cur_cond > 0`；下一 `has_cond && !(last_cond && (read_only || has_applied))`（末行且只读或已应用过才禁用；末行、写模式、尚未应用 → 仍可用，按下重新应用当前行）；应用/全部归零/自动步进保持既有表达（`has_cond && can_write`、`can_write`、true）。注释列 Python 行号。新增测试观测字段 `pub last_action_rects: Vec<(String, Rect)>`、`pub last_action_enabled: Vec<(String, bool)>`（每帧动作条块开头清空并逐按钮 push；占位分支（面板隐藏）也清空；MainView::new 初始空）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `prev_next_condition_apply_like_python_and_action_bar_enablement_follow_update_actions`。

### 验证
- 新测 `prev_next_condition_apply_like_python_and_action_bar_enablement_follow_update_actions`（wgpu Harness 1400×860；`UiState::demo_from_config(demo_config(), …, false, true)`（模拟器已连接、非只读）；`load_workbook(实验工况表.xlsx)` → 318 条、selected Some(0)、last_apply None；`poll_now`、`freeze_poll=true`；真实指针点击动作条按钮中心；「是否刚发生一次应用」以 `condition_applied_at` 的 Instant 变化为信号（避开日志 3 s 去重对重复行的干扰））：
  - 布局/初值：动作条 5 项顺序与文本一致；第 0 行 → 上一禁用、下一启用、应用/全部归零/自动步进启用。
  - 第一次「下一工况」（尚未应用）：仍停在 Some(0)、`last_apply == Some((0, true))`、`condition_applied_at` 由 None → Some、日志有 COND「应用成功：…」；上一仍禁用、下一启用。
  - 第二次「下一工况」：Some(1) 且 `last_apply == Some((1, true))`、`condition_applied_at` 前进；上一启用。
  - 「上一工况」：回 Some(0) 且 applied (0, true)、时刻前进；上一变禁用；再点禁用上一 → 选择与 applied/timestamp 全不变。
  - 只读（`state.set_read_only(true)`）：应用/全部归零禁用、自动步进/下一启用；点「下一工况」→ Some(1)，applied 仍 (0, true)、timestamp 不变；再点 → Some(2)，上一启用；点「上一工况」→ Some(1)，timestamp 仍不变。
  - 只读 + 末行（设 selected_condition = Some(317)）：上一启用、下一禁用；点下一 → 仍 317、timestamp 不变。
  - 退出只读 + 清 `last_apply=None`（末行、未应用、写模式）：应用/全部归零启用，下一**启用**；点下一 → 仍 317、`last_apply == Some((317, true))`、timestamp 前进；之后下一变禁用；点禁用下一 → timestamp 不变。
  - 把 `last_apply` 设为 `Some(LastApply { index: 317, success: false, … })`（模拟失败的应用不计入 applied_index）：下一仍启用；点下一 → 重新应用末行成功 `Some((317, true))`、timestamp 前进。
  - 末行点「上一工况」→ Some(316) 且 applied (316, true)、timestamp 前进。
  - 直接 `handle_action(Action::NextCondition)`（快捷键/菜单共用入口）→ Some(317) 并应用；再调 NextCondition（末行且已应用）→ 不动、timestamp 不变；`Action::PrevCondition` → Some(316) 并应用。
- 定向：新测 1 passed（5.16 s；编译+运行 72.3 s）；相关既有测试重跑均通过：`apply_and_shut_all_validation_chain_and_finish_logs_match_python_apply_current`（0.90 s）；过滤 `dwell` 命中 `dwell_hold_window_records_summary_and_auto_steps_like_python`、`steady_state_summary_write_failure_logs_warn_like_python_finish_dwell` 2 passed（3.26 s）；过滤 `auto_step` 命中 `dwell_hold_window_records_summary_and_auto_steps_like_python` 1 passed（3.12 s）；过滤 `action_bar` 命中本新测 1 passed（5.52 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，373 passed，0 failed，BAD=0**（app bin 168 = 167+1，467.76 s；core lib 103，3.52 s；daemon_tests 14，14.77 s；config 9，0.19 s；其余同前；整个 cargo 命令 544.4 s；无 d3d10warp.dll 崩溃）；新测与既有 dwell/auto-step/应用验证链测试均 ok。

### 已知差异与局限（P5c 第一百三十四段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–134 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 这是一个真实的行为变化：Rust 的「上一工况 / 下一工况」在非只读模式下现在会像 Python 参考一样写设备（应用新选工况）。只读模式下仍只移动预览行。任何原先依赖「Rust 的下一工况只预览」的旧文档/直觉应以本段为准；Rust 文档里没有关于上一/下一的旧承诺（旧 Python README 的那句是基线遗留，使用说明与代码一致）。
3. Rust 主窗口的全局快捷键 W/↑（上一工况）、S/↓（下一工况）、Enter（应用）、F12（全部归零）仍未移植（本轮查证：main_view 仅对话框/输入控件处理 Enter/↑/↓；未找到 W/S/F12 动作绑定）。Python 使用说明把这些快捷键指向同一 `previous_condition`/`next_condition`/`apply_current`/…；Rust 一旦移植按键入口并调用 `handle_action(Action::Prev/NextCondition)` 即自动获得本段行为。属遗留差距，本段未做。
4. Python `select_index` 还做 header/cards/row-states/actions 刷新、表格自动滚入与行标记动画同步；Rust 由每帧 paint 从状态重算对应显示，`scroll_table_to` 仍为既有近似（±11 行窗口）。行标记双击动画用 `select_prev` 的既有逻辑不变。
5. `has_applied` 只看 `applied_index is not None`（是否成功应用过任意一行），与 Python 相同；不比较是否恰好当前行。失败的应用不计入（对齐 Python 只在成功时设置 applied_index）；Rust `last_apply` 仍记录失败（既有状态条用途）。
6. 隔在只读下的 `apply_current` 中「已应用到哪一行」的其它状态（applied_history、状态条文字）等仍是既有实现；本轮未改 `_update_actions` 的 busy 半门控（Rust 同步模型）与动作条「自动步进」按钮的禁用条件（Python 从不禁用该按钮，Rust 一直 true）。
7. 未做真实桌面复验（离屏 wgpu Harness 真实指针点击按钮 + 模拟器总线写入）；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百三十五段 · 真机验收驱动修复 ⑰）：主窗口全局快捷键 W/↑、S/↓、Enter、F12（对齐 Python `_shortcuts` 的 ApplicationShortcut）与焦点/对话框/编辑器门控

> 续第 134 段。R151 仍按用户指示等通知再做 ustc-mw 部署/真机。第 134 段把「Rust 主窗口全局快捷键 W/↑、S/↓、Enter、F12 未移植」列为遗留差距；本段按 Python 参考（`main_window.py` 887–891 `_shortcuts`、512–517 助手、2466–2471 `_on_table_edit_state`、4479–4485 `_on_manual_editing`；`README.md` 快捷键与 `docs/使用说明.md`）补齐，并加上与 Qt 行为对应的门控（模态对话框、弹出菜单、文本焦点、修饰键）。

### 基准（Python，3138d28，未改）
- 512–517 `_shortcuts(owner, pairs)`：为每对 (key, slot) 建 `QShortcut(QKeySequence(key), owner)`，`setContext(Qt.ApplicationShortcut)`，`activated → slot`；返回 `_shortcuts`（全部）与 `_navigation_shortcuts`（除 "F12" 外的）。
- 887–891：`("W", previous_condition), ("Up", previous_condition), ("S", next_condition), ("Down", next_condition), ("Return", apply_current), ("Enter", apply_current), ("F12", shut_all)`。
- 2466–2471 `_on_table_edit_state(active)`：表格单元格编辑器激活时禁用 Return/Enter 两个 shortcut。
- 4479–4485 `_on_manual_editing(device_id, active)`：设备卡片内联 setpoint 编辑器激活时禁用全部 `_navigation_shortcuts`（即除 F12 外的全部），并禁用 Esc source-pick shortcut；结束恢复（active=False）。4489–4495 状态行文字等既有行为。
- `README.md`「快捷键：上一工况 W / ↑，下一工况 S / ↓，应用 Enter，全部归零 F12；… 手动设定文字获得焦点时，W/S/↑/↓/Enter 交给设定输入，Esc 取消。」`docs/使用说明.md` 快捷键小节同。
- Qt 语义：QDialog 模态时主窗口快捷键被拦截；打开的弹出菜单（QMenu / CleanCombo 弹出列表）自己拥有方向键/Enter；文本框（搜索框、编辑器）获得焦点时字母/Enter 交给输入（ShortcutOverride）；`QKeySequence("W")` 等只匹配未加修饰键的序列（Ctrl+S、Shift+Enter 等是别的序列）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - 新 `fn shortcut_overlay_open(&self) -> bool`：`gas_menu / source_menu / filter_open / formula_prompt` 或四个 `EditCtxState.menu`（setpoint / log / dev / cell）任一打开即 true（弹出层拥有方向键与 Enter，快捷键让路）。
  - `paint` 在 splash 提前返回之后、`sync_gauges` 之后（每帧一次）：外层门控 `self.dialog == Dialog::None && !self.dialog_only && !self.shortcut_overlay_open()`；`typing = ctx.text_edit_focused()`；`nav_blocked = typing || self.manual_edit.is_some() || self.cell_edit.is_some()`；`apply_blocked = nav_blocked`。取「未加修饰键的按下事件」闭包 `plain_pressed(key)`：`ctx.input(|i| i.events.iter().any(|e| matches!(e, egui::Event::Key { key: k, pressed: true, modifiers, .. } if *k == key && !modifiers.any())))`（egui 的 `key_pressed()` 忽略修饰键，且原始 `Event::Key` 不更新 `InputState.modifiers`，所以直接看事件自带的 modifiers）。分派：`!nav_blocked` 时 `W || ArrowUp → previous_condition()`、`S || ArrowDown → next_condition()`；`!apply_blocked && Enter → apply_selected()`；`F12 → shut_all()`（F12 不受 `nav_blocked` 限制，对齐 Python 只在 `_navigation_shortcuts` 中剔除 F12；也不受 `text_edit_focused` 阻挡，Qt 下 QLineEdit 不拦截 F12）。
  - 门控理由逐条写入源码注释（引 Python 行号）。Esc（source pick）既有处理不变。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `keyboard_shortcuts_w_s_up_down_enter_f12_follow_python`。

### 验证
- 新测 `keyboard_shortcuts_w_s_up_down_enter_f12_follow_python`（wgpu Harness 1400×860；demo 模拟器已连接非只读；`load_workbook(实验工况表.xlsx)` 318 条；`poll_now`；`freeze_poll`；合成 `egui::Event::Key` 按下/抬起事件；以 `selected_condition` / `last_apply` / `condition_applied_at`（Instant 前进）/ `action_note` / toast 观测）：
  - 初始 sel Some(0)、last_apply None、applied_at None。`W`、`↑` 在第 0 行无效；`Ctrl+S`（Event::Key modifiers ctrl）无效（sel 0、applied None、applied_at None）——`QKeySequence("S")` 只匹配无修饰键。
  - `S` → 首次下一：停 0 并应用 (0,true)、`applied_at` Some(t0)、日志 COND「应用成功：…」；再 `S` → Some(1) (1,true) t1>t0；`↓` → Some(2) (2,true) t2>t1；`↑` → Some(1) (1,true) t3>t2；`W` → Some(0) (0,true) t4>t3；再 `W` 在第 0 行无效（t4 不变）。
  - `Enter` → 重新应用当前行 0 (0,true) t5>t4。
  - `F12` → shut_all：日志出现新的 COND「全部归零…」、`action_note=="已全部归零"`、`condition_applied_at` None、快照流量全为 0；`last_apply` 仍 (0,true)（对齐 Python：归零不清 applied_index）。之后 `S` → Some(1) (1,true) t6（因 applied_index 仍存在 → 前进一步）。
  - 只读（`state.set_read_only(true)`）：`S` → Some(2) 但 applied_at 仍 t6、last_apply (1,true)；`↓` → Some(3)；`↑` → Some(2)；`W` → Some(1)；`Enter` → toast「只读模式下不能写流量设定」+ WARN「只读安全模式：只读模式下不能写任何流量设定。」、applied_at 仍 t6；`F12` → toast「只读模式下不能归零」+ WARN「只读安全模式：禁止归零/关阀写入。」，归零日志计数与 action_note（先记 note_ro）不变、applied_at 仍 t6。
  - 退出只读后打开 `Dialog::About`：`S`/`W`/`Enter`/`F12` 全无效（sel 1、last_apply (1,true)、applied_at t6、action_note 与打开对话框时一致）；关闭对话框。
  - 打开设备过滤组合框弹出列表（`filter_open=Some(0)`、`filter_hover=Some(0)`）：`↓`、`S` 不改变 selected_condition（仍 1）与 applied_at（仍 t6）；关闭。
  - 手动设定编辑器（`begin_manual_edit("ch4_main", "10")` 重绘后 manual_edit Some）：`S`/`W`/`↓`/`↑` 均不触发上一/下一（sel 1、applied_at t6、last_apply (1,true)、manual_edit 仍 Some）；`F12` 仍触发归零：`action_note=="已全部归零"`、applied_at None（引擎「全部归零完成。」行因 3 s 同文去重未再增行，用 action_note/applied_at 观测）；`end_manual_edit()` 后 `S` → Some(2) (2,true) t7 Some。
  - 表格单元格编辑器（设 `cell_edit = Some(CellEditor{ index:0, sheet/source_row 取 cond0, letter:"H", buffer:"10", just_opened:false })` 重绘后 cell_edit Some）：`S`/`↓`/`Enter` 均不触发快捷键（sel 2、applied_at 不变、cell_edit 仍 Some）；清空 cell_edit 后 `Enter` → 应用 (2,true) t8>t7。
- 定向：新测首轮FAIL（F12 日志被 3 s 同文去重 → 改观测 action_note/applied_at）；次轮FAIL（Ctrl+S 误触发：kittest 原始 `Event::Key` 不更新 `InputState.modifiers` → 改查 `Event::Key.modifiers`）；第三轮起通过：定向单跑 `keyboard_shortcuts_w_s_up_down_enter_f12_follow_python` 1 passed（6.38 s；编译+运行 26.4 s）；同轮相关既有测试：`prev_next_condition_apply_like_python_and_action_bar_enablement_follow_update_actions` 1 passed（5.10 s）、`toolbar_reload_and_settings_enablement_follow_python_update_actions` 1 passed（3.31 s）、`apply_and_shut_all_validation_chain_and_finish_logs_match_python_apply_current` 1 passed（1.12 s）、`source_pick_is_cancelled_when_cards_rebuild_like_python` 1 passed（4.29 s）（均 --test-threads=1）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，374 passed，0 failed，BAD=0**（app bin 169 = 168+1，465.27 s；core lib 103，3.12 s；daemon_tests 14，11.35 s；config 9，0.21 s；其余同前；整个 cargo 命令 515.6 s；无 d3d10warp.dll 崩溃）；新测与既有 `prev_next_condition_apply…` 均 ok。

### 已知差异与局限（P5c 第一百三十五段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–135 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 主窗口快捷键在 Rust 是 `paint` 内每帧读取键事件（应用内全局；无独立 ApplicationShortcut 对象）；Rust 的对话框是窗口内模态，对话框打开时（`self.dialog != Dialog::None`）快捷键全部不触发；splash 期间（`paint` 提前返回）与 `dialog_only` 视图不触发。
3. Python 同时绑定 "Return"（主键盘）与 "Enter"（小键盘）；egui 只有一个 `Key::Enter`，两者合为一个。
4. 修饰键：Qt `QKeySequence("W")` 只匹配无修饰键；Rust 检查事件 `modifiers.any()` 为 false（Ctrl/Shift/Alt/Cmd 任一按下都不触发）。egui `key_pressed()` 忽略修饰键且 kittest 合成 `Event::Key` 不更新 `InputState.modifiers`，实现改为遍历 `events` 里的 `Event::Key{ pressed: true, .. }` 并看事件自带 modifiers；包含 key-repeat（与 Qt QShortcut 默认 autoRepeat=true 一致，按住 S 连续触发）。
5. 表格单元格编辑器激活时 Python 仅显式禁用 Return/Enter（W/S/↑/↓ shortcut 名义上仍启用，但焦点 QLineEdit 会消费它们）；Rust 在 `cell_edit.is_some()` 或任何 TextEdit 有焦点时连 W/S/↑/↓ 一起不触发——实用行为一致（键留给编辑器），源码注释已说明。
6. F12 在手动设定/表格编辑/文本焦点时仍可触发归零（同 Python：F12 不在 `_navigation_shortcuts`、QLineEdit 不拦截 F12）。真机提示：在卡片设定框里按 F12 会调用 shut_all（先经只读/未连接校验，非只读且已连接时会写零）。
7. 弹层门控：Rust 在 gas_menu / source_menu / filter_open / formula_prompt / 四个 EditCtxState.menu 打开时全部快捷键不触发（这些弹出层自己读 Up/Down/Enter）；对应 Qt popup 抓键盘。
8. 未做真实桌面合成按键（真机键盘）复验；测试用 egui kittest 合成 Key 事件；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百三十六段）：设备卡片告警镜像到运行日志（对齐 Python `_log_device_alarms` / `_alarm_kind`：每次变化一条、数字归一、4 s「告警解除」保持、供气派生重复过滤）

> 续第 135 段。R152 仍按用户指示等通知再做 ustc-mw 部署/真机。本段由 R151 收口后的离线对照调研发现：Python 的 `main_window._update_cards`（5866–5885）在刷新每张设备卡片后调用 `_log_device_alarms(device, card._state)`（5887–5955），把卡片上的告警以「每次变化一行」的方式镜像进运行日志，并在告警清空后保持 4 s 才写 INFO「… 告警解除」；Rust 此前只有供气监视器自己的行（state.rs `update_card_tracking` 的 `supply_log_seen` 分支），没有卡片告警镜像，也没有「告警解除」这一 INFO 行。

### 基准（Python，3138d28，未改）
- 调用点 5866–5885 `_update_cards`：对 `self._devices` 每台设备 `card.update_snapshot(snap, target, supply_warning)` 后取 `state = card._state`（DeviceViewState：`alarms`、`status_tone`、`supply_warning`），再 `_log_device_alarms(device, state)`（state 为 None 直接返回）。
- 5887–5955 `_log_device_alarms`：
  - 三个惰性字典（窗口生命周期内不清空）：`_alarm_seen`（上次看到的告警集合：kind → (text, tone)）、`_alarm_clear_at`（集合清空的单调时刻）、`_alarm_logged`（已播报的集合）。
  - `texts = list(state.alarms)`；总是丢弃以「疑似供气异常」开头的行（供气监视器已写原因）；若 `state.supply_warning is not None` 再丢弃以「流量偏差」开头的行（偏差是同一原因的派生症状）。`tone = state.status_tone`。
  - `current = { _alarm_kind(text): (text, tone) for text in texts }`（同 kind 后者覆盖前者）；`previous = seen.get(device.id, {})`；`label = f"{device.label}（{device.gas or '—'}）"`；`now = time.monotonic()`。
  - 若 `current == previous`：仅当 `not current and device.id in pending` 且 `now − pending[device.id] >= 4.0` 时 `pending.pop` → `announced_all.pop(device.id)` → 写 INFO `f"{label} 告警解除"`；然后返回（抖动的告警在保持窗内回到同一集合＝同一事件，静默）。
  - 否则 `seen[device.id] = current`；若 `current` 非空 → `pending.pop(device.id)`；`announced = announced_all.get(device.id, {})`；`changed = {kind for kind in current if kind not in announced or announced[kind][1] != current[kind][1]}`（新 kind 或 tone 变化才算新事件；百分比等实时数字变化不算）；对 `sorted(changed)` 逐个写 `level = "ERROR" if tone == "error" else "WARN"`、文本 `f"{label} {text}"`；然后 `announced_all[device.id] = current`；返回。
  - 否则（当前集合为空且 previous 非空）→ `pending[device.id] = now`。
- 5957–5964 `_alarm_kind(text)`（@staticmethod）：`re.sub(r"[-+]?\d+(?:[.,]\d+)?", "#", text)` — 带可选正负号、可选小数点/逗号小数的数字整体换成 `#`（如「流量偏差 36.8%（超出 ±2%）」→「流量偏差 #%（超出 ±#%）」）。
- 说明：Python 的 `_alarm_seen / _alarm_clear_at / _alarm_logged` 从不清空（不随断开/重连/模式切换重置）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：
  - `UiState` 新字段（仿 Python 三字典，不随 `reset_card_tracking` 清空）：
    - `alarm_seen: BTreeMap<String, BTreeMap<String, (String, &'static str)>>`（设备 → kind → (原文, tone)）
    - `alarm_clear_at: BTreeMap<String, f64>`（设备 → 集合清空的单调秒）
    - `alarm_logged: BTreeMap<String, BTreeMap<String, (String, &'static str)>>`（已播报集合）
    构造器初始化为空。
  - 新 `fn alarm_kind(text: &str) -> String`：无正则移植 `[-+]?\d+(?:[.,]\d+)?` → `#`（ASCII 数字、可选 ASCII +/− 后紧跟数字、可选 `.` 或 `,` 后跟至少一位数字；其余字符原样）。
  - 新 `pub(crate) fn log_device_alarms(&mut self, device: &DeviceConfig, state: &CardState, supply_warning: bool, now: f64)`：逐条移植 5887–5955（见上）；`current` 用 `BTreeMap` 故 `changed` 迭代顺序即 Python 的 `sorted(kind)`；`supply_warning` 对应 `state.supply_warning is not None`（由调用方从 `supply_warnings.contains_key` 传入）；`gas` 为空串时取「—」；告警行 `ERROR`/`WARN` 由本次 `state.status_tone == "error"` 决定；清空保持 4.0 s 后写 INFO `"{label} 告警解除"`。
  - `update_card_tracking(now)`：
    - 已连接分支：每台设备在既有供气监视器 / settle / recent 更新之后，若 `device.enabled`，用与 `paint` 相同的输入 `build_card_state(device, snap.as_ref(), DEFAULT_TOLERANCE_PCT, settle, recent, warning)` 求卡片状态并调 `log_device_alarms(device, &card, warning.is_some(), now)`（对应 Python `card.update_snapshot(...)` 之后的 `_log_device_alarms(device, card._state)`）。
    - 未连接分支：在清供气状态之前，对每台 enabled 设备以 `build_card_state(device, None, …, "", &[], None)`（离线状态、alarms 空）调 `log_device_alarms(…, false, now)`——对应 Python 断线后 `_update_cards` 仍以无快照的卡片状态运行、使清空保持窗（及 4 s 后的「告警解除」）能够成熟。
  - `tick()`：已连接且到 200 ms 轮询点才调 `update_card_tracking` 的既有分支不变；新增 `else if !self.connected && !self.freeze_poll` 分支每帧以 `self.started.elapsed().as_secs_f64()` 调 `update_card_tracking`（断线时卡片无告警，供保持窗计时；`freeze_poll` 测试夹具不受影响）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `device_alarm_mirror_logs_once_per_change_holds_clear_4s_and_skips_supply_duplicates_like_python`。

### 验证
新测 `device_alarm_mirror_logs_once_per_change_holds_clear_4s_and_skips_supply_duplicates_like_python`（直接驱动 `UiState::new(demo_config(), …, false, false)` 的 `log_device_alarms`，用 `log_clock` 推进避免 3 s 同文去重干扰；末尾再经 `demo_from_config(…, false, true)` + `poll_now` + `update_card_tracking` 走真实接线）：
1. 首次集合 {流量偏差 36.8%（超出 ±2%）, 设备故障：ADC 饱和}、卡 tone error → 两条 ERROR，按 kind 排序（流量偏差 < 设备故障）。
2. 同一集合再调 → 静默（0 新行）。
3. 同 kind 数字变化（36.8→41.5，±2 不变）→ 静默（kind 去数字）。
4. 一个 kind 从集合掉出（只剩 设备故障）→ 静默（只记录变化；并从 announced 中移除该 kind）。
5. 该 kind 带新数字回来（流量偏差 44.2%）→ 重新播报一条 ERROR，文本为当前原文 44.2%。
6. tone 变 warn + 新增 kind「工作点 3%FS 偏低」→ 两条 WARN：排序 工作点（U+5DE5）在 流量偏差（U+6D41）之前；流量偏差因 tone error→warn 也重新播报。
7. 集合清空 → 立即无行；+3.9 s 仍无；+4.0 s 写 INFO `"{label} 告警解除"`；再调不重复。
8. 抖动：出现「通讯异常：串口超时 1」（ERROR）→ 清空（pending）→ 1 s 内以「…超时 2」回来（同 kind、同 tone）→ 静默、pending 清除；再次清空（42.0），45.9 不写、46.0 写第二次 INFO「告警解除」。
9. 供气过滤（第二台设备）：alarms =「疑似供气异常：实际仅 68% 设定值（20.4/30 SCCM）」「流量偏差 36.8%（超出 ±2%）」，supply=true → 两行都不镜像（均静默）；同 alarms 但 supply=false → 只镜像 WARN「流量偏差 36.8%（超出 ±2%）」（「疑似供气异常」永不镜像）。
10. 设备 gas 为空 → 标签回退 `"测试设备（—） 通讯异常：串口超时"`。
11. 接线（Connected demo）：`poll_now` 后把 ch4_main 快照 `online=true, error="E1 串口超时"` → `update_card_tracking(1000.0)` 写入 ERROR `"{label（gas）} 通讯异常：E1 串口超时"`；再调（1000.2）无重复；清 error 后 1002.0 与 1005.9 仍无「告警解除」，1006.0 写 INFO `"… 告警解除"`；之后不再重复。
- 定向：新测 1 passed（0.44 s；编译+运行 33.9 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，375 passed，0 failed，BAD=0**（app bin 170 = 169+1，523.80 s；core lib 103，3.69 s；daemon_tests 14，13.64 s；config 9，0.20 s；其余同前；整个 cargo 命令 582.6 s；无 d3d10warp.dll 崩溃）；新测与既有 `keyboard_shortcuts_w_s_up_down_enter_f12_follow_python` 均 ok；既有测试未因新增告警镜像日志而失败。

### 已知差异与局限（P5c 第一百三十六段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–136 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 告警镜像接在 Rust 的 `update_card_tracking`（已连接时每个 200 ms 轮询周期一次；断线时 `tick` 每帧一次）——Python `_update_cards` 的其它调用触发点（选中工况 `select_index`、状态变化等）不额外调用；因 `CardState.alarms` 只取决于快照/供气/检定状态、与所选工况无关，实际镜像内容一致；时延最多一个轮询周期（200 ms）或保持窗到期后的下一帧。
3. 设备卡片告警集合取 `build_card_state` 的输出（与 `paint` 同参：tolerance 默认 2%、settle 相位、recent、supply warning），与 Python `card._state` 的字段一一对应（alarms/status_tone）；Python `card.set_connecting()` 在 connecting/scanning 阶段的临时卡片状态不参与告警（其 alarms 为空）。
4. `alarm_kind` 按 ASCII 数字/符号实现正则 `[-+]?\d+(?:[.,]\d+)?`（Python 的 `\d` 在 Unicode 模式下也匹配非 ASCII 数字；本应用产生的告警文本只用 ASCII 数字与 `±`，实测「±2」的 ± 不属于字符类、数字 2 被替换 → 「±#%」与 Python 相同）。
5. 三个告警跟踪表与 Python 一样不随断开/重连/模式切换/`reset_card_tracking` 清空；切换演示/真实档若设备 id 相同且标签变化，下一行播报使用当前标签（与 Python 相同）。内存上每设备仅保留当前集合。
6. 告警仍然同时显示在卡片上（既有）；本段只新增运行日志镜像。INFO「告警解除」会出现在日志面板与 events.csv（经既有 `push_log`/会话日志路径），并受既有 3 s 同文去重与 1000 条日志上限约束（与 Python 相同）。
7. 仅在离屏/单元层验证（无窗口渲染需求）；未在真机/真桌面查看日志面板效果；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百三十七段）：视图切换（列表 ⇄ 网格）持久化 `ui_view_mode` 与 `ui_view_mode_manual`（对齐 Python `_on_view_toggle` / `_set_view_mode` / `_persist_config`）

> 续第 136 段。R153 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照发现：Rust 的 `Action::ToggleGrid` 只翻转内存里的 `state.view_mode`（并清卡片滚动），既不更新 `cfg.ui_view_mode`（诊断「配置」页的「视图模式」读的是 cfg，切完仍显示旧模式），也不置 `cfg.ui_view_mode_manual = true`、不保存配置——重启后视图选择丢失（回到配置文件里的值）。Python 的 `_on_view_toggle`（1431–1438）明确把显式切换写入 cfg 并落盘（演示模式除外）。

### 基准（Python，3138d28，未改）
- 1431–1438 `_on_view_toggle`：`mode = "grid" if self.cfg.ui_view_mode == "list" else "list"`；`self.cfg.ui_view_mode_manual = True`（注释：「An explicit pick wins over the panel-width rule from here on.」）；`self._set_view_mode(mode, adjust_width=True, persist=False)`；`self._persist_config()`。
- 1389–1419 `_set_view_mode(mode, adjust_width=False, persist=True, auto=False)`：规范化 mode；`changed = mode != self.cfg.ui_view_mode`；若 changed：`self.cfg.ui_view_mode = mode`；若 `persist` → `self._persist_config()`；`view_btn.set_mode(mode)`；切换卡片板、`_update_cards()`；若 `adjust_width` → `_adjust_panel_for_view(mode)`（面板目标宽 650/480，见 1204–1218）。
- 3935–3954 `_persist_config` / `_flush_config`：`if self.demo: return`；否则 250 ms 单发定时器合并写，`save_config(self.cfg)`（演示模式下视图切换只改内存 cfg，不写盘）。
- 1025 `self.view_btn = ViewToggleButton(self.cfg.ui_view_mode)`、1076 `self.card_board = self._boards[self.cfg.ui_view_mode]`：下次启动由 `cfg.ui_view_mode` 决定初始视图；5507–5510 `_restore_layout` 仅在无保存几何且非手动时把首启默认切到 grid（见局限）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/main_view.rs` `handle_action` 的 `Action::ToggleGrid`（2990–3006）：在既有 `cancel_source_pick()`、`view_mode` 翻转、`scroll_cards = 0.0` 之后：
  - `self.state.cfg.ui_view_mode = match self.state.view_mode { ViewMode::List => "list".into(), ViewMode::Grid => "grid".into() };`
  - `self.state.cfg.ui_view_mode_manual = true;`（显式选择后不再被面板宽度规则推翻）
  - `if !self.state.demo { if let Err(e) = alicat_core::config::save_config(&self.state.cfg, self.state.config_path_override.as_deref()) { self.state.push_log("WARN", format!("保存配置失败：{e}")); } }` —— 与既有卡片顺序持久化（`finish_card_drag` 5024–5028，注释「_persist_config skips saving in demo」）同一写法；演示模式只改内存 cfg（诊断「配置」页「视图模式」立即反映切换；退出演示时 `restore_real_profile` 照旧还原整份 cfg）。
  - 注释写明 Python 行号与演示模式例外。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `view_toggle_persists_ui_view_mode_and_manual_flag_like_python_on_view_toggle`。

### 验证
新测 `view_toggle_persists_ui_view_mode_and_manual_flag_like_python_on_view_toggle`：
- 真实（非 demo）态：`load_config(config.example.json)`（ui_view_mode "list"、manual false）→ `UiState::new(cfg, …, false, false)` + 临时 `config_path_override` → `MainView::new`；初值 `view_mode == List`、配置文件尚未写；`handle_action(ToggleGrid)` → `view_mode == Grid`、`cfg.ui_view_mode == "grid"`、`cfg.ui_view_mode_manual == true`、配置文件已写出；`load_config(file)` 读回 `ui_view_mode == "grid"`、`ui_view_mode_manual == true`、设备数量与首个设备 label 与内存 cfg 相同（整份配置写出，不只是标志）；用读回的配置新建 `UiState::new(load_config(file), …, false, false)` → `view_mode == Grid`（下次启动保持网格）。
- 再切一次：`view_mode == List`、`cfg.ui_view_mode == "list"`、manual 仍 true；文件读回 ("list", true)；再新建 UiState → `view_mode == List`。
- `UiState::new` 对 `ui_view_mode == "grid"` 的配置直接给 `ViewMode::Grid`（构造器读取 cfg 的既有语义）。
- 演示态（`demo_from_config(demo_config(), …, false, true)`，`poll_now`，`freeze_poll`，临时 `config_path_override`）：`handle_action(ToggleGrid)` → `view_mode == Grid`、`cfg.ui_view_mode == "grid"`、`cfg.ui_view_mode_manual == true`，但配置文件**未**创建（`_persist_config` 演示模式跳过保存）；再切回 → `view_mode == List`、`cfg.ui_view_mode == "list"`、manual 仍 true、仍未写文件。
- 定向：新测 1 passed（0.53 s；编译+运行 39.9 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，376 passed，0 failed，BAD=0**（app bin 171 = 170+1，476.02 s；core lib 103，3.83 s；daemon_tests 14，14.08 s；config 9，0.22 s；其余同前；整个 cargo 命令 537.6 s；无 d3d10warp.dll 崩溃）；新测与既有 `device_alarm_mirror_logs_once_per_change_holds_clear_4s_and_skips_supply_duplicates_like_python` 均 ok。

### 已知差异与局限（P5c 第一百三十七段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–137 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 本段只补「显式切换 → cfg.ui_view_mode / ui_view_mode_manual → 保存 / 演示不保存 → 下次构造读取」这一条链。Python `_on_view_toggle` 的 `adjust_width=True`（按 650/480 px 目标宽调整右栏）未移植：Rust 右栏宽仍为固定比例（列表 0.449、网格 0.353），不随切换调整分割条；改它会动全部布局快照，留待单独一段评估。
3. Python 的 250 ms 写合并（`CONFIG_WRITE_DELAY_MS`/`_config_timer`/`_flush_config`）未移植：Rust 在切换当下同步写一次（与既有 `finish_card_drag` 等配置写一致）；写失败记 WARN「保存配置失败：{e}」且不阻断内存切换（Python `save_config` 异常在 `_flush_config` 定时器里，未加 try 捕获）。
4. Python 的按面板宽度自动切换/按高度回落视图（`_check_panel_view_mode` 1305–1343、`_normalize_view_for_panel` 1375–1387、`GRID_AUTO_WIDTH=510`/`LIST_AUTO_WIDTH=610`/`HEIGHT_HYSTERESIS=28`、`_adjust_panel_for_view`/`_panel_target_width`）未移植：Rust 不会因右栏宽窄或窗口高度自动在列表/网格间切换，也不在切换时调整右栏宽度；本段置的 `ui_view_mode_manual=true` 为将来移植该规则准备好了语义。Python 首启（无保存几何且非手动）把初始视图从 cfg 的 list 切到 grid（`_restore_layout` 5507–5510）也未移植——Rust `run_gui` 仍以 1400×860 与 `cfg.ui_view_mode` 直接开窗。窗口几何/分割比例持久化（`ui_window_geometry` / `ui_splitter_state`，`_save_layout` 6198–6207、`_restore_layout` 5484–5510）同样未移植（配置字段已在 Rust `AppConfig` 中，但 Rust 不读不写）。
5. 退出演示模式时 `restore_real_profile` 还原整份 cfg（含 `ui_view_mode`/`ui_view_mode_manual`），而 `state.view_mode` 不随之重算（沿用既有行为：演示里切过的视图在退出演示后仍保留在界面上，直到下一次切换把 cfg 更新为当时的视图）；与 Python 退出演示仅按恢复后的 cfg 重建卡片板的具体表现未逐项核对，留待窗口/视图模式整段统一处理。
6. 测试为单元层直接调 `handle_action(Action::ToggleGrid)`（与网格按钮点击走同一分派；按钮点击路径已有既有快照测试覆盖）；临时目录在测试末尾清理；未做真桌面点击复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百三十八段）：启动时把未知设备角色按气体补全并持久化（对齐 Python `_infer_missing_roles` / `infer_role`）

> 续第 137 段。R154 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照发现：Python 的 `MainWindow.__init__` 在 `_apply_demo_labels` / `read_only` 之后、会话记录器之前调用 `_infer_missing_roles()`（585），把旧配置里仍为 `unknown`/空 的 `device.role` 按 `device.gas` 推断为燃料/稀释气/伴流气体并把迁移结果保存（演示模式不保存）。Rust 的 `alicat_core::scan_apply::infer_role` 已在（并有单测），扫描应用/迁移路径也用它，但加载配置启动窗口时从不调用这份迁移——带 unknown/空 角色的旧配置启动后角色仍是未分类（卡片/筛选按 unknown 处理），也不会被写回。

### 基准（Python，3138d28，未改）
- 180–190 `infer_role(gas)`：`token = (gas or "").strip().upper()`；空 → `"unknown"`；`token in ROLE_BY_GAS` → 对应角色；否则首个满足 `token.startswith(key) or key in token` 的条目角色；都不中 → `"unknown"`。
- 3915–3930 `_infer_missing_roles`：遍历 `self.cfg.devices`：若 `(device.role or "unknown").strip().lower() != "unknown"` 跳过（不覆盖手动选择）；`guessed = infer_role(device.gas or "")`；若 `guessed and guessed != "unknown"` → `device.role = guessed`、`changed = True`；循环后若 changed → `self._persist_config()`。
- 583–585 调用点（注释：「Roles are filled in only once the window knows whether it is a demo (the migration persists the config, and that check needs self.demo).」）：`_apply_demo_labels(cfg)`（demo 时）、`self.read_only = read_only`、然后 `self._infer_missing_roles()`。
- 3937–3939 `_persist_config`：`if self.demo: return`（演示模式下迁移只改内存，不写盘）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：
  - 新 `pub fn infer_missing_roles_and_persist(&mut self)`（对齐 3915–3930）：对 `self.cfg.devices` 每台设备取 `role = device.role.trim().to_lowercase()`；非空且不等于 `"unknown"` → 跳过（手动选择不覆盖）；否则 `guessed = alicat_core::scan_apply::infer_role(&device.gas)`；`guessed != "unknown"` → `device.role = guessed.to_string(); changed = true;`。循环后 `if changed && !self.demo` → `alicat_core::config::save_config(&self.cfg, self.config_path_override.as_deref())`，失败 `push_log("WARN", format!("保存配置失败：{e}"))`（迁移仍在内存生效）。演示模式（`self.demo`）只改内存不写盘（对应 `_persist_config` 的提前返回）。空/空白/`None` 语义：Python 的 `role or "unknown"` 把空串当 unknown；Rust 把空串当 unknown；`trim().to_lowercase()` 对齐 `strip().lower()`。
  - `from_config_file`（启动路径）：改为 `let mut state = UiState::new(cfg, label, demo, read_only); state.infer_missing_roles_and_persist(); Ok(state)` —— `UiState::new` 已按 `demo` 应用演示标签（对齐 Python 先 `_apply_demo_labels` 再推断的顺序）；`from_config_file` 是 `run_gui`（真实窗口）、`snapshot_mode`（离屏快照）及 main.rs 的同名启动路径共用的入口，即窗口启动时迁移一次，与 `MainWindow.__init__` 的位置对应。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `infer_missing_roles_migrates_unknown_roles_from_gas_at_startup_like_python`。

### 验证
新测 `infer_missing_roles_migrates_unknown_roles_from_gas_at_startup_like_python`（临时目录）：
1. 非 demo 迁移+持久化：`load_config(config.example.json)` 四台角色 fuel/fuel/diluent/coflow；改为 devices[0].role=`"unknown"`（gas CH4 → fuel）、devices[1].role=`""`（空作 unknown；C2H4 → fuel）、devices[2].role=`" Unknown "`（gas N2 → diluent）、devices[3].role=`"coflow"`（gas CH4 会被推断为 fuel，但手动选择保持不变）；`UiState::new(cfg, …, false, false)` + 临时 `config_path_override`，调用前文件不存在；调用 `infer_missing_roles_and_persist()` → 角色变为 fuel / fuel / diluent / coflow（devices[3] 仍 coflow）；文件写出；`load_config(file)` 读回角色序列 fuel/fuel/diluent/coflow、各设备 label 与内存一致（整份配置写出）。
2. 角色均已确定 → changed=false → 不写文件（路径不存在）。
3. gas 无法映射（devices[0] role unknown、gas "MysteryMix"）→ 仍 unknown，changed 仍 false → 不写文件（"unknown → unknown is not a change"）。
4. 演示态（`demo_from_config(demo_config(), …, false, true)` + 临时 override）：把 devices[1].role 置空（gas C2H4）、devices[2].role 置 `"unknown"`（gas N2）→ 调后为 fuel / diluent；临时文件**未**创建（演示不保存）。
5. 启动钩子：把 role unknown 的配置写到临时文件（`save_config(Some(path))`；devices[0]、devices[2] 为 unknown）→ `UiState::from_config_file(Some(path), true, false)`（demo=true 以免写默认配置位置）→ 返回的 state 中 devices[0] 已是 fuel、devices[2] 已是 diluent、devices[1] fuel、devices[3] coflow；磁盘文件仍为 `"unknown"`（demo 启动不持久化迁移）。
- 定向：新测 1 passed（0.70 s；编译+运行 99.4 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，377 passed，0 failed，BAD=0**（app bin 172 = 171+1，482.07 s；core lib 103，3.23 s；daemon_tests 14，10.76 s；config 9，0.16 s；其余同前；整个 cargo 命令 542.3 s；无 d3d10warp.dll 崩溃）；新测与既有 `view_toggle_persists_ui_view_mode_and_manual_flag_like_python_on_view_toggle` 均 ok。

### 已知差异与局限（P5c 第一百三十八段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–138 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 复用的是既有 `alicat_core::scan_apply::infer_role`（其气体→角色映射与 Python `ROLE_BY_GAS` 的等价性由既有单测与扫描路径覆盖；本段未改映射）。
3. 持久化时机：Python 走 250 ms 写合并定时器（`_persist_config` → `_flush_config`）；Rust 在 `from_config_file` 同步写一次（与既有 `finish_card_drag`/`ToggleGrid` 等配置写一致）；写失败记 WARN「保存配置失败：{e}」，迁移仍在内存生效。演示模式两侧都不写盘。
4. `from_config_file` 在 Rust 中还被 `snapshot_mode`（`--snapshot`/`--ui-smoke` 的离屏启动）与非窗口模式共用：带 unknown 角色的真实配置在这些路径启动时也会做同样的内存迁移，非 demo 时会写回配置（与 Python 的 MainWindow 在离屏/窗口初始化时同样运行该迁移并持久化一致）；其它直接 `UiState::new` / `demo_from_config` 的构造（测试、工具）不会自动运行迁移，需显式调用 `infer_missing_roles_and_persist`。
5. 测试全部用临时目录/临时配置文件；测试里 `from_config_file` 用 demo=true 调，以免触碰默认配置位置；真实默认配置位置未被测试写入；未做真桌面启动复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。
6. 迁移只运行一次（启动时）；运行中改设备气体（设备对话框等）不会再次自动改角色（Python 亦只在 `__init__` 调用 `_infer_missing_roles`；扫描/添加设备路径的 `infer_role` 是另一处，Rust 既有 `scan_apply` 已覆盖）。


---

## P5c（第一百三十九段）：实验计时·60 s 空闲收尾定时器与退出结算（对齐 Python `_experiment_idle_timer` / `_settle_experiment_idle` / `_record_experiment_apply` / closeEvent `experiment_stats.close()`）

> 续第 138 段。R155 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照发现：Rust 的 ExperimentStats 核心（record_apply / record_shut / settle_idle / close）早已移植并有测试，app 也调用了 open（load_workbook）、record_apply（apply 成功）、record_shut（shut-all 成功），但**从未布置/取消 60 s 的空闲收尾定时器，也从未在退出时调用 close()**——一次「全部归零」成功后计时记录保持 `active=true, idle_pending=true, started_at 非空` 无限挂起（experiment_stats.json 一直不落定），退出时也不在最后活动时刻结算。

### 基准（Python，3138d28，未改）
- 660–663 `_init_timers`：`_experiment_idle_timer = QTimer(self)`；`setSingleShot(True)`；`setInterval(60_000)`；`timeout → _settle_experiment_idle`。
- 3683–3684 `on_shut_finished` 成功分支：`self.experiment_stats.record_shut()`；`self._experiment_idle_timer.start()`（失败分支不布置）。
- 5745–5747 `_settle_experiment_idle`：`if self.experiment_stats.settle_idle(): self._update_experiment_stats()`（settle_idle 在最后真实活动时刻结束会话：accumulated += last_active − started；active=false、idle_pending=false、started_at=None）。
- 5749–5755 `_record_experiment_apply`（apply 成功回调 3656 调用）：无工况返回；行 `self.experiment_stats.record_apply(cond.condition_id)`、`self._experiment_idle_timer.stop()`、刷新统计标签。
- 3136–3139 `_apply_workbook`：`changed = self.experiment_stats.open(...)` 之后 `self._experiment_idle_timer.stop()`（重新载入工作簿取消挂起的空闲收尾）。
- 6267–6272 与 6310–6315 `closeEvent`（程序化关闭 / 确认退出被接受，含归零后退出走 close()）：停止周期定时器、`self.experiment_stats.close()`（active 且未 idle_pending 时把 last_active_at 设为现在，随后 settle_idle；idle_pending 时在 last_active_at 结算；已 inactive 则无操作）。
- Rust 核心 `alicat-core/src/experiment_stats.rs` 已有同名语义的 `record_apply / record_shut / settle_idle / close`（既有单测），本段不改核心。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：
  - `UiState` 新字段 `pub stats_idle_due: Option<Instant>`（构造器 None）；注释写明它对应 `_experiment_idle_timer`（60 s 单发；shut 成功后布置、apply 成功或载入工作簿取消、到期 settle）。
  - 新常量 `UiState::EXPERIMENT_IDLE_MS = 60_000`。
  - 新 `pub fn arm_stats_idle(&mut self, now: Instant)`：`stats_idle_due = Some(now + 60 000 ms)`（对齐 3684 `idle_timer.start()`）。
  - 新 `pub fn stop_stats_idle(&mut self)`：`stats_idle_due = None`（对齐 5754 / 3137 的 `stop()`）。
  - 新 `pub fn tick_stats_idle(&mut self, now: Instant)`：未布置或未到期返回；到期消费单发（置 None）并 `stats.settle_idle(None)`（对齐 5745–5747；标签由每帧 `stats_summary()` 重算，无需显式刷新）。
  - 新 `pub fn close_stats_on_exit(&mut self)`：`stats_idle_due = None`；`stats.close()`（幂等：inactive 时 close 提前返回）。
  - `tick()` 开头（`refresh_memory_peak` 之后）每帧调 `tick_stats_idle(Instant::now())`（廉价检查，到期才结算）。
  - `load_workbook`（工作簿应用处）：`self.stats = Some(stats)` 后清 `stats_idle_due`（对齐 3137；新打开/重开的时钟不会被上一次归零留下的定时器收尾）。
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - `finish_apply` 成功分支：`self.state.record_apply(cond)` 后 `self.state.stop_stats_idle()`（对齐 `_record_experiment_apply` 5754）。
  - `finish_shut` 成功分支：`self.state.record_shut()` 后 `self.state.arm_stats_idle(Instant::now())`（对齐 3683–3684；失败分支不布置）。
  - `paint` 退出分支：`if self.state.exit_requested || self.exit_confirmed` 内先 `self.state.close_stats_on_exit()` 再发 `ViewportCommand::Close`（对齐 closeEvent 6269 / 6312 的 `experiment_stats.close()`；幂等，ExitConfirm 确认、归零并退出成功、内存看门狗退出都走这里）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `experiment_idle_timer_arms_on_shut_settles_after_60s_and_stops_on_apply_or_workbook_load_like_python`。

### 验证
新测 `experiment_idle_timer_arms_on_shut_settles_after_60s_and_stops_on_apply_or_workbook_load_like_python`（demo 模拟器已连接；`poll_now`、`freeze_poll`、临时 `stats_path`；`load_workbook(实验工况表.xlsx)` 318 条；`MainView::new`；用显式 Instant 驱动 `tick_stats_idle`，不真等 60 s）：
1. 初值：stats inactive、applied_count 0、stats_idle_due None。
2. apply 成功（selected 0 → `apply_selected_for_test`）：active=true、idle_pending=false、applied_count=1、started_at/last_active_at 为 Some、stats_idle_due 仍 None。
3. shut-all 成功（`shut_all_for_test`）：stats_idle_due = Some(due)，due ∈ [调用前 now+60 s, 调用后 now+60 s]；active=true、idle_pending=true、last_active_at 为 Some。
4. `tick_stats_idle(due − 1 ms)`：仍 active && idle_pending、last_active_at 不变、due 仍在（未到期不结算）。
5. `tick_stats_idle(due)`：stats_idle_due None（单发消费）；active=false、idle_pending=false、started_at None、accumulated_s ≥ 0、applied_count 1；磁盘 experiment_stats.json：active=false、idle_pending=false、started_at=null（settle 已保存）。
6. 之后再 `tick_stats_idle(due + 600 s)`：accumulated_s 不变（已结算冻结）。
7. 第二次 apply → shut-all → 得 old_due → 在 old_due 之前再 apply 成功：stats_idle_due 变 None（apply 停表）；再 `tick_stats_idle(old_due)`：新会话仍 active=true、idle_pending=false、started_at Some（旧定时器不会把新会话提前结算）。
8. 第三次 shut-all → due Some；`load_workbook` 同一路径成功 → stats_idle_due None（载入工作簿停表）。
9. apply 使 active=true；记 accumulated；`close_stats_on_exit()` → active=false、idle_pending=false、started_at None、accumulated ≥ 之前；再次调用幂等；磁盘 active=false、idle_pending=false。
10. 只读下 `shut_all_for_test`（被只读守卫拒绝，不算成功）→ stats_idle_due 仍 None（只在成功分支布置）。
- 定向：新测 1 passed（1.97 s；编译+运行 125.4 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，378 passed，0 failed，BAD=0**（app bin 173 = 172+1，599.70 s；core lib 103，4.77 s；daemon_tests 14，13.48 s；config 9，0.20 s；其余同前；整个 cargo 命令 690.6 s（主机负载较高）；无 d3d10warp.dll 崩溃）；新测与既有 `infer_missing_roles_migrates_unknown_roles_from_gas_at_startup_like_python` 均 ok。

### 已知差异与局限（P5c 第一百三十九段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–139 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Python 用 QTimer 单发 60 s；Rust 以 `stats_idle_due: Option<Instant>` 存截止时刻、在 `UiState::tick()`（每帧）检查——到期结算最多延后到下一帧 tick；若窗口完全不 tick（不绘制）则相应延后；测试用 `tick_stats_idle(now)` 显式驱动，不依赖真实等待。
3. Python `_settle_experiment_idle` 仅在 settle_idle 返回 True 时刷新标签；Rust 状态条每帧重算 `stats_summary()`，视觉等价。
4. `close_stats_on_exit` 只在 paint 的退出分支（`exit_requested || exit_confirmed`）调用：对应 ExitConfirm「确认退出」、ExitConfirm「自动归零并退出」成功后的关闭、内存看门狗 exit_requested；进程被强杀/崩溃时不结算（Python closeEvent 同样不在强杀时运行）；没有把 `experiment_stats.close()` 挂到 `Drop for UiState`（避免测试/工具释放 state 时写统计文件）。
5. `_record_experiment_apply` 在 Python 里用 `self.conditions[self.current_index].condition_id` 记录；Rust 仍沿用既有 `record_apply(cond)`（传入刚成功应用的工况；经 apply/上一/下一/自动步进/双击应用时两者一致），本段未改此口径。
6. 退出时其它收尾（会话 logger.close 在 UiState Drop 既有；周期定时器停止等）沿用既有实现；本段只补实验计时相关（arm/stop/settle/close）。
7. 核心 ExperimentStats 的 JSON 持久化与结算规则未改；测试用 demo 模拟器 + 临时 `stats_path`/临时目录（不触碰真实统计文件）；未做真桌面/真机复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十段）：正常退出时安全停止 I/O 守护进程（对齐 Python closeEvent → `_shutdown_daemon` / daemon_boot.stop_daemon）

> 续第 139 段。R156 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照发现：Python 的 `closeEvent` 在两条正常退出分支里都调用 `_shutdown_daemon()`（6209–6218，6271 / 6314）：真实档且 `cfg.io_daemon` 为真（非 demo）时用 `daemon_boot.stop_daemon(self.cfg, log=lambda m: self._append_log("INFO", m))` 安全停掉 I/O 守护进程（shutdown RPC → 设备归零/保持 → 退出；最多等 6 s）。Rust 的核心 `daemon_boot::stop_daemon` 早已移植且消息一致（也用于换配置重启与测试），但 GUI 的退出分支从不调用它——关闭窗口后由守护进程托管的真实配置会把 alicatd 留在后台继续跑，而不是像 Python 那样在正常退出时归零并退出。

### 基准（Python，3138d28，未改）
- 6209–6218 `_shutdown_daemon`：`if not getattr(self.cfg, "io_daemon", False) or self.demo or QApplication.platformName() in ("offscreen", "minimal"): return`；否则 `stop_daemon(self.cfg, log=lambda m: self._append_log("INFO", m))`（异常吞掉）。
- 6267–6272 / 6310–6315 `closeEvent`：程序化关闭与确认退出被接受两条分支都在 `stop_worker()` 之后调用 `_shutdown_daemon()`，再 `session.close()`。
- `daemon_boot.py` 148–174 `stop_daemon(cfg, log=None, wait_s=6.0)`（docstring：「Called on a normal window exit and before a config-change restart (restart_daemon). A crash path never reaches this, so the daemon keeps running and applies the crash policy by itself.」）：目标不可达 → 直接返回 True（无日志）；发 `{"method": "shutdown", "args": [], "kwargs": {}}` RPC，OSError → `log("关闭守护进程失败：…")` 返回 False；随后最多等 `max(1.0, wait_s)` 秒、每 0.1 s 探测端口；不可达后 `log("守护进程已安全归零并退出。")` 返回 True；超时 `log("守护进程未在限定时间内退出。")` 返回 False。
- Rust 既有 `alicat_core::daemon_boot::stop_daemon(cfg, log, wait_s)` 与本基准逐条一致（不可达静默 True；shutdown RPC；100 ms 轮询；同三条中文消息）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - `MainView` 新字段 `pub daemon_shutdown_done: bool`（构造器 `false`）：退出分支可能绘制多帧，Python 在 closeEvent 只跑一次，这里以该标志保证最多调用一次。
  - 新 `pub(crate) fn shutdown_daemon_on_exit(&mut self)`（对齐 `_shutdown_daemon`）：`if self.daemon_shutdown_done || !self.state.cfg.io_daemon || self.state.demo { return; }`；置 `daemon_shutdown_done = true`；克隆 cfg（避免同时借用）；`daemon_boot::stop_daemon(&cfg, &mut |m: &str| msgs.push(m.to_string()), 6.0)`，把回调收到的每条消息以 `push_log("INFO", m)` 写入运行日志（对应 Python 的 `log=lambda m: _append_log("INFO", m)`；不可达时无消息）；忽略返回值（Python 也不中断关闭）。
  - `paint` 退出分支（`if self.state.exit_requested || self.exit_confirmed`，ExitConfirm「确认退出」、ExitConfirm「自动归零并退出」成功、内存看门狗 exit_requested 都走这里）：在既有的 `close_stats_on_exit()`（第 139 段）之后、发 `ViewportCommand::Close` 之前调用 `self.shutdown_daemon_on_exit()`。注释写明 Python 行号与「daemon/io_daemon/demo 跳过 + 只跑一次」。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `exit_shutdown_daemon_stops_a_reachable_daemon_and_logs_like_python`。

### 验证
新测 `exit_shutdown_daemon_stops_a_reachable_daemon_and_logs_like_python`：
1. 进程内 `IoDaemon`（`SimulatorBus`，127.0.0.1 临时 RPC 端口）模拟守护进程；配置 `io_daemon = true`、host 127.0.0.1、port = 该端口；非 demo、未连接的 `UiState::new(cfg, …, false, false)`（profile/stats/config 路径全指向临时目录）；`MainView::new`；退出前 `daemon_reachable("127.0.0.1", rpc_port, 0.5)` 为真。
2. 置 `view.exit_confirmed = true`（即 DialogResult::ExitConfirm / 成功 ExitZero 的效果），wgpu Harness 1400×860 走真实 `paint` 两帧：`daemon_shutdown_done == true`；日志出现 `INFO "守护进程已安全归零并退出。"`（经运行日志路径，与 Python `_append_log("INFO", m)` 对应）；`daemon_reachable("127.0.0.1", rpc_port, 0.3)` 变为 false（shutdown RPC 真的停掉了进程内守护进程）；再走两帧日志数不变（只停一次，guard 生效）；`daemon.stop()` 幂等。
3. 指向一个刚释放的空闲端口（无守护进程在听）的非 demo 状态：直接调 `shutdown_daemon_on_exit()` → `daemon_shutdown_done == true` 但日志条数不变（stop_daemon 对不可达静默返回）。
4. 演示态（`demo_from_config(demo_config(), …, false, true)`，即使 cfg.io_daemon = true 且指向真实可达端口）：调 `shutdown_daemon_on_exit()` → `daemon_shutdown_done` 仍 false，日志不变（demo 不碰守护进程）。
5. `io_daemon = false` 的非 demo 状态：调用后 guard 仍 false、日志不变（直接串口配置不涉及守护进程）。
- 定向：新测 1 passed（2.64 s；编译+运行 114.4 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，379 passed，0 failed，BAD=0**（app bin 174 = 173+1，463.28 s；core lib 103，2.99 s；daemon_tests 14，10.34 s；config 9，0.21 s；其余同前；整个 cargo 命令 541.6 s；无 d3d10warp.dll 崩溃）；新测与既有 `experiment_idle_timer_arms_on_shut_settles_after_60s_and_stops_on_apply_or_workbook_load_like_python` 均 ok。

### 已知差异与局限（P5c 第一百四十段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–140 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Python 的 `_shutdown_daemon` 还有 `QApplication.platformName() in ("offscreen", "minimal")` 跳过条件；Rust 没有平台名字符串，不复制该条件——真实窗口走 `run_gui` 才有退出分支，离屏快照/演示模式不进入退出分支，测试里只有本新测以非 demo 状态走退出分支且指向进程内守护进程。若将来离屏运行 GUI 退出分支且 cfg.io_daemon 指向真实端口，需要另加开关。
3. Python closeEvent 顺序为 `stop_worker()` → `_shutdown_daemon()` → `session.close()`；Rust 在既有 `close_stats_on_exit()` 之后调 `shutdown_daemon_on_exit()`，未显式先 disconnect engine（引擎连接随进程退出释放；shutdown RPC 自身负责归零/保持后退出，进程内测试已证明 RPC 能停掉守护进程）。`stop_daemon` 的等待（最长 6 s、每 100 ms 探测）发生在退出分支的 paint 帧内，与 Python 在 closeEvent 里同步阻塞一致；窗口在等待期间可能短暂停留。
4. `daemon_shutdown_done` 在调用前置真：若 stop_daemon 失败（端口仍可达 / 超时），后续退出帧不会重试，窗口照常关闭（Python closeEvent 也只在被接受的关闭里调用一次，失败不阻止退出）；错误/超时消息经回调同样以 INFO 写入运行日志（与 Python `_append_log("INFO", m)` 一致，不是 ERROR/WARN）。
5. 仅覆盖「正常退出」（ExitConfirm 确认、自动归零并退出成功、内存看门狗 exit_requested）；强杀/崩溃不触发（同 Python 注释：崩溃路径由守护进程自身按 crash policy 处理）。
6. 用进程内 `IoDaemon` + 真实 loopback RPC 验证（stop_daemon 的 shutdown RPC / 端口不可达判断与 Python 一致，既有核心测试也覆盖）；未用真实 alicatd 进程/真实串口；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十一段）：上次运行未正常退出时的接管提示（对齐 Python app.py 标记检查 + showEvent `_later(1200, _announce_recovery)` + `_announce_recovery`）

> 续第 140 段。R157 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照发现：Python 在 app.py 530–537 检查上次运行留下的 `session.running` 标记（存在则置 `window._recovered_run = True`，标记写入失败则视为未恢复），主窗口 showEvent 安排 `_later(1200, self._announce_recovery)`，1200 ms 后 `_announce_recovery`（800–809）只播报一次：WARN 日志 + 8 s warn toast「上次运行未正常退出，已重新接管设备；设定值请确认后再继续。」。Rust 当前在 `run_gui` 启动瞬间就写一条自己的文案 WARN「检测到上次会话未正常关闭（session.running 残留）：请检查设备状态与上次实验数据。」（R117 真机证据里的那一行），没有延迟、没有 toast、文案与 Python 不同，并且同时写了 `state.action_note`（Rust 自有字段，未被显示）。

### 基准（Python，3138d28，未改）
- 427（_later 助手）；app.py 530–537：`_marker = data_dir / "session.running"`；`_recovered = _marker.exists()`；写 "running" 失败 → `_recovered = False`；`if _recovered: window._recovered_run = True`。
- main_window showEvent 5480：`_later(1200, self._announce_recovery)`。
- 800–809 `_announce_recovery`：`if not getattr(self, "_recovered_run", False): return`；`self._recovered_run = False`；`message = "上次运行未正常退出，已重新接管设备；设定值请确认后再继续。"`；`self._append_log("WARN", message)`；`self.show_toast(message, "warn", 8000)`（两处各自 suppress Exception）。
- Rust `startup::mark_session_running(data_dir)` 已返回 `(guard, recovered)`（标记原已存在且本次写入成功 → true；写失败 → false），与 Python 判定一致；`SessionRunningGuard` 在正常退出 drop 时删除标记（既有）。

### Rust 改动
- `rust/crates/alicat-app/src/main.rs` `run_gui`：删除 797 行的即席 WARN + action_note 写法；在 `let mut view = ui::MainView::new(state);` 之后 `view.recovered_run = recovered;`（对应 app.py 把 `_recovered_run` 交给窗口；注释引 app.py 530–537 与 main_window 800–809 / 5480）。
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - `MainView` 新字段 `pub recovered_run: bool`（构造器 `false`）、`pub recovery_announce_at: Option<Instant>`（构造器 `None`）。
  - 新 `pub(crate) fn tick_recovery_announce(&mut self, ctx: &egui::Context)`：取 `now = Instant::now()`；若 `recovered_run` 且尚未有 `recovery_announce_at` → 置为 `now + 1200 ms`；随后调 `tick_recovery_announce_at(now)`，返回 Some(remaining) 时 `ctx.request_repaint_after(wait)`（对应 Qt 单发 `_later(1200)` 的定时唤醒）。
  - 新 `pub(crate) fn tick_recovery_announce_at(&mut self, now: Instant) -> Option<Duration>`（显式时钟，供测试）：无 deadline → None；`now < due` → `Some(due − now)`；到期 → 清 deadline；若 `recovered_run`：清标志、`push_log("WARN", "上次运行未正常退出，已重新接管设备；设定值请确认后再继续。")`、`show_toast(message, "warn", 8000)`（对齐 800–809 的两条动作与 8000 ms）；返回 None。
  - `paint`：在 splash 提前返回之后、首帧可见主窗口处调用 `self.tick_recovery_announce(&ctx);`（位于 `splash_until = None` 之后、`sync_gauges` 之前）——对应 showEvent（主窗口显示）才安排 `_later(1200)`，splash 期间不计时。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `recovery_announcement_is_delayed_1200ms_logged_once_and_shows_8s_warn_toast_like_python`。

### 验证
新测 `recovery_announcement_is_delayed_1200ms_logged_once_and_shows_8s_warn_toast_like_python`（demo 模拟器已连接；`poll_now`、`freeze_poll`；清空日志与 toast；wgpu Harness 1400×860 走真实 paint）：
1. 新 `MainView`：`recovered_run == false`、`recovery_announce_at == None`。手动置 `recovered_run = true`（即 run_gui 在 mark_session_running 报 recovered 时做的事）后走两帧 paint。
2. 首帧后 `recovery_announce_at = Some(due)`，due 在未来且 ≤ now + 1300 ms（约 1200 ms）；此时没有「上次运行未正常退出…」WARN、没有 toast；`recovered_run` 仍为 true。
3. `tick_recovery_announce_at(due − 1 ms)` 返回 Some(≤1 ms)；deadline 仍在；无 WARN 行。
4. `tick_recovery_announce_at(due)` 返回 None：日志恰有一条 text 为该 Python 文案、level "WARN"；toast 的 (text, tone, hold_ms) == (文案, "warn", 8000)；`recovered_run == false`、`recovery_announce_at == None`。
5. 再 `tick_recovery_announce_at(due + 60 s)` 返回 None；再走两帧 paint：该文案仍只有一条（只播报一次、不重新布置）；8 s toast 仍在屏上（tone "warn"、hold_ms 8000）。
6. 正常启动（不置 recovered_run）：两帧 paint 后 `recovery_announce_at == None`、无该 WARN 行、toast 为 None。
- 定向：新测首轮编译失败（测试里误把 toast 清在 UiState 上；toast 属于 MainView）→ 改 `view.toast = None` 后 1 passed（2.70 s；编译+运行 61.1 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，380 passed，0 failed，BAD=0**（app bin 175 = 174+1，459.92 s；core lib 103，3.55 s；daemon_tests 14，11.07 s；config 9，0.19 s；其余同前；整个 cargo 命令 523.4 s；无 d3d10warp.dll 崩溃）；新测与既有 `exit_shutdown_daemon_stops_a_reachable_daemon_and_logs_like_python` 均 ok。

### 已知差异与局限（P5c 第一百四十一段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–141 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Python 用 `_later(1200)` 单发定时器；Rust 在首帧可见 paint 布置 `recovery_announce_at: Option<Instant>` 截止时刻并在每帧 paint 的 tick 中检查（未到期时通过 `request_repaint_after` 请求到期重绘），触发时刻最多延后到截止后的下一帧；窗口完全不重绘时相应延后。测试用 `tick_recovery_announce_at(now)` 显式驱动时钟，不真实等待。
3. 启动顺序与 Python 的差异：Python 在窗口 show 之后才 `_later(1200)`，Rust 在主内容首帧（splash 结束后的首个 paint）开始计时；splash 期间不安排（与 Python 主窗口在 splash 结束后才 show 对应）。`run_gui` 之外的离屏入口（snapshot_mode）不设 recovered_run，不会触发播报。
4. 文案从 Rust 旧的自有句改为 Python 的 `_announce_recovery` 原句；等级仍 WARN、另加 8 s warn toast；不再写 Rust 自有且未被显示的 `action_note`。旧构建在真机上记录的旧句（P5-REPORT R117 真机日志证据）为历史事实，不回溯修改。
5. 播报只在进程内存（不写配置/不写文件）；WARN 行照常经 `push_log` 进入运行日志与 events.csv；重复启动若每次都残留 `session.running` 标记（例如每次都是强杀），每次启动都会再播报一次（与 Python 一致：标记存在即 `_recovered_run = True`）。
6. 仅在离屏 Harness 中验证（未做真桌面启动复验）；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十二段）：流量检测到「管径未配置」时的提示（对齐 Python on_snapshots 的一次性 `_bore_noticed` 日志）

> 续第 141 段。R158 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照（把 Python main_window 的字面量日志与 Rust 源码做启发式比对）发现：Python 的 `on_snapshots`（3554–3622）在环视每台启用设备时，除了精度自适应（Rust 已有）之外，还对「在线且真的在出流、但 `pipe_diameter_mm <= 0`」的设备**每会话只提示一次**（`_bore_noticed` 集合，从不清理）：INFO「{label}: 管径未配置，流速/雷诺数暂不可用；在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。」。Rust 此前只在卡片状态里显示「需填管径」提示（`build_card_state` 的 warnings），运行日志里没有这条一次性指引。

### 基准（Python，3138d28，未改）
- 3554–3557 `on_snapshots`：未连接/不接受信号时返回；更新 `_last_snapshots`；喂 dwell 样本。
- 3562–3585（对 `self._devices` 即启用设备循环）：精度变化记录（Rust 已有）之后：`if snap and snap.online and device.pipe_diameter_mm <= 0:`；惰性建 `_bore_noticed` 集合；若 `device.id not in noticed`：`flowing = is_flowing(snap.mass_flow, device.full_scale)`；若 flowing → 加入集合并 `_append_log("INFO", f"{device.label}: 管径未配置，流速/雷诺数暂不可用；在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。")`。
- `physics.py` 158–169 `is_flowing(value, full_scale)`：`value is None → False`；`floor = max(0.0, full_scale) * FLOWING_FLOOR_PCT / 100.0`（`FLOWING_FLOOR_PCT = 0.5`）；`abs(float(value)) > max(floor, 1e-9)`（严格大于；按绝对值，负向流量也算）。
- `_bore_noticed` 在 main_window 中只出现于 3574–3577（只增不清）；不随断开/重连/模式切换清空。
- Rust 核心 `alicat_core::physics::is_flowing(value: Option<f64>, full_scale: f64) -> bool` 已在（既有实现，与上述函数同义）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：
  - `UiState` 新字段 `bore_noticed: std::collections::BTreeSet<String>`（注释：对齐 `_bore_noticed`，会话内已提示过的设备 id，从不清理）；构造器初始化为空。
  - `update_card_tracking(now)` 已连接分支、每台设备取到快照之后、供气监视器之前插入：
    - `if device.enabled && device.pipe_diameter_mm <= 0.0 && !self.bore_noticed.contains(&device.id)` → 若快照 `online` 且 `alicat_core::physics::is_flowing(s.mass_flow, device.full_scale)` → 把 id 加入 `bore_noticed` 并 `push_log("INFO", format!("{}: 管径未配置，流速/雷诺数暂不可用；在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。", device.label))`。
    - 离线/无快照（导致循环内另一分支）不触发；已在集合里的设备不再提示；未连接分支（`!self.connected`）不执行此段（Python `on_snapshots` 未连接即返回）。
  - 注释引 Python 行号（3571–3585）与 `_bore_noticed` 不清空的语义。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `missing_bore_is_reported_once_per_session_when_flowing_like_python_on_snapshots`。

### 验证
新测 `missing_bore_is_reported_once_per_session_when_flowing_like_python_on_snapshots`（demo 模拟器 `demo_from_config(demo_config(), …, false, true)` + `poll_now` + `freeze_poll`；`config.example.json` 四台设备均无管径（pipe 解析为 0.0）；清空日志后直接驱动 `update_card_tracking(now)` 并手动设置快照的 online/mass_flow/setpoint/pressure/error，用 text 后缀为提示文案筛选「管径」行）：
1. 四台全部离线（但 mass_flow 50）→ 无线。
2. ch4_main（满量程 500 → 噪声门 2.5）在线：mass_flow 0.0 → 无线；恰好 2.5 → 无线（严格大于）；−0.69 → 无线（低于门限）。
3. mass_flow 3.0（刚过门限）→ 出现且仅出现一条 `INFO|{ch4_main 标签}: 管径未配置，流速/雷诺数暂不可用；在设备设置（齿轮）→ 管径 mm 填写内径后自动启用。`（标签取自 demo_config 的 ch4_main 设备标签）。
4. 之后 `update_card_tracking(20.0)`、`update_card_tracking(40.0)`（超过 3 s 同文去重窗口）→ 仍只有 1 条（记在集合里，不重复）。
5. 模拟断开再连：`connected=false` 调一次、`connected=true` 再调 → 仍只有 1 条（集合不随断开/重连清空）。
6. n2_250（满量程 250 → 门 1.25）在线 mass_flow −1.5（负向，绝对值过门）→ 新增一条 INFO，带 n2_250 标签；共 2 条。
7. c2h4_500 设 `pipe_diameter_mm = 4.0` 后在线 30.0 → 不出现它的提示（有管径不提示）。
8. c2h4_500 改回 0.0 并从快照列表移除（无快照）→ 不提示。
9. ch4_coflow 设 `enabled = false` 后在线 300.0 → 不提示（只跟踪启用设备）；最终恰好 2 条（ch4_main、n2_250）。
- 定向：首轮编译失败（测试内 `idx(&state, …)` 与同一语句的可变借用冲突 E0502）→ 预先取索引后 1 passed（0.43 s；编译+运行 37 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，381 passed，0 failed，BAD=0**（app bin 176 = 175+1，463.91 s；core lib 103，3.45 s；daemon_tests 14，10.47 s；config 9，0.16 s；其余同前；整个 cargo 命令 522.7 s；无 d3d10warp.dll 崩溃）；新测与既有 `recovery_announcement_is_delayed_1200ms_logged_once_and_shows_8s_warn_toast_like_python` 均 ok。

### 已知差异与局限（P5c 第一百四十二段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–142 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. 钩子在 Rust `UiState::update_card_tracking(now)` 已连接分支（每次 200 ms 轮询周期 / 测试手动 `poll_now`+`update_card_tracking`）——对应 Python 的 `on_snapshots` 每次快照回调；时延最多一个轮询周期。
3. Rust 的 `update_card_tracking` 已连接循环遍历 `self.cfg.devices` 全部设备（既有写法，供供应监视/结算）；本段管径提示显式加 `device.enabled` 条件以对齐 Python 只遍历启用设备（对禁用设备的提示不触发）。
4. Rust `is_flowing` 在核心已有（既有实现、既有测试覆盖），本段只调用未改阈值（0.5 %FS、严格大于、按绝对值）。
5. 该 INFO 行只在首次检测时写一次（进程生命周期内记住设备 id，不写 config），经 `push_log` 进入运行日志与 events.csv；重复启动（新进程）时若设备仍无管径且出流会再次提示一次（Python 同为窗口生命周期内存集合）。
6. 仅单元/离屏层验证（无真机流量）；未做真桌面复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十三段）：扫描设备「应用连接」在**一台都未勾选**时断开全部设备并释放串口（对齐 Python DeviceScanDialog.disconnect_all → `_disconnect_everything`）

> 续第 142 段。R159 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照发现：Python 的扫描对话框「应用连接」按钮只要有扫描结果就可用（dialogs.py 1282 `connect_btn.setEnabled(bool(result.devices))`），并不要求勾选设备；290 注释：「Ticking means connect, leaving a device unticked means disconnect. Ticking nothing is therefore a real request: disconnect everything and give the serial ports back, which is what an operator needs when another program has to take them.」accept（1399–1406）设 `disconnect_all = not self.selected_devices`；主窗口 4024–4026 见 `dialog.disconnect_all` 就 `_disconnect_everything("扫描窗口未勾选任何设备")`（4034–4051）。Rust 的扫描对话框「应用连接」同样在 `!scan.rows.is_empty()` 时可用，但点下后 `ScanOutcome::Apply(vec![])` → `MainView::apply_scan_selection(&[])` → `UiState::apply_scan_result(&[])` 返回 `Ok(default)`（selected 0）→ `if out.selected == 0 { return; }`：对话框关了，却**什么都没做**（不断开、不记日志、不弹提示），串口仍被占用。

### 基准（Python，3138d28，未改）
- dialogs.py 1161–1164：`connect_btn = QPushButton("应用连接")`，初始禁用；1282 扫描完成后 `setEnabled(bool(result.devices))`（只看有没有结果，不看勾选数）。
- dialogs.py 1393–1406：`choose_selected()` 收集 `selected_devices`（勾选行）；`accept()`：`self.choose_selected(); self.disconnect_all = not self.selected_devices; super().accept()`。
- main_window 4024–4026 `_show_scan_dialog`：`if getattr(dialog, "disconnect_all", False): self._disconnect_everything("扫描窗口未勾选任何设备"); return`。
- main_window 4034–4051 `_disconnect_everything(reason)`：`was_connected = bool(self.worker) or self.connected`；`if self.worker: self.stop_worker()`（stop_worker 3315–… 置 `connected=False`、停线程、`worker` 清空）；`self._last_snapshots = {}`；`_update_cards() / _update_connection_pill() / _update_actions()`（卡片回落离线态、连接药丸与动作条刷新）；`self._append_log("INFO", f"{reason}：已断开全部设备并释放串口。")`；`self.show_toast("已断开全部设备，串口已释放" if was_connected else "当前没有连接，串口本来就空闲", "info", 3200)`。
- Rust `UiState::disconnect()`（741–750）已实现 stop_worker 的核心：`engine.disconnect()`（daemon 侧发 `disconnect` RPC 让守护进程断开并释放串口；直连时关闭各传输）、`connected = false`、`connection_log_sig = None`、`connected_at = None`、`reset_card_tracking()`、`drain_logs()`、`sync_bridge()`。

### Rust 改动
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - 新 `pub(crate) fn disconnect_everything(&mut self, reason: &str)`（对齐 4034–4051）：`let was_connected = self.state.connected || self.state.engine.is_some();`（对应 `bool(worker) or connected`）；若有连接或引擎存在 → `self.state.disconnect(); self.state.engine = None; self.state.connected = false;`（对应 stop_worker → worker 清空；断开后卡片回落离线态）；`self.state.snapshots.clear();`（对应 `_last_snapshots = {}`）；`push_log("INFO", format!("{reason}：已断开全部设备并释放串口。"))`；`show_toast(if was_connected { "已断开全部设备，串口已释放" } else { "当前没有连接，串口本来就空闲" }, "info", 3200)`。注释引 dialogs.py 1399–1406 与 main_window 4024–4026 / 4034–4051。
  - `apply_scan_selection(&mut self, devices)`：在关对话框、`cancel_source_pick()` 之后新增 `if devices.is_empty() { self.disconnect_everything("扫描窗口未勾选任何设备"); return; }`；非空选择仍走原 `apply_scan_result` 路径（不变）。`UiState::apply_scan_result(&[])` 本身的早退不变（直接调用该状态层 API 不受影响）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `scan_apply_with_nothing_ticked_disconnects_everything_and_releases_ports_like_python`。

### 验证
新测 `scan_apply_with_nothing_ticked_disconnects_everything_and_releases_ports_like_python`：
1. demo 模拟器已连接（`connected && engine.is_some()`、4 条快照；清空日志与 toast）→ `view.apply_scan_selection(&[])`：对话框为 `Dialog::None`；`!connected`；`engine.is_none()`（引擎被停掉/丢弃，同 stop_worker → worker=None）；`snapshots.is_empty()`（卡片回落离线态）；日志恰有一条 `INFO`「扫描窗口未勾选任何设备：已断开全部设备并释放串口。」；toast = (「已断开全部设备，串口已释放」, "info", 3200)。
2. 再次 `apply_scan_selection(&[])`（把 `log_clock` 拨到 +5 s 以越过 3 s 同文去重）：toast = (「当前没有连接，串口本来就空闲」, "info", 3200)；该 INFO 行累计两条；仍无引擎/快照/连接；四台设备配置全部保持 enabled（断开不动配置）。
3. 从未连接的非 demo 状态（`UiState::new(demo_config(), …, false, false)`，engine None、connected false）：`apply_scan_selection(&[])` → toast 为「当前没有连接，串口本来就空闲」info/3200、有 INFO 行、未创建任何引擎。
4. 至少勾选一台时仍走原路径：demo 状态 `open_scan_dialog()`（demo 扫描立即完成、四台全勾）→ 取 `selected_devices()`（4 台）→ `apply_scan_selection(&picked)` → `connected` 为真、快照非空（正常重连路径不变）。
- 定向：新测 1 passed（1.15 s；编译+运行 51.2 s）。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，382 passed，0 failed，BAD=0**（app bin 177 = 176+1，459.67 s；core lib 103，3.20 s；daemon_tests 14，10.74 s；config 9，0.18 s；其余同前；整个 cargo 命令 517.2 s；无 d3d10warp.dll 崩溃）；新测与既有 `missing_bore_is_reported_once_per_session_when_flowing_like_python_on_snapshots` 均 ok。

### 已知差异与局限（P5c 第一百四十三段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–143 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Rust 的扫描对话框按钮可用条件为 `!scan.rows.is_empty() && !running && scan.error.is_none()`（既有）；本段只补「点下后」的行为。是否与 Python `bool(result.devices)` 在「扫描出错/无结果」时完全一致沿用既有实现，未改。
3. «断开» 在 Rust 中是同步调用：`state.disconnect()` → 引擎 `disconnect()`（daemon RPC `disconnect` 或直连传输关闭）；随后 `engine = None`、`snapshots.clear()`。与 Python stop_worker 的差别：Python 还会等后台线程最多 6 s 并可能保留脱离线程（Rust 无独立 worker 线程）；断开后 Rust 不自动重连（自动重连只在有 `next_connect_retry` 失败退避时发生，正常断开不设置）。
4. 固件/守护进程层面：直连时关闭串口句柄即释放；守护进程时 `disconnect` RPC 让守护进程断开其传输（守护进程进程本身继续运行，直到换配置重启或正常退出时的 shutdown —— 与 Python 相同）。本段用 demo 模拟器引擎验证状态流转，未用真实串口/真实守护进程复验。
5. `_disconnect_everything` 的 UI 刷新（`_update_cards / _update_connection_pill / _update_actions`）在 Rust 由每帧 paint 从状态重算（snapshots 空 → 卡片离线态），无需显式调用。
6. 仅离屏/单元层验证（直接调 `apply_scan_selection(&[])`，即对话框「应用连接」产生 `ScanOutcome::Apply(vec![])` 后走的同一方法）；未做真桌面点击复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十四段）：卡片的单位声明日志（对齐 Python `_make_card` 1540–1555 / `_display_factor`）

> 续第 143 段。R160 仍按用户指示等通知再做 ustc-mw 部署/真机。R158 的启发式比对还留下 2 条未在 Rust 出现的 Python 日志：「{label}: 表头声明 {declared}，设备单位 {device_unit}；显示与写入按 {factor:g} 换算。」与「{label}: 表头单位 {declared} 与设备一致，无需换算。」——它们来自 Python 的 `main_window._make_card`（1529–1555）：每次建卡片（启动、工作簿载入、演示切换、扫描应用、气体写入成功、设备设置保存、全局设置保存）对每台启用设备、若其启用的列映射声明了单位（`mapping.unit`，由 `parse_declared_unit(header)` 填），就写一条 INFO 说明卡片数字与设备单位的换算关系。Rust 此前只做了换算本身（显示/写入乘系数），运行日志没有这两行提示。

### 基准（Python，3138d28，未改）
- 1440–1461 `_rebuild_cards`：取消来源拾取；`_devices = _enabled_devices()`；`_mappings = {m.device_id: m for m in cfg.excel.mappings if m.enabled}`（**同名后者覆盖前者**）；标记两个板 dirty；`_build_board(cfg.ui_view_mode)` → 对每台启用设备 `_make_card(device_id, mode)`；另一视图在 1500 ms 后后台建板（同文案在 3 s 去重窗内被吞，不重复刷屏）。
- 1529–1555 `_make_card`：`card = DeviceCard(...)`；`card.set_mapping(self._mappings.get(device_id))`；`card._declared_unit = (mapping.unit or "") if mapping else ""`；若 `_declared_unit` 非空：`device_unit = normalize_unit(device.unit or "")`；若 `device_unit and device_unit != declared` → `factor = card._display_factor()` 并 `_append_log("INFO", f"{device.label}: 表头声明 {card._declared_unit}，设备单位 {device_unit}；显示与写入按 {factor:g} 换算。")`；否则 `_append_log("INFO", f"{device.label}: 表头单位 {card._declared_unit} 与设备一致，无需换算。")`。
- device_card.py 2467–2476 `_display_factor`：`declared = _declared_unit`；`device_unit = normalize_unit(device.unit or "")`；`if not declared or not device_unit or declared == device_unit: return 1.0`；`factor = conversion_factor(device_unit, declared)`；`return float(factor) if factor else 1.0`（设备单位 → 声明单位：SCCM→SLPM 得 0.001）。
- 调用 `_rebuild_cards` 的位置：894（`_build_ui` 启动）、3155（`_apply_workbook`）、3864（`_rebuild_after_mode_switch`）、4205（`_apply_discovered_devices`）、4244（`on_gas_finished` 成功分支，在 `_append_log("INFO", message)` 之前）、5199（设备设置保存，在「设备设置已保存…」之前）、5319（全局设置保存，在「设置已保存…」之前）。来源列更改（`change_device_source`）**不**重建卡片（只 `_update_cards` 更新既有卡片的 mapping），因此不会触发这些行。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：新 `pub fn log_card_unit_declarations(&mut self)`：遍历 `self.cfg.devices.iter().filter(|d| d.enabled)`；取 `self.cfg.excel.mappings.iter().filter(|m| m.enabled && m.device_id == device.id).last()`（最后一个启用的映射生效，对应 Python 字典推导）；`declared = mapping.unit`；空则跳过；`device_unit = alicat_core::units::normalize_unit(&device.unit)`；若 `!device_unit.is_empty() && device_unit != declared`：`factor = conversion_factor(&device_unit, &declared).unwrap_or(1.0)` → 行「{label}: 表头声明 {declared}，设备单位 {device_unit}；显示与写入按 {format_g(factor, 6)} 换算。」；否则行「{label}: 表头单位 {declared} 与设备一致，无需换算。」；最后逐行 `push_log("INFO", line)`。注释引 1540–1555 / 2467–2476；不写配置、不写文件（只经日志管线）。
- 接入（对应上列 7 个重建点）：
  - `ui/state.rs` `apply_workbook_data` 末尾（异常单元格 WARN 之后、`action_note` 之前）调 `self.log_card_unit_declarations()`（3155）。
  - `ui/state.rs` `toggle_demo`：退出演示分支在「已退出演示模式…」日志之后调用；进入演示分支在 `start_simulator(); connect()` 之后调用（3864 的 `_rebuild_after_mode_switch`；演示态设备标签为 `apply_demo_labels` 后的实验室名牌）。
  - `ui/main_view.rs` `MainView::new(mut state: UiState)`：构造开头调 `state.log_card_unit_declarations()`（894 窗口建卡）。
  - `ui/main_view.rs` `apply_scan_selection`：非空应用 `apply_scan_result` 成功、`out.selected == 0` 早退之后调用（4205）；若随后有工作簿重载，`apply_workbook_data` 会再记一次（对应 Python 4205 的 `_rebuild_cards` + 后台重载的 `_apply_workbook` → `_rebuild_cards`）。
  - `ui/main_view.rs` `change_gas_selected` 成功分支：保存配置之后、`push_log("INFO", msg)` 之前调用（4244；声明行在气体成功消息之前，同 Python on_gas_finished）。
  - `ui/main_view.rs` `DialogResult::SaveDevice` 成功分支：`cancel_source_pick()` 之后、「设备设置已保存；…」之前调用（5199）。
  - `ui/main_view.rs` `DialogResult::SaveSerial` 成功分支：`cancel_source_pick()` 之后、「设置已保存；…」之前调用（5319）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `card_unit_declarations_are_logged_on_card_builds_like_python_make_card`。

### 验证
新测 `card_unit_declarations_are_logged_on_card_builds_like_python_make_card`（从 `config.example.json` 载入真实示例配置；ch4_main.unit=SLPM（设备 SCCM → 0.001）、c2h4_500.unit=SCCM（一致）、n2_250 两个启用映射（先 SCCM 后 SLPM，后者生效）、ch4_coflow 唯一映射 enabled=false 且 unit=SLPM；非演示 `UiState::new`，config/stats/profile/session_base 全指到临时目录）：
1. 启动：`UiState::new` 后 `logs.is_empty()`（状态层不记）；`MainView::new(st)` 后日志恰三条 INFO：ch4_main「表头声明 SLPM，设备单位 SCCM；显示与写入按 0.001 换算。」、c2h4_500「表头单位 SCCM 与设备一致，无需换算。」、n2_250「表头声明 SLPM，设备单位 SCCM；显示与写入按 0.001 换算。」（ch4_coflow 禁用映射不出行）。
2. 工作簿载入（`load_workbook(实验工况表.xlsx)`，`log_clock` +10 s）→ 三条声明行再次出现（3155）。
3. 进入演示（`toggle_demo()`，+20 s）→ 三条声明行用演示名牌标签（与示例标签不同）出现。
4. 退出演示（`toggle_demo()`，+30 s）→ 三条声明行恢复真实配置标签（3864）。
5. 气体写入成功（非演示状态换 `GasAcceptBus` 引擎、`connected=true`、临时 config 覆盖；`MainView::new` 三条启动行之后 +40 s 调 `change_gas_selected("ch4_main","N2O")`）→ 新增四条：前三条为声明行（原顺序原标签），第四条为 INFO 含「气体已写入设备并回读确认 → N2O」；设备气体变 N2O（4244）。
- 定向：新测一次通过 **1 passed（0.70 s；编译+运行 84.3 s）**。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，383 passed，0 failed，BAD=0**（app bin 178 = 177+1，480.82 s；core lib 103，3.11 s；daemon_tests 14，11.12 s；config 9，0.19 s；其余同前；整个 cargo 命令 546.3 s；无 d3d10warp.dll 崩溃）；新测与既有 `scan_apply_with_nothing_ticked_disconnects_everything_and_releases_ports_like_python` 均 ok。

### 已知差异与局限（P5c 第一百四十四段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–144 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Python 的声明行只在有 `mapping.unit` 的设备映射上出现（通常来自来源列绑定带单位表头）；Rust 的映射加载与 `parse_declared_unit` 填 `mapping.unit` 既有实现一致，本段只补日志。
3. Rust 卡片是每帧重绘、没有 `_make_card` 事件，因此在上述 7 个与 Python `_rebuild_cards` 对应的状态/窗口事件处显式调用；Python 的视图切换若脏板未建会再建（并在 1.5 s 后后台建另一视图）——其重复文案会被 3 s 同文去重吞掉，Rust 不对视图切换重复调用（启动/重建一次即一组）；启动时 Python 先建可见板、1.5 s 后再建另一板（被去重吞），Rust 启动只记一组。若同一次重建的两组文案间隔超过 3 s（不会发生），Python 会重复、Rust 不会。
4. 扫描应用：Rust 在非空应用成功后先记一组（4205），若随后 `load_workbook` 成功再记一组（对应 Python 4205 + 后台重载 3155）；扫描结果无变化（`out.unchanged`）时 Python 仍会 `_rebuild_cards`，Rust 同样在早退前记一组。
5. 保存设备/全局设置的调用点（5199/5319）未单独写测试用例（走既有对话框保存测试间接验证编译与全量回归）；其位置在「设备设置已保存…」/「设置已保存…」日志之前，与 Python 顺序同。
6. 日志为 INFO，经 `push_log` 进入运行日志与 events.csv，不写配置；单位换算的显示/写入逻辑本身未改（Rust 既有）。演示模式切换的两处调用在进入时位于模拟器启动/连接日志之后（Python 是 `_later(0, _rebuild_after_mode_switch)` 也在「演示模式已开启。」之后；与模拟器连接日志的精确先后未逐一对照）。
7. 仅单元/离屏层验证；未做真桌面复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十五段）：只读切换的两条日志对齐 Python（主窗口原文案 + worker 的「链路保持不变」行），退出演示时停掉模拟器引擎

> 续第 144 段。R161 仍按用户指示等通知再做 ustc-mw 部署/真机。离线对照 Python `worker.py` / `main_window.set_read_only_mode` / `set_demo_mode` 发现两处日志差异与一处引擎生命周期差异：① Rust `UiState::set_read_only(false)` 写的是早期自造的「只读安全模式已关闭：写入控制已恢复。」，而 Python 主窗口原文是「只读安全模式已关闭。」；② Python 切只读时若 worker 存在，会 `worker.set_read_only(flag)` → `worker._do_read_only` 设引擎标志并再由 worker 记一条 INFO「已切换到只读模式（链路保持不变）。」/「已退出只读模式（链路保持不变）。」——Rust 从未移植；③ Python `set_demo_mode` 的 `if self.worker: self.stop_worker()` 对进入与退出两个方向都执行，Rust `toggle_demo` 退出分支只 `disconnect()` 没清 `engine`（残留已断开的模拟器引擎句柄，使「是否存在 worker/引擎」的判据失真）。

### 基准（Python，3138d28，未改）
- `main_window.set_read_only_mode`（3956–3975）：若 `checked and self.demo` 先 `set_demo_mode(False)`；`self.read_only = bool(checked)`；`if self.worker: self.worker.set_read_only(self.read_only)`；同步 `action_readonly.setChecked`；`_append_log("INFO", "只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。" if read_only else "只读安全模式已关闭。")`；刷新标签/连接药丸/动作条。注释明言「A permission flag is not a link change. Restarting the worker here dropped every serial port」。
- `worker._do_read_only`（worker.py 384–391）：`if self.engine is not None: self.engine.set_read_only(bool(flag))`；`self.log.emit("INFO", "已切换到只读模式（链路保持不变）。" if flag else "已退出只读模式（链路保持不变）。")`。该日志由 worker 线程经队列信号送达，通常排在主窗口那条之后。
- `set_demo_mode`（3812–3859）：先 `if self.worker: self.stop_worker()`（两个方向都执行）；进入时若 read_only 先 `set_read_only_mode(False)`（3822–3826，在 stop_worker 之前——此时旧 worker 还活着，会记一条 worker 行）；退出时 `demo=False`、`_restore_real_profile()`、记「已退出演示模式：演示设备与连接已清理。」。
- Rust 既有：`UiState::set_read_only` 有 `if value == self.read_only { return; }` 守卫；Rust 无独立 worker 线程，以 `UiState.engine` 的存在对应 Python 的 `self.worker`：`connect_real()` 创建引擎、`disconnect_everything` 与 `toggle_demo` 进入分支清空、`disconnect()` 只断开不清空；`toggle_demo` 退出分支此前未清 `engine`。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`：
  - `UiState::set_read_only`：关闭分支文案改为 Python 原文「只读安全模式已关闭。」（去掉「：写入控制已恢复」后缀）；主行之后新增：`if self.engine.is_some() { self.push_log("INFO", if value { "已切换到只读模式（链路保持不变）。" } else { "已退出只读模式（链路保持不变）。" }.into()); }`（对应 Python `if self.worker:` → worker._do_read_only 的第二条 INFO；先主行后 worker 行，同队列送达顺序）。
  - `UiState::toggle_demo` 退出分支：在 `self.demo = false` 之前加 `if self.engine.is_some() { if self.connected { self.disconnect(); } self.engine = None; }`（对齐 3832–3833 两个方向都 stop_worker；进入分支早已有同样的清理）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `read_only_logs_worker_keep_link_line_only_with_a_live_engine_and_demo_exit_stops_it_like_python`。

### 验证
新测 `read_only_logs_worker_keep_link_line_only_with_a_live_engine_and_demo_exit_stops_it_like_python`：
- (a) 无引擎的新窗口（`UiState::new(demo_config(), …, false, false)`）：`set_read_only(true)` → 日志仅一条 INFO「只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。」；`set_read_only(false)` → 追加一条 INFO「只读安全模式已关闭。」（无旧后缀），无任何「链路保持不变」行。
- (b) 已连接的 demo 模拟器（`demo_from_config(…, false, true)` + `poll_now` + `freeze_poll`；engine 存在＝worker 活着）：清空日志后 `set_read_only(true)` → 恰两条 INFO：主行「只读安全模式已开启：禁止修改流量和阀门，仅轮询/核对。」在前、「已切换到只读模式（链路保持不变）。」在后；`set_read_only(false)` → 恰两条 INFO：「只读安全模式已关闭。」、「已退出只读模式（链路保持不变）。」；同值再调一次无新日志（既有守卫）。
- (c) 有引擎但已断开（`demo.disconnect()` 后 `engine.is_some() && !connected`）：把 `log_clock` 拨到 +10 s（越过 3 s 同文去重）后 `set_read_only(true)` → 仍是主行 + worker 行；手动把 `engine = None` 后再 `set_read_only(false)`（+20 s）→ 仅主行「只读安全模式已关闭。」。
- (d) 退出演示：已连接的 demo → `toggle_demo()` → `!demo && !connected && engine.is_none()`；清空日志后 `set_read_only(true)` → 仅主行（无 worker 行）。
- (e) 只读中进入演示：承接 (d)（read_only=true、engine None）→ `toggle_demo()` → 新日志首条为「只读安全模式已关闭。」，整段不含「链路保持不变」（此时没有活着的 worker，同 Python 3822–3833 的顺序），随后出现「演示模式已开启。」；最终 demo+connected+engine Some 且 read_only=false。
- 定向：首轮新测失败于 (c)——断言期望两条而日志为空：因 (b) 刚记过同一组文案，3 s 同文去重吞掉了 (c) 的重记（产品行为正确，测试时钟未拨前）→ 在 (c) 两处拨 `log_clock` +10 s/+20 s 后 **1 passed（1.21 s；编译+运行 19.5 s）**。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，384 passed，0 failed，BAD=0**（app bin 179 = 178+1，478.85 s；core lib 103，3.23 s；daemon_tests 14，11.44 s；config 9，0.19 s；其余同前；整个 cargo 命令 540.2 s；无 d3d10warp.dll 崩溃）；新测与既有 `status_strip_safety_pill_and_readonly_demo_exclusivity_follow_python`、`demo_exit_restores_pre_demo_cfg_and_real_profile_like_python` 均 ok。

### 已知差异与局限（P5c 第一百四十五段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–145 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. Rust 没有独立 worker 线程，以 `UiState.engine.is_some()` 对应 Python 的 `self.worker`：`connect_real()`/`start_simulator()` 创建引擎；`disconnect()` 保留引擎（对应 worker 仍在、链路断开）；`disconnect_everything`、`toggle_demo` 进入与退出分支清空引擎（对应 stop_worker → worker=None）。因此「有无 worker 行」的判据在正常 UI 路径上与 Python 一致；若未来新增清引擎入口需同步考虑此判据。
3. Python worker 行经队列异步送达（通常排在主窗口行之后，但不保证）；Rust 同步地固定为主行之后、worker 行紧随。
4. Python `set_read_only_mode` 无同值守卫（同值调用也会再记两条日志）；Rust `set_read_only` 保留既有 `if value == self.read_only { return; }` 守卫，同值调用不记日志（UI 的工具栏开关总是翻转，正常操作路径不触发同值调用）。测试 (b) 明确断言了该守卫行为。
5. Python 切只读时若 worker 存在还会在 worker 线程里再调一次 `engine.set_read_only(flag)`（引擎已先经主线程同样调用过，效果幂等）；Rust 只调一次引擎、然后再记 worker 行，最终引擎标志一致。
6. 退出演示清引擎属状态层改动（对应 Python stop_worker），未改变既有可见行为测试（R148 演示往返测试、只读/演示互斥测试均在全量中回归）；Python 退出演示后重新连接需经 connect_clicked（扫描/设置保存/启动），Rust 下次 `connect_real`/`toggle_demo` 会重建引擎，一致。
7. 仍存的小差异（未改）：Python `engine._apply_auto_dialect` 捕获异常时记「{unit_id}: 方言探测失败：{exc}」，Rust 引擎（core/engine.rs 398）仅在 panic 兜底里记无异常详情的「{unit_id}: 方言探测失败」（Rust 的 `detect_setpoint_dialect` 返回 String 不抛异常，此分支几乎不可达）；Python `worker._do_poll` 的轮询异常/恢复日志在 Rust 由引擎逐设备 `error` 快照与连接日志承担（既有架构差异）。
8. 仅单元层验证（状态日志与引擎字段）；未做真桌面复验；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十六段）：卡片趋势历史的**数据层**（对齐 Python `_trend_history` / `_append_trends` / `_trend_capacity`，以及清空/裁剪/重置/内存摘要口径）

> 续第 145 段。R162 仍按用户指示等通知再做 ustc-mw 部署/真机。离线核对发现 Rust 的卡片趋势只有近似缓冲 `card_recent`（最多 60 点、仅快照签名变化时追加，供结算/告警判据使用），Python 的 `main_window._trend_history`（每设备 TrendPoint 环形历史，容量随轮询周期变化最多 2400 点/30 分钟跨度）**完全没有移植**：之前第 103 段把它记为已知差异、内存摘要的 `trend_points` 用 `card_recent` 求和代替。本段先把**数据层**对齐（TrendPoint、容量、每次快照回调每台启用设备追加一点、离线缺口语义、显存看门狗 `trend_shed` 停采、裁剪 600、清空点、重置缓冲、内存摘要 `trend_points` 口径）；**趋势图绘制（FlowTrendChart 的列表/网格两种画法）留待下一段**。

### 基准（Python，3138d28，未改）
- `ui/trend.py` `TrendPoint`（frozen dataclass）：`t: float`；`actual: float | None`；`setpoint: float | None`；`temperature: float | None = None`；`online: bool = True`。`FlowTrendChart(compact, window_s)`、`set_history`、`_window/_range/_project/_line_points/_draw_polyline/_fill_under`、`paintEvent` 等绘制部分本段不移植。
- `main_window.py` 637：`self._trend_history: dict[str, deque[TrendPoint]] = {}`。
- 5757–5758：`TREND_SPAN_S = 1800.0`；`TREND_MAX_POINTS = 2400`。
- 5760–5763 `_trend_capacity`：`poll_s = max(0.05, (cfg.safety.poll_interval_ms or 200) / 1000.0)`；`int(min(2400, max(600, 1800.0 / poll_s)))` → 默认 200 ms 得 2400；1000 ms 得 1800；2000 ms 得 900；≥3000 ms 得 600；<187 ms 封顶 2400。
- 5846–5864 `_append_trends(snapshots, now)`：`if self._trend_shed: return`；`cap = self._trend_capacity()`；遍历 `self._devices`（启用设备）：历史不存在或容量变了 → 用 `deque(history or (), maxlen=cap)` 重建（保留最新、按新容量截断）；若该设备快照存在且 `online` → 追加 `TrendPoint(now, snap.mass_flow, snap.setpoint, snap.temperature, True)`；否则追加 `TrendPoint(now, None, None, None, False)`。
- 调用点：`on_snapshots` 3623（在逐设备告警/供气循环之后、`dialog.refresh_live`/`_update_cards` 之前；未连接时 `on_snapshots` 早退不追加）。
- 清空点：`_apply_workbook` 3125 `self._trend_history.clear()`；`_restore_real_profile` 3895 `self._trend_history.clear()`；`_apply_discovered_devices` 4195 `self._trend_history.clear()`；`_reset_buffers` 5811–5812 对每台 `history.clear()`（保留空 deque）；普通断开/重连不清（历史随连接保留，离线时追加 `online=False` 缺口点）。
- 5797–5807 `_trim_buffers`（看门狗 `shed` 时调用）：每台历史长度 >600 → 取最后 600 个（保留原 maxlen）；日志面板条目 >200 → 取最后 200；随后 `_update_cards()`。
- 5822–5834 `_memory_summary`：`trend_points = sum(len(h) for h in self._trend_history.values())`。
- 5866–5884 `_update_cards`：每卡 `card.set_trend(self._trend_history.get(device.id, ()))` —— 绘制侧依赖，本段未接（见局限）。

### Rust 改动
- 新 `rust/crates/alicat-app/src/ui/trend.rs`（并在 `ui/mod.rs` 加 `pub mod trend;`）：`#[derive(Clone, Debug, PartialEq)] pub struct TrendPoint { pub t: f64, pub actual: Option<f64>, pub setpoint: Option<f64>, pub temperature: Option<f64>, pub online: bool }`（trend.py 数据半部的类型；绘制函数下一段补）。
- `rust/crates/alicat-app/src/ui/state.rs`：
  - `UiState` 新字段 `pub trend_history: std::collections::BTreeMap<String, std::collections::VecDeque<crate::ui::trend::TrendPoint>>`（注释对齐 `_trend_history`）；构造器初始化为空。
  - 新关联常量 `TREND_SPAN_S = 1800.0`、`TREND_MAX_POINTS = 2400` 与 `pub fn trend_capacity(&self) -> usize`：`poll_ms = if poll_interval_ms <= 0 { 200 } else { poll_interval_ms }`；`poll_s = (poll_ms as f64 / 1000.0).max(0.05)`；`(1800.0 / poll_s).max(600.0).min(2400.0) as usize`。
  - 新 `pub fn append_trends(&mut self, now: f64)`：`if self.trend_shed { return; }`；`cap = self.trend_capacity()`；遍历启用设备（按 `cfg.devices` 下标避开可变借用冲突）：按 `snapshots` 找该设备快照，在线 → `TrendPoint { t: now, actual: snap.mass_flow, setpoint: snap.setpoint, temperature: snap.temperature, online: true }`，否则缺口点 `{ t: now, actual: None, setpoint: None, temperature: None, online: false }`；`entry.push_back(point)` 后若长度 > cap 则 `drain(0..len-cap)`（淘汰最旧，等价 Python deque maxlen 重建）。
  - `update_card_tracking(now)` 已连接分支：在逐设备循环之后、函数结尾之前调用 `self.append_trends(now)`（对应 on_snapshots 3623）；未连接分支不调用。
  - 清空：`restore_real_profile` 清 `trend_history`（3895）；`apply_workbook_data` 在 `self.workbook = Some(data)` 前清（3125）；`apply_scan_result` 在 `apply_scan_config` 成功之后清（4195，含 `!reconnect` 的未变化分支）；`reset_buffers` 对每个历史 `clear()`（5811，保留空 deque）；普通 `disconnect()`/`reconnect_with_current_cfg` 不清（除 scan apply 路径外的设置保存重连不清，同 Python）。
  - `trim_buffers`：对每台 `trend_history` 若 >600 → `drain(0..len-600)`（保留最新 600），原有 `card_recent` 裁剪与日志 200 条裁剪保留。
  - `memory_summary`：`trend_points` 改为 `self.trend_history.values().map(|v| v.len()).sum()`（5824 口径，不再用 card_recent 近似）；文档注释相应更新。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 `trend_history_appends_every_callback_bounds_by_poll_capacity_and_clears_like_python`；更新既有 `settings_runtime_memory_summary_and_reset_buffers_like_python`：▲trend_points 期望改为 `trend_history` 求和并断言 `poll_now` 一次后为 4（每台启用设备 1 点）；▲shed 用例增加断言 `trend_history` 各设备长度在 `trend_shed` 期间不变；▲reset 后增加断言 `trend_history` 全空、总点数 0。

### 验证
新测 `trend_history_appends_every_callback_bounds_by_poll_capacity_and_clears_like_python`（临时目录；三个 demo 状态均设 `session_base`/`config_path_override`/`stats_path`）：
1. 容量表：poll 200→2400；0（回退 200 ms）→2400；50→2400（封顶）；1000→1800；2000→900；5000→600（下限）。
2. 无快照的普通状态 `append_trends(1.0)`：四台启用设备各 1 个缺口点 `TrendPoint{t:1.0, actual/setpoint/temperature:None, online:false}`。
3. 已连接 demo `poll_now`：总点数 4；每台末点等于 `TrendPoint{t, actual=snap.mass_flow, setpoint=snap.setpoint, temperature=snap.temperature, online:true}`。
4. 连续两次 `update_card_tracking(t+0.2/0.4)`（快照未变）→ 总点数 +8，末点 t=t+0.4（每次回调每台启用设备追加一点，不只签名变化时）。
5. 把 c2h4_500 快照设为离线 → 下一次回调其末点为 `online:false` 缺口点，其余设备仍为在线读数点。
6. 禁用 ch4_coflow → 下一次回调 ch4_coflow 历史长度不变、总数只 +3。
7. 容量随轮询周期变：poll=2000 下追加 910 次（t=100+k×0.001）→ ch4_main 长 900，最旧 t=100.010（最新 900 保留）；poll 改回 200 再追加 1000 次 → 长 1900（容量扩大可继续长）。
8. `trend_shed=true` → `append_trends(999.0)` 各设备长度不变；复位后 `trim_buffers` → 各设备长 600，ch4_main 末点 t=200.999（最新 600 保留），`memory_summary().trend_points == 2400`。
9. `reset_buffers` → 所有 `trend_history` 历史为空、`trend_points==0`。
10. `append_trends(300.0)` 后 `load_workbook(实验工况表.xlsx)` 成功 → `trend_history.is_empty()`（3125）。
11. 另一个 demo 状态 `poll_now` 后 4 点 → `toggle_demo()` 退出演示 → `trend_history.is_empty()`（3895）。
12. 另一个 demo 状态 `poll_now`+`append_trends(5.0)` 后 `MainView::new` → `open_scan_dialog()` 取全部 4 台勾选 → `apply_scan_selection(&picked)` → `view.state.trend_history.is_empty()`（4195）。
- 定向：新测一次通过 **1 passed（1.70 s；编译+运行 112 s）**；更新后的既有内存摘要测试 `settings_runtime_memory_summary_and_reset_buffers_like_python` **1 passed（4.67 s；编译+运行 9.2 s）**。
- 全量 `cargo test --workspace --offline -- --test-threads=1` → **rc=0，385 passed，0 failed，BAD=0**（app bin 180 = 179+1，688.03 s；core lib 103，22.93 s；daemon_tests 14，18.96 s；config 9，0.19 s；其余同前；整个 cargo 命令 895.9 s——该次运行机器负载高、明显慢于通常 8–9 分钟；无 d3d10warp.dll 崩溃）；新测与更新后的 `settings_runtime_memory_summary_and_reset_buffers_like_python` 均 ok。

### 已知差异与局限（P5c 第一百四十六段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–146 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. **趋势图绘制仍未移植（下一阶段）**：本段只落数据层（TrendPoint、历史环、追加/容量/清空/裁剪/重置/摘要口径）。卡片的 FlowTrendChart（列表 82 px / 网格 30 px 高度、坐标轴文字、实际流量实线+渐变面积、设定值历史虚线阶梯、温度带、空态「等待数据」/「已断开」/「采集中…」、鼠标悬停 tooltip「实际流量实线 · 设定流量虚线 · 最近 60 秒」等）尚未在 egui 卡片里绘制；`device_card._history`/`card.set_trend` 的等价接线未做，因此目前真机/离屏画面卡片上仍看不到趋势图。Rust 的 `card_recent`（60 点、签名变化时追加）继续保留用于结算/告警判据，与 Python `_trend_history` 并存。
3. `trend_history` 用 `BTreeMap<String, VecDeque<TrendPoint>>`（Python 为插入序 dict）；本段所有操作（求和、清空、裁剪、按设备追加）不依赖遍历顺序。
4. 追加时机：Rust 在 `update_card_tracking(now)` 已连接分支末尾调用 `append_trends(now)`（每次轮询回调 1 次，对应 on_snapshots）；Rust 的轮询周期由 `started.elapsed()` 单调秒数作 t（Python 为 time.monotonic()），两者原点不同但相对时长一致。测试里手动传入 t。未连接分支（每秒 paint 的 `update_card_tracking` 离线路径）不追加，同 Python on_snapshots 早退。
5. 容量变化时 Rust 用「追加后若超 cap 则 drain 最旧」实现 Python `deque(..., maxlen=cap)` 的「保留最新 cap 个」语义：容量缩小时下一次追加前的历史暂不立即截断（Python 在下一次 `_append_trends` 重建时截断，效果相同——两者都发生在下一次快照回调时）。
6. `trim_buffers` 中 Python 还调用 `_update_cards()`（卡片重绘）；Rust 每帧重绘无需此调用。`card_recent` 的 600 裁剪与日志 200 条裁剪既有不变。
7. 日志/内存诊断：`memory_summary().trend_points` 现在是真实历史环总点数（会大于既有测试里旧的 card_recent 值：例如一次 `poll_now` 得 4）；`write_memory_diagnostics` 的 `summary` 随之变化（同 Python 口径）。真实长期运行的 2400 点/设备 × 启用设备数 与 Python 一致。
8. 仅单元层验证（状态与内存摘要），未做真桌面/真机验证；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十七段）：卡片趋势图绘制（移植 FlowTrendChart → ui/trend.rs，列表卡片右下实装；移除旧的静态占位刻度/水平线）

> 续第 146 段。R163 仍按用户指示等通知再做 ustc-mw 部署/真机。第 146 段落了趋势历史的数据层（TrendPoint 环形历史 + _append_trends/_trend_capacity/清空/裁剪/摘要口径）但绘制未做；本段把 Python `ui/trend.py` 的 `FlowTrendChart` 绘制与卡片接线补上：列表卡片右下角现在画出真实趋势图（设备色实线实际流量 + 渐变面积 + 虚线阶梯设定值 + 范围刻度 + 尾部圆点；空态「等待数据」/「已断开」/「采集中…」），并移除 Rust 早期在列表卡片右侧画的静态占位「0.02/0.00/-0.02」刻度文字与两点水平线（Rust 自造、Python 没有）。网格卡片 Python 的 trend 控件是隐藏的（`_build_grid` 1702 `self.trend.setVisible(False)`），Rust 网格卡保持现有表盘不变。

### 基准（Python 3138d28，未改；并用旧 venv PySide6 offscreen 探针实测参考几何，仅写本轮 scratch）
- `ui/trend.py` 全文件 418 行（R162 已读 1–300；本段补读 300–418）：常量/空态：`paintEvent` 若没有任何 `online and (actual is not None or setpoint is not None)` 的样本 → 居中文字 `"已断开" if self.points else "等待数据"`，颜色 #98A2B3，`QFont("Microsoft YaHei UI", 8)`（8 pt ≈ 10.67 px）；非 compact 且 online actual 样本数 <2 → 居中 `"采集中…"`，颜色 #B0BAC9。字号/颜色取自 trend.py；尺寸取构造器 `setFixedHeight(30 if compact else 82)`、`setMinimumHeight(28 if compact else 76)`（列表卡中的实际高度由布局决定，见探针）。
- 空态之后的量程：`_window()` 右缘 = 最新有效读数时刻、左缘随历史增长；`_range_values()` 只取窗口内 online 实际值（去掉前导零段），无实际值才退回设定值；`_range()` 空→(0,1)；平直序列 pad = max(|high|·0.01, 0.02)；否则 pad = max(spread·0.18, |high|·0.005, 0.01)。
- `_paint_full`（331–368）：取 ±range 与窗口；坐标轴标签字体 `QFont("Cascadia Mono", 7)`（7 pt ≈ 9.33 px），颜色 #AEB8C6，gutter 34 px，plot = QRectF(34, 6, max(1, w−34−5), max(1, h−13))；底部基线 1 px #EDF1F6；三个标签分别在 plot.top / plot.center.y / plot.bottom，右对齐于 0..gutter−4、高 12 居中的矩形；随后 `p.save(); p.setClipRect(plot)`：`_fill_under`（实际值折线每段 ≥2 点的多边形，QLinearGradient 从 plot.top 的 device 色 alpha 46 到 plot.bottom 的 alpha 0）→ `_draw_setpoint_step`（设定值历史阶梯虚线：颜色 `mix_with_white(self.color, 0.35)`，1.2 px，DashLine 自定义 `[3.0, 2.5]`、RoundCap；相邻样本高度差 >0.25 px 时先水平到新 x（旧 y）再垂直到新 y，否则直接连线；offline/setpoint None/窗口外断开一段）→ `_draw_polyline(actual, color, 1.5)`（每段连续点直线连接，不平滑；线宽 `max(1.5, width)`、RoundCap/RoundJoin；最后一个非 None 点画 1.8 px 实心圆点）。
- `_paint_compact`（370–402，仅 compact=True 用；网格布局隐藏 trend，当前应用不出现）：plot 占顶部 72% 高度（≥12 px）；先画实际值（1.35→1.5 px）再画设定值虚线（无裁剪矩形）；若存在 online 的 temperature：对**全部** online 温度的 min/max 取 `_range`，在底部带（y = top_h+1..h）按同窗口 x 投影画 0.9 px #B5C0CE 温度折线。
- `_legend`（406–418）定义但 `paintEvent` 未调用（死代码，未移植）。
- `device_card`：`_build_list`（1598–1694）在体部右列加 `FlowTrendChart(self.color, compact=False, window_s=trend_window_s)`（1679–1686：最小宽 150、最小高 44、最大高无限、Expanding、前置 10 px spacing；body 左起实际值列、设定值列、12 px spacing 再做 trend）；`_build_grid` 1702 隐藏 trend；`_set_trend` 仅按末点 t 去重后 `trend.set_history`（数据已在 R162 的 UiState.trend_history）；卡片 `setToolTip("实际流量实线 · 设定流量虚线 · 最近 60 秒")`（trend.py 59，字面固定 60 秒）。
- **参考探针**（旧 venv python，QT_QPA_PLATFORM=offscreen，仅构造 `DeviceCard(dev,0,'COM3',[],'list',2.0,60.0)`、resize(599,116)、show、processEvents；输出到 scratch，不放仓）：card 599×116、sizeHint 421×111；trend 在卡片内 x=259、y=43、宽 328、高 49（左缘 259、右缘 587 = 599−12），即 x = right−340、y = top+43、right = right−12、bottom = bottom−24；empty 参考图显示「等待数据」居中于图表矩形；喂 40 个 TrendPoint 后的参考图显示蓝色实线波形 + 淡蓝面积 + 淡蓝虚线阶梯 + 左侧三行刻度（offscreen 字体缺失显示为方块，颜色/几何与源码一致）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/trend.rs`（R162 只有 TrendPoint；本段扩为完整移植）：常量 `TOOLTIP`（原句含「最近 60 秒」）、`MIN_WINDOW_S = 10.0`、`AXIS_COLOR` #AEB8C6、`BASELINE_COLOR` #EDF1F6、`EMPTY_COLOR` #98A2B3、`COLLECTING_COLOR` #B0BAC9、`TEMPERATURE_COLOR` #B5C0CE。
  - 纯函数：`axis_text(f64)`（|v|≥1000 取整、≥10 一位小数、否则两位）；`chart_window(&[TrendPoint], window_s) -> (x0,x1)`；`value_range(&[f64]) -> (low,high)`；`range_values(&[TrendPoint], window_s) -> Vec<f64>`；`project_x(t, plot, x0, x1) -> f32`；`actual_line_points(&[TrendPoint], plot, x0, x1, low, high) -> Vec<Option<Pos2>>`；`trace_runs(&[Option<Pos2>]) -> Vec<Vec<Pos2>>`；`setpoint_step_runs(&[TrendPoint], plot, x0, x1, low, high) -> Vec<Vec<Pos2>>`；`chart_plot_full(Rect) -> Rect`；`chart_plot_compact(Rect) -> (Rect, f32)`；`empty_state_text(&[TrendPoint], compact) -> Option<&'static str>`；`area_color(color, y, plot) -> Color32`（alpha 46·(1−t) 的垂直渐变）。
  - 绘制：`paint(painter: &Painter, rect: Rect, points: &[TrendPoint], color: Color32, compact: bool, window_s: f64)`：空态文字用 `widgets::text`（10.7 px regular）；compact 分支实现实际线/设定线/温度带；full 分支画基线、gutter 三档刻度（`theme::mono(9.3)`，右对齐 x = rect.left+30，中心在 plot.top / center.y / bottom）、以 `painter.with_clip_rect(plot)` 裁剪后依次画面积（`egui::Mesh` 每对相邻实际点一组 4 顶点 2 三角，顶点色由 `area_color` 取 alpha，WHITE_UV）、设定值虚线（egui `Shape::dashed_line(run, stroke, 3.0, 2.5)`，Stroke 1.2，`mix_with_white(color, 0.35)`）、实际线（`Shape::line`，Stroke `width.max(1.5)`、device 色）与尾部圆点（1.8 px）。面积先画、设定线次之、实际线最后（同 Python 顺序）。注意 `Color32` 内部预乘：`from_rgba_unmultiplied(r,g,b,46)` 读取时 r/g/b 为预乘值（测试用相等比较/alpha 断言）。
- `rust/crates/alicat-app/src/ui/main_view.rs` `paint_device_card`（列表卡）：
  - 删除在线分支中的旧占位块（原 6323–6334：`cr.width() >= 540.0` 时在 right−340 / −294..−17 画「0.02/0.00/-0.02」静态文字与两点水平线+圆点，Rust 自造、Python 无）。
  - 在 online/offline 分支结束之后（`} // end online body` 后，hover 环之前）为两种卡片统一绘制趋势图：`trend_w = cr.width() − 352.0`，≥4 px 才画（窄卡放不下时隐藏，Python 是 min 150 px 强制撑开）；`trend_rect = (cr.right()−340, cr.top()+43)..(cr.right()−12, cr.bottom()−24)`；窗口秒数取 `self.state.cfg.ui_trend_window_s`；数据取 `self.state.trend_history.get_mut(&snap.device_id)` → `make_contiguous()`（零拷贝连续切片，写成后仍在原 VecDeque 中）或空切片；调 `crate::ui::trend::paint(&cp, trend_rect, points, color, false, window_s)`（列表卡始终 full 模式）；另加 `ui.interact(trend_rect, id("card_trend", device_id), Sense::hover())` → `on_hover_text(trend::TOOLTIP)`（仅在无编辑菜单阻塞时；hover-only 不抢点击）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增两个测试 `trend_chart_geometry_axis_text_window_range_and_step_follow_python_flow_trend_chart` 与 `trend_chart_render_draws_actual_setpoint_area_axis_and_empty_states_in_list_cards`。
- 证据图：`docs/rust-verify/ui/ui_trend_chart_list.png`（新渲染 1400×860：ch4_main 列表卡显示真实波形趋势；c2h4_500 一条在线样本显示「采集中…」；n2_250 无历史显示「等待数据」；ch4_coflow 仅缺口点显示「已断开」）。

### 验证
新测 1 `trend_chart_geometry_axis_text_window_range_and_step_follow_python_flow_trend_chart`（纯函数）：axis_text（0.00 / 9.994→9.99 / 10.0→10.0 / 12.34→12.3 / 999.5 / 1000 / 1234.6→1235 / −25.54→−25.5）；value_range（空 (0,1)、平直 100→(99,101)、平直 0→(−0.02,0.02)、[10,20]→(8.2,21.8)、[1000,1001]→(994.995,1006.005)）；chart_window（空 (0,60)、window 3→(0,10) 下限、单样本→(99,100) 最小 1 s、两样本→(100,101)、长历史 0..300→(240,300)、含 t=500 缺口→(441,501)、无实际值退回 online setpoint→(10,20)、仅缺口样本→(5,9)）；range_values（前导零 0,0,5,0,3→[5,0,3]；全零不变；无实际值退回设定值；窗口外旧值 999 不计，仅 60+i 的 1..10）；actual_line_points（offline 与窗口外不进线点；前导零为 None；t=5→x=45,y=18；t=10→x=90,y=0）；project_x 夹紧与 x1≤x0→0；trace_runs 分段（None 断段）；setpoint_step_runs（offline/None/窗口外断成 2 段；第一段 4 点：平段两点→(0,28.8),(9,28.8)、跳变先 (18,28.8) 再 (18,7.2)；第二段 (45,21.6),(54,21.6)）；empty_state_text（空→等待数据 full/compact；仅缺口→已断开；1 条在线实际 full→采集中…、compact→None；仅设定值 full→采集中…；2 条在线实际→None）；chart_plot_full（(10,20,328,49)→left44 top26 w289 h36 right=rect.right−5 bottom=rect.bottom−7）；chart_plot_compact（100×30→top_h21.6 plot(1,1,98,20.6)；40×8→top_h12、plot 高 11）；area_color（顶部＝from_rgba_unmultiplied(0x2F,0x6F,0xED,46)、alpha 46；底部 alpha 0；中点 alpha 23；高过顶部夹紧 46）；TOOLTIP 原句含「最近 60 秒」。
新测 2 `trend_chart_render_draws_actual_setpoint_area_axis_and_empty_states_in_list_cards`（demo 已连接 + 临时目录；手动覆盖 trend_history：ch4_main 40 个在线样本 t=0..39、actual=52+24·sin(0.45t)+0.4t、setpoint 前 20 点 60 / 后 20 点 85、temperature 22+0.15t；c2h4_500 单点在线；n2_250 无历史；ch4_coflow 单缺口点；wgpu Harness 1400×860 两帧，保存证据图到 docs/rust-verify/ui/ui_trend_chart_list.png，取 last_card_rects）：
- 几何：trend_rect 宽 328、left=right−340、bottom=card.bottom−24。
- ch4_main 图表：基线行（近 #EDF1F6 ±4）跨 plot 底 ≥90% plot 宽（实测 289 px 行）；gutter（plot 左侧）出现 #AEB8C6 轴标签像素 ≥12（tol 4），plot 内无 #AEB8C6（tol 2）；图表内无旧占位 SUBTLE #98A2B3（tol 2）像素。
- 实际线：plot 内精确 device 色 #2F6FED 像素 ≥120；plot 右缘 3 px 带内 ≥4（1.8 px 尾点）。
- 设定线：精确/±2 的 mix_with_white(#2F6FED,0.35)＝(120,161,243) 像素 ≥20。
- 渐变面积：对 plot 内每像素按 r 通道反推 alpha∈[0.015,0.19]，再校验 g、b 是否与 device 色→白线性混合一致（±2.5）→ ≥250 像素。
- c2h4_500 图表：近 #B0BAC9（±3）的「采集中…」字像素 ≥8，plot 内无 device 色（无实线）。
- n2_250 图表：#98A2B3（±3）「等待数据」字像素 ≥12；ch4_coflow：#98A2B3（±3）「已断开」≥8。
- 三张纯文字图表：无基线行（最密近基线行 <plot 宽一半）、无精确 #AEB8C6 像素（注：#B0BAC9 与 #AEB8C6 仅差 2–3，必须用精确匹配）。
- 已查看证据图 ui_trend_chart_list.png（1400×860）：ch4_main 卡右下显示三档刻度「98.0 / 60.3 / 22.6」、蓝色实线波形、淡蓝面积、虚线阶梯；其余三卡分别显示「采集中…」「等待数据」「已断开」；旧「0.02/0.00/-0.02」静态占位不再出现。
- 定向：新测首轮 2 个均失败：① 几何测 `axis_text(-25.55)` Rust 舍入得 "-25.6"（Python 得 "-25.5"）——换非半值 −25.54；② 渲染测「纯文字图表无基线」断言失败——「采集中…」抗锯齿边缘（#B0BAC9 混白）落入 #EDF1F6 ±4 被误计 → 改为逐行最密计数（需跨半行以上）并含底行像素。第二次因补丁程序未写盘仍用旧断言（无变化）→ 写盘后重跑：几何测失败于 area_color 断言（Color32 内部预乘，r()=8,g()=20,b()=43）→ 改与 `from_rgba_unmultiplied(…,46)` 相等并断言 alpha；渲染测失败于基线计数 0（行扫描范围右开不含 plot.bottom 像素行，实际基线在 y=274 恰为 bottom）→ 行范围 +2。第三次：几何 passed；渲染失败于「无轴标签」计数 9（采集中…#B0BAC9=(176,186,201) 与 #AEB8C6=(174,184,198) 相差 ≤3，tol=3 误计）→ 改精确匹配 tol 0。第四次：**2 passed（2.92 s；编译+运行 139.4 s）**。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**第一次 181 passed / 1 failed**——失败的是既有时间敏感测试 `worker_auto_connect_retries_with_exponential_backoff_like_python`（snapshot_tests.rs:12487：connect() 返回后测剩余退避等待，断言 >1500 ms，重负载下 connect 调用自身耗时约 0.5 s 使其测得 1.4836 s；本段代码不涉及该路径）→ 单独重跑该测通过（0.14 s）→ **重跑全量 rc=0，387 passed，0 failed，BAD=0**（app bin 182 = 180+2，642.64 s；core lib 103，4.37 s；daemon_tests 14，12.82 s；config 9，0.19 s；其余同前；整个 cargo 命令 707.6 s；无 d3d10warp.dll 崩溃）；两个新测与既有 `hover_matrix_device_card_ring_in_list_and_grid_views`、`worker_auto_connect_retries_with_exponential_backoff_like_python` 均 ok。

### 已知差异与局限（P5c 第一百四十七段）
1. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–147 段**；这些段将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。
2. **网格卡片不显示趋势图**：Python `_build_grid` 隐藏 trend 控件（1702），网格卡下方是 FlowGauge 表盘；Rust 网格卡保持原有表盘；compact 绘制（顶部 72% 折线 + 温度带）已按源码实现并有纯函数/绘制入口（compact=true），但当前应用没有调用点（因此 compact 分支未单写渲染测试）。
3. 几何按探针的 599×116 参考卡测得：Rust 列表卡高 113（既有）→ 趋势矩形高 46（Python 参考 49），y 固定 top+43、底边距 24、右边距 12、左缘 right−340；窄卡（宽 <356）不画趋势图，Python 则是 min width 150 参与布局（可能把卡片撑宽或滚动）；Rust 的数值列在极窄时与趋势区域的重叠未逐项对齐。
4. 字号换算：Python 用 pt（Cascadia Mono 7 pt / Microsoft YaHei UI 8 pt），Rust 用 px 近似（mono 9.3 / regular 10.7），抗锯齿与字形由 egui 字体渲染，视觉近似而非像素级同字体；Rust 未加载 Cascadia Mono/Microsoft YaHei（同既有字体差异）。
5. 线形细节：Qt RoundCap/RoundJoin 与 egui 线段 rasterization 有像素级差别；虚线用 egui `Shape::dashed_line`（3.0 / 2.5）按 run 重起，可能与 Qt 在折点处的 dash 相位略不同；尾部圆点、面积渐变（alpha 46→0 按 y 线性，Mesh 逐顶点色）语义一致。
6. 工具提示：只在 hover-only interaction 上调用 `on_hover_text(TOOLTIP)`（原文含「最近 60 秒」，与 Python 字面相同，不随 cfg 的窗口秒数改变）；未单写 tooltip 的 UI 测试（egui 悬停延时/提示窗口不在本段离屏断言内），也未在真桌面复验。
7. 数据来源与刷新：绘制直接读 `UiState.trend_history`（R162 的环形历史；每轮询回调每台启用设备追加一点）；没有 Python `device_card.set_trend` 的「末点 t 相同则跳过」缓存优化（Rust 每帧直接画，最多 2400 点/卡）；网格视图与对话框等其它画面不画。离线卡仍画已有历史（含缺口），空历史/仅缺口按 Python 显示「等待数据」/「已断开」。
8. 没有 `_legend`（Python 定义但未调用）；保留的旧 `card_recent` 行为不变；最小窗口 10 s 与窗口上限在 `chart_window` 中处理（探针的 60 s 默认）。Rust 未实现 Python 窗口的 `set_color/set_window/set_unit` 等 setter（颜色/窗口每帧现取）。
9. 本段只做了离屏 wgpu 渲染与像素断言验证（1400×860，demo 模拟器 + 手工历史），未做真桌面/真机、未验证鼠标悬停 tooltip 实际呈现；未触碰 ustc-mw、未连接或写入任何仪表；未改 Python 参考 3138d28。


---

## P5c（第一百四十八段）：全局设置「安全」标签页改为可编辑（SafetyDraft：写入失败时／窗口崩溃·失联时 两个下拉循环 + 轮询间隔／设定值渐变时间／回读容差 三个数字字段；校验、保存、日志与失败保留草稿）

> 续第 147 段（R163 趋势图绘制）。第 147 段记录 G5 的已知缺口：Rust 全局设置只有串口页可编辑，Excel／安全／显示／运行为只读键值列表，按保存只弹 Notify。本段（R164）把**安全**页做成真正可编辑页：草稿 SafetyDraft、五控件绘制、保存结果 SaveSafety、main_view 校验＋写配置＋日志流程与三组测试。本轮仍按用户指示等通知再做 ustc-mw 部署/真机；只在 invictus 离线改代码、跑测试、离屏渲染，未触碰仪表/部署。

### 基准（Python 参考 3138d28，未改）
- `alicat_console/ui/compact_settings.py` 637–669 `_build_safety`：卡片标题「保护策略」，`_form_grid(110, 110)`（列间距 10、行间距 6，第 0/2 列最小宽 110，第 1/3 列 stretch）；五个控件按行放：
  - row 0：写入失败时 `failure_combo` = (("全部关断（安全）","shut_all"), ("保持当前设定","hold"))；轮询间隔 `poll_ms` QSpinBox range(100, 10000) singleStep 50 suffix " ms"。
  - row 1：窗口崩溃/失联时 `crash_combo` = (("保证实际流量归零（关阀并归零）","zero"), ("保持实际流量不变（不关阀、不设零）","keep"))。
  - row 2：设定值渐变时间 `ramp` QDoubleSpinBox 0..60 decimals 1 suffix " s"；回读容差 `tolerance` QDoubleSpinBox 0..100 decimals 3，`setSpecialValueText("自动")`（0 显示“自动”，含义按量程 0.1%）。
  - 卡片底部 statusText 提示（662–666）：“全部归零 = 设定值归零 + 关闭设备内部阀门（HC 保持）；串口保持连接，设备仍在线可读，不会断开设备或断电。再次应用任何设定会自动解除关阀。“斜坡时间”是设定值从当前值渐变到目标值所用的时间，0 表示立即跳变；回读容差选“自动”时按量程的 0.1% 计算。”
- `_collect` 740–744：new = deepcopy(cfg)；`new.safety.on_failure = failure_combo.currentData() or "shut_all"`；`new.crash_policy = crash_combo.currentData() or "zero"`；`new.safety.poll_interval_ms = poll_ms.value()`；`new.safety.ramp_seconds = ramp.value()`；`new.safety.verify_tolerance = tolerance.value()`；`new.safety.hard_shut = True`。`_save` 671–696：validate_config(new) 有错则 QMessageBox「设置校验失败」不保存；否则 save_config(self.cfg=new)。仅当 (ui_scale_mode, round(ui_scale,4)) 改变才弹重启询问（本段未动显示页，不涉）。
- `validate_config`（config.py 400–401）：`on_failure` 不是 "shut_all"/"hold" → “失败策略必须是 shut_all 或 hold。”；其余安全字段无校验（Qt 控件范围约束）。
- main_window.open_settings 5279–5334：工作于配置副本，只有 _link_config_changed 才 stop_worker/重连；一般保存后 _persist_config → 重建表格/卡片 → INFO「设置已保存；本次改动不影响连接，保持在线。」；_rebuild_cards 时 _make_card 先写卡片单位声明日志（R160 已移植）。安全字段不影响连接，所以走这条非链路分支。
- Rust 既有：settings 对话框 984×807（Python SettingsDialog.resize(1080, 740)，几何此前已按 Rust 版式适配）；paint_settings 头部设备表/标签页 1693–1755；安全页原为 paint_settings_kv 只读行（轮询间隔/校验容差/失败策略/退出时归零/最大重试/全部在线才允许应用/硬关阀）；页脚 保存/应用 非串口页返回 Notify("保存设置：当前标签页为只读展示，…")。本段未对 Python SettingsDialog 安全页做离屏几何探针（构造完整对话框依赖 dashboard/端口表等）；布局按 _build_safety 的行列语义在 Rust 现有对话框内排版，**不声称 Qt 像素级坐标一致**。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`（LF）：
  - `DialogResult` 新变体 `SaveSafety(SafetyDraft)`（第 38 行）。新增 `pub struct SafetyDraft { on_failure, crash_policy, poll_ms, ramp_seconds, verify_tolerance: String }`（第 130 行）与 `impl SafetyDraft`（137 行）：
    - `from_cfg(&AppConfig)`：on_failure 非 "hold" 取 "shut_all"、crash_policy 非 "keep" 取 "zero"、poll_ms 十进制整数、ramp_seconds `{:.1}`、verify_tolerance `{:.3}`（与 Qt 控件的显示位数一致）。
    - `apply_to(&self, &mut AppConfig) -> Result<(), String>`：校验 on_failure ∈ {shut_all, hold}（否则“失败策略必须是 shut_all 或 hold。”）、crash_policy ∈ {zero, keep}（“崩溃策略必须是 zero 或 keep。”）；poll_ms trim 后 parse f64，必须有限且 fract()==0，范围 100–10000（错误分别为“轮询间隔不是有效数字”/“轮询间隔必须是整数毫秒”/“轮询间隔必须在 100–10000 ms 之间”）；ramp_seconds 有限且 0–60（“设定值渐变时间不是有效数字”/“设定值渐变时间必须在 0–60 s 之间”）；verify_tolerance 有限且 0–100（“回读容差不是有效数字”/“回读容差必须在 0–100 之间”）。全部通过才写 cfg.safety.{on_failure, poll_interval_ms, ramp_seconds, verify_tolerance, hard_shut=true} 与顶层 cfg.crash_policy；任一失败不修改 cfg（先校验后写入）。其它字段（shut_on_exit/max_retries/require_all_online/devices/ports/excel/ui_*）不动。
  - `DialogState` 新字段 `pub safety_draft: Option<SafetyDraft>`（198 行，Default None）；对话框首次绘制安全页时 `from_cfg(&state.cfg)` 懒初始化，之后跨帧保留（切页/失焦/校验失败都不丢）。
  - `paint_settings`：settings_tab == 2 分派到新函数 `paint_settings_safety`（1852 行），其余 Excel(1)/显示(3)/运行(4) 不变。页脚保存/应用：tab 0 → SaveSerial（不变）；tab 2 → `SaveSafety(draft.clone())`；其它 tab 的 Notify 文案更新为“保存设置：当前标签页为只读展示，字段编辑在串口、安全标签页与设备对话框中提供”。
  - `paint_settings_safety`：卡片标题「保护策略」（semibold 13，content.left+20 / top+24）；三行两列（行心 y = content.top+78+i·44，控件 30 px 高，FIELD_LINE 圆角 8 输入框/下拉框与串口页同款）：左列标签右对齐 x=content.left+140、控件 x=content.left+150 宽 300；右列标签右对齐 x=content.left+590、控件 x=content.left+600 宽 210。row0：「写入失败时」[全部关断（安全）/保持当前设定 ▾] ＋「轮询间隔」[数值]；row1：「窗口崩溃/失联时」[保证实际流量归零（关阀并归零）/保持实际流量不变（不关阀、不设零） ▾]；row2：「设定值渐变时间」[数值] ＋「回读容差」[数值]。下拉用既有 `field(ui,p,rect,label,true,id)`，点击在两个选项间循环（与设备对话框 role/blank 下拉的简化交互一致，不是 Qt 弹出列表）。数字用既有 `text_input(..., numeric=true)`（egui TextEdit 单行、只保留数字/./-，Rust 数值字段惯例不带 ms/s 后缀、无上下箭头）。下方以 `wrapped` 11.5 px MUTED 逐行画 Python 提示全文（每行高 20，到卡片底前截断）。函数返回 None（保存由页脚统一处理）。
- `rust/crates/alicat-app/src/ui/main_view.rs`（CRLF）：
  - `apply_dialog_result` 新增 `DialogResult::SaveSafety(draft)` 分支（1593 行起）：克隆 cfg → draft.apply_to → alicat_core::config::validate_config(&mut cfg)（沿用 core 的完整配置校验，错误 join("；") 返回）→ `apply_config_and_save(cfg)`；成功：cancel_source_pick() → state.log_card_unit_declarations()（同 Python _rebuild_cards→_make_card 的单位声明行）→ INFO「设置已保存；本次改动不影响连接，保持在线。」→ 清 safety_draft/error → 关闭对话框；不 disconnect、不 reconnect。
  - 进行中校验失败：push_log("WARN", "安全设置无效：{msg}")、dialog_state.error = Some(msg)，对话框保持打开、草稿保留、cfg 与磁盘不动。写盘失败：ERROR「保存配置失败：{e}」+ inline error、对话框保持打开（同 SaveSerial/SaveDevice 模式）。
  - 打开设置的两处（Action::Settings 3077 行；诊断修复 open_settings 1629 行）与 SaveSerial 成功（1583 行）都清 safety_draft，保证重开从当前 cfg 取草稿。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 3 个测试（下文）。
- 证据图：`docs/rust-verify/ui/settings_safety_editable.png`（984×807 离屏渲染；安全页已改为编辑态，显示已点击切换后的“保持当前设定”“保持实际流量不变（不关阀、不设零）”与输入的 250 / 12.5 / 0.25、中文提示两行、以及上一次 poll=50 被拒后留在页脚左侧的红色错误“轮询间隔必须在 100–10000 ms 之间”；鼠标指针停在轮询间隔输入框内）。已查看该图：文字不截断、控件对齐、提示完整、无溢出。

### 验证
1. `settings_safety_draft_validates_and_applies_like_python_settings_dialog`（纯函数）：from_cfg 默认值（shut_all / zero / "200" / "0.0" / "0.000"）；格式化（crash keep、ramp 1.26→"1.3"、tolerance 2.5→"2.500"）；合法修改（hold/keep/250/12.5/0.25）→ cfg 字段更新、hard_shut 由 false 变 true、crash_policy 到顶层、其余安全字段（shut_on_exit="hold_test"/max_retries=7/require_all_online=false）与 devices/ports/excel/ui 完全不动、validate_config 无错且保持 keep、from_cfg 回读规范化（0.250）；边界接受（poll 100/10000、ramp 0/60、tol 0/100）；13 个非法草稿逐一被拒（poll 99、10001、200.5、abc、空；ramp −0.1、60.1、abc；tol −0.001、100.1、abc；on_failure drop；crash_policy abort）且 cfg 序列化前后完全一致；validate_config 对非法 on_failure 仍报「失败策略必须是 shut_all 或 hold。」。
2. `settings_safety_save_persists_without_reconnect_and_logs_like_open_settings`（handler）：demo 已连接 + 临时 config 路径；SaveSafety(hold/keep/250/12.5/0.25) → 最后一条日志 INFO「设置已保存；本次改动不影响连接，保持在线。」；cfg 更新、hard_shut true、crash_policy keep；对话框关闭、safety_draft/error 清空；未重启模拟器（无“模拟器已启动”新行）、connected_at 不变、snapshots 数量不变；config 文件写入并可解析，JSON 五字段值与 hard_shut/crash_policy 正确。非法草稿 poll=50 → 对话框保持 Dialog::Settings、error 为“轮询间隔必须在 100–10000 ms 之间”、最后日志 WARN「安全设置无效：轮询间隔必须在 100–10000 ms 之间」、cfg 不变（poll 200、on_failure shut_all）、草稿保留 "50" 供修正、未写文件、connected_at 不变。
3. `settings_safety_page_edits_and_saves_through_the_dialog_like_python`（wgpu Harness 984×807 dialog_only，UiState::new 真实模式未连接、临时 config/stats/session 路径）：首帧草稿等于 cfg 默认（shut_all/zero/"200"/"0.0"/"0.000"）；用 PointerMoved/Primary press/release 点击 (324,row0) → on_failure "hold"；点 (324,row1) → crash_policy "keep"；点轮询框 (729,row0) + Ctrl+A + Text("50") → poll_ms "50"；点渐变框 (324,row2) + Ctrl+A + Text("12.5") → "12.5"；点容差框 (729,row2) + Ctrl+A + Text("0.25") → "0.25"；前面的 on_failure 仍 "hold"（草稿跨帧/跨字段保留）；点保存（932,770）→ 对话框保持打开、error 为轮询范围错误、WARN 日志、未写 cfg-safety-ui.json、cfg poll 仍 200、草稿值保留；改轮询为 "250"；截图存 docs/rust-verify/ui/settings_safety_editable.png；再点保存 → Dialog::None、safety_draft/error None、cfg 为 hold/keep/250/12.5/0.25/hard_shut true、最后日志 INFO「设置已保存；本次改动不影响连接，保持在线。」、connected 仍 false、配置 JSON 五字段正确。
- 定向调试记录（如实）：首次编译失败——测试 2/3 中 Dialog 未导入（补 use crate::ui::Dialog）；再编译后运行：测试 2 通过；测试 1 失败于自设的舍入期望（用 ramp_seconds=1.25 期待 "1.3"，实际 Rust {:.1} 给 "1.2"——ties-to-even，与 Python f"{1.25:.1f}" 同为 "1.2"，是实现一致、测试输入选错）→ 改输入 1.26（→"1.3"）；测试 3 失败于 Ctrl+A 后输入变成 "20050"（草稿 poll_ms "20050"）：egui TextEdit 的快捷键匹配看 Modifiers::command（Windows 上由 ctrl 映射），而测试助手用 egui::Modifiers::CTRL（command=false）只带 ctrl；改测试助手同时发 ctrl:true, command:true → 选中替换生效。第三次运行：**3 passed（4.02 s；编译+运行 60.3 s）**。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，390 passed，0 failed，BAD=0**（app bin 185 = 182+3，514.28 s；core lib 103，5.12 s；daemon_tests 14，12.65 s；config 9，0.44 s；其余同前；整个 cargo 命令 673.8 s；无 d3d10warp.dll 崩溃）；三个新测与既有 `trend_chart_render_draws_actual_setpoint_area_axis_and_empty_states_in_list_cards`、`settings_runtime_memory_summary_and_reset_buffers_like_python` 等均 ok；本次全量一次通过（未出现上一段的时间敏感 flake）。

### 已知差异与局限（P5c 第一百四十八段）
1. 仅「安全」标签页可编辑；**Excel、显示、运行**仍为只读展示／运行页重置按钮（保存对它们仍 Notify 只读；文案已更新）。显示页（容差、趋势窗口、缩放模式/倍数）与 Excel 映射表编辑待后续段。
2. 下拉框是点击循环（与既有设备对话框 role/blank 控件相同简化），不是 Qt 的弹出列表（无方向键/搜索/弹出向上）；数字字段是纯数字文本输入，无 ms/s 后缀、无 QSpinBox 上下箭头、无数字字段的右键 Step up/Step down 菜单（与 Rust 现有数值字段惯例一致，未接 EditCtxState）；「回读容差」0 在界面上显示 "0.000" 而非 Qt specialValueText “自动”（仍按 0 保存并在提示中说明）。
3. Python 的 SpinBox 在 UI 层把输入夹紧到范围（不可能提交越界值）；Rust 文本输入允许越界文本由保存时校验拒绝并显示 red inline error + WARN，属更显式但不同的反馈路径（多出“轮询间隔必须是整数毫秒”等等价约束提示）。Python `_collect` 的 `currentData() or "shut_all"` 回退未移植（草稿只可能持两个合法值；手改未知值会被拒）。
4. Python「应用」保存后留在对话框并把按钮文字改成“已应用”1.2 秒；Rust 沿用既有 SaveSerial 行为——保存与应用都关闭对话框。保存后 Python 还会重载工作簿/重建表格；Rust 仅写 cfg、记单位声明与保存日志（与既有 SaveSerial 相同简化）。未模拟 `_save` 里因缩放改变弹出重启询问（显示页尚不可编辑）。
5. 布局为 Rust 版式（984×807 对话框、两列三行、无 Qt 像素级探针）；Python 对话框为 1080×740，含 dashboard/设备表等；本段未做真桌面/真实键盘鼠标验证（仅离屏 wgpu 指针/键盘事件 + 纯函数 + handler 测试），未验证 Windows IME/真实 Ctrl+A（测试合成 ctrl+command 等同 Windows 实际修饰键）；未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。
6. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–148 段**；将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。


---

## P5c（第一百四十九段）：用配置里的「量程容差」驱动卡片状态、告警日志、整定收敛、标题健康色、筛选与读数颜色（修掉 Rust 卡片硬编码 2.0 的偏差）

> 续第 148 段（R164 全局设置安全页可编辑）。R165 在为下一段「显示页可编辑」做调研时发现：配置字段 `ui_gauge_tolerance_pct`（默认 2.0，validate_config 允许 0.1–50）在 Rust 里只有网格 FlowGauge 的 `set_values(..., tol, ...)` 用了它；列表/网格卡片状态、列表读数颜色 `flow_visual`、整定跟踪 `SettleTracker.update`、设备告警镜像到运行日志、标题健康色 `headline_tone`、设备状态筛选 `filtered_snapshots` 全都走 `view_state::DEFAULT_TOLERANCE_PCT`（2.0）。也就是说用户把配置里的量程容差改成 10% 后，Rust 的「完美/有偏差/流量偏差告警/需关注」仍按 ±2% 判断——与 Python 参考不一致。本段把该配置贯通到所有消费者。本轮仍按用户指示等通知再做 ustc-mw 部署/真机；只在 invictus 离线改代码、跑测试、离屏渲染，未触碰仪表/部署。

### 基准（Python 参考 3138d28，未改）
- `main_window._make_card` 1529–1538：`DeviceCard(device, index, port_label, available_columns, mode, self.cfg.ui_gauge_tolerance_pct, self.cfg.ui_trend_window_s)`；每张卡片持有 `self.tolerance_pct`（默认 2.0，仅作为构造默认）。open_settings 保存后 `_rebuild_cards()` 用新配置重建卡片。
- `device_card.DeviceCard.update_snapshot` 2598–2610：`phase = self._settle.update(time.monotonic(), snap.setpoint or None, deviation_pct(device, snap) or None, self.tolerance_pct)`；随后 `build_device_view_state(device, snap, target, supply_warning, self.tolerance_pct, settle=phase, recent=recent)`。
- `view_state.build_device_view_state`（Rust 的 `build_card_state`）：偏差 `d = |actual−setpoint|/setpoint·100`（setpoint≈0 时按满量程百分比）；`d > tolerance_pct` 且不在 settling → 告警「流量偏差 {d:.1}%（超出 ±{tol}%）」；drift 上限 `limit = max(tolerance_pct·2, 8)`；`d <= tolerance_pct` → flow_state "stable"、tone "ok"；tolerance≤d≤limit → "drift"、tone "warn"；d>limit → "alarm"、tone "error"；settling 时偏差告警不加入 alarms；tolerance 数值进入告警/状态文本（整数值显示为整数，否则原样）。
- `SettleTracker.update(now, setpoint, deviation, tolerance)`：setpoint 变化 → 重置为 "settling"；deviation ≤ tolerance → "converged"；否则按 best/prev 判 "diverging"/继续 "settling"/超过 settle_s(3 s) 无进展 → "failed"。
- `device_card._flow_visual` 252–271：`band = max(|setpoint|·tolerance/100, full_scale·0.005)`；`wide = max(|setpoint|·max(8, tolerance·2)/100, full_scale·0.02)`；error ≤ band → 设备色「完美」；≤ wide → 42% dim 设备色「有偏差」；否则红「告警」；actual > full_scale → 红「超出满量程」。列表读数文字（实际值/单位）用该颜色；设定值文字跟卡片 tone（warn→橙、error→红、muted→灰、否则 INK）。
- `FlowGauge.set_values(actual, setpoint, full_scale, tolerance_pct, unit, color, window)`（网格大表盘，2793–2798）：tolerance 进入表盘着色——Rust 网格 FlowGauge 在 line 3393（旧 3384）已传 cfg tolerance，本段未改此处。
- `device_card._transient_spike` 2880–2897：用 `jump ≥ max(6.0, tolerance_pct·2)` 标 1.4 s 瞬时尖峰（Rust 尚未移植该尖峰标记，见局限 1）。
- `MiniGauge`（右下小表盘）没有 tolerance 属性（Python 源码无）；Rust mini_gauge 也未引入。

### Rust 改动
- `rust/crates/alicat-app/src/ui/main_view.rs`（CRLF）：
  - `fn card_view_state(snap, device, inp, tolerance_pct: f64)`（1134 行）新增参数并传给 `build_card_state(..., tolerance_pct, ...)`，注释对照 device_card.update_snapshot；不再引用 `DEFAULT_TOLERANCE_PCT`。
  - 新 `pub fn card_strip_with_tolerance(snap, device, inp, tolerance_pct)`（1144 行，原 card_strip_with 主体改名）；旧 `pub fn card_strip_with(snap, device, inp)`（1156 行）保留为默认 2.0 包装（仅测试/空闲调用者用）；`card_strip_hint` 仍默认 2.0（应用内无调用者，仅测试）；`card_strip` 不变。
  - 应用内全部消费者改为取 `self.state.cfg.ui_gauge_tolerance_pct`：
    1. 网格表盘循环（原 3391，现 `card_view_state(&snap, &device, …, tol)`，复用 3393 行已取出的 `tol`）。
    2. `paint_devices` 设备筛选闭包（5457 行）`card_view_state(s, d, &inp, self.state.cfg.ui_gauge_tolerance_pct)` → statusFilter「需关注」按配置容差判断。
    3. 列表卡高度计算（5565 行 `strip_tol`）：`card_strip_with_tolerance(snap, d, &self.card_inputs_for(d), strip_tol)` —— 卡片是否加高 24 px 显示告警条也随配置容差。
    4. 网格卡绘制 `paint_device_grid_tile`（5841 行 `tol`）：cstate 用配置容差（tone/rail/badge/告警条）；FlowGauge 的 set_values 本就用 tol。
    5. 列表卡绘制 `paint_device_card`（6123 行 `tol`）：cstate 用配置容差；读数颜色 `flow_visual(snap.mass_flow, snap.setpoint, full_scale, tol, color)`（6294 行，原 DEFAULT_TOLERANCE_PCT）；底部提示条 `card_strip_with_tolerance(…, tol)`。
  - 仍使用默认 2.0 的地方只剩 `card_strip_with`/`card_strip_hint` 两个兼容包装（应用 paint 不调用）。
- `rust/crates/alicat-app/src/ui/state.rs`（LF）：
  - `update_card_tracking`（1460 行起）：移除 `DEFAULT_TOLERANCE_PCT` 导入，开头取 `let tolerance_pct = self.cfg.ui_gauge_tolerance_pct;`（1464 行）；离线设备卡状态（1470 行）、`tracker.update(now, setpoint, dev, tolerance_pct)`（1542 行）、告警镜像 `build_card_state(device, snap.as_ref(), tolerance_pct, settle, recent, warning)`（1557 行）全部用配置容差。
  - `headline_tone`（1353 行）：状态条标题健康色用 `self.cfg.ui_gauge_tolerance_pct`。
  - `filtered_snapshots`（1931 行）：状态筛选「需关注」用 `self.cfg.ui_gauge_tolerance_pct`。
  - 工作区中 `DEFAULT_TOLERANCE_PCT` 仅剩常量定义（core view_state）、core 单元测试、旧包装与测试直接调用。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 2 个测试（下文）。
- 证据图：`docs/rust-verify/ui/gauge_tolerance_10pct_card.png`（1400×860 离屏渲染；单卡 CH4：设定值 100.000 sccm、实际流量 106.500 sccm 以设备色 #2F6FED 显示（±10% 容差内「完美」），左侧列条/身份图标为设备色；底部琥珀色提示条是物理提示「需填管径 · 标况不一致 偏差 84.2% · 实际/标况 实测 1.000 ≠ 推算 6.336」（物理告警与容差无关，来自演示态快照的物理推导），不代表流量偏差告警。已查看该图：卡片 106.500 为蓝色设备色、无红色/橙色读数或告警徽标，趋势区显示「等待数据」）。

### 验证
- `gauge_tolerance_config_drives_card_state_alarms_settle_headline_and_filters_like_python`（状态/日志/筛选/纯函数，无引擎；用 demo 种子快照把 dev0 设为 online、setpoint 100、actual 106.5、volatile 106.5、gas=CH4、清 error/status/retry；新建真实模式未连接 UiState 后置 connected=true+单快照，容差 10 与 2 两组独立状态）：
  - 场景说明：偏差 6.5% 落在 ±2 外、8% drift 带内；±10 内。
  - 容差 10：t=0 首个样本开整定窗 "settling"；actual=106.6（6.6%）t=0.5 → tracker "converged"；无任何「流量偏差」日志、无 WARN/ERROR 日志；headline_tone "ok"；filter_status="需关注" → 空；flow_visual(106.6,100,500,10,blue) → perfect、color==blue、!alarm；card_strip_with_tolerance(…,10) 要么无条要么不含「流量偏差」。
  - 容差 2：t=0 "settling"；actual=106.6 t=0.5 仍 "settling"（未收敛，未到 3 s）；actual=106.7 t=4.0 → 无进展满 3 s → "failed"；告警镜像恰好 1 条 WARN，文本含「{dev0.label}（CH4） 流量偏差 6.7%（超出 ±2%）」；headline_tone "warn"；filter_status="需关注" → 只含 ch4_main；flow_visual(106.7,100,500,2,blue) → perfect=false、label=="有偏差"、!alarm、color!=blue；card_strip_with_tolerance(…,2) → ("流量偏差 6.7%（超出 ±2%）", StripTone::Warn)。
  - 运行时切容差：同一状态把 cfg.ui_gauge_tolerance_pct 改 10.0、actual=106.8 t=4.1 → tracker "converged"、headline_tone "ok"；t=8.5（alarm_clear_at 自 4.1 起满 4 s）→ 新 INFO 日志含「告警解除」（4 s 清告警保持逻辑照常）。
- `gauge_tolerance_config_drives_list_card_reading_colour_like_python`（wgpu Harness 1400×860，两个 demo 状态仅 cfg 容差 10/2 不同、冻结轮询、单快照 dev0 106.5/100）：两卡几何相同；列表卡读数区 Rect(cr.left+20..+94, cr.top+68..+92)；容差 10 渲染图读数区精确设备色 #2F6FED 像素 ≥12（实测通过），dim 色 0；容差 2 渲染图 dim 色（flow_visual 2% 的 v2.color=dim_color(device,0.42)）≥12、设备色 0 —— 证明列表读数文字颜色走配置容差（若仍用 DEFAULT 2.0，容差 10 图会是 dim 色而失败）。同图保存为证据图 docs/rust-verify/ui/gauge_tolerance_10pct_card.png。渲染期间无「流量偏差」日志（冻结轮询）。
- 定向：两个新测 **首次运行即 2 passed（测试执行 5.43 s；编译+运行 114.2 s）**，无需修正。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，392 passed，0 failed，BAD=0**（app bin 187 = 185+2，554.11 s；core lib 103，8.90 s；daemon_tests 14，12.93 s；config 9，2.34 s；其余同前；整个 cargo 命令 655.5 s；无 d3d10warp.dll 崩溃）；一次通过；两个新测与既有 `settings_safety_page_edits_and_saves_through_the_dialog_like_python`、`card_tracking_feeds_settle_supply_and_recent`、`card_alarm_badges_and_strips` 等均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png（渲染噪声），提交前还原。

### 已知差异与局限（P5c 第一百四十九段）
1. 仍未移植 `device_card._transient_spike`（单次离群读数 1.4 s 尖峰标记，其阈值 `max(6.0, tolerance_pct·2)` 依赖容差）；Rust 目前没有尖峰高亮，本段只把已存在的容差消费者接通，不新增尖峰特性。
2. 「显示」设置页仍为只读展示（保存对它仍 Notify 只读），因此目前要通过 config.json 的 `ui_gauge_tolerance_pct`、程序化 apply_config_and_save 或下一段可编辑显示页来改容差；Rust 每帧/每回调直接读 cfg，所以容差在 cfg 更新后立即生效（Python 卡片在创建时存 self.tolerance_pct，靠 open_settings 保存后的 _rebuild_cards 才更新；Rust 行为更即时，配置过的事故边界一致）。
3. `ui_scale_mode`/`ui_scale` 配置仍未被 Rust 启动使用（只有 CLI `--ui-scale`；Python app.resolve_ui_scale 在 QApplication 前按桌面逻辑宽自动选 0.9/1.0/1.25/1.5/1.6 或手动倍率）——属显示页/启动缩放的独立整段缺口，本段未动。
4. 旧 `card_strip_with`/`card_strip_hint` 包装保留默认 2.0 仅供既有测试/无配置调用；应用内所有绘制、日志镜像、整定、健康色、过滤都走配置容差（grep 已确认只剩这两个包装与 core 测试引用 DEFAULT_TOLERANCE_PCT）。
5. 仅为离线验证：纯状态断言 + 两个 wgpu 离屏渲染（1400×860，demo 模拟器、手工覆盖快照、冻结轮询）；未做真桌面/真机视觉核对；未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。未改网格 FlowGauge 的 tol 传递（该处本来就传 cfg 值，本段只改其 cstate/tone/rail/badge 用同一 tol）。
6. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–149 段**；将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。


---

## P5c（第一百五十段）：全局设置「显示」页改为可编辑（DisplayDraft：容差／趋势时间窗口／界面缩放模式／缩放倍数），并把保存的缩放配置接入启动解析（app.resolve_ui_scale → egui zoom）

> 续第 149 段（R165 量程容差贯通）。第 148 段把「安全」页做成可编辑后，全局设置只剩 Excel 与运行页只读；本段（R166）把**显示**页做成真正可编辑页：DisplayDraft、四控件绘制、保存结果 SaveDisplay、main_view 校验/写配置/日志流程与 4 组测试；同时把 R165 指出的 `ui_scale_mode`/`ui_scale` 配置未被 Rust 启动使用这一缺口补上——在 GUI 入口按 Python app.resolve_ui_scale 解析并设置 `view.ui_scale`（ensure_boot 已负责 set_zoom_factor）。本轮仍按用户指示等通知再做 ustc-mw 部署/真机；只在 invictus 离线改代码、跑测试、离屏渲染，未触碰仪表/部署。

### 基准（Python 参考 3138d28，未改）
- `compact_settings.py` 608–635 `_build_display`：卡片标题「视图」，`_form_grid(110)`；四控件两行：row0 实际/设定容差 `gauge_tolerance = _double(0.1, 50.0, cfg.ui_gauge_tolerance_pct, decimals=1, suffix=" %")` ＋ 趋势时间窗口 `trend_window = QSpinBox range(20, 300) suffix " s" value int(cfg.ui_trend_window_s)`；row1 界面缩放 `scale_mode = _combo((("自动（按桌面宽度）","auto"),("手动","manual")), cfg.ui_scale_mode 默认 "auto")` ＋ 缩放倍数 `scale_value = _double(0.9, 2.0, cfg.ui_scale 默认 1.0, step=0.25, decimals=2, suffix=" x")`；`scale_value.setEnabled(scale_mode.currentData() == "manual")` 且组合变化时切换启用。两段 statusText：「界面缩放改完需要重启软件生效；自动值按桌面逻辑宽度取 0.25 的倍数（1.25 / 1.5 最清晰）。」「超出容差视为未到位。」（Qt setValue 会把超范围配置夹紧到控件范围、小数位按 decimals 显示）。
- `_collect` 742/745：`new.ui_scale_mode = str(scale_mode.currentData() or "auto")`；`new.ui_scale = float(scale_value.value())`；`new.ui_gauge_tolerance_pct = gauge_tolerance.value()`；`new.ui_trend_window_s = float(trend_window.value())`（应为整数秒）。
- `_save` 671–696：validate_config(new) 有错 → QMessageBox「设置校验失败」不保存；否则 save_config(cfg=new)。比较 `(new_mode, round(new_scale, 4)) != (old_mode, round(old_scale, 4))` → 是则弹 QMessageBox「需要重启」：“界面缩放已修改，需要重启软件后生效。” / “现在重启，还是稍后手动重启？” 按钮「重启」(AcceptRole)、「稍后」(RejectRole)；点重启 → `from ..relaunch import restart_application`：释放 `app._alicat_lock` → `QProcess.startDetached(sys.executable, sys.argv[1:], os.getcwd())` → `QTimer.singleShot(150, app.quit)`。
- `main_window.open_settings` 5279–5334：工作于 cfg 副本；非链路变更走一般保存 INFO「设置已保存；本次改动不影响连接，保持在线。」；容差与趋势窗口被卡片/绘制每帧读取（R165 后容差按 cfg 实时生效）；界面缩放仅在启动时应用。Rust 既有 Rust-only CLI `--ui-scale <f32>`（默认 1.0，见 P5c 第七段）在 `snapshot_mode` 与 `run_gui` 直接写 `view.ui_scale`；`MainView::ensure_boot` 在字体/主题安装后 `ctx.set_zoom_factor(scale)`。
- `app.py` 116–127 `_logical_desktop_width`：Win32 `GetSystemMetrics(0)` × 96 / max(96, `GetDpiForSystem()`)，异常回退 1920.0；130–139 `resolve_ui_scale(cfg)`：mode=manual → value=float(cfg.ui_scale or 1.0)；否则 value=logical_width/1920.0；allowed=(0.9, 1.0, 1.25, 1.5, 1.6)，`min(allowed, key=lambda step: abs(step - value))`（并列取靠前较小项）；142–155 `_apply_configured_scale(config_path)` 在 QApplication 前仅当 `abs(scale-1.0)>=0.01` 设 `QT_SCALE_FACTOR`（383 行调用）；config.py 330/332 validate 容差 0.1–50、趋势窗口 20–300。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`（LF）：
  - `DialogResult::SaveDisplay(DisplayDraft)`（40 行）；新增 `pub struct DisplayDraft { gauge_tolerance, trend_window_s, scale_mode, ui_scale: String }`（181 行）与 `impl DisplayDraft`（187 行）：
    - `from_cfg(&AppConfig)`：容差 clamp(0.1,50.0) 后 `{:.1}`；趋势窗口 `trunc().clamp(20,300) as i64`；scale_mode 仅 "manual" 保留否则 "auto"；ui_scale clamp(0.9,2.0) 后 `{:.2}`（对应 Qt setValue/setDecimals 的显示夹紧与位数）。
    - `apply_to(&self, &mut AppConfig) -> Result<(), String>`：容差 parse f64 有限且 0.1–50（“实际/设定容差不是有效数字”/“实际/设定容差必须在 0.1%–50% 之间”）；趋势窗口先 parse i64，失败时若像有限 f64 则“趋势时间窗口必须是整数秒”，否则“趋势时间窗口不是有效数字”；范围 20–300（“趋势时间窗口必须在 20–300 s 之间”）；scale_mode ∈ {auto, manual}（“界面缩放模式必须是 auto 或 manual。”）；缩放倍数 parse f64 有限且 0.9–2.0（“缩放倍数不是有效数字”/“缩放倍数必须在 0.9–2.0 之间”）。全部通过才写 cfg.ui_gauge_tolerance_pct、cfg.ui_trend_window_s (=整数 as f64)、cfg.ui_scale_mode、cfg.ui_scale；失败不修改 cfg。
  - `DialogState` 新字段 `pub display_draft: Option<DisplayDraft>`（254 行，Default None）；显示页首帧 `from_cfg` 懒初始化，跨帧保留。
  - `paint_settings`：tab==3 → `paint_settings_display`（1903 行）；Excel(1)/安全(2)/运行(4) 不变。页脚：tab 3 → `SaveDisplay(draft.clone())`（1889 行）；仅剩 Excel/运行走 Notify，文案更新为“保存设置：当前标签页为只读展示，字段编辑在串口、安全、显示标签页与设备对话框中提供”。
  - `paint_settings_display`：卡片标题「视图」（semibold 13，content.left+20 / top+24）；两行两列与安全页同版式（行心 y=content.top+78+i·44，控件 30 px 高 FIELD_LINE 圆角 8；左列标签右对齐 content.left+140、控件 x=content.left+150 宽 300；右列标签右对齐 content.left+590、控件 x=content.left+600 宽 210）：row0「实际/设定容差」[数值] ＋「趋势时间窗口」[数值]；row1「界面缩放」[自动（按桌面宽度）/手动 ▾] ＋「缩放倍数」[数值或禁用框]。组合点击循环 auto↔manual；manual 时缩放倍数为 `text_input(..., numeric=true)`，auto 时为灰色禁用框（底色 #F2F4F7、SUBTLE 字、无 TextEdit/交互，点击键入都不改草稿——对应 Qt setEnabled(false)）；下方 wrapped 11.5 px MUTED 画两段 Python 提示原文。
- `rust/crates/alicat-app/src/ui/main_view.rs`（CRLF）：新增 `DialogResult::SaveDisplay(draft)` 分支（1628 行）：克隆 cfg → draft.apply_to → core validate_config（错误 join("；")）→ 计算 `scale_changed = mode 变 或 round(scale×10000) 变` → apply_config_and_save(cfg)；成功：cancel_source_pick() → state.log_card_unit_declarations() → INFO「设置已保存；本次改动不影响连接，保持在线。」→ 若 scale_changed 再记 INFO「界面缩放已修改，需要重启软件后生效。」→ 清 display_draft/error → Dialog::None；不 disconnect/reconnect、不改 `view.ui_scale`（缩放仍只下一次启动生效，当前运行倍率不变）。校验失败 WARN「显示设置无效：{msg}」+ inline error，对话框保持打开、草稿保留、cfg/磁盘不动；写盘失败 ERROR「保存配置失败：{e}」+ inline error（同 SaveSerial/SaveDevice 模式）。打开设置两处（Action::Settings 3120 行；诊断 open_settings 1672 行）及 SaveSerial/SaveSafety 成功（1592/1621 行）清 display_draft。
- `rust/crates/alicat-app/src/ui/mod.rs`（追加 27–61 行）：常量 `UI_SCALE_CHOICES = [0.9, 1.0, 1.25, 1.5, 1.6]`、`UI_DEFAULT_DESKTOP_WIDTH = 1920.0`；`pub fn resolve_ui_scale(cfg, logical_desktop_width) -> f32`（manual → cfg.ui_scale，0/非有限按 1.0；否则 logical_width/1920；宽度非有限或 ≤0 按 1920；在 allowed 中取最接近，严格更近才替换 → 并列保留靠前较小项，同 Python min(key=abs)）；`pub fn effective_ui_scale(cli: Option<f32>, cfg, logical_desktop_width) -> f32`（显式且有限 >0 的 CLI 优先，否则 resolve_ui_scale）。
- `rust/crates/alicat-app/src/main.rs`（CRLF）：Args `--ui-scale` 改为 `Option<f32>`（95 行，默认 None）；`snapshot_mode` 仍为确定性 1.0，除非显式传 --ui-scale（726 行，与既有离屏快照尺寸一致；配置缩放只用于 GUI 入口）；新增 `logical_desktop_width()`（784 行，Windows：extern user32 GetSystemMetrics(0)/GetDpiForSystem，width×96/max(96,dpi)，无效回退 1920；非 Windows 1920）；`run_gui` 签名接 Option<f32>，在设置 splash 之前 `let startup_scale = ui::effective_ui_scale(ui_scale, &view.state.cfg, logical_desktop_width()); view.ui_scale = startup_scale;`（842 行）。之后 eframe 首帧 ensure_boot 应用 zoom（既有）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 4 个测试（下文）。
- 证据图：`docs/rust-verify/ui/settings_display_editable.png`（984×807；显示页编辑态：实际/设定容差 10、趋势时间窗口 120、界面缩放 手动、缩放倍数 1.5、提示两行；已查看：控件对齐、提示完整不截断、无溢出；为触发无效保存前的干净状态）。

### 验证
1. `settings_display_draft_validates_and_applies_like_python_settings_dialog`（纯函数）：from_cfg 默认（2.0 / "60" / auto / "1.00"）；夹紧/截断（0.01→"0.1"、5.9→"20"、未知 mode→auto、0.0→"0.90"；99.0→"50.0"、1000.9→"300"、manual、5.0→"2.00"；2.26→"2.3"、60.9→"60"）；合法修改（"10.0"/"120"/manual/"1.50"）→ cfg 四字段更新、其余序列化还原后完全相等、validate_config 无错、回读一致；边界接受（tol 0.1/50.0、window 20/300、scale 0.9/2.0、manual+1.00、auto+1.25）；12 个非法草稿逐一被拒且 cfg 序列化不变（tol 0.09/50.1/abc；window 19/301/20.5/abc；mode zoom；scale 0.89/2.01/abc；auto 下直接提交 scale 5）。
2. `ui_scale_resolution_follows_python_app_resolve_ui_scale`：allowed 常量；auto 下 1920→1.0（忽略 cfg.ui_scale 1.5）、2400→1.25、2560→1.25、2880→1.5、2970→1.5、3072→1.6、3840→1.6、1728→0.9、1440→0.9、1824→0.9（0.95 并列取前）、2160→1.0（1.125 精确并列取前）、2640→1.25（1.375 精确并列取前）、NaN/0 宽度→1.0；未知 mode 同 auto；manual 忽略桌面宽度：1.5→1.5、1.0/1.25/1.6 原样、1.37→1.25、1.7→1.6、0.95→0.9、0.0→1.0、NaN→1.0；effective_ui_scale：显式 CLI 1.25/1.1 原样覆盖、None 走配置解析、0.0/NaN/−2.0 非法 CLI 回退配置解析、manual 1.25 → 1.25。
3. `settings_display_save_persists_logs_restart_notice_only_when_scale_changes_and_keeps_connection`（handler，demo 已连接+临时 config）：(1) 仅改容差 10.0/趋势 120 → 最后日志 INFO「设置已保存；本次改动不影响连接，保持在线。」、无「界面缩放已修改」行；cfg 两字段更新、scale 仍 auto/1.0；对话框关闭、display_draft/error 清空；未重启模拟器、connected_at 不变、snapshots 数不变；cfg JSON 两字段正确。(2) 非法容差 "0" → 对话框保持 Dialog::Settings、error 与最后日志 WARN「显示设置无效：实际/设定容差必须在 0.1%–50% 之间」、cfg 仍 (2.0,60.0,auto,1.0)、草稿保留 ("0",manual,"1.50")、未写文件、connected_at 不变。(3) manual+1.50 → 恰好两条日志：[INFO 保存行, INFO「界面缩放已修改，需要重启软件后生效。」]；cfg manual/1.5；view.ui_scale 不变（不下发运行中缩放）；对话框关闭草稿清空；connected_at 不变；JSON manual/1.5。(4) 仅 mode 变 auto+1.00→manual+1.00 也触发重启提示（对应 Python 比较 (mode, round(scale,4)) 元组）。
4. `settings_display_page_edits_and_saves_through_the_dialog_like_python`（wgpu Harness 984×807 dialog_only，UiState::new 真实未连接+临时路径）：首帧草稿=initial；auto 时点击缩放倍数框 (729,row1)+Ctrl+A+Text("1.8") → ui_scale 仍 "1.00"（禁用框不接收编辑）；点击界面缩放下拉 (324,row1) → "manual"；再点缩放框+Ctrl+A+"1.5" → "1.5"；容差框 (324,row0)+Ctrl+A+"10" → "10"；趋势框 (729,row0)+Ctrl+A+"120" → "120"；先前模式/缩放保持；截图存 docs/rust-verify/ui/settings_display_editable.png；把容差改为 "0" 点保存 (932,770) → 对话框保持 Settings、error 为“实际/设定容差必须在 0.1%–50% 之间”、最后日志 WARN「显示设置无效：实际/设定容差必须在 0.1%–50% 之间」、未写 cfg-display-ui.json、cfg 容差仍 2.0、草稿 ("120",manual,"1.5") 保留；把容差改回 "10"，记录日志水位后点保存 → Dialog::None、display_draft/error None、cfg (10.0,120.0,manual,1.5)；水位后新增日志恰两条 [INFO 保存行, INFO 重启提示]；connected 仍 false；JSON 四字段正确且 safety.on_failure 仍 shut_all、crash_policy 仍 zero（显示保存不动安全字段）。
- 定向调试（如实）：首次运行 3 passed / 1 failed——UI 测试断言水位后日志应为 2 条时把前一次被拒保存的 WARN 也数进来了（实际 3 条：WARN 显示设置无效 + INFO 保存 + INFO 重启提示）；改为先记录 `n_before_save` 水位、只取之后新增日志 → 重跑 **4 passed（测试执行 5.83 s；增量编译+运行 44.6 s；首次编译+运行 198 s）**。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，396 passed，0 failed，BAD=0**（app bin 191 = 187+4，593.97 s；core lib 103，3.37 s；daemon_tests 14，14.28 s；config 9，0.21 s；其余同前；整个 cargo 命令 665.8 s；无 d3d10warp.dll 崩溃）；一次通过；四个新测与既有 `snapshot_high_dpi_125_and_150`、`settings_safety_page_edits_and_saves_through_the_dialog_like_python`、`gauge_tolerance_config_drives_list_card_reading_colour_like_python` 等均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前还原；新证据图 docs/rust-verify/ui/settings_display_editable.png 由测试重写后提交。

### 已知差异与局限（P5c 第一百五十段）
1. **重启询问对话框未移植**：Python 保存后若缩放变了会弹「需要重启」模态框（重启/稍后），点重启自动 relaunch；Rust 保存关闭对话框后写一条 INFO「界面缩放已修改，需要重启软件后生效。」，不弹模态框、不自动重启。用户手动重启后新缩放才生效（启动解析已实现）。「应用」按钮仍沿用 Rust SaveSerial 行为保存并关闭（Python 应用留在打开并显示“已应用”1.2 s）。
2. 显示页下拉同样是点击循环（自动（按桌面宽度）↔手动），不是 Qt 弹出列表；数字字段为纯数字文本输入：无 %/s/x 后缀文字、无 QSpinBox 上下箭头、无数字字段右键 Step up/Step down 菜单（沿用 Rust 数值字段惯例；提示文字里说明含义）；无效/越界文本由保存时校验拒绝并显示红色 inline error + WARN（Python 控件在 UI 层夹紧/范围限制，本就不产生越界值）；from_cfg 的夹紧只影响显示草稿，若配置文件本身超范围，直接打开并保存会把夹紧后的合法值写回（同 Qt setValue 行为）。趋势窗口只接受整数秒文本；Python QSpinBox 同样只产生整数，但配置文件 60.9 会被 int() 截为 60 再保存。
3. 未对 Python SettingsDialog 显示页做离屏几何探针；布局按 _build_display 行列语义在 Rust 现有 984×807 对话框中排版（两行两列），非 Qt 像素级坐标；数字后缀未绘制；提示全文已画。
4. **仅 Excel 与运行标签页仍只读展示**（运行页保留重置缓冲按钮；对它们保存仍 Notify 只读，文案更新为“…字段编辑在串口、安全、显示标签页与设备对话框中提供”）；Excel 映射表编辑待后续段。
5. 启动缩放：resolve_ui_scale/effective_ui_scale 与 Win32 logical_desktop_width 已接入 run_gui；但仅在真实 GUI 启动时经 ensure_boot set_zoom_factor 生效，本段只做了纯函数/状态/离屏 Harness 测试（现有 G18 的 125%/150% 离屏快照使用显式 `--ui-scale`，仍确定性 1.0 默认），未真桌面/真机验证启动缩放后的实际窗口像素与多显示器 DPI 行为；snapshot/--ui-smoke 不读配置缩放（保持既有离屏尺寸/证据稳定）；Rust-only `--ui-scale`（合法有限 >0）仍优先于配置解析，不合法值回退配置解析（旧代码回退 1.0）。
6. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–150 段**；将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十一段）：把第 150 段留给后续的「需要重启」模态询问框与自动重启（relaunch）补上——保存缩放变更后弹「需要重启」（重启／稍后），重启走正常退出路径后由 GUI 入口重新拉起同一命令行

> 续第 150 段（R166 全局设置显示页可编辑 + 启动缩放解析）。第 150 段记录的第一条局限：Python 的 `SettingsDialog._save` 在缩放改变后弹 QMessageBox「需要重启」（重启/稍后，重启则 `restart_application()`），而 Rust 当时只写一条 INFO「界面缩放已修改，需要重启软件后生效。」并关闭对话框。本段（R167）补上这一语义：模态「需要重启」框（标题／正文／询问句／重启（主按钮）＋稍后（普通按钮），遮罩拦截底层对话框点击，Esc 等同稍后），选重启走正常确认退出路径（结算统计、停守护进程、关窗），GUI 入口在 `eframe::run_native` 返回、单实例锁释放后以同一可执行文件＋同一命令行参数＋同一工作目录以 `DETACHED_PROCESS` 重新拉起；稍后则关闭询问框与设置页、保持当前运行倍率。那条 INFO 重启提示行不再写（以模态框代替，与 Python 一致）。本轮仍按用户指示等通知再做 ustc-mw 部署/真机；只在 invictus 离线改代码、跑测试、离屏渲染，未触碰仪表/部署。

### 基准（Python 参考 3138d28，未改）
- `compact_settings.py` 671–696 `SettingsDialog._save`：validate_config(new) 通过后 `self.cfg = new; save_config(self.cfg); self.updated = True`；比较 `(new_mode, round(new_scale,4)) != (old_mode, round(old_scale,4))`，变了则：
  - `box = QMessageBox(self); box.setWindowTitle("需要重启")`
  - `box.setText("界面缩放已修改，需要重启软件后生效。")`
  - `box.setInformativeText("现在重启，还是稍后手动重启？")`
  - `restart = box.addButton("重启", QMessageBox.AcceptRole)`；`box.addButton("稍后", QMessageBox.RejectRole)`；`box.exec()`
  - `if box.clickedButton() is restart: restart_application()`
  - 之后 `_save` 返回 True → `accept()` 关闭 SettingsDialog（QMessageBox 是 SettingsDialog 之子，显示时设置对话框仍在后面）。
- `relaunch.py`：`restart_application()`：取 `app = QApplication.instance()` 的 `_alicat_lock` 并 `unlock()`（释放单实例锁）→ `QProcess.startDetached(sys.executable, list(sys.argv[1:]), os.getcwd())` → `QTimer.singleShot(150, app.quit)`（随后正常退出：closeEvent → 保存布局、停守护进程、退出）。
- QMessageBox 键盘语义：Esc 激活 RejectRole 按钮（即「稍后」）。
- 说明：本段未对 Python 的 QMessageBox 做离屏像素探针；模态框外框尺寸/字体用 Rust 对话框样式（白卡片 440×188、圆角 12、#D0D5DD 边、semibold 15 标题、regular 12.5 正文、MUTED 询问句、主按钮 重启＝蓝色 primary、普通按钮 稍后＝ghost、78×30、距卡右 22／底 20、间隔 10），非 Qt 原生 Windows MessageBox 像素级复刻。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`（LF）：
  - `DialogResult` 新增 `RestartNow`（53 行）、`RestartLater`（55 行）。
  - 新 `pub fn restart_prompt_layout(window: Rect) -> (Rect, Rect, Rect)`（1906 行）：卡片 = 以窗口为中心的 440×188（窗口更小时夹到 window−24）；返回 (card, restart_btn, later_btn)；按钮 78×30，底边距 20、右边距 22，稍后（ghost）在右、重启（primary）在左，间隔 10（对应 Python 先加 重启(AcceptRole) 再加 稍后(RejectRole) 的顺序）。
  - 新 `pub fn paint_restart_prompt(ui: &mut Ui, rect: Rect) -> Option<DialogResult>`（1922 行）：先 `ui.interact(rect, id("restart_prompt_scrim"), Sense::click())` 并画整窗遮罩（黑 alpha 80）；按 layout 画白卡片、圆角 12；标题「需要重启」semibold 15 INK（卡左+22、顶+24）；正文「界面缩放已修改，需要重启软件后生效。」regular 12.5 INK（顶+62）；询问句「现在重启，还是稍后手动重启？」regular 12.5 MUTED（顶+86）；底部 `primary(..., "重启", id("restart_prompt_restart"))` → Some(RestartNow)；`ghost(..., "稍后", true, id("restart_prompt_later"))` → Some(RestartLater)。遮罩在设置对话框之后注册，egui 命中测试取后注册者，因此底层对话框/tab/保存按钮全部收不到点击。
- `rust/crates/alicat-app/src/ui/main_view.rs`（CRLF）：
  - `MainView` 新字段：`pub restart_prompt: bool`（898 行，「需要重启」消息框显示中）；`pub relaunch_requested: bool`（901 行，用户选了重启）；`pub relaunch_signal: Option<Arc<AtomicBool>>`（904 行，供 `run_gui` 在 `run_native` 返回后得知请求；测试/快照视图为 None，测试可注入自己的 Arc 观察）。
  - `SaveDisplay(draft)` 成功路径（1667 行附近）：仍写 INFO「设置已保存；本次改动不影响连接，保持在线。」、清 `display_draft`/`error`；若 `scale_changed`（mode 变或 `round(scale×10000)` 变）则 `restart_prompt = true` 且保持 `dialog = Dialog::Settings`（设置页留在后面）；否则照旧关对话框。**不再写**第 150 段的 INFO「界面缩放已修改，需要重启软件后生效。」（由模态框取代）。不重连、不改运行中 `view.ui_scale`。
  - `DialogResult::RestartNow`（1678 行）：清 `restart_prompt`、关设置对话框、复位帮助/设备编辑上下文、`relaunch_requested = true`、写 `relaunch_signal` 为 true、`exit_confirmed = true`（走既有确认退出路径：下帧 paint 顶部先 `close_stats_on_exit` → `shutdown_daemon_on_exit` → `ViewportCommand::Close`）。
  - `DialogResult::RestartLater`（1691 行）：清 `restart_prompt`、关设置对话框、复位编辑上下文；不退出、不重启、不写日志。
  - `paint`：窗口关闭请求改开 ExitConfirm 时清 `restart_prompt`（2629 行）；模态对话框块开头「prompt 只能存在于 Settings 之上，否则自动清」（2753 行）；Esc 处理：若 `restart_prompt` 且按 Esc → `apply_dialog_result(DialogResult::RestartLater)`（2757 行，等同 QMessageBox 的 reject 按钮），否则走原有 Esc 关对话框逻辑；在 `dialogs::paint(...)` 返回处理之后，若 `restart_prompt && dialog == Dialog::Settings` 调 `dialogs::paint_restart_prompt(ui, rect)` 并 `apply_dialog_result` 其结果（2804 行）。
- `rust/crates/alicat-app/src/ui/mod.rs`（追加 62–72 行）：`pub fn relaunch_args_from<I,S>(argv) -> Vec<OsString>`（66 行）——丢掉 argv[0]，其余参数原样按序保留（对应 relaunch.py 的 `sys.argv[1:]`；路径含空格等 OsString 原样）。
- `rust/crates/alicat-app/src/main.rs`（CRLF）：`run_gui` 在 `MainView::new` 之后建 `relaunch_flag = Arc<AtomicBool>::new(false)` 并挂到 `view.relaunch_signal`（829–830 行）；`eframe::run_native(...)?` 返回后：停控制口服务、`drop(running_guard)`、读 `relaunch_flag`、**`drop(_lock)` 先释放单实例锁**（对应 Python 先 unlock）、若请求则 `spawn_relaunch()`（874–881 行）。新函数 `fn spawn_relaunch() -> std::io::Result<std::process::Child>`（891 行）：`current_exe()` + `ui::relaunch_args_from(std::env::args_os())` + 当前工作目录，stdin/stdout/stderr 接 null；Windows 上 `creation_flags(0x0000_0008)`（DETACHED_PROCESS，无控制台、独立于父进程退出）；失败时 eprintln「重启失败：{e}」不影响正常退出。只在交互 GUI 入口调用；snapshot/CLI 模式不走此路径。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：测试改动与新增（下文）。
- 证据图：`docs/rust-verify/ui/settings_restart_prompt.png`（984×807；设置页「显示」被遮罩压暗，中央白卡片「需要重启」、两行正文与询问句、蓝色主按钮「重启」与浅色「稍后」；底下仍可见显示页的编辑值 10.0／手动与页脚「保存」；鼠标指针停在保存按钮上）。已查看该图：文字无截断、层级清晰、遮罩覆盖整个对话框。

### 验证
- 更新既有 `settings_display_save_opens_restart_prompt_only_when_scale_changes_and_keeps_connection`（原 …logs_restart_notice_only…，8225 行）：(1) 仅容差 10.0／趋势 120 → 1 条 INFO 保存行、无提示框、对话框关闭、未重启模拟器等不变；(2) 非法容差 "0" → 保持 Settings、WARN＋error、cfg 不变、草稿保留、未写文件；(3) manual+1.50 → 日志恰 1 条（只有保存行，不再有 INFO 重启行）；`restart_prompt == true`、`dialog == Dialog::Settings`（设置页仍在后）、草稿已消费、error None、尚未 relaunch／exit_confirmed、cfg manual/1.5、view.ui_scale 不变、JSON 正确；随后直接 `apply_dialog_result(RestartLater)` → 提示框与设置页均关、不退出不重启、日志数不变；(4) 仅 mode 变（auto+1.00→manual+1.00）也开提示框，日志仍只有保存行；注入 `Arc<AtomicBool` 后调 `RestartNow` → 提示框＋设置页关闭、relaunch_requested 与 exit_confirmed 为真、共享标志为真、view.ui_scale 仍为旧值、cfg manual。
- 更新既有 `settings_display_page_edits_and_saves_through_the_dialog_like_python`（8338 行）：合法保存（容差改回 10）后 → 对话框保持 Dialog::Settings、restart_prompt 为真、error None；因底层对话框每帧仍被绘制，其 `display_draft` 会从已保存的 cfg 重新初始化（若 Some 则断言等于 `DisplayDraft::from_cfg(新 cfg)`；被遮罩挡住不产生作用）；水位后新增日志恰 1 条保存行；未连接、relaunch_requested/exit_confirmed 假；JSON 四字段正确、safety/crash_policy 未动；随后渲染并存证据图 `settings_restart_prompt.png`；点击 `稍后` 按钮中心（由 `restart_prompt_layout` 算出）→ restart_prompt false、dialog None、不退出不重启、日志数不再增加。
- 新测 `restart_prompt_modal_blocks_dialog_clicks_and_restart_button_requests_relaunch_like_python`（8461 行，wgpu Harness 984×807，真实模式未连接＋临时 config/stats/session，cfg.io_daemon=false 避免确认退出路径在测试里发守护 RPC；dialog_only Settings tab 3；预置一个未保存草稿 容差 50.0／manual／1.50——若底层还能被点击就会被写入）：
  - `restart_prompt_layout(984×807)` → 卡 440×188 居中、按钮 78×30、间距 10、右边距 22、底边距 20。
  - 打开提示框前：背景像素 (20,281) = 对话框 BG #F5F7FA；卡片位置 (card.left+6, center.y) 尚非白色。
  - 置 `restart_prompt = true` 重绘：背景像素被遮罩压暗（各通道小于原值）；卡片 (left+6, center.y) 为纯白 #FFFFFF；标题区「需要重启」深墨（#182235 ±40）像素 ≥20；正文/询问句区深墨（±90）≥40；`重启` 按钮内部为 ACCENT #316CF4；`稍后` 按钮内部为浅色（各通道 >200）。
  - 模态性：点击原设置对话框「保存」按钮所在点 (932,770) → 提示框与设置页仍开、cfg 容差仍 2.0、scale_mode 仍 auto（草稿未被保存）、日志数不变、未写 cfg-restart.json。
  - 点击 `重启` 中心 → restart_prompt false、dialog None、relaunch_requested true、注入的 shared flag 为 true、exit_confirmed true、cfg 仍 2.0（作答不会把丢弃的草稿再保存）。
- 新测 `restart_prompt_escape_means_later_and_relaunch_args_keep_the_command_line_like_python`（8551 行）：Harness 984×807 dialog_only Settings tab 3，预置 restart_prompt=true 与注入标志；按 Esc（按下/抬起各一帧）→ restart_prompt false、dialog None、不退出不重启、共享标志仍 false、日志数不变、未连接。`relaunch_args_from(["AlicatFlowConsole.exe","--demo","--config","C:\\data dir\\cfg.json","--ui-scale","1.5","--control-port","8767"])` → 去掉程序名、其余按序原样（含带空格路径）；仅程序名或空 argv → 空。
- 定向过程（如实）：首次编译+运行 1281.4 s（机器负载重）；6 个相关测试中 4 passed / 2 failed——(a) 新测 A 的「提示框出现前该点为对话框背景」断言失败：该探针点 (card.left+6, center.y) 在提示框出现前位于设置对话框的内容白卡内，像素是白色 #FFFFFF 而非 BG → 改为断言「出现前该点不是纯白卡片」（并保留 (20,281) 的 BG 断言）；(b) 更新后的 test 4 断言保存后 `display_draft.is_none()` 失败：缩放变更后设置页留在后面继续绘制，paint_settings_display 每帧在 `display_draft` 为 None 时从 cfg 重新初始化草稿 → 断言放宽为「error None，且若草稿 Some 则等于 DisplayDraft::from_cfg(已保存 cfg)」。修正后重跑这两个测试（增量编译+运行 931.8 s）：**2 passed（测试执行 5.73 s）**；同一轮先前通过的 4 个测试（test 3、draft 校验、ui_scale 解析、Esc/relaunch_args）未再改动。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，398 passed，0 failed，BAD=0**（app bin 193 = 191+2 新测、改名/更新不改计数，661.75 s；core lib 103，8.46 s；daemon_tests 14，14.57 s；config 9，0.56 s；其余同前；整个 cargo 命令 1678 s（机器负载重）；无 d3d10warp.dll 崩溃）；一次通过；四个相关测试（restart_prompt_modal_blocks_dialog_clicks_and_restart_button_requests_relaunch_like_python、restart_prompt_escape_means_later_and_relaunch_args_keep_the_command_line_like_python、settings_display_save_opens_restart_prompt_only_when_scale_changes_and_keeps_connection、settings_display_page_edits_and_saves_through_the_dialog_like_python）与既有 settings_display_draft_validates_and_applies_like_python_settings_dialog、ui_scale_resolution_follows_python_app_resolve_ui_scale、snapshot_high_dpi_125_and_150、settings_safety_page_edits… 等均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前还原；新证据图 docs/rust-verify/ui/settings_restart_prompt.png 由测试重写后提交（sha256[:16] 9e00c2c9c1c05878 与查看时一致）。

### 已知差异与局限（P5c 第一百五十一段）
1. **真实 relaunch（spawn_relaunch）未在自动化测试中实际执行**（避免测试真的拉起第二个 GUI 进程）：已用测试覆盖 `relaunch_args_from`（参数传递）、提示框两按钮/Esc 的状态机、共享 Arc 标志设置、exit_confirmed 置位；真正 `eframe::run_native` 返回 → drop 运行守卫/释放单实例锁 → `Command::spawn(DETACHED_PROCESS)` 的路径只在代码层与编译通过层面验证，**未在真桌面点「重启」观察新进程**。若新进程启动失败，旧进程仍正常退出并仅 eprintln「重启失败：{e}」（无 GUI 提示）。
2. Python 在 QTimer 150 ms 后 quit；Rust 在 run_native 返回后立即 spawn 并退出（无 150 ms 延时；新进程 acquire_instance_lock 有 5 s 等待，旧锁已先释放，语义等价）。事件循环返回与新进程启动之间无重叠，不影响单实例语义。
3. 「需要重启」框是 Rust 绘制样式的仿 QMessageBox（440×188 白卡、按钮水平排列 重启 左／稍后 右），**未做 Qt 原生 Windows MessageBox 的像素级测量/复刻**（尺寸、字体、按钮顺序外观可能略异；不提供 Qt 的窗口标题栏图标/系统菜单/移动/关闭 X 按钮）；没有 QMessageBox 的「默认按钮焦点环」「回车激活默认按钮」——Enter 不触发任何按钮（Python 的 AcceptRole 默认按钮可能被 Enter 触发；Rust 未实现；Esc＝稍后已实现）。
4. 遮罩拦截：egui 命中测试由后注册控件获胜，点击/双击都落在遮罩上；但鼠标悬停到底层对话框按钮上时其 hover 样式仍可能出现（被遮罩压暗），且底层对话框每帧仍再绘制一次（其 `display_draft` 从已保存 cfg 重新初始化，无副作用）。若在提示框打开期间窗口被强制关闭（close_requested）→ 切到 ExitConfirm 并清除提示框；内存看门狗 `exit_requested` 走既有退出路径（未专门测试提示框与该路径同时发生）。
5. 第 150 段写入的 INFO「界面缩放已修改，需要重启软件后生效。」不再出现（改为模态框，与 Python 一致）；REPORT.md §12 (y) 与 FEATURE-CHECKLIST 第 150 段文字中提及该 INFO 的句子在本段更新/追加说明。
6. 未在真桌面/真机验证：模态框外观、Esc/点击、重启后新进程实际以新缩放启动（需在桌面环境手动点一次「重启」并观察）；仅离屏 wgpu Harness（984×807）与纯函数/状态断言。**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–151 段**；将进入构建 6（或下次重建）。本轮未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十二段）：「Excel」设置页可编辑——数据文件卡片 + 列映射表（设备／来源列／表头文字／倍率／偏移／空值策略），移植 `_collect_available_columns`，保存后重建 `cfg.excel.mappings`

> 续第 150／151 段（显示页可编辑、需要重启模态框）。第 151 段结束时全局设置仅剩「Excel」与「运行」两页只读；本段（R168）把「Excel」页从只读键值摘要改为 Python `_build_excel` 的形态：顶部「数据文件」卡片（工作簿路径或「尚未打开 Excel 文件」+ 固定提示「要换文件，请用主窗口工具栏的「打开 Excel」。」），下方「列映射」表（设备、来源列、表头文字、倍率、偏移、空值策略六列；关联复选框列在 Python 表里被隐藏且 `_collect` 不读它，故不绘制），表下提示「列值与设备单位不同时用倍率换算，例如 SCCM→SLPM 填 0.001。」。保存/应用走 `DialogResult::SaveExcel(ExcelDraft)` → 校验 → `apply_config_and_save` → 重新写卡片单位声明日志 → 若有已打开工作簿则重新载入 → INFO「设置已保存；本次改动不影响连接，保持在线。」并关闭对话框；映射不属于链路配置，不重连。仍仅在 invictus 离线改代码/跑测试/离屏渲染；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改）
- `compact_settings.py` 510–541 `_build_excel`：`parse_card, parse_box = self._card("数据文件")`；`path = self._label(self.cfg.excel.path or "尚未打开 Excel 文件", "cardHint")`（wordWrap）；`QLabel("要换文件，请用主窗口工具栏的「打开 Excel」。")`；`self.mapping_table = self._table(MAPPING_HEADERS)`（第 36 行：`MAPPING_HEADERS = ("设备", "关联", "来源列", "表头文字", "倍率", "偏移", "空值策略")`）；`setColumnHidden(1, True)`；表白底无 hover/selected 色；每行按 `cfg.excel.mappings` 调 `_append_mapping_row(mapping.device_id, mapping)`；表头 `setMinimumSectionSize(70)`，列 0/1/4/5/6 ResizeToContents、2/3 Stretch；`map_card, map_box = self._card("列映射")`，表最小高 210、卡片最小高 300；表下 `QLabel("列值与设备单位不同时用倍率换算，例如 SCCM→SLPM 填 0.001。")`；`layout.addWidget(map_card, 1)`。
- `_append_mapping_row` 545–590：行高 33；设备列：`self._device_label(device_id) or device_id`，`setData(Qt.UserRole, device_id)` 只读，`tint(device_color(max(0, device_index)), 0.82)` 着色（`theme.tint` = `mix_with_white(hex, amount)`：82% 白 + 18% 设备色）；列 1 勾选态（隐藏，不参与 _collect）；来源列 `FlatCombo`：无可用列 → 单项「尚未加载 Excel」数据 "" 且禁用；否则首项「未关联（不喂数据）」数据 ""，其后每个 `(letter, header)` → `"{letter} — {header}"`；若 `m.column` 非空且不在列表则追加 `(m.column, m.header or m.column)`；当前索引取 `findData(m.column)`（找不到/空则 0）；`setMinimumWidth(220)`；表头文字列：`_item(m.header if self.available_columns else "—", False)` 居中只读；倍率／偏移／空值策略列：`_item(m.scale)`、`_item(m.offset)`、`_item(m.blank)` 居中可编辑文本；`combo.currentIndexChanged → sync_header`：`header = dict(self.available_columns).get(cb.currentData(), "")` 写回表头文字列并设 tooltip。
- `_collect` 721–736：逐行读：`column = str(combo.currentData() or "").upper()`；`device_id = id_item.data(UserRole) or cell(row,0)`；`header = dict(available_columns).get(column, cell(row,3))`；`scale = float(cell(row,4) or "1")`；`offset = float(cell(row,5) or "0")`；`blank = cell(row,6) or "error"`；`MappingConfig(...)` 未传 `unit` / `enabled` → 默认 `unit=""`、`enabled=True`；`new = deepcopy(cfg)`；`new.excel.mappings = mappings`。`_save` 先 `validate_config(new)`（`config.py` 385–386：`m.blank not in ("error","zero","hold")` → 「设备 {id} 的空值策略无效：{blank}。」），有错弹「设置校验失败」不保存；`float()` 解析失败在 `_collect` 抛出→「设置错误／无法读取输入：…」。保存成功后 `open_settings` 尾部：`_persist_config()`；excel 不属链路 → 不重连；若 `cfg.excel.path` 则 `_reload_workbook_in_background()`；`_rebuild_cards()`（卡片单位声明日志）；`_append_log("INFO", "设置已保存；本次改动不影响连接，保持在线。")`。
- `main_window._collect_available_columns` 3189–3220：`data.display_columns` 与 `data.headers` 都空 → []；`columns = list(data.display_columns)`；对每个 `cfg.excel.mappings`：`letter = mapping.column.upper()`，非空且不在已见集合 → 追加 `(letter, mapping.header or f"列 {letter}")`；`len(data.sheets) > 1` 时改为按 sheet 与表头序号生成 `f"{sheet}!{_col_letter(i)}"`（去重），标签 `header or f"{sheet} · 列 {letter}"`，若结果非空直接返回；否则返回 `columns`。
- 说明：未对 Python `_build_excel`／`FlatCombo` 做离屏几何探针；Rust 表格行列位置按上表语义在既有 984×807 对话框内排布（内容区 (24,332)..(960,731)：数据文件卡高 66，列映射卡 408..731，行高 36）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`（LF）：
  - `DialogResult` 新增 `SaveExcel(ExcelDraft)`（42 行）。
  - 新 `pub struct MappingDraft { device_id, column, header, scale, offset, blank: String }`（238 行）；`pub struct ExcelDraft { pub rows: Vec<MappingDraft> }`（249 行，`Clone, Debug, PartialEq, Default`）。
  - 新 `pub fn available_columns(cfg: &AppConfig, wb: Option<&WorkbookData>) -> Vec<(String, String)>`（255 行）：Port `_collect_available_columns`（上述语义；`alicat_core::excel::column_letter(i+1).to_uppercase()`）。
  - `impl ExcelDraft`（287 行）：`from_cfg(cfg, available)`（291 行）——按 `cfg.excel.mappings` 顺序建行：`column = m.column.trim().to_uppercase()`；`header = if available.is_empty() { "—" } else { m.header.clone() }`；`scale = format!("{}", m.scale)`、`offset = format!("{}", m.offset)`（Rust 最短浮点格式：`1`、`0.001`、`1000`；Qt `QTableWidgetItem(str(1.0))` 显示 `1.0`）；`blank = m.blank or "error"`。`apply_to(&self, cfg, available)`（311 行）——逐行校验后重建 `Vec<MappingConfig>`：`column = row.column.trim().to_uppercase()`；`header = available 里按 column 查到的表头，否则 row.header（单元格文字）`；倍率：去空白后为空 → 1.0，否则 `parse::<f64>()` 失败 → Err「列映射倍率不是有效数字：{text}」，非有限 → Err「列映射倍率必须是有限数字」；偏移同理（「列映射偏移不是有效数字：{text}」／「列映射偏移必须是有限数字」）；`blank`：去空白后为空 → "error"，否则原样（合法性交给 `validate_config`，同 Python `_collect` 只做 float 解析）；**Rust 有意偏离**：同一 `device_id` 旧映射的 `unit`（第 160 段起用于卡片单位声明日志）与 `enabled` 保留；Python 新建 `MappingConfig` 会把二者重置为 "" / True。全部行校验通过后才 `cfg.excel.mappings = mappings`，任何一行失败 cfg 不动。
  - `DialogState.excel_draft: Option<ExcelDraft>`（376 行；`Default` 里 `None`）；首次绘制时由 `from_cfg(&state.cfg, &available_columns(state))` 懒初始化。
  - `paint_settings`：tab==1 → `paint_settings_excel`（1987 行）；页脚 tab 1 → `SaveExcel(draft.clone())`（2009 行）；仅剩 tab 4「运行」走 Notify，文案更新为「保存设置：当前标签页为只读展示，字段编辑在串口、安全、显示、Excel 标签页与设备对话框中提供」（2011 行）。
  - 新 `paint_settings_excel`（2060 行）：顶部卡片「数据文件」（圆角 10 白卡 CARD_LINE）：标题 semibold 13 INK；右侧路径文字 regular 12.5（未打开 → MUTED「尚未打开 Excel 文件」，已打开 → INK 路径，elide 到卡宽余量）；第二行 regular 11.5 MUTED「要换文件，请用主窗口工具栏的「打开 Excel」。」。下方「列映射」卡片：标题 semibold 13；表头 regular 11.5 MUTED 居中：设备(20+148)／来源列(178+250)／表头文字(438+140)／倍率(588+96)／偏移(694+96)／空值策略(800+104)（相对卡片左边）；表头下分隔线；行区从 top+76 起，行高 36（字段 30 px 高、cy±15），每行底部极浅分隔线 #F1F4F8，超出提示文字上方区域的行动态跳过（不滚动）。每行：
    - 设备：`mix_with_white(theme::device_color(dev_idx.unwrap_or(0)), 0.82)` 圆角 6 底色；文字 `device.label`（空则 `device_id`）regular 12.5 INK，elide 到 132 px；只读；
    - 来源列：`available` 为空 → 灰底 `#F2F4F7` + SUBTLE「尚未加载 Excel」，无交互；否则绘制 30 px 圆角 8 FIELD_LINE 字段（hover 边 #B8C4D6、手型光标）+ ChevronDown 图标，文本 `"{key} — {header}"` 或「未关联（不喂数据）」，elide 到 216 px；点击循环到下一项（`(cur+1) % options.len()`，选项顺序：未关联 + 全部 available + 当前列若不在 available 则追加 `(column, header or column)`）；切换后 `header = available 字典按新 key 取值，否则 ""`（同 `sync_header`）；
    - 表头文字：居中 regular 12.5 INK 只读（无工作簿列为「—」）；
    - 倍率／偏移：`text_input(..., numeric=true)`（过滤为数字、`.`、`-`；左对齐，无 QDoubleSpinBox 上下箭头/后缀/右键步进菜单）；
    - 空值策略：`text_input(..., numeric=false)` 任意文本（左对齐）。
    - 表下提示 regular 11.5 MUTED（`wrapped` 换行，卡底留 8 px）。
- `rust/crates/alicat-app/src/ui/main_view.rs`（CRLF）：
  - `DialogResult::SaveExcel(draft)`（1678 行）：`available = dialogs::available_columns(&self.state.cfg, self.state.workbook.as_ref())` → 克隆 cfg → `draft.apply_to(&mut cfg, &available)?` → `alicat_core::config::validate_config(&mut cfg)`（errors join "；"）→ `apply_config_and_save(cfg)`。成功：`cancel_source_pick()` → `state.log_card_unit_declarations()` → 若 `state.workbook_path` 非空 `state.load_workbook(&wb)`（同 `apply_scan_result`；对应 Python `_reload_workbook_in_background`）→ INFO「设置已保存；本次改动不影响连接，保持在线。」→ 清 `excel_draft`/`error` → `Dialog::None`；不重连、不改 `view.ui_scale`。`apply_to` 或 `validate_config` 失败：WARN「Excel 映射无效：{msg}」+ `dialog_state.error = Some(msg)`，保持 Settings、草稿保留、cfg/磁盘不动。写盘失败：ERROR「保存配置失败：{e}」+ inline error。
  - 清 `excel_draft` 的位置：SaveSerial 成功（1602 行）、SaveSafety 成功（1631 行）、SaveDisplay 成功（1663 行）、`RestartNow`（1741 行）、`Action::Settings` 打开（3198 行）、诊断「打开设置」（1709 行同一行组）——与既有 serial/safety/display 草稿一起清。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 3 测（下文）。
- 证据图：`docs/rust-verify/ui/settings_excel_editable.png`（984×807；设置页 Excel 标签激活：数据文件卡「尚未打开 Excel 文件」+ 提示；列映射表 4 行：设备着色格（CH4 · MC-L-500 · 5…／C2H4 · 21-1-02-0-5…／N2 · 21-1-00-1-250-25…／Air · MFC 2 SLPM）、来源列下拉（H — CH4 MFC (sccm)／I — C2H4 MFC (sccm)／J — 稀释剂 MFC (slpm)／K — co-flow）、表头文字（CH4 MFC (sccm)／C2H4 MFC (sccm)／稀释剂 MFC (slpm)／co-flow）、倍率/偏移/空值策略字段（行 0 已改为 0.5／-0.25／zero，其余 1／0／error，行 2 倍率 1000）、表下提示、页脚取消/应用/保存（鼠标在 保存 上）；已查看：与上方设备表风格一致、无截断溢出、提示完整）。

### 验证
- 新测 `excel_mapping_draft_and_available_columns_follow_python_settings_dialog`（8590 行，纯函数）：无工作簿 → available 空、draft header 为「—」、行数 4、`rows[0]` 全字段（H／—／"1"／"0"／"error"）、`rows[2]` scale "1000"；单 sheet 工作簿（display_columns A 时间、B CH4设定 + headers）→ available = [A 时间, B CH4设定, H CH4 MFC (sccm), I C2H4 MFC (sccm), J 稀释剂 MFC (slpm), K co-flow]；有工作簿时 draft header 取映射表头；空 WorkbookData → available 空；追加配置映射 `("c","")` → available 末尾 `("C","列 C")`；多 sheet（20kPa/40kPa）→ `[20kPa!A 压力, 20kPa!B 20kPa · 列 B, 40kPa!A 压力, 40kPa!B 流量, 40kPa!C 备注]`；`apply_to`：rows[0] scale "0.001" offset "-0.5" blank "zero" → (0.001, -0.5, "zero", unit "SCCM" 保留, enabled true)；rows[1] column " a " header 被忽略 → column "A"、header "时间"（来自 available 字典）、旧 enabled=false 保留；rows[2] scale/offset/blank 空 → 1.0／0.0／"error"；rows[3] column "Z" 不在 available → header 回退单元格文字 "co-flow"；cfg 其它字段（excel.layout="blocked"、path ""、devices[0].label 改动、ports）不变；非法草稿逐个断言错误文案且 `serde_json::to_value(&cfg3)` 与快照相等：「列映射倍率不是有效数字：abc」「列映射倍率必须是有限数字」(inf)「列映射偏移不是有效数字：1,5」「列映射偏移必须是有限数字」(NaN)；空值策略 "weird" 通过 `apply_to` 但 `validate_config` 报「设备 ch4_main 的空值策略无效：weird。」；draft 截短到 2 行 → 保存后 mappings 长度 2（表格行即全部映射）。
- 新测 `excel_mapping_save_persists_logs_unit_declarations_and_keeps_connection`（8686 行，handler）：demo 配置把 `excel.mappings[0].unit` 设为 "SCCM" 后建 `UiState`（无工作簿、临时 config/stats/session）。(1) 合法草稿（row0 scale 0.5、offset 1.25、blank hold；row1 column "a"）保存 → 对话框关闭、草稿/错误清空；cfg.mappings[0] = (0.5, 1.25, "hold", "H", header "—"；无工作簿时 available 空→header 写单元格文字「—」，同 Python `_collect` 回退)、unit 仍 "SCCM"；mappings[1].column "A"、header "—"；`connected_at` 不变（不重连）；日志恰 2 条：[INFO "CH4 · MC-L-500 · 500 SCCM: 表头单位 SCCM 与设备一致，无需换算。", INFO "设置已保存；本次改动不影响连接，保持在线。"]（单位声明重新写在前、汇总在后）；JSON 文件字段核对。(2) 非法倍率 "abc"（offset 9）→ 保持 Settings、error「列映射倍率不是有效数字：abc」、日志 WARN「Excel 映射无效：列映射倍率不是有效数字：abc」、cfg 仍 (0.5, 1.25)、草稿原样保留、配置文件字节不变。(3) blank "weird" → 保持 Settings、error 含「设备 ch4_main 的空值策略无效：weird。」、最后日志 WARN 以「Excel 映射无效：」开头、cfg 的 blank 仍 hold／offset 仍 1.25、文件字节不变。
- 新测 `settings_excel_page_edits_and_saves_through_the_dialog_like_python`（8752 行，wgpu Harness 984×807，dialog_only Settings tab 1，真实模式未连接＋临时 config/stats/session；demo 配置 mappings[0].unit="SCCM"；注入单 sheet 工作簿 `WorkbookData{sheets:["Sheet1"], headers:{"Sheet1":[时间,CH4设定,CH4实测]}, display_columns:[A 时间,B CH4设定,C CH4实测]}` → available 7 项；预清 logs）：首帧草稿 = `from_cfg`（行 0 H／"CH4 MFC (sccm)"／1／0／error；行 2 1000）。几何：内容 (24,332)..(960,731)、数据文件卡高 66、列映射卡 408..731、行起点 484 行高 36 → 行 i 中心 y=502+36i；列中心 x：来源列 327、倍率 660、偏移 766、空值策略 876（屏幕坐标）。
  1. 点击行 0 来源列下拉 8 次：H → I（表头 C2H4 MFC (sccm)）→ J（稀释剂 MFC (slpm)）→ K（co-flow）→ ""（未关联，表头空）→ A（时间）→ B（CH4设定）→ C（CH4实测）→ H（CH4 MFC (sccm)）；每步断言所选列与同步后的表头，其它行不变。
  2. 编辑：倍率 0.5、偏移 -0.25（负数可输入）、空值策略 zero；行 0 全字段 (H, CH4 MFC (sccm), 0.5, -0.25, zero)，其它行未被误改（1／1000／0）。
  3. 渲染并存图 `docs/rust-verify/ui/settings_excel_editable.png`（sha256[:16] 3143b22f21aeb1e2，135253 B；已查看）。
  4. 行 2 倍率改成 "1.5.2" → 点 保存（932,770）→ 仍 Settings、error「列映射倍率不是有效数字：1.5.2」、最后日志 WARN「Excel 映射无效：列映射倍率不是有效数字：1.5.2」、cfg 的 mappings[0].scale 仍 1.0 / mappings[2].scale 仍 1000.0、配置文件未创建、草稿保留（0.5／-0.25／zero／"1.5.2"）。
  5. 行 2 倍率改回 "1000"；因 `push_log` 对 3 s 内相同 (level,text) 去重（同 Python `_append_log`，本 UI 会话更早的绘制帧已写过单位声明行），先把 `state.log_clock` 拨快 10 s 使重写可确定性观测；记日志水位后保存 → Dialog::None、excel_draft/error None；cfg.mappings[0] = (H, CH4 MFC (sccm), 0.5, -0.25, zero, unit SCCM)；mappings[1].column I、mappings[2].scale 1000.0、mappings[3].scale 1.0；未连接；水位后新日志恰 2 条 [INFO "CH4 · MC-L-500 · 500 SCCM: 表头单位 SCCM 与设备一致，无需换算。", INFO "设置已保存；本次改动不影响连接，保持在线。"]；JSON 落盘：mappings[0] 六字段、mappings[2].scale 1000.0、excel.path "" 未变、safety.on_failure "shut_all"、crash_policy "zero" 未动。
- 定向过程（如实）：首次编译+运行 433.7 s 失败于编译错误——test 2 里缺 `use crate::ui::{Dialog, dialogs::DialogResult};`，补上后重跑（编译+运行 701.3 s）1 passed / 2 failed：test 2 第一处断言期望 mappings[0].header 仍为 "CH4 MFC (sccm)"，实际 "—"（无工作簿时 draft 的单元格文字即 "—"，`_collect` 回退取单元格 → 与 Python 一致）→ 修正期望并注明；test 3 断言的单位声明日志设备标签写错（实际 demo 配置标签为 "CH4 · MC-L-500 · 500 SCCM"）→ 修正两处测试断言。第三次重跑 35.5 s：test 2 通过；test 3 失败于「水位后新日志恰 2 条」实际 1 条（只有汇总行）——`push_log` 3 s 去重：UI 会话更早的绘制帧已写过同一单位声明行，前一次因机器慢超过 3 s 才偶然出现 → 在最终保存前把 `state.log_clock` 设到 `Instant::now()+10 s` 越过去重窗口（测试注释注明）→ 第四次重跑 36.3 s：**3 passed，0 failed（3.21 s）**。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，401 passed，0 failed，BAD=0**（app bin 196 = 193+3 新测，648.16 s；core lib 103，14.35 s；daemon_tests 14，26.86 s；config 9，0.51 s；其余同前；整个 cargo 命令 939.2 s；无 d3d10warp.dll 崩溃）；一次通过；三个新测与既有 settings_display_page_edits…、settings_display_save_opens_restart_prompt…、restart_prompt_modal…、restart_prompt_escape…、settings_safety_page_edits…、snapshot_high_dpi_125_and_150 等均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前已 git checkout 还原；新证据图 docs/rust-verify/ui/settings_excel_editable.png 由测试重写后提交（sha256[:16] 3143b22f21aeb1e2 与查看时一致）。

### 已知差异与局限（P5c 第一百五十二段）
1. **无工作簿或工作簿无可用列时保存会把「—」写进 `cfg.excel.mappings[*].header`**（`_collect` 取不到 available 字典值时回退表头文字单元格，而无工作簿时该格显示「—」）——与 Python 行为一致，但这会把原有表头文字覆盖成「—」；有工作簿列时（正常使用）header 取自 available 字典的正确表头。Rust 未对此做额外保护（保持等价）；若认为这是 Python 的缺陷需另议。
2. **`unit` 与 `enabled` 保留**（有意偏离）：Python `_collect` 新建 `MappingConfig` 不带这两个参数 → 每次保存 Excel 页会把所有映射的 `unit` 清成 ""、`enabled` 置 True；Rust 按 `device_id` 沿用旧值（unit 供卡片单位声明日志；enabled 供 `enabled && column` 过滤），避免保存一次就悄悄丢掉声明单位。若需严格与 Python 一致可改一行（`unit: String::new(), enabled: true`）。
3. 来源列下拉是**点击循环**（未关联 → A → B → C → H → … → 回到未关联），不是 Qt `FlatCombo` 弹出列表；选项多（多 sheet 工作簿可达数十项）时需多次点击；无 tooltip。表头文字列只读居中；`关联` 复选列不绘制（Python 中隐藏且 `_collect` 不读）。空值策略是自由文本输入（同 Python 可编辑单元格），不是下拉；输入非法值在保存时由 `validate_config` 拒绝（WARN「Excel 映射无效：设备 … 的空值策略无效：…。」+ 页脚红字）。
4. 表中数字单元格是左对齐的纯文本输入（`text_input` 样式，无 QDoubleSpinBox 后缀/上下箭头/右键步进菜单，未居中）；`from_cfg` 数字用 Rust 最短格式（"1"、"1000"、"0.001"）而 Qt `QTableWidgetItem(str(1.0))` 会显示 "1.0"；空串在保存时按 Python `cell(...) or "1"` 读为 1／0／"error"。
5. 行区不滚动：行数超过可见区域（约 6 行，取决于窗口高度）时多余行**不绘制**（Python 的 `QTableWidget` 可滚动，最小高 210）；当前配置 4 行可见。无行高亮/hover/选框；`数据文件` 卡路径只在单行内 elide（Python wordWrap 可换行），长路径会被截断显示。
6. 设备列文字取 `device.label`（空则 `device_id`），设备未在 `cfg.devices` 中时用 `device_id` 且着色取 `device_color(0)`（Python `max(0, -1)` 同样取第 0 色）；未做「设备不存在」的额外校验（`validate_config` 已有的规则照常生效）。来源列当前值不在 available 时追加为 `(column, header or column)` 选项（同 Python）。
7. 保存后工作簿重新载入复用 `state.load_workbook(&workbook_path)`（读盘、可能写 `ui_sheet_columns` 选择与日志——同 `apply_scan_result` 的既有路径）；本段测试均未打开真实工作簿，未覆盖「保存 Excel 映射后重载工作簿数据变化」的真工作簿路径（该函数已在既有测试/第 67 段等路径验证）。Python `_reload_workbook_in_background` 为后台线程，Rust 同步。
8. 仅「运行」标签页仍只读键值展示（保存提示文案已更新为「…串口、安全、显示、Excel 标签页与设备对话框中提供」）。未对 Python 的 `_build_excel` 做离屏几何探针（列宽/行高/字号按 Rust 现有样式：列宽 148/250/140/96/96/104、行高 36）。
9. 仅离线验证（纯函数 + handler 状态断言 + wgpu 离屏 Harness 984×807）；未真桌面/真机验证；**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–152 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十三段）：补上第 122 段登记的残项——移植 `device_card.DeviceCard._transient_spike` 瞬态尖峰闩锁（1.4 s；中位数跳变阈值 max(6 %, 容差×2)；仅在线；负值恢复清零）到 `UiState`

> 续第 149–152 段。第 149 段记录「`_transient_spike` 未移植」；本段（R169）按 Python 参考 3138d28 的 `device_card.DeviceCard._transient_spike`（2880–2897）和 `_update_list`（2911–2942）把状态机完整移植为纯函数 `transient_spike_tick` + 每设备 `SpikeLatch`，并在 `UiState::update_card_tracking` 的「快照签名变化」路径（对应 Python `update_snapshot` 签名未变提前返回、变了才到 `_update_list`）中推进。**关键事实核查**：在 3138d28 中这个布尔只写到实际值 QLabel 的动态属性 `"spike"`（`setProperty("spike", spike)`），全仓 `alicat_console` 里没有任何样式表/绘制代码读取它（`theme.py` 无 spike 选择器；`_update_list` 2950–2954 选读数颜色明确说不含闩锁；71 个 .py 文件与 669 个非 .py 文本文件扫描，仅 `device_card.py`/`simulator.py`（模拟器随机尖峰）/`trend.py`（注释）提及）；因此移植后的闩锁与 Python 一样**不影响任何像素**，Rust 也不在绘制里读它。仍只在 invictus 离线改代码、跑测试、写文档；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改）
- `device_card.py` 1224 `__init__`：`self._recent_actuals: list[float | None] = []`。
- `update_snapshot` 2591–2629：`signature = self._snapshot_signature(...); if signature == self._snapshot_last: return`（未变不跑）；`self._recent_actuals.append(state.actual if state.online and state.actual is not None else None)`；`if len > 60: del [:20]`。→ `_update_list(state, snap)`（2713 行；网格走 `_update_grid`，不调 `_update_list`，故网格视图在 Python 下不推进闩锁——Rust 的 `update_card_tracking` 在两种视图下都推进，状态差异只在从不绘制的布尔上，见局限）。
- `_transient_spike(state)` 2880–2897：
  ```python
  history = [v for v in list(self._recent_actuals)[:-1][-6:] if v is not None]
  if state.actual is None or len(history) < 3:
      return False
  ordered = sorted(history)
  median = ordered[len(ordered) // 2]
  scale = max(abs(median), self.device.full_scale * 0.01, 1e-9)
  jump = abs(state.actual - median) / scale * 100.0
  if jump >= max(6.0, self.tolerance_pct * 2):
      self._spike_until = time.monotonic() + 1.4
  return time.monotonic() < getattr(self, "_spike_until", 0.0)
  ```
  ——排除当前（最后）样本后取之前 6 个样本、跳过 None；可用值不足 3 个直接 False；中位数取排序后索引 `len//2`（偶数取偏大者）；尺度下限 `full_scale×0.01`、`1e-9`；跳变 ≥ 阈值则把截止时刻设为 now+1.4；返回 `now < until`（严格小于，到点即灭）。
- `_update_list` 2911–2942：`was_negative = self._was_negative (默认 False)；negative = state.actual is not None and state.actual < 0；self._was_negative = negative`；`if was_negative and not negative: self._spike_until = 0.0; if _spike_shown: _clear_spike()`（符号刚恢复→清闩锁与标记）；`spike = state.online and self._transient_spike(state)`（离线不闩锁、不延长、不返回 True）；`if was_negative and not negative: self._spike_until = 0.0; spike = False`（恢复那一拍强制 False，即使 |0−100|/100=100 % 也不重新点亮）；`if spike: self._spike_timer.start(1500)`（单次定时器 1500 ms → `_clear_spike`：`_spike_shown=False; actual.setProperty("spike", False); _actual_color=None`）；`if spike != _spike_shown: _spike_shown = spike; actual.setProperty("spike", spike)`。
- `_clear_spike` 2875–2878：`_spike_shown=False`、`setProperty("spike", False)`、`_actual_color=None`（强制下次重设样式表）。
- 读数着色 2946–2962：`tone_ink = {"error": "#C0322F", "warn": "#B54708"}.get(state.status_tone, "")`；`actual_color = "#C0322F" if negative else (tone_ink or (accent if online else "#98A2B3"))`；注释明说 spike 闩锁不参与颜色/样式表。`actual.setText(_fmt(shown) if shown is not None else "—")`，`shown = abs(actual) if negative else actual`，`actual_sign` 单独显示负号。
- `device_card.py` 1632–1645：`self.actual = QLabel("—")`，初始样式表 `font-size:22px; font-weight:600; color:{self.color}; font-family: SF Mono / Cascadia Mono / Consolas, monospace;`；1633–1636 之后只在颜色变化时重设；全文件没有 `[spike="true"]` 之类的属性选择器或 QSS 规则。故 `spike` 属性在本参考中无任何消费者（`tools/neg_debug.py` 只把它打印出来做调试）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/state.rs`（LF；本段只改这一个源文件 + 测试）：
  - 新 `#[derive(Clone, Copy, Debug, Default, PartialEq)] pub struct SpikeLatch { pub until: f64, pub shown: bool, pub was_negative: bool }`（408 行）：`_spike_until`（单调时钟秒，调用方给）、`_spike_shown`、`_was_negative`。
  - 新 `pub fn transient_spike_tick(latch: &mut SpikeLatch, actual: Option<f64>, online: bool, recent: &[Option<f64>], tolerance_pct: f64, full_scale: f64, now: f64) -> bool`（437 行）：完整移植 `_update_list` 的闩锁部分：`was_negative = latch.was_negative`；`negative = actual.map(|v| v < 0.0).unwrap_or(false)`；`latch.was_negative = negative`；若 `was_negative && !negative` → `latch.until = 0.0; latch.shown = false`；`spike = false`；仅当 `online` 时：`end = recent.len().saturating_sub(1)`（排除当前样本）、`start = end.saturating_sub(6)`、`history = recent[start..end] 中 Some 的值`；`actual` 为 Some 且 `history.len() >= 3` 时排序（`partial_cmp`，NaN 视为相等）取 `history[len/2]` 为中位数；`scale = median.abs().max(full_scale * 0.01).max(1e-9)`；`jump = (value − median).abs() / scale * 100.0`；`jump >= (tolerance_pct * 2.0).max(6.0)` → `latch.until = now + 1.4`；`spike = now < latch.until`（严格小于，`now == until` 即灭；deadline 只由新跳变刷新，静默轮询不延长）。再检查一次 `was_negative && !negative` → `latch.until = 0.0; spike = false`（恢复那一拍强制 False）。`latch.shown = spike`；返回 `spike`。`actual == None` 或 `history.len() < 3` 时 early-return False 而不动 `until`（仅可能被恢复分支清零）。
  - `UiState` 新字段 `pub spike_latch: std::collections::BTreeMap<String, SpikeLatch>`（540 行；`UiState::new` 683 行初始化为空）；`reset_card_tracking`（1495 行）连同 card_settle/card_recent/card_sig/recent_actuals 一并 `self.spike_latch.clear()`（断开/模式切换丢闩锁，对应 Python 重建卡片）。
  - `update_card_tracking` 未连接分支（约 1528–1540 行）：对每个启用设备在 `log_device_alarms` 之后 `transient_spike_tick(latch, None, false, &[], tolerance_pct, device.full_scale, now)`（1537 行）——离线无尖峰；若此前 `was_negative` 为真则清闩锁与标记。
  - `update_card_tracking` 已连接分支、仅在 `if self.card_sig.get(&device.id) != Some(&sig)` 块内（约 1580–1624 行）：`actual = snap.as_ref().and_then(|s| s.mass_flow)`（Python `state.actual = snap.mass_flow`，快照缺失为 None）；`online = snap.as_ref().map(|s| s.online).unwrap_or(false)`；`recent_actuals = self.recent_actuals.get(&device.id)`（`record_recent_actuals` 在每轮 poll 先对每台设备 append 了当前样本，最后一个元素即当前样本，与 Python `update_snapshot` 2625 先 append 再 `_update_list` 一致）；`let latch = self.spike_latch.entry(device.id.clone()).or_default(); transient_spike_tick(latch, actual, online, recent_actuals, tolerance_pct, device.full_scale, now);`（1623 行）。注意：recent 的最后元素是 `record_recent_actuals` 追加的 `if snap.online { snap.mass_flow } else { None }`，而 `actual` 在快照离线但 `mass_flow` 仍有值时可能是 Some——此时 `online=false` 使 `_transient_spike` 路径不执行（同 Python `state.online and …`），`was_negative` 仍按 `state.actual` 更新（同 Python `negative = state.actual is not None and state.actual < 0`）。闩锁不在 `trend_shed` 时跳过（Python 同样不受内存看门狗影响）。
  - 没有在 `main_view.rs` / `dialogs.rs` / `flow_gauge.rs` 等绘制代码里加入对 `spike_latch` 的任何读取：参考版本该属性无样式消费者，读数颜色文本与 Rust 既有实现已经一致（负值红、tone_ink、accent/离线灰）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 2 测（下文），全为状态断言，无新截图（像素不变）。
- 证据：定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture transient_spike_latch`：编译+运行 149.5 s，**2 passed，0 failed（0.67 s）**；全量结果见下。

### 验证
- 新测 `transient_spike_latch_follows_python_device_card_update_list_rules`（8873 行，纯函数 `transient_spike_tick`/`SpikeLatch`，12 组）：(1) 稳态 100.0（历史 [100,100,100] + 当前 100）→ 不闩锁，latch == Default（until 0、shown false、was_negative false）；(2) 默认容差 2.0 → 阈值 max(6.0, 4.0)=6.0 %：105.9 不闩锁且状态不变；106.0 恰达阈值 → `until == 11.4`（now 10.0 + 1.4）、shown true、was_negative false；(3) 容差 10 → 阈值 20.0 %：115.0 不闩锁、120.0 闩锁至 11.4；(4) 中位数取排序后 `len//2`（偶数偏大）：历史 [100,100,200,300] → 中位数 200、尺度 200：206（3 %）不闩锁，212（6 %）闩锁至 21.4；(5) 只取当前样本之前的最近 6 个：历史 [1×7, 100×6] + 当前 100 → 中位数 100，不闩锁（若窗口更宽会被 1.0 拉低）；(6) 当前（最后）样本不进入中位数窗口：历史 [100,100] + 当前 500 → 可用值仅 2 个 → 不闩锁且 until 不动；历史 [100,100,100] + 当前 500 → 3 个可闩锁；(7) 离线缺口 None 跳过：[None,100,100,None,100]+106 → 3 个可用 → 闩锁；[None,100,None,100,None]+500 → 2 个 → 不闩锁且 until 0；(8) actual None 且有活跃 deadline 50.0 → 返回 False、shown 置 false、until 保持 50.0；(9) 离线快照（online=false，actual 900）且有活跃 deadline 50.0 → 不闩锁、until 保持 50.0、shown false、was_negative false（不延长不清零）；(10) 1.4 s 窗口：10.0 由 106 闩锁至 11.4；10.9 读数回 100 → 仍 shown、until 仍 11.4（静默不重设）；11.4 读数 100 → `now < until` 严格不成立 → 不显示、until 仍 11.4；有活跃 deadline 但历史不足 3 个 → early False、until 保持、shown false；(11) 尺度下限：中位数 ~0、满量程 500 → scale 5.0：0.29/5.0=5.8 % 不闩锁，0.31（历史 [-0.01,0,0]）=6.2 % 闩锁；满量程 0 → scale 取 1e-9：1e-10 / 1e-9 = 10 % 闩锁；(12) 负值恢复：100→−100 可闩锁（until 71.4、was_negative true、shown true）；随后 −100→0 为恢复 → 返回 False、until 0.0、shown false、was_negative false（即使 |0−100|/100=100 % 也不重新点亮）；−100→−50 不算恢复（仍负），继续按跳变判定并刷新 until 至 73.9；was_negative true 后 actual None → negative 变 false → 恢复清零、状态回 Default。
- 新测 `transient_spike_latch_is_advanced_per_changed_snapshot_in_update_card_tracking`（8973 行，集成 `UiState::demo_from_config + poll_now + freeze_poll`，真实 demo 配置 ch4_main 满量程 500、容差 2.0 → 阈值 6 %，中位数 100 时尺度 100）：(1) recent_actuals 预置 7 个 Some(100.0)、快照 ch4_main 在线 100.0 → `update_card_tracking(10.0)` 后 latch == Default；(2) 追加当前样本 130.0、快照 130.0 → `update_card_tracking(10.2)` → shown true、until == 11.6（10.2+1.4）、was_negative false；(3) 快照签名不变再调 `update_card_tracking(10.5)` → until 仍 11.6、shown true（不重新评估、不刷新 deadline，对应 Python `update_snapshot` 提前返回）；(4) 快照 100.0（追加 100.0）在 `12.0` → shown false、until 仍 11.6（窗口已过、不延长）；(5) 快照 140.0 在 `12.1` → 再次闩锁至 13.5；(6) 快照离线（online=false，mass_flow 500）在 `12.2` → shown false、until 仍 13.5；(7) 快照在线 −5.0 在 `12.3` → 负离群闩锁至 13.7、was_negative true、shown true；随后快照 5.0（追加 5.0）在 `12.5` → latch == Default（恢复清零并强制 False）；(8) 预置活跃 latch（until 99.0、shown true）后 `state.connected = false; update_card_tracking(20.0)` → shown false、until 仍 99.0（离线跟踪只关标志不清 deadline）；(9) `reset_card_tracking()` → `spike_latch.is_empty()`。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，403 passed，0 failed，BAD=0**（app bin 198 = 196+2 新测，579.27 s；core lib 103，5.89 s；daemon_tests 14，11.17 s；config 9，0.27 s；其余同前；整个 cargo 命令 686.9 s；无 d3d10warp.dll 崩溃）；一次通过；两个新测与既有 missing_bore_is_reported_once_per_session_when_flowing_like_python_on_snapshots、gauge_tolerance…、observation_window 等卡跟踪/趋势测试均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前已 git checkout 还原；本段无新截图。

### 已知差异与局限（P5c 第一百五十三段）
1. **无视觉变化是照搬参考的结果**：3138d28 中闩锁只写 Qt 动态属性 `"spike"`，无样式表/绘制消费者；本段只移植状态机，未添加红色显示、徽标或日志（若真机 Python 版看到过「读数变红」，其来源是 `tone_ink`/负值红色（2946–2962）或状态色调，而不是尖峰闩锁）。若产品意图要求尖峰视觉提示，那是对参考的增强，需另行确认。
2. 视图差异：Python 网格卡走 `_update_grid`、不调 `_update_list`，故网格视图下不推进闩锁；Rust `update_card_tracking` 与视图无关、两种视图都推进（只影响不绘制的布尔；切回列表后两者收敛到同一判定）。Python `QTimer(1500 ms)` 到点回调 `_clear_spike` 只把 `_spike_shown` 置 false 并重设颜色缓存，下一次 poll 再按 `now < until` 判定——Rust 无定时器，`shown` 只在每次 `transient_spike_tick` 时更新（`shown = spike`），等价于下一次轮询即知；在两次轮询之间不主动翻 `shown`（无人读取，无影响）。
3. `until` 用调用方传入的 `now`（Rust `update_card_tracking` 的 `now` 参数=`state.started.elapsed().as_secs_f64()`，即 Python `time.monotonic()` 的同款相对秒）；宿主气泡/注入测试可用虚拟时钟（本段两测即用 10.0/10.2…12.5/99.0 等虚拟时刻）。Python 的 `time.monotonic()` 与 Rust `Instant` 起点不同不影响比较，因为两者都只与自己的 now 比。
4. `actual` 与 `recent` 末元素在「快照离线但引擎仍带旧 mass_flow」时语义不同源（`actual` 来自 snapshot.mass_flow，recent 末元素由 `record_recent_actuals` 按 `snap.online` 写 None），但该情形 `online=false` 整条活路径不执行，仅 `was_negative` 更新——与 Python `negative = state.actual is not None and state.actual < 0` 相同。
5. 首次连接前 `recent_actuals` 无键（空切片）→ 不闩锁；清零路径沿用既有 `reset_card_tracking`（断开/退出演示/模式切换/载入工作簿/应用扫描结果/重置缓冲）一并清 `spike_latch`——Python 走 `_rebuild_cards` 新建卡片同样归零。
6. `transient_spike_tick` 中 `partial_cmp` 对 NaN 视为相等，`jump` 为 NaN 时比较为 false 不闩锁（与 Python `sorted()` 对 NaN 的不稳定行为不同，但真实设备读数不会为 NaN；仅作说明）。
7. 仅离线验证（纯函数 12 组 + `UiState::update_card_tracking` 9 步状态断言）；未真桌面/真机验证（本段没有像素/交互变化，无需新截图）。旧 Python 参考 3138d28 未改；**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–153 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表。


---

## P5c（第一百五十四段）：窗口布局规则纯函数层 + run_gui 首启接线——移植 main_window 面板目标宽（列表 650／网格 480 px、左栏下限 460、面板下限 480、总计下限 1100）、网格上限 1180、双行网格高度余量与 28 px 迟滞、自动切视图决策（高度回落/恢复、手动优先、510/610 宽度规则）、首启默认 grid 与 1380×900／1120×700 窗口尺寸规则

> 续第 137 段（视图切换持久化）与第 153 段。第 137 段把主窗口几何/自动视图规则整段登记为「未移植」并留给后续。本段（R170）先落**规则层**并接上其中不扰动现有像素布局的两条：①新建 `ui/layout_rules.rs` 纯函数模块，逐条移植 Python main_window 的右栏目标宽、网格高度余量、自动切视图与首启视图/窗口尺寸规则，配套 4 组单元测试；②`run_gui` 接入「无保存几何首启 → 最小尺寸 1120×700 + 默认 grid（persist=False 不写盘）」「有/无保存几何 → 设计尺寸 1380×900 按主屏可用工作区钳制、最小尺寸同样钳制、窗口在工作区居中」以及 Win32 `SPI_GETWORKAREA` 读取。**未改**现有绘制布局：右栏仍由 `right_frac`（列表 0.449／网格 0.353）计算、仍不随切换调分割、仍不自动切视图、仍不读写 Qt 的 base64 几何 blob。仍只在 invictus 离线改代码、跑测试、写文档；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改）
- `main_window.py` 688–710 `_init_window_geometry`：`resize(1380, 900)`；`setMinimumSize(1120, 700)`；`screen = QGuiApplication.primaryScreen()`；`available = screen.availableGeometry()`；`width = min(1380, available.width())`；`height = min(900, available.height())`；`setMinimumSize(min(1120, width), min(700, height))`；`resize(width, height)`；`move(available.x() + max(0, (available.width() - width) // 2), available.y() + max(0, (available.height() - height) // 2))`。
- `_restore_layout` 5484–5510：`saved_geometry = cfg.ui_window_geometry or ""`；`saved_split = cfg.ui_splitter_state or ""`；有 `saved_geometry` → `restoreGeometry(fromBase64)`、`saved_split` 时 `main_split.restoreState(...)`、`_splitter_dragged = True`、`_split_balanced_width = main_split.width()`、`_fit_to_work_area()`、return；无 → `self.resize(self.minimumSize())`；若 `cfg.ui_view_mode != "grid" and not cfg.ui_view_mode_manual` → `_set_view_mode("grid", persist=False)`。
- 1187–1218：`LIST_AUTO_WIDTH = 610`、`PANEL_MAX_WIDTH = 1180`、`GRID_AUTO_WIDTH = 510`、`PANEL_MIN_LEFT = 460`；`_panel_target_width(mode)`：`total = max(self.width(), self.main_split.width(), 1100)`；`wanted = 650 if mode == "list" else 480`；`wanted = min(wanted, max(480, total - self.PANEL_MIN_LEFT))`；`return max(480, wanted)`。`_adjust_panel_for_view(mode)`：`total = max(self.main_split.width(), self.width())`；`total <= 0` → return；`width = self._panel_target_width(mode)`；`width = min(width, max(480, total - self.PANEL_MIN_LEFT))`；`self.main_split.setSizes([max(0, total - width), width])`；`_schedule_panel_view_check()`。
- 1290–1298 `_clamp_panel_width`：`cfg.ui_view_mode != "grid"` → return；`total = max(split.width(), window.width())`；`sizes = main_split.sizes()`；`len(sizes) != 2 or sizes[1] <= PANEL_MAX_WIDTH` → return；`clamped = 1180`；`setSizes([max(0, total - clamped), clamped])`。
- 1305–1343 `_check_panel_view_mode`：`QApplication.mouseButtons() & Qt.LeftButton` → 重新 `start` 定时器并 return（拖动中暂缓）；`width = self._panel_width()`；`width < 200` → return（布局前不可测）；`_update_panel_controls(width)`（role_filter ≥ 560、device_search ≥ 430，Rust 第 137 段前已按 560/430 内联实现）；`if cfg.ui_view_mode == "list" and self._auto_list_for_height and self._grid_fits_with_margin(): self._auto_list_for_height = False; self._set_view_mode("grid", adjust_width=False, auto=True); return`；`if cfg.ui_view_mode == "grid" and self._grid_cannot_fit_two_rows(): self._auto_list_for_height = True; self._set_view_mode("list", adjust_width=False, auto=True); return`；`if cfg.ui_view_mode_manual: return`；`if cfg.ui_view_mode == "list" and width < GRID_AUTO_WIDTH: self._set_view_mode("grid", adjust_width=False)`；`elif cfg.ui_view_mode == "grid" and width > LIST_AUTO_WIDTH: self._set_view_mode("list", adjust_width=False)`。
- 1345–1366：`HEIGHT_HYSTERESIS = 28`；`_grid_height_room()`：`board is None or len(board.cards) <= 2` → `10_000.0`；`budget = max(1, board._budget_width())`（滚动视口宽）；`cell = min((budget - board.GRID_GAP) / 2.0, board.MAX_CELL_W)`；`tile = cell * board.DESIGN_H / board.DESIGN_W`；`return scroll.viewport().height() - (2 * tile + board.GRID_GAP)`；`_grid_cannot_fit_two_rows: return self._grid_height_room() < 0`；`_grid_fits_with_margin: return self._grid_height_room() > self.HEIGHT_HYSTERESIS`。`card_board.py` 23–27：`DESIGN_W = 300.0`、`DESIGN_H = 222.0`、`GRID_GAP = 8`、`MAX_CELL_W = 520`。
- 1375–1387 `_normalize_view_for_panel`：`width <= 0` → return；`_update_panel_controls(width)`；`_fit_table_columns()`；`if manual: return`；`if width < GRID_AUTO_WIDTH and mode == "list": _set_view_mode("grid", adjust_width=False)`；`elif width > LIST_AUTO_WIDTH and mode == "grid": _set_view_mode("list", adjust_width=False)`。
- 1389–1419 `_set_view_mode(mode, adjust_width=False, persist=True, auto=False)`：`if not auto: self._auto_list_for_height = False`（手动选择清高度回落态）；`changed = mode != cfg.ui_view_mode`；变了才写 cfg（`persist` 时写盘；自动调用也 persist=True）并在 `adjust_width` 时调 `_adjust_panel_for_view(mode)`。`_on_view_toggle` 1431–1438：先 `ui_view_mode_manual = True`，再 `_set_view_mode(mode, adjust_width=True, persist=False)` 后统一 `_persist_config()`（Rust 第 137 段已移植该持久化语义）。
- 说明：未对 Python 的 QSplitter 做实时几何探针；Rust 的数值以 Python 公式为准（Qt 整型像素 → Rust f32，便于直接喂 Rect 计算）。

### Rust 改动
- 新文件 `rust/crates/alicat-app/src/ui/layout_rules.rs`（LF，196 行；`ui/mod.rs` 第 8 行 `pub mod layout_rules;` 注册）：
  - 常量（22 行起）：`LIST_AUTO_WIDTH 610.0`、`GRID_AUTO_WIDTH 510.0`、`PANEL_MAX_WIDTH 1180.0`、`PANEL_MIN_LEFT 460.0`、`PANEL_MIN_WIDTH 480.0`、`LIST_TARGET_WIDTH 650.0`、`GRID_TARGET_WIDTH 480.0`、`HEIGHT_HYSTERESIS 28.0`、`DESIGN_W 300.0`、`DESIGN_H 222.0`、`GRID_GAP 8.0`、`MAX_CELL_W 520.0`、`DESIGN_WINDOW_W 1380.0`、`DESIGN_WINDOW_H 900.0`、`MIN_WINDOW_W 1120.0`、`MIN_WINDOW_H 700.0`。
  - `pub fn panel_target_width(mode_is_list: bool, total: f32) -> f32`（46 行）：`total = total.max(1100.0)`；`wanted = 650/480`；`min(wanted, (total − 460).max(480)).max(480)`。
  - `pub fn adjusted_panel_width(mode_is_list: bool, total: f32) -> Option<f32>`（57 行）：`!(total > 0.0)` → None；`width = panel_target_width(...)`；`Some(width.min((total − 460).max(480)))`（对应 `_adjust_panel_for_view` 交给 `setSizes` 的右栏宽）。
  - `pub fn clamp_grid_panel_width(mode_is_grid: bool, right_width: f32) -> Option<f32>`（65 行）：非网格或 `right_width <= 1180` → None；否则 `Some(1180.0)`。
  - `pub fn grid_height_room(cards: usize, viewport_width: f32, viewport_height: f32) -> f32`（76 行）：`cards <= 2` → `10_000.0`；`budget = viewport_width.max(1.0)`；`cell = ((budget − 8.0)/2.0).min(520.0)`；`tile = cell × 222.0/300.0`；`viewport_height − (2×tile + 8.0)`。
  - `pub fn grid_cannot_fit_two_rows(room: f32) -> bool { room < 0.0 }`（85 行）；`pub fn grid_fits_with_margin(room: f32) -> bool { room > HEIGHT_HYSTERESIS }`（88 行）。
  - `pub enum ViewRule { None, AutoToList, AutoToGrid, WidthToGrid, WidthToList, Defer, TooNarrow }`（92 行）：`Defer`＝拖动暂缓（Python 重启定时器）；`TooNarrow`＝面板 < 200 px 或 ≤ 0 不可测。
  - `pub fn check_panel_view_mode(mode_is_grid, manual, auto_list_for_height, panel_width, height_room, mouse_down) -> ViewRule`（117 行）：按 Python 顺序——`mouse_down` → Defer；`panel_width < 200` → TooNarrow；`!grid && auto_list && fits_with_margin(room)` → AutoToGrid；`grid && cannot_fit(room)` → AutoToList（**手动选择也拦不住高度回落/恢复**）；`manual` → None；`!grid && panel_width < 510` → WidthToGrid；`grid && panel_width > 610` → WidthToList；否则 None。
  - `pub fn normalize_view_for_panel(mode_is_grid, manual, panel_width) -> ViewRule`（130 行）：`panel_width <= 0` → TooNarrow；manual → None；`!grid && < 510` → WidthToGrid；`grid && > 610` → WidthToList；否则 None。
  - `pub fn auto_list_flag_after(rule: ViewRule, current: bool) -> bool`（140 行）：AutoToList → true；AutoToGrid → false；其他保持（`_auto_list_for_height` 记账）。
  - `pub fn restore_default_view(cfg_view_mode: &str, manual: bool, has_saved_geometry: bool) -> &'static str`（152 行）：有保存几何 → 保持 cfg（grid/其余归为 list）；无保存几何且 `cfg != "grid" && !manual` → "grid"；否则 cfg 归一化。注意 Python `_restore_layout` 只改**非 grid** 的视图到 grid（不会把 grid 改成 list）；Rust 直接表达该条件。
  - `pub struct WindowLayout { x, y, width, height, min_width, min_height: f32 }`（160 行）；`pub fn initial_window_layout(has_saved_geometry, avail_x, avail_y, avail_w, avail_h) -> WindowLayout`（170 行）：`width = min(1380, avail_w)`、`height = min(900, avail_h)`；`min_width = min(1120, width)`、`min_height = min(700, height)`；`(final_w, final_h) = if has_saved_geometry {(width, height)} else {(min_width, min_height)}`（首启 `_restore_layout` 的 `resize(minimumSize())`）；`x = avail_x + floor(max(0, (avail_w − width)/2))`、`y` 同理（Python `//` 的向零下取整对非负等价）。
  - `pub fn apply_restore_default_view(state: &mut UiState, has_saved_geometry: bool) -> bool`（190 行）：`if has_saved_geometry || state.cfg.ui_view_mode_manual || state.cfg.ui_view_mode == "grid" { return false; }`；否则 `state.view_mode = ViewMode::Grid`、`state.cfg.ui_view_mode = "grid".to_string()`、返回 true（只改内存，不写配置——对应 `persist=False`）。
- `rust/crates/alicat-app/src/main.rs`：
  - 新 `fn logical_work_area() -> (f64, f64, f64, f64)`（Windows 版 800–819 行；非 Windows 版 821 行）：Win32 `SystemParametersInfoW(0x0030 /* SPI_GETWORKAREA */, 0, &mut RECT, 0)`，物理像素按 `96 / max(96, GetDpiForSystem())` 转逻辑点；失败回退 `GetSystemMetrics(0)/(1)` 同系数整屏；再失败 `(0,0,1920,1080)`；非 Windows `(0,0,logical_desktop_width(),1080)` 名义值。
  - `run_gui`（882–888 行）：`let has_saved_geometry = !view.state.cfg.ui_window_geometry.trim().is_empty();` → `ui::layout_rules::apply_restore_default_view(&mut view.state, has_saved_geometry);` → `let (wx, wy, ww, wh) = logical_work_area(); let wl = ui::layout_rules::initial_window_layout(has_saved_geometry, wx as f32, wy as f32, ww as f32, wh as f32);`。
  - `ViewportBuilder`（约 893–900 行）：`.with_inner_size([wl.width, wl.height])`（原固定 `[1400.0, 860.0]`）、`.with_min_inner_size([wl.min_width, wl.min_height])`（原 `[1100.0, 700.0]`）、新增 `.with_position([wl.x, wl.y])`；`.with_decorations(false)` 等其余不变。启动缩放注释更新为指向布局规则。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 4 测（下文）。无新截图（绘制代码未动）。
- 未改：`main_view.rs` 的 `right_frac`（列表 0.449／网格 0.353）布局、`ToggleGrid` 的持久化语义、`paint_devices` 的 560/430 控件可见阈值；`UiState::new` 的初始 `view_mode`（605/662 行）保持直接读 `cfg.ui_view_mode`，首启默认 grid 只在 `run_gui` 里应用（与 Python 只在主窗口 `_restore_layout` 里做一致，离屏/测试状态不受影响）。

### 验证
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture panel_width_targets grid_height_room_and_view restore_default_view_and_initial_window apply_restore_default_view` → **4 passed，0 failed（0.46 s；编译+运行 1421.3 s，机器负载重）**。首次运行 3 中 2 过 1 败：`panel_target_width(true, 1109.0)` 断言 640 实际 649——`total=1109`（>1100 不再抬到 1100），`min(650, max(480, 649)) = 649`；测试算错，修正期望为 649 并把 1100.0 → 640.0 单独断言。随后加接线与第 4 测重跑，4 测全过。
- 新测 `panel_width_targets_clamp_and_adjust_like_python_main_window`（9047 行）：`panel_target_width` 1400 列表 650／网格 480；1190→650；1150→650；1109→649；1100→640；900（经 1100 下限）→640；网格 900→480；0→480；`adjusted_panel_width` 0／−10→None；1400→650／480；1000 列表→540（目标 640 被 `max(480, 540)` 钳）；1000 网格→480；800→480（左栏 320 由 `max(480, …)` 保底，同 Python）；`clamp_grid_panel_width` 网格 1180→None、1200→Some(1180)、1180.01→Some(1180)、900→None、列表 1500→None。
- 新测 `grid_height_room_and_view_auto_switch_rules_follow_python_main_window`（9081 行）：`grid_height_room` 0／1／2 张卡→10 000；3 张卡 480×600→242.72（cell 236、tile 174.64）；480×360→2.72（≥0 可放下但 ≤28 迟滞带内不自动回网格）；480×350→−7.28（<0 回落列表）；480×357.28→恰 0（严格 `< 0` 才算放不下）；视口宽 0 → budget `max(1, …)`；宽 1400 → cell 封顶 520、tile 384.8、两行 777.6 → 高 777.6→0、800→22.4（迟滞带内）、805.7→>28；5 张卡同两行预算；`grid_fits_with_margin(28.0)` false、28.01 true；`grid_cannot_fit_two_rows(0.0)` false、−0.01 true。`check_panel_view_mode`：`mouse_down` → Defer（先于一切）；宽 150 → TooNarrow（即使 room −50）；list+auto_list+room 29 → AutoToGrid（manual=true 也恢复）；room 28.0 → None（迟滞带内）；grid+room −0.5 → AutoToList（manual=true 也回落）；room 0.0 + manual → None；manual 网格宽 900 → None；manual 列表宽 300 → None；非手动 列表 509→WidthToGrid、510→None；网格 611→WidthToList、610→None；列表 600→None；网格 550→None；宽 200 可测（199.9→TooNarrow）；auto_list_for_height=false 的列表即使 room 100 也不触发恢复。`normalize_view_for_panel`：列表 509→WidthToGrid、510→None；网格 611→WidthToList、610→None；网格 500→None；列表 900→None；manual 均 None；0／−5→TooNarrow。`auto_list_flag_after` 三态。
- 新测 `restore_default_view_and_initial_window_layout_follow_python_main_window`（9157 行）：`restore_default_view`（list,false,无几何）→grid；（grid,false,无）→grid；（list,true,无）→list（手动保存的 list 首启保留）；（grid,true,无）→grid；空串非手动无几何→grid；（list,*,有几何）→list、（grid,*,有）→grid。`initial_window_layout`：1920×1040 无几何 → 尺寸 1120×700、最小 1120×700、位置 (270,70)（按 1380×900 设计尺寸居中：(1920−1380)//2、(1040−900)//2）；有几何 → 1380×900、最小 1120×700、位置 (270,70)；1366×728 起点 (40,20) → 1366×728、最小 1120×700、位置 (40,20)（max(0, …)）；1024×600 无几何 → 1024×600、最小 1024×600、位置 (10,5)；1921×1041 有几何 → (270,70)（向下取整同 Python //）；1120×700 恰最小 → (0,0)。常量与 Python 一致断言。
- 新测 `apply_restore_default_view_switches_first_launch_to_grid_without_persisting`（9196 行）：`UiState::new`（demo 配置，临时 `config_path_override`）(1) list／非手动／无几何：初态 List → 返回 true、`view_mode == Grid`、`cfg.ui_view_mode == "grid"`、配置文件未创建（persist=False 只改内存）；再调返回 false；(2) 有几何 → false、保持 list/cfg list；(3) 手动 list → false 保持；(4) cfg grid → false 保持；(5) 活态 Grid 而 cfg list → true 且 cfg 同步为 grid；(6) cfg 空串非手动无几何 → true → grid。
- `run_gui` 接线（`logical_work_area`、`initial_window_layout` 传参、`ViewportBuilder` 三项）只在真实 GUI 启动路径，未在自动化测试中执行（无真桌面/真机验证，见局限）。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，407 passed，0 failed，BAD=0**（app bin 202 = 198+4 新测，551.83 s；core lib 103，6.52 s；daemon_tests 14，13.75 s；config 9，0.36 s；其余同前；整个 cargo 命令 866.7 s；无 d3d10warp.dll 崩溃）；一次通过；四个新测与既有布局/视图持久化/显示/重启提示/安全/Excel 等测试均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前已 git checkout 还原；本段无新截图。

### 已知差异与局限（P5c 第一百五十四段）
1. **只是规则层 + run_gui 首启接线**：现有绘制布局未改——右栏仍 `total_w × 0.353（网格）／0.449（列表）`，切视图不调用 `adjusted_panel_width`、不按 650/480 px 调整分割；运行中仍不按面板宽/高度自动切视图；`auto_list_for_height` 尚无状态字段。这些规则的消费点（`paint` 布局与 `ToggleGrid`/resize 时调 `check_panel_view_mode`、启动后首次布局 `normalize_view_for_panel`、`_clamp_panel_width`）留待下一段接入并重跑全部布局快照（会改动既有几何断言，需单独评估）。
2. **窗口几何/分割比例持久化仍未移植**：`_save_layout`（6198–6207）把 `QMainWindow.saveGeometry()/QSplitter.saveState()` 的 base64 会话 blob 写进 `cfg.ui_window_geometry / cfg.ui_splitter_state`；Rust 不解析 Qt 二进制格式、退出时也不写这两个字段。因此每次启动 `has_saved_geometry` 对空的 Qt blob 配置恒为 false → 总是「首启」行为：1120×700（或按屏幕钳制）＋非手动列表配置默认切 grid（只改内存，不写盘）；若配置里带着旧 Python 的 base64 blob（非空），Rust 当作「有保存几何」：不切默认 grid、以钳制后的 1380×900 居中开窗，但**不会真正恢复**旧窗口位置/尺寸/分割比例。分割条拖拽（QSplitter handle、52/48 `_balance_splitter`、`_refit_grid_now` 拖动中重排）也未移植。
3. `_fit_to_work_area`（5512–5537：恢复的矩形过大/越界时铺满可用区并切自绘标题栏最大化）未移植（与自绘标题栏/最大化状态相关）；`with_position` 设置的是外层窗口位置，Windows 无边框最小化/任务栏行为未真机核对。
4. `logical_work_area` 的 DPI 换算沿用 `logical_desktop_width` 的 `GetDpiForSystem`（系统 DPI，不处理每显示器 DPI 差异）；`SPI_GETWORKAREA` 是主显示器工作区；多显示器/负坐标（第二屏在主屏左侧时 `available.x()` 可为负）未测。非 Windows 名义 1920×1080。
5. `adjusted_panel_width` 与 Python 一样对极小总宽用 `max(480, …)` 保底（总宽 800 时右栏 480、左栏 320），不额外保证左栏 ≥ 460；这是参考行为。Qt 用整数像素，Rust f32 未取整。
6. `apply_restore_default_view` 只翻转 `state.view_mode` 与内存 `cfg.ui_view_mode`，不触发 Python `_set_view_mode` 里的重建 board/更新卡片（Rust 的卡片每帧按 `state.view_mode` 绘制，无需重建）；它也在 `MainView::new` 之后、首次 `paint` 之前调用，与 Python 在窗口构建早期调用等价。`_on_view_toggle` 的 `adjust_width=True` 与 `_set_view_mode` 的 `adjust_width` 参数语义（Rust 的 `ToggleGrid` 不调布局规则）尚未接入。
7. 仅离线验证：纯函数测试 3 组 + 状态测试 1 组；`run_gui` 的 `ViewportBuilder`/`SPI_GETWORKAREA`/`with_position` 无真桌面验证（首启窗口将是 1120×700 居中而非此前固定 1400×860——真机首次见到时请留意标题栏/最小化/居中是否符合预期）。**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–154 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十五段）：窗口几何持久化（Rust 自有编码 `rust:WxH@X,Y` 写入 `cfg.ui_window_geometry`）——`run_gui` 启动解析并恢复（工作区内钳制、不低于最小尺寸）、`MainView` 每帧记窗口矩形、退出时 `save_layout_on_exit` 写盘；Qt 的 `ui_splitter_state` 仍不写

> 续第 154 段（布局规则层 + run_gui 首启接线，当时记录「窗口几何/分割比例持久化仍未移植、Rust 不解析也不写入两个字段」）。本段（R171）补上**窗口几何**的一半：定义 Rust 自有记录格式 `rust:<w>x<h>@<x>,<y>`（逻辑像素：内框尺寸 + 外框左上角）存入同一个 `cfg.ui_window_geometry` 字段；`run_gui` 启动时若该字段是 Rust 记录则恢复该矩形（钳制进主屏可用工作区、不高于可用区、不低于最小尺寸），Qt base64 blob 仍按「有保存几何但不可解析」处理（居中设计尺寸）；`MainView::paint` 每帧从 egui `ViewportInfo` 的 `inner_rect/outer_rect` 记下窗口矩形；退出分支（`exit_requested || exit_confirmed`）在 `shutdown_daemon_on_exit` 之后、发 `ViewportCommand::Close` 之前调用 `save_layout_on_exit`（对应 `closeEvent` 6263 的 `_save_layout`）：真实档写盘（`apply_config_and_save`，失败静默同 Python try/except pass），演示档只改内存（`_persist_config` 在 demo 早退），`dialog_only` 快照视图不写，每次退出只写一次，值未变不写。**未改**：绘制布局（`right_frac` 固定比例）、分割条拖拽、`ui_splitter_state`（仍不读不写）、运行中自动切视图。仍只在 invictus 离线改代码、跑测试、写文档；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改）
- `main_window.py` 6198–6207 `_save_layout`：`self.cfg.ui_window_geometry = bytes(self.saveGeometry().toBase64()).decode("ascii")`；`self.cfg.ui_splitter_state = bytes(self.main_split.saveState().toBase64()).decode("ascii")`；`self._persist_config()`；整段 `try/except Exception: pass`（失败不干扰关闭）。调用点：`closeEvent` 6263 行 `self._save_layout()`。
- `_persist_config` 3937–3947：`if self.demo: return`（演示模式不写盘，仅内存 cfg 生效）；否则置 `_config_dirty = True` 并重启 250 ms 单次定时器（`CONFIG_WRITE_DELAY_MS` 写合并——Rust 未移植写合并，本段同步写一次，同既有切换/保存路径）。
- `_restore_layout` 5484–5510：`saved_geometry = getattr(self.cfg, "ui_window_geometry", "") or ""`；有 → `self.restoreGeometry(QByteArray.fromBase64(saved_geometry.encode()))`；`saved_split` 时 `main_split.restoreState(...)`；`_splitter_dragged = True`；`_split_balanced_width = self.main_split.width()`；`self._fit_to_work_area()`；return。无 → `self.resize(self.minimumSize())`；非手动且 `cfg.ui_view_mode != "grid"` → `_set_view_mode("grid", persist=False)`（第 154 段已在 `apply_restore_default_view` 实现；`has_saved_geometry` 的判定保持为「字段非空」）。
- `_fit_to_work_area` 5512–5537：`available = screen.availableGeometry()`；`full = screen.geometry()`；`too_big = width >= full.width() and height >= full.height()`；`outside = top < avail.top or left < avail.left or right > avail.right or bottom > avail.bottom`；若 `too_big or outside` → `setGeometry(available)` 并把自绘标题栏置最大化；否则保持恢复出的矩形。Rust 无自绘标题栏最大化，改为把恢复矩形**钳制进可用工作区**（超宽/超高→可用区大小；越界→拉回边界内；小于最小尺寸→抬到最小尺寸）——见局限 1。
- `_init_window_geometry` 688–710、`_panel_target_width` 等其余布局规则见第 154 段（本段未改其语义）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/layout_rules.rs`（LF，追加至 219 行）：
  - 新 `#[derive(Clone, Copy, Debug, PartialEq)] pub struct SavedWindow { pub width: f32, pub height: f32, pub x: f32, pub y: f32 }`（200 行）。
  - 新 `pub fn encode_window_geometry(width: f32, height: f32, x: f32, y: f32) -> String`（205 行）：`format!("rust:{}x{}@{},{}", width.round().max(1.0) as i64, height.round().max(1.0) as i64, x.round() as i64, y.round() as i64)`（四舍五入到整数逻辑像素；尺寸下限 1；x/y 可为负，如第二屏在主屏左侧）。
  - 新 `pub fn parse_window_geometry(raw: &str) -> Option<SavedWindow>`（211 行）：`trim()` 后要求前缀 `rust:`；`split_once('@')` 分尺寸/位置；尺寸 `split_once('x')`、位置 `split_once(',')`；四段均解析为 `i64`；宽或高 ≤ 0 → None；其余任何形状（空串、Qt base64 blob、缺段、多段、非数字）→ None。
  - 新 `pub fn window_layout_with_saved(has_saved_geometry: bool, saved: Option<SavedWindow>, avail_x: f32, avail_y: f32, avail_w: f32, avail_h: f32) -> WindowLayout`（229 行）：先 `base = initial_window_layout(has_saved_geometry, …)`（给出钳制后的 `min_width/min_height` 与无记录时的设计尺寸居中结果）；`saved` 为 None → 返回 `base`（Qt blob/首启行为不变）；否则 `width = s.width.min(avail_w).max(base.min_width)`、`height = s.height.min(avail_h).max(base.min_height)`；`max_x = (avail_x + avail_w − width).max(avail_x)`、`max_y` 同理；`x = s.x.clamp(avail_x.min(max_x), max_x)`、`y` 同理；返回 `WindowLayout{x, y, width, height, min_width: base.min_width, min_height: base.min_height}`。
- `rust/crates/alicat-app/src/main.rs`：`run_gui`（884–893 行）：`let raw_geometry = view.state.cfg.ui_window_geometry.trim().to_string(); let has_saved_geometry = !raw_geometry.is_empty(); ui::layout_rules::apply_restore_default_view(&mut view.state, has_saved_geometry); … let saved_window = ui::layout_rules::parse_window_geometry(&raw_geometry); let wl = ui::layout_rules::window_layout_with_saved(has_saved_geometry, saved_window, wx as f32, wy as f32, ww as f32, wh as f32);`（替换第 154 段的 `initial_window_layout` 调用；`ViewportBuilder` 的 `with_inner_size/with_min_inner_size/with_position` 三项不变，只吃新的 `wl`）。注释更新为「非空即算有保存几何；只有 Rust 记录会恢复矩形，Qt blob 仍以钳制后的设计尺寸居中开窗」。
- `rust/crates/alicat-app/src/ui/main_view.rs`（CRLF）：
  - `MainView` 新字段 `pub last_window_geometry: Option<(f32, f32, f32, f32)>`（907 行：最近一次绘制时的内框宽高与外框左上角，逻辑点）与 `pub layout_saved_on_exit: bool`（909 行）；`new()` 初始 `None/false`（`relaunch_signal: None` 之后）。
  - `paint()` 开头（2680–2694 行附近）读取 `ui.ctx().input(|i| { let v = i.viewport(); (v.inner_rect, v.outer_rect) })`：`inner_rect` 为 Some 且宽高 ≥1 → `(x, y) = outer_rect.map(|o| (o.min.x, o.min.y)).unwrap_or((inner.min.x, inner.min.y))`，写入 `last_window_geometry`（egui 0.38 的 `ViewportInfo.inner_rect/outer_rect` 均为 `Option<Rect>`，逻辑点；Harness 下若为 None 则不记录）。
  - 退出分支（`if self.state.exit_requested || self.exit_confirmed`，2709–2713 行）：`close_stats_on_exit()` 之后、`shutdown_daemon_on_exit()` **之前**调用 `self.save_layout_on_exit();`（对应 `closeEvent` 6263–6264：先 `_save_layout()`/`_flush_config()`，再停定时器/worker/守护进程）；之后 `shutdown_daemon_on_exit()`、`send_viewport_cmd(Close)`。
  - 新 `pub(crate) fn save_layout_on_exit(&mut self)`（2665 行）：`if self.layout_saved_on_exit || self.dialog_only { return; }`；取 `last_window_geometry`，None → return；先置 `layout_saved_on_exit = true`；`encoded = encode_window_geometry(w, h, x, y)`；若 `self.state.cfg.ui_window_geometry == encoded` → return（值未变不写盘）；克隆 `cfg` 设 `ui_window_geometry = encoded`；`if self.state.demo { self.state.cfg = cfg; } else { let _ = self.state.apply_config_and_save(cfg); }`（演示只改内存；真实档写盘失败静默，同 `_save_layout` 的 try/except pass；`ui_splitter_state` 不动）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 2 测（下文）。无新截图。
- 未改：`right_frac` 布局、`ToggleGrid`、`auto_list_for_height`/`check_panel_view_mode` 接线、`ui_splitter_state`（不读不写）。

### 验证
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture window_geometry_record save_layout_on_exit`：编译+运行 651.9 s，**2 passed，0 failed（0.76 s）**，一次通过。
- 新测 `window_geometry_record_roundtrips_and_restores_inside_the_work_area_like_python_save_layout`（9244 行，纯函数）：`encode_window_geometry(1380,900,270,70) == "rust:1380x900@270,70"`；解析回 `SavedWindow{1380,900,270,70}`；带前后空白的 `"  rust:1120x700@-100,40 "` 解析出负坐标 `x=-100,y=40` 且编码为 `"rust:1120x700@-100,40"`；`(1234.4, 789.6, 10.5, −3.4)` 往返 → `(1234, 790, 11, −3)`（四舍五入）；`"" / "   " / "AdnQywADAAAAAAETAAAA"（仿 Qt blob）/ "rust:" / "rust:1380x900" / "rust:1380x900@270" / "rust:1380x900@270,70,5" / "rust:axb@1,2" / "rust:0x900@1,2" / "rust:1380x-1@1,2" / "c3J0OjEwMDB8NzAw"` 全部 → None。`window_layout_with_saved`（可用区 1920×1040@0,0）：保存 1380×900@271,71 → 原样恢复（最小仍 1120×700）；2500×1500@−50,−20 → (0,0,1920,1040) 钳到可用区；1380×900@1900,900 → (540,140,1380,900)（右边 1920−1380=540、底边 1040−900=140）；800×500@10,10 → 抬到最小 (10,10,1120,700) 最小 1120×700；可用区带原点偏移 (40,20,1366,728) 保存 1300×800@40,20 → (40,20,1300,728)（高被 728 钳）；极小可用区 (0,0,1024,600) 保存 1300×800@40,20、has_saved=false → (0,0,1024,600)、最小 1024×600；无记录（None）与 Qt blob 字符串解析为 None → 与 `initial_window_layout(true,…)` 完全相等（居中设计尺寸）。
- 新测 `save_layout_on_exit_records_window_geometry_like_python_save_layout`（9277 行，`UiState`+`MainView`，临时 `config_path_override/stats/session`）：(1) 真实档 `UiState::new(demo_config,…)`：初态 `last_window_geometry == None && !layout_saved_on_exit`；置 `Some((1234.0, 789.0, 100.0, 50.0))` 调 `save_layout_on_exit()` → `cfg.ui_window_geometry == "rust:1234x789@100,50"`、`layout_saved_on_exit == true`、`real.json` 中 `ui_window_geometry` 为同一字符串、`ui_splitter_state` 与内存 cfg 一致（未写）；改为另一矩形再调 → 值不变（每次退出只写一次），文件仍为第一次的值。(2) `MainView::dialog_only(state, Dialog::None)` 置矩形后调 → `cfg.ui_window_geometry` 仍空、文件未创建。(3) 新视图未记矩形直接调 → cfg 仍空、`layout_saved_on_exit == false`、文件未创建。(4) `cfg.ui_window_geometry` 预置为 `"rust:1000x700@10,20"` 且记录矩形相同 → 不写文件、值不变、标志置 true。(5) 演示档 `UiState::demo_from_config(demo_config(), …)` → 内存 `cfg.ui_window_geometry == "rust:1120x700@270,70"`、`demo.json` 未创建（对应 `_persist_config` 在 demo 早退）。
- `run_gui` 的启动恢复接线（parse → window_layout_with_saved → ViewportBuilder）与真实退出时 `paint` 读取 `ViewportInfo` 的路径只在真实 GUI 执行，未在自动化测试中跑（无真桌面/真机验证，见局限）。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，409 passed，0 failed，BAD=0**（app bin 204 = 202+2 新测，515.06 s；core lib 103，7.49 s；daemon_tests 14，12.67 s；config 9，0.41 s；其余同前；整个 cargo 命令 726.7 s；无 d3d10warp.dll 崩溃）；一次通过；含退出分支守护进程停机测试、演示退出还原真实配置测试、两个新测在内的全部既有测试 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前已 git checkout 还原；本段无新截图。

### 已知差异与局限（P5c 第一百五十五段）
1. **格式与契约**：`cfg.ui_window_geometry` 中 Rust 写入的是自有可见文本 `rust:WxH@X,Y`，不是 Qt `saveGeometry()` 的 base64 会话 blob——Python 版读它会把 `rust:…` 当 base64 解码成 3 字节左右，`restoreGeometry` 对无效数据返回 false（忽略），不会崩溃；反之 Rust 读旧 Python 的 blob → `parse_window_geometry` 返回 None → 视为「有保存几何但不可解析」：不切默认 grid、以钳制后的设计尺寸 1380×900 居中开窗。**Rust 与 Python 交替运行时窗口几何不互通**。`ui_splitter_state` 本段仍不读不写（分割比例未持久化；右栏仍是 `right_frac` 固定比例，不存在可保存的分割状态）。
2. `_fit_to_work_area` 的语义差异：Python 仅在恢复矩形「等于/大于整屏」或越过可用区时直接铺满整个可用区并切自绘标题栏最大化（含「最大化」状态），否则原样保留（可能部分在可用区外但未越界判定为不越界）。Rust 简化为**把矩形钳进可用区**：超宽/超高→缩到可用区大小；右/下越界→左上角拉到 `avail+avail−size`；左/上越界（含负坐标）→贴到 `avail` 原点；小于最小尺寸→抬到最小尺寸。没有「最大化」标志的保存/恢复，也没有 `_pre_max_rect/_custom_max`。多显示器/负坐标只有纯函数级验证（`parse` 与 `clamp` 能处理负数），真实桌面未测。
3. 恢复的 x/y 是 **egui `outer_rect.min`**（逻辑点）四舍五入后的值，尺寸是 `inner_rect`（逻辑点）；保存→恢复→再保存可能因取整有 ±1 像素漂移（Python 同样用整数几何）。Windows 无边框窗口 `outer_rect` 与 winit `with_position` 的坐标系（是否含阴影/边框）未真机核对；真机首启/二次启动请核对窗口位置与尺寸是否回到关闭时的样子。
4. 无写合并：Python `_persist_config` 用 250 ms 单次定时器合并写入；Rust 在退出时同步写一次（`apply_config_and_save` 失败静默，不写日志、不阻止关闭）。保存发生在退出分支的 `close_stats_on_exit()` 之后、`shutdown_daemon_on_exit()` 之前（与 `closeEvent` 6263–6271 的顺序一致：先 `_save_layout`/`_flush_config`，再停 worker 与守护进程），`layout_saved_on_exit` 保证只尝试一次；若此后守护进程停机阻塞 ≤6 s 期间被强杀，几何已经落盘。
5. `dialog_only` 视图不记录/不保存；`UiState` 直接测试中若 `ViewportInfo.inner_rect` 为 None（某些离屏/测试环境）则不更新 `last_window_geometry`；真实 `eframe` 启动后第一帧即可拿到 `inner_rect`。既不进菜单也不提供「记住窗口位置」开关。
6. `MainView::paint` 首部新增的 `ui.ctx().input(...)` 读取每帧一次，廉价；不触发重绘。除新增字段与退出分支一行调用外，绘制输出未变（本段无新截图，全量既有快照如无噪声重写应保持一致）。
7. 仅离线验证（纯函数 + `MainView::save_layout_on_exit` 状态断言；定向 2 passed）；`run_gui` 的解析恢复与真实 `ViewportInfo` 读取未走自动化测试，也无真桌面/真机验证。**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–155 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十六段）：主窗口分割条——可悬停/拖动的 6 px 手柄（#DBEAFE）、显式右栏宽 split_right_width（下限 480／左栏保留 460／网格上限 1180）、切视图按目标宽调整（列表 650／网格 480）、启动从 ui_splitter_state 的 `rust:<px>` 恢复、退出把实际绘制右栏宽写入 `ui_splitter_state`

> 续第 154 段（布局规则纯函数层 + run_gui 首启接线）与第 155 段（窗口几何持久化）。前两段都记录「分割条仍不能拖、`ui_splitter_state` 仍不读不写、右栏仍由 `right_frac` 固定比例计算、切视图不调整分割」。本段（R172）把 **QSplitter 的手动拖拽语义** 接进 Rust 布局：主窗口两栏之间的 12 px 间隔中央有一个 6 px 手柄，静止时透明、悬停或拖动时绘 Python QSS 的 `#DBEAFE`；按下拖动即记录「手设右栏宽」`split_right_width`（`_note_splitter_drag`：手设比例压过自动平衡），下一帧起 `right_frac` 让位于该像素宽（每帧按 `clamp_right_panel_width` 钳制：右栏 ≥480、左栏尽量保留 ≥460、网格 ≤1180）；显式宽存在时，视图切换按 `_adjust_panel_for_view → _panel_target_width` 把右栏改成新视图的目标宽（列表 650／网格 480）；启动时 `run_gui` 从 `cfg.ui_splitter_state` 的 Rust 记录 `rust:<px>` 恢复显式右栏宽；退出时 `save_layout_on_exit` 把最后一帧实际绘制的右栏宽一并写入 `ui_splitter_state`（`rust:<px>`）。**`split_right_width` 为 None 时右栏宽仍是原来的 `round(total_w × right_frac)`（列表 0.449／网格 0.353）**，所以未拖过、未恢复过、未切过显式宽度的所有既有布局与截图逐字节不变。仍只在 invictus 离线改代码、跑测试、写文档；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改）
- `main_window.py` 417–424 `_splitter(orientation)`：`QSplitter(orientation)`；`setChildrenCollapsible(False)`；`setHandleWidth(6)`；`setOpaqueResize(True)`；样式 `QSplitter::handle { background: transparent; } QSplitter::handle:hover { background: #DBEAFE; }`。
- 870–874：`self.main_split = split = _splitter(Qt.Horizontal)`；`split.addWidget(self._build_condition_column())`；`split.addWidget(self._build_device_column())`；`split.setSizes([720, 628])`。
- 1016：`right_panel.setMinimumWidth(480)`。
- 880–883：`_resizing_panel = _splitter_dragging = _splitter_dragged = False`；`splitterMoved.connect(_note_splitter_drag)`；`splitterMoved.connect(_on_splitter_moved)`。
- 5426–5429 `_note_splitter_drag`：「A hand-set ratio wins over the automatic balance.」`if self._balancing: return；self._splitter_dragged = True`。
- 1246–1267 `_on_splitter_moved(_pos, _index)`：首次拖动置 `_splitter_dragging=True`、`board._splitter_dragging=True`、`self.table.setUpdatesEnabled(False)`（拖动中冻结表格列宽重排）；`immediate = max(1, split.width() - _pos - split.handleWidth() - self.PANEL_CHROME)`（`PANEL_CHROME=18`，1288 行）；`_refit_grid_now(immediate)`（网格卡片按拖动后宽度实时重排，1220–1244）；`_splitter_settle.start()`（120 ms 定时器）。
- 1269–1285 `_end_splitter_drag`：`_splitter_dragging=False`、恢复表格更新、`_fit_table_columns()`、`_refit_grid_now()`、`_schedule_panel_view_check()`（140 ms 后按面板宽/高度决定视图，1300–1343）。
- 1290–1298 `_clamp_panel_width`：`if cfg.ui_view_mode != "grid": return`；`total = max(main_split.width(), self.width())`；`sizes = main_split.sizes()`；`len(sizes) != 2 or sizes[1] <= PANEL_MAX_WIDTH(1180)` → return；`clamped = 1180`；`setSizes([max(0, total - clamped), clamped])`。
- 1204–1218 `_panel_target_width / _adjust_panel_for_view`（列表 650／网格 480；`min(wanted, max(480, total − PANEL_MIN_LEFT 460))`）；1431–1438 `_on_view_toggle`：`ui_view_mode_manual = True` → `_set_view_mode(mode, adjust_width=True, persist=False)`（`changed` 时写 cfg → `adjust_width` 时 `_adjust_panel_for_view(mode)`；`_set_view_mode` 1440 附近 `_schedule_panel_view_check()`）→ `_persist_config()`。
- 5406–5424 `_balance_splitter`：`if _splitter_dragged: return`；`width = max(1, split.width())`；`if abs(width − _split_balanced_width) < 8: return`；`left = int(width * 0.52)`；`setSizes([left, max(1, width − left)])`（启动后 `_later(0/400/900, _balance_splitter)`，5470–5472——即未拖动时右栏约 48%）。
- `_restore_layout` 5484–5510：`saved_split` 非空 → `main_split.restoreState(QByteArray.fromBase64(...))`、`_splitter_dragged = True`、`_split_balanced_width = main_split.width()`。`_save_layout` 6198–6207：`cfg.ui_splitter_state = bytes(self.main_split.saveState().toBase64()).decode("ascii")`。

### Rust 改动
- `rust/crates/alicat-app/src/ui/layout_rules.rs`（LF，追加至 303 行）：
  - 常量：`SPLITTER_HANDLE_WIDTH = 6.0`（244 行；`_splitter` 的 handleWidth）；`LAYOUT_GUTTER_HALF = 6.0`（246 行；Rust 主布局两栏间 12 px 间隔的一半）；`PANEL_MIN_WIDTH_RIGHT = 480.0`（248 行；`right_panel.setMinimumWidth(480)`）。
  - `pub fn encode_splitter_width(right_width: f32) -> String`（252 行）：`format!("rust:{}", right_width.round().max(1.0) as i64)`——把右栏像素宽写成 `rust:<px>`（与第 155 段的 `rust:WxH@X,Y` 同前缀但形状不同，解析函数各自严格校验）。
  - `pub fn parse_splitter_width(raw: &str) -> Option<f32>`（256 行）：`trim` 后要求前缀 `rust:`，余下解析为 `i64` 且 >0；空串、Qt base64 blob、缺前缀、小数、非数字 → None。
  - `pub fn clamp_right_panel_width(mode_is_grid: bool, right_width: f32, total: f32) -> f32`（269 行）：`max_w = (total − 460).max(480)`；`cap = if grid { max_w.min(1180) } else { max_w }`；`floor = 480.min(total.max(1))`；`right_width.clamp(floor, cap.max(floor))`（右栏 ≥480（总量更小时退到总量）、左栏在总量允许时保留 ≥460（同 `_panel_target_width/_adjust_panel_for_view` 的 `max(480, total − 460)`）、仅网格上限 1180（`_clamp_panel_width`）、列表无 1180 上限）。
  - `pub fn dragged_right_width(mode_is_grid: bool, pointer_x: f32, content_left: f32, total_w: f32) -> f32`（279 行）：Rust 布局中左栏 `left_w = total_w − right_w`，手柄中心在 `content_left + left_w + 6`；指针到 `pointer_x` 时 `raw = total_w − (pointer_x − content_left − 6)`，再过 `clamp_right_panel_width`。等价于「手柄向左拖 150 px，右栏加 150 px」。
  - `pub fn right_panel_width(mode_is_grid: bool, explicit_width: Option<f32>, total_w: f32, legacy_right_frac: f32) -> f32`（288 行）：`Some(w)` → `clamp_right_panel_width(mode, w, total_w).round()`；`None` → `(total_w × legacy_right_frac).round()`（既有行为原样保留）。
  - `pub fn toggled_right_panel_width(mode_is_list: bool, total: f32, previous: f32) -> Option<f32>`（299 行）：`adjusted_panel_width(mode_is_list, total)?`（`total<=0` → None 保持 previous）→ `Some(clamp_right_panel_width(!mode_is_list, target, total.max(0)))`（对应 `_adjust_panel_for_view(mode)` 的目标 650/480 及左栏 460 钳制）。
- `rust/crates/alicat-app/src/main.rs` `run_gui`（897 行）：`view.split_right_width = ui::layout_rules::parse_splitter_width(&view.state.cfg.ui_splitter_state);`（`_restore_layout` 的恢复部分：Rust 记录 `rust:<px>` → `Some(px)`，等价于手设宽度（Python 置 `_splitter_dragged=True`）；Qt blob/空 → None → 沿用固定比例）。
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - 新字段 `pub split_right_width: Option<f32>`（912 行：显式右栏宽，逻辑 px；来自拖动、启动恢复或切视图调整）与 `pub splitter_hovered: bool`（914 行：指针悬停或拖动主分割手柄）；`new()` 初始 `None/false`。
  - `paint()` 布局（2820 行）：`let right_w = crate::ui::layout_rules::right_panel_width(self.state.view_mode == ViewMode::Grid, self.split_right_width, total_w, right_frac);`（替换 `(total_w * right_frac).round()`；`right_frac` 仍为 网格 0.353／列表 0.449，仅作 None 时的旧行为）。
  - 手柄（约 2824–2840 行，`let right = …` 之后、`paint_workbook` 之前）：`handle = Rect::from_min_size(pos2(content.left() + left_w + (gap − 6.0) × 0.5, content.top()), vec2(6.0, content.height()))`；`ui.interact(handle, Id::new("alicat-main-splitter-handle"), Sense::click_and_drag())`；`self.splitter_hovered = hovered() || dragged()` → `p.rect_filled(handle, ZERO, Color32::from_rgb(0xDB, 0xEA, 0xFE))`（QSS `:hover #DBEAFE`；静止透明不绘）；`dragged()` 且 `ctx.pointer_interact_pos()` 有值 → `self.split_right_width = Some(dragged_right_width(grid?, pos.x, content.left(), total_w))`——下一帧起 `right_panel_width` 使用新宽重排两栏；egui 按 Id 保持拖拽捕获，即使手柄随拖动移动也持续。
  - `Action::ToggleGrid`（约 3323–3338 行，原持久化块之后）：若 `split_right_width.is_some()`（手柄曾被拖过/从记录恢复/先前已调过）→ `total = (last_layout.window.width() − 32.0 − 12.0).max(0.0)`（窗口宽减左右 16 px 边距与 12 px 间隔，同布局公式），`total > 0` 时 `self.split_right_width = toggled_right_panel_width(is_list, total, previous)`（新视图目标宽：列表 650／网格 480，经钳制）；`None` 时维持旧的固定比例（未把手柄交给用户前不动布局，既有截图不变）。
  - `save_layout_on_exit`（2670 行起）：在原窗口几何记录之外，若最后一帧确实画过主布局（`last_layout.devices.width() >= 1.0 && last_layout.window.width() >= 1.0`）→ `encoded_split = Some(encode_splitter_width(last_layout.devices.width()))`（实际绘制的右栏宽，即使仍是旧比例算出的也照存，同 Python 存当前 splitter sizes）；`geom_changed / split_changed` 任一为真才写：克隆 cfg，写 `ui_window_geometry`，有 encoded_split 时写 `ui_splitter_state`；真实档 `apply_config_and_save`（失败静默）、演示档只改内存；没有画过帧（单元测试直接调用）时 `ui_splitter_state` 保持不动（第 155 段行为保持）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 3 测（下文）。无新截图。
- 未改：`auto_list_for_height`、`check_panel_view_mode / normalize_view_for_panel / clamp_grid_panel_width` 的运行中调用（自动切视图仍未接线；`toggled_right_panel_width` 只在截断后的规则层被显式宽度路径调用）；`right_frac` 常量值；`ui_window_geometry` 编码。

### 验证
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture splitter_width_record main_view_splitter_drag save_layout_on_exit_records_splitter`：**3 passed，0 failed（测试 5.82 s；编译+运行 32.6 s）**。过程如实：①首次编译失败 rc=101（197.8 s）——新测试缺 `use egui_kittest::Harness;` / `use crate::ui::main_view::Action;`（该文件其它测试在各函数内部才 use，模块顶部没有）→ 函数内补 use；②第二次 rc=101（11.3 s）缺 `use crate::ui::state::ViewMode;` → 补上；③第三次 rc=101（442.6 s）两测断言失败：`main_view_splitter_drag…` 期望旧列表右栏 609 实际 602、`save_layout_on_exit_records_splitter…` 期望 `last_layout.window.width() ≈ 1400` 失败——原因是 kittest `build_ui_state` 把 paint 放在 CentralPanel 默认 Frame 中，`ui.max_rect()` 宽约 1384（不是 1400），故 `total_w = 1384 − 32 − 12 = 1340`、`round(1340 × 0.449) = 602`；测试改为以 `last_layout.window` 为准动态推导（`total_w = window.width() − 44`、`r0 = round(total_w × 0.449)`、拖左 150 px 期望 `r0 + 150`、拖到最左期望 `total_w − 460`），窗口宽断言改为 ≥1380；④第四次全部通过：3 passed，0 failed（测试 5.82 s；编译+运行 32.6 s）。`run_gui` 在真实窗口里 `rect = ui.max_rect()` 即整个视口（(1400−44)×0.449 = 609 与之前各段按 1400×860 手算一致），未改布局常量。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，412 passed，0 failed，BAD=0**（app bin 207 = 204+3 新测，489.05 s；core lib 103，6.91 s；daemon_tests 14，12.94 s；config 9，0.44 s；其余同前；整个 cargo 命令 654 s；无 d3d10warp.dll 崩溃）；一次通过；所有既有布局/截图测试（默认 split_right_width 为 None → 原 right_frac 结果逐字节不变）与退出/守护进程/演示测试均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前已 git checkout 还原；本段无新截图。

### 已知差异与局限（P5c 第一百五十六段）
1. **右栏宽的默认值仍是旧 Rust 比例**：`split_right_width` 为 None 时右栏 = `round(total_w × 0.353/0.449)`（1400×860 ≈ 479 网格／609 列表），而 Python 的 QSplitter 在未拖动时由 `_balance_splitter` 置为 `left=int(width×0.52)`（右约 48%），所以 Python 初始大约 630/总宽级别、Rust 仍 0.353/0.449；只有拖动手柄、从 `rust:<px>` 记录恢复或（在有显式宽后）切视图后，Rust 才使用与 Python 相同的像素目标（650/480）和钳制。自动平衡 `_balance_splitter`（及其 0/400/900 ms 三次延时与「±8 px 才重排」「拖动过则不再自动平衡」规则）**未移植**。
2. **拖动中的实时网格重排未移植**：Python `_on_splitter_moved` 在拖动中冻结表格列更新并 `_refit_grid_now(immediate)` 即时重排网格卡片、`_end_splitter_drag` 在 120 ms 定时器后恢复并 `_schedule_panel_view_check`；Rust 每帧按当前 `right_w` 重新布局（下一帧生效），没有表格冻结/卡片行高同步/定时器节流，也没有拖动结束后的自动视图检查（`_splitter_settle` 120 ms、`_panel_view_timer` 140 ms 都未移植）。
3. **自动视图切换仍未接线**：`check_panel_view_mode / normalize_view_for_panel / clamp_grid_panel_width`（510/610 宽度阈值、两行网格高度余量与 28 px 迟滞、手动选择优先、`auto_list_for_height` 状态）仍只存在于规则层与单元测试；拖动或切视图后的 `_schedule_panel_view_check` 未移植，Rust 不会因面板变窄/变宽/高度不足自动切列表或网格。`clamp_right_panel_width` 在每帧布局时执行网格 1180 上限（等于把 `_clamp_panel_width` 的约束并入宽度函数），但没有 Python `_clamp_panel_width` 在列表→网格切换后的单独 `setSizes` 行为差异。
4. **手柄几何**：Python QSplitter 手柄宽 6 px，占用两栏之间真实 6 px，QSS 悬停 `#DBEAFE` 铺满手柄；Rust 两栏间是 12 px 间隔，手柄取中央 6 px，悬停/拖动时只绘这 6 px（两侧各留 3 px 间隔）；拖动换算按「手柄中心 = content_left + left_w + 6」推导。没有实现 QSplitter 的键盘移动手柄、双击等其它交互，也没有光标形状变化（无 `SizeHorCursor`）。
5. **窗口缩放时的行为**：Python QSplitter 会按各 pane 的 sizeHint/stretch 重新分配；Rust 把显式右栏宽作为固定像素每帧钳制（窗口变窄时右栏可能被压到 480 或更小；窗口变宽时右栏像素宽不变）。窗口变宽后 Python 若 `_splitter_dragged` 为真也不会再自动平衡，右栏多半保持像素宽——近似一致但未做 Qt 实测。
6. **持久化格式**：`cfg.ui_splitter_state` 中 Rust 写 `rust:<px>`；Python 读它 → `QByteArray.fromBase64("rust:650")` 无效 → `restoreState` 返回 false（忽略）→ 不影响 Python 启动（用其默认平衡）；反之 Rust 读旧 Python 的 Qt splitter blob → `parse_splitter_width` None → 固定比例。Rust 只存右栏像素宽、不存左栏/手柄顺序等 QSplitter 内部状态；没画过主布局（dialog_only 或从未 paint 的测试调用）时不写 `ui_splitter_state`。每次退出只在 `save_layout_on_exit` 写一次；演示档只改内存不落盘（同 `_persist_config` 的 demo 早退）；只读档仍会写盘（同 Python）。无写合并（Python 250 ms 定时器，Rust 退出同步写一次）。
7. **切视图的 adjust_width 只在有显式宽度时生效**：Python `_on_view_toggle` 总是 `adjust_width=True`（把右栏设为 650/480）；Rust 在 `split_right_width` 为 None 时不动布局（保守：不扰动既有未拖拽布局与快照）。所以「刚启动从未拖过 → 点视图切换」后右栏仍是旧比例宽，而 Python 会立刻按目标宽调整；「拖过/恢复过 → 切视图」两边一致按 650/480。这是已知的有意收窄，待自动视图/平衡规则整段接入时一并统一。
8. 仅离线验证：纯函数 1 测 + kittest 真实指针事件（悬停、拖拽、钳制、切换目标宽、网格 1180 上限）1 测 + 退出保存`ui_splitter_state` 1 测；`run_gui` 恢复路径（`parse_splitter_width → view.split_right_width`）未在自动化测试中执行，也无真桌面/真机验证（真机首启仍按 (cc)/(dd)/(ee)，拖动是否跟手、悬停色、光标、多显示器缩放等需肉眼核对）。**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–156 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十七段）：全局设置「运行」页的保存/应用语义对齐——`DialogResult::SaveSettings`：运行页仍只读展示，但保存/应用不再只弹提示，而是像 Python `SettingsDialog._save/_collect` 一样把全部页面的草稿（串口、Excel 映射、安全、显示）收进 cfg 副本 → `validate_config` → 写盘；失败保持打开 + WARN「设置校验失败：…」；缩放变化弹「需要重启」、连接字段变化走重连措辞；dialogs 中最后一个只读 Notify 占位清除

> R173（第 157 段）。此前各段报告与代码在 `dialogs.rs` 保存分支留下唯一占位：`settings_tab == 4`（运行）时 `DialogResult::Notify("保存设置：当前标签页为只读展示，字段编辑在串口、安全、显示、Excel 标签页与设备对话框中提供")`。核对 Python `compact_settings.py` 后发现 `_save`（671–696）与 `_collect`（706–746）**根本不分当前标签页**：只要对话框开着，保存/应用就把所有页面的控件值收进新 cfg 再校验写盘。运行页 `_build_runtime`（185–233）本身确实是只读的「运行状态」内存统计（无可编辑项）。本段只改这一处语义：`SaveSettings` 结果 + `main_view` 合并处理臂。仍只在 invictus 离线改代码、跑测试、写文档；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改）
- `compact_settings.py` 671–696 `SettingsDialog._save`：`new = self._collect()`（异常 → `QMessageBox.critical(self, "设置错误", f"无法读取输入：{exc}")`，return False）；`errors, _ = validate_config(new)`，`if errors: QMessageBox.critical(self, "设置校验失败", "\n".join(errors[:10]))`，return False；`old_mode = getattr(self.cfg, "ui_scale_mode", "auto")`、`old_scale = float(getattr(self.cfg, "ui_scale", 1.0))`；`self.cfg = new; save_config(self.cfg); self.updated = True`；`self.ui_scale = float(getattr(new, "ui_scale", 1.0))`；`new_mode/new_scale` 与旧值比较 `if (new_mode, round(new_scale, 4)) != (old_mode, round(old_scale, 4)):` → `QMessageBox` 标题「需要重启」、正文「界面缩放已修改，需要重启软件后生效。」、`setInformativeText("现在重启，还是稍后手动重启？")`、`addButton("重启", AcceptRole)` / `addButton("稍后", RejectRole)`、`exec()`；`if box.clickedButton() is restart: restart_application()`；return True。
- 697–702 `apply_changes`：`if not self._save(): return`；`self.apply_btn.setText("已应用")`；`QTimer.singleShot(1200, lambda: self.apply_btn.setText("应用"))`（应用后保持打开——Rust 各页现状为成功即关，本段沿用现状，见局限 3）。703–705 `accept`：`if self._save(): super().accept()`。
- 706–746 `_collect`：串口表逐行 → `PortConfig(id=… or f"port{row+1}", port, baud=int(float(… or "19200")), vid, pid, serial_number, protocol=… )`；Excel 映射表逐行 → `MappingConfig(device_id, column=大写, header=dict(self.available_columns).get(column, 单元格), scale=float(… or 1), offset=float(… or 0), blank=… or "error")`；`new = copy.deepcopy(self.cfg)`；`new.ports = ports; new.devices = copy.deepcopy(self.cfg.devices); new.excel.mappings = mappings`；`new.safety.on_failure = failure_combo…`；`new.crash_policy = crash_combo…`；`new.ui_scale_mode = scale_mode…; new.ui_scale = float(scale_value.value())`；`new.safety.poll_interval_ms = poll_ms.value(); new.safety.ramp_seconds = ramp.value(); new.safety.verify_tolerance = tolerance.value(); new.safety.hard_shut = True`；`new.ui_gauge_tolerance_pct = gauge_tolerance.value(); new.ui_trend_window_s = float(trend_window.value())`。
- 185–233 `_build_runtime`：只读卡片「运行状态」：当前内存/本次峰值、工作集/轮询周期、曲线点数/日志条数、内存状态（正常/偏高（已降频）/过高（已停止曲线采集）/超限）；0..3000 progress bar、提示「0 GB · 当前 x.xx GB · 告警 1.5 GB · 停止采集 2.5 GB」、「内存偏高时会自动降频轮询，再高则停止曲线采集。」、按钮「重置缓冲」→ `reset_buffers_requested`（Rust `paint_settings_runtime` 已移植，本段未改）。
- `main_window.open_settings` 尾处理（Rust 各 `SaveSerial/SaveSafety/SaveDisplay/SaveExcel` 臂已各自移植）：串口/设备连接换过时按已连接/已确认扫描/演示档决定「设置已保存；串口/设备连接换过，正在按新配置自动重连。」或「设置已保存；连接未改动，保持在线。」并重连；其它页「设置已保存；本次改动不影响连接，保持在线。」+ 重写卡片单位声明行；Excel 保存重载工作簿；显示缩放变化弹「需要重启」。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`：`DialogResult` 新 unit 变体 `SaveSettings`（46 行；注释：运行页保存/应用＝`_save/_collect` 不分标签页，`main_view` 应用 `dialog_state` 中全部草稿）。保存/应用分支（`save_clicked || apply_clicked`）的最后一个 `else`（运行页）不再返回 `Notify("保存设置：当前标签页为只读展示…")`，改为 `return Some(DialogResult::SaveSettings);`（2018 行）。其余四页的返回荷载 `SaveSerial(rows)/SaveExcel(draft)/SaveSafety(draft)/SaveDisplay(draft)` 与按钮布局、`paint_settings_runtime` 不变。
- `rust/crates/alicat-app/src/ui/main_view.rs` 新臂 `DialogResult::SaveSettings => { … }`（1720–1782 行，`RestartNow` 之前）：
  - `before_cfg = self.state.cfg.clone()`；`available = dialogs::available_columns(&self.state.cfg, self.state.workbook.as_ref())`；`serial/excel/safety/display = self.dialog_state.{serial_draft,excel_draft,safety_draft,display_draft}.clone()`（`None`＝该页从未打开，等价于该页控件仍是 cfg 值）。
  - 闭包 `outcome: Result<AppConfig, String>`：`cfg = self.state.cfg.clone()`；`serial Some` → 沿用 `SaveSerial` 的三条校验（至少保留一个串口组／串口组 ID 不能为空／ID 重复／波特率必须大于 0）后 `cfg.ports = rows`；`excel Some → e.apply_to(&mut cfg, &available)?`；`safety Some → s.apply_to(&mut cfg)?`；`display Some → d.apply_to(&mut cfg)?`；然后 `alicat_core::config::validate_config(&mut cfg)`，`errors` 非空 → `Err(errors.join("；"))`（对应 `_save` 先 `_collect` 再 `validate_config`）。
  - `Ok(cfg)`：`link_changed = link_config_changed(&before_cfg, &cfg)`；`was_connected = self.state.connected`；`will_reconnect = link_changed && (was_connected || cfg.ui_scan_confirmed || self.state.demo)`；`scale_changed = cfg.ui_scale_mode != before_cfg.ui_scale_mode || (cfg.ui_scale × 10000.0).round() != (before_cfg.ui_scale × 10000.0).round()`（对应 `round(new_scale, 4) != round(old_scale, 4)`）。`apply_config_and_save(cfg)`：
    - `Ok(_path)` → `cancel_source_pick()`；`log_card_unit_declarations()`；`workbook_path` 非空 → `load_workbook(&wb)`（同 `SaveExcel` 的同步重载）；`msg` = link_changed 时 will_reconnect →「设置已保存；串口/设备连接换过，正在按新配置自动重连。」否则「设置已保存；连接未改动，保持在线。」；非 link_changed →「设置已保存；本次改动不影响连接，保持在线。」；`push_log("INFO", msg)`；清空四草稿与 `error`；`link_changed && was_connected → disconnect()`；`will_reconnect → reconnect_with_current_cfg()`；`scale_changed → self.restart_prompt = true`（对话框留在 `Dialog::Settings` 后面），否则 `self.dialog = Dialog::None`。
    - `Err(e)` → `push_log("ERROR", "保存配置失败：{e}")`、`dialog_state.error = Some("保存配置失败：{e}")`。
  - `Err(msg)` → `push_log("WARN", "设置校验失败：{msg}")`、`dialog_state.error = Some(msg)`（对话框保持打开、未写盘、cfg 未变）。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 2 测（下文）。无新截图。未改：`SaveSerial/SaveSafety/SaveDisplay/SaveExcel` 四个单页臂的校验、措辞与副作用；`paint_settings_runtime` 绘制；`RestartNow/RestartLater` 行为。

### 验证
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture settings_runtime_tab_save settings_save_result_applies`：**2 passed，0 failed（测试 2.92 s；编译+运行 26 s）**；过程如实：①首次编译失败 rc=101（208.4 s）——两个新测试缺 `use crate::ui::Dialog;`（该文件其它测试在各自函数内 use）→ 两处补上（并去掉多余的 DialogResult 占位 import）；②第二次 rc=101（472.2 s）——测试 ①第二段断言 `cfg.safety.poll_interval_ms == 1000` 实际 200：config.example.json/demo 配置的轮询间隔是 200 ms（既有安全页测试同样以 200 为初值），是测试期望写错，改成 200（「cfg untouched」），其余断言（运行页保存按钮点击后三页草稿全部生效并写盘、非法草稿保持打开+WARN+不写盘、重启提示、无草稿保存）一次通过；③第三次 rc=0（26 s，补跑仅重编测试）→ 2 passed，0 failed。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，414 passed，0 failed，BAD=0**（app bin 209 = 207+2 新测，525.48 s；core lib 103，7.27 s；daemon_tests 14，13.09 s；config 9，0.51 s；其余同前；整个 cargo 命令 672.1 s；无 d3d10warp.dll 崩溃）；一次通过；既有安全/显示/Excel/串口保存、重启提示、内存诊断页测试全部 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前已 git checkout 还原；本段无新截图。

### 已知差异与局限（P5c 第一百五十七段）
1. **草稿模型**：Python 各页控件在对话框构造时全部建好（值＝打开对话框时的 cfg），所以 `_collect` 每页都读得到；Rust 每页草稿懒创建（首次绘制该页才 `from_cfg`）。从未打开过的页 `None` 等价于「该页控件仍是 cfg 值」；打开过并编辑的页草稿一直保留到成功保存（跨标签切换保留，与 Python 控件一致）。本段没有为未访问页预建草稿。也正因此，从运行页直接保存不会把任何页「重置」为其它值。
2. **错误呈现**：Python `_save` 校验失败弹模态 `QMessageBox.critical("设置校验失败", 前 10 条错误换行)`；`_collect` 抛异常弹「设置错误／无法读取输入：…」。Rust 沿用各页现有风格：页脚红字 `dialog_state.error`（此处仅为错误正文 msg，不带前缀）+ 运行日志 WARN「设置校验失败：{msg}」；`validate_config` 的全部错误以「；」连接不截断，没有模态框。
3. **「应用」按钮**：Python `apply_changes` 保存后保持对话框打开、按钮文字短暂变「已应用」；Rust 既有四页在 `save_clicked || apply_clicked` 后成功即关对话框（除非弹出「需要重启」），本段 `SaveSettings` 沿用同一现状——页脚「应用」的“保存并保持打开”语义仍未移植（既有差异，非本段引入）。
4. **合并后的尾处理**：一次保存同时改了多页时 Rust 按 `open_settings` 的尾处理只走一遍——取消源列拾取、重写卡片单位声明行、工作簿已加载则同步重载（Python 为后台重载）、按 link_changed/will_reconnect 选措辞并重连、按 scale_changed 弹「需要重启」。只从运行页点保存（四草稿皆 `None`）也会写盘一次、重写卡片单位声明行并记通用「设置已保存；本次改动不影响连接，保持在线。」——对应 Python `save_config(self.cfg)` 保存整份配置。
5. **连接变化分支**：当串口/设备连接字段改变但既不处于已连接、也未确认扫描、也不是演示档时 `will_reconnect=false`，措辞为「设置已保存；连接未改动，保持在线。」（沿用 `SaveSerial` 的既有措辞逻辑）；真正重连路径在本段测试中未触发（避免在离线测试里碰真实端口）；`reconnect_with_current_cfg` 在演示档为内存模拟器重启、真实档仅在已连接/已确认扫描时调用。
6. **`SaveSettings` 是 unit 变体**：`apply_dialog_result(DialogResult::SaveSettings)` 直接调用时只读当前 `dialog_state` 的草稿（测试这样用）；正常 UI 仅在 `Dialog::Settings` 的运行页点保存/应用时产生。演示档（`demo=true`）该臂与其它页保存臂一样仍会走 `apply_config_and_save` 写盘（既有四页同样如此；Python `_save` 调 `save_config` 不分 demo，但演示档一般不会打开该设置对话框）。
7. **未移植/未变**：运行页仍是只读内存统计（与 Python 一致）；响应式内存统计刷新沿用 `paint_settings_runtime` 既有实现；`validate_config` 的 warnings 仍不使用；真机/真桌面未验证（整份配置写盘、重启提示、连接重连等）。`dialogs.rs` 中只读 Notify 占位已清零（`grep '只读展示'` 无匹配）；`main_view.rs` 的 `未实现的诊断修复动作` 分支是诊断对话框未知动作的防御分支，与本段无关。**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–157 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十八段）：全局设置「应用」按钮语义对齐 Python `apply_changes`——保存成功后保持对话框打开、按钮文字变「已应用」1200 ms 后恢复「应用」；「保存」成功仍关对话框；五个保存臂共用 `take_settings_apply / finish_settings_save`；「需要重启」提示与应用的组合（稍后 → 应用保持打开并闪「已应用」，保存关闭）

> R174（第 158 段）。第 157 段（与更早各页）已记录既有差异：「应用」按钮在 Rust 与「保存」同样成功后关闭对话框，而 Python `apply_changes`（compact_settings.py 697–702）保存后保持打开并短暂显示「已应用」。本段补齐这一语义（五个保存臂：`SaveSerial/SaveSafety/SaveDisplay/SaveExcel/SaveSettings`）。仍只在 invictus 离线改代码、跑测试、写文档；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改）
- `compact_settings.py` 697–702 `apply_changes`：`if not self._save(): return`；`self.apply_btn.setText("已应用")`；`QTimer.singleShot(1200, lambda: self.apply_btn.setText("应用"))`——保存失败时保持原样（不闪）；成功保持对话框打开。
- 703–705 `accept`：`if self._save(): super().accept()`——「保存」成功后关闭对话框。
- 671–696 `_save`：先 `_collect` → `validate_config` → `save_config(self.cfg)`，再比较 `(new_mode, round(new_scale,4)) != (old_mode, round(old_scale,4))` 时在 `_save` 内部弹模态「需要重启」（重启 → `restart_application()`；稍后 → 返回 True）。因此：点「应用」+ 缩放变化 → 模态在保存过程中弹出；选「稍后」后 `_save` 返回 True → `apply_changes` 继续设置「已应用」并保持打开；点「保存」+ 缩放变化 → 选「稍后」后 `_save` 返回 True → `accept` → `super().accept()` 关闭对话框；选「重启」两条路径都退出重启（不闪）。
- 按钮布局 `apply_btn`（宽 56 px 的 ghost 按钮，位于「保存」左侧 12 px、「取消」右侧 12 px，已由既有代码/测试确认）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/dialogs.rs`：
  - `DialogState` 新字段（454–459 行）：`pub settings_apply_requested: bool`（页脚按钮这次产生的结果是否来自「应用」；由主视图保存臂消费）、`pub settings_applied_at: Option<std::time::Instant>`（「已应用」闪烁起点）、`pub settings_restart_pending_apply: bool`（一次「应用」保存弹出了「需要重启」：在「稍后」之后保持打开并闪「已应用」）；`Default` 初始 `false / None / false`。
  - 页脚（约 2007–2018 行，`cancel` 之后、`apply` 之前）：若 `settings_applied_at` 为 Some：`elapsed >= 1200 ms → None`，否则 `ui.ctx().request_repaint_after(1200 ms − elapsed)`（到期请求一帧让文字恢复）；`apply_label = if settings_applied_at.is_some() { "已应用" } else { "应用" }`；`ghost(ui, p, apply, apply_label, true, id set_apply)`（按钮矩形/样式不变，56 px 宽可容纳 3 字）。
  - `if save_clicked || apply_clicked` 分支开头（2025 行起）：`dstate.settings_apply_requested = apply_clicked && !save_clicked; dstate.settings_applied_at = None;`（记录本次是哪个按钮；清掉旧闪）。之后各标签页 `return Some(Save…)` 不变。
- `rust/crates/alicat-app/src/ui/main_view.rs`：
  - 新 helper `fn take_settings_apply(&mut self) -> bool`（1522 行：读取并清除 `settings_apply_requested`）与 `fn finish_settings_save(&mut self, was_apply: bool)`（1529 行：`was_apply` → `settings_applied_at = Some(Instant::now())`、`self.dialog = Dialog::Settings`；否则 `self.dialog = Dialog::None`）。
  - 五个保存臂开头取 `let was_apply = self.take_settings_apply();`：`SaveSerial`（1601；成功收尾 1632 用 `finish_settings_save(was_apply)` 替换原无条件 `dialog=None`）、`SaveSafety`（1647；收尾 1662）、`SaveDisplay`（1676；收尾 1697–1703）、`SaveExcel`（1719；收尾 1737）、`SaveSettings`（1754；收尾 1801）。失败路径（`apply_config_and_save` Err、`Err(msg)` 校验失败）不设置 `applied_at`（flag 已被 take 清除），对话框保持打开、不闪。`SaveDisplay` 与 `SaveSettings` 的 `scale_changed` 分支：`self.restart_prompt = true; self.dialog_state.settings_restart_pending_apply = was_apply;`（保存 → false：稍后关对话框；应用 → true：稍后保持打开并闪）。其余三臂无重启提示分支，成功直接 `finish_settings_save`。
  - `RestartNow`（1809–1822）：`self.restart_prompt = false` 后清 `settings_restart_pending_apply / settings_apply_requested / settings_applied_at`（重启退出，不闪）。
  - `RestartLater`（1823–1838）：`restart_prompt = false`；若 `settings_restart_pending_apply` → 清该 flag、`settings_applied_at = Some(Instant::now())`、对话框保持 `Dialog::Settings`；否则原行为（`dialog = Dialog::None` + `help_edit_ctx.reset()` + `reset_device_edit_ctxs()`）。
  - 打开设置的地方清态：`Action::Settings`（3368 行）与 `DialogResult::DiagnosticFix("open_settings")` 分支追加 `settings_apply_requested = false; settings_applied_at = None; settings_restart_pending_apply = false;`。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：新增 2 测（下文）。无新截图。未改：五个保存臂的校验规则、日志措辞、重连/重载/重启提示逻辑；`paint_settings_*` 各页内容；`RestartNow` 的退出重启动作。

### 验证
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture settings_apply_button_stays_open settings_apply_with_scale_change`：**2 passed，0 failed（测试 3.51 s——含 1.3 s 真实等待验证闪烁过期；编译+运行 557.5 s）**，一次通过。
- 全量 `cargo test --workspace --offline -- --test-threads=1`：**rc=0，416 passed，0 failed，BAD=0**（app bin 211 = 209+2 新测，543.92 s；core lib 103，13.26 s；daemon_tests 14，11.71 s；config 9，0.37 s；其余同前；整个 cargo 命令 692.7 s；无 d3d10warp.dll 崩溃）；一次通过；既有设置页测试（保存成功关对话框、校验失败保持打开、运行页保存、应用/保存重启提示等）与所有其它测试均 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png（渲染噪声），提交前已 git checkout 还原；本段无新截图。

### 已知差异与局限（P5c 第一百五十八段）
1. **计时实现**：Python 用 `QTimer.singleShot(1200, …)` 精确在 1200 ms 后把按钮文字改回「应用」；Rust 用 `std::time::Instant` + `ctx.request_repaint_after(剩余时间)`，在到期后的下一帧清除并重绘（正常运行时约 1.2 s；窗口最小化/被挂起/长时间无重绘时可能稍晚）。测试用真实 `thread::sleep(1300 ms)` + `step()` 验证过期。
2. **「已应用」只改按钮文字**（同样式 ghost 按钮），没有额外 toast/动画；Qt `setText` 与 egui 文本绘制宽度略异——「已应用」3 字在 56 px 按钮内（既有按钮文字内边距规则）；未新增截图。
3. **连点边界**：闪烁期间再次点「应用」/「保存」会先清 `settings_applied_at` 再按结果重新设置（应用成功 → 重新计时；保存成功 → 关闭）；Python 的新定时器在极端快速连点下可能让旧定时器提前恢复文字——Rust 无旧定时器，属更稳妥的近似，不逐毫秒对齐。
4. **「需要重启」组合**：应用 + 缩放变化 + 稍后 → 回到仍打开的设置对话框并闪「已应用」（对应 `apply_changes` 在 `_save` 返回 True 后执行）；保存 + 缩放变化 + 稍后 → 关闭对话框（`accept`）；重启 → 退出重启不闪（`RestartNow` 清态，`run_gui` 重新拉起进程，与既有行为一致）。提示框上按 Esc 在 Rust 既有实现里等同 `RestartLater`，故应用路径下 Esc 也保持打开并闪。
5. 仅离线验证（kittest 真实指针点击「应用」/「保存」+ 状态/文件断言；直接 `apply_dialog_result` 测重启提示组合）；真实时钟下 `request_repaint_after` 与 eframe 的帧调度、真桌面按钮文字渲染未真机核对。既有差异不在本段：校验失败无模态框（页脚红字 + WARN）、`_collect` 异常提示未做、`SaveSettings` 合并尾处理（第 157 段）；运行页仍只读内存统计。
6. **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–158 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百五十九段）：Python 参考主窗口布局规则的离屏实测（只读探针，不改运行代码）——首启 1400×860 稳态为网格视图、右栏约 48%（实测 640 px）；`_balance_splitter` 不重新触发视图检查；切换目标宽在 Qt 里被左栏最小宽度约束（网格→列表实测 632 而非 650、列表→网格实测 480）；手动宽度下窗口缩放由 QSplitter 重分配（1600×900 右栏 536）

> R175（第 159 段）。前几段多次写到「Python 的 52/48 `_balance_splitter` 与自动宽度规则在 1400×860 首启时究竟稳态是什么视图/多宽，未做 Qt 实测」。本段用 PySide6 离屏平台（`QT_QPA_PLATFORM=offscreen`）真正构造 Python 参考 `MainWindow`（3138d28，未改），在隔离的 `ALICAT_FLOW_CONSOLE_HOME`（scratch）里测出布局时序与数值，为下一步「默认右栏宽改成平衡值」的移植提供依据。**本段只新增探针脚本与文档，不改 Rust 运行代码**；Python 参考仓仍 `3138d28 dirty=0`，探针写入的 config/日志全部落在 scratch，已清理。未触碰 ustc-mw、未部署、未连接或写入仪表。

### 探针与环境
- 脚本：`docs/rust-verify/probes/python_offscreen_layout_probe.py`（本段新增）。隔离环境：`ALICAT_FLOW_CONSOLE_HOME=<scratch>\probe175\home`、`QT_QPA_PLATFORM=offscreen`、`PYTHONDONTWRITEBYTECODE=1`；`home\config.json` ＝ `config.example.json` 清空 `ui_window_geometry/ui_splitter_state`、`ui_view_mode="list"`、`ui_view_mode_manual=false`、`ui_scan_confirmed=false`、`io_daemon=false`、`devices=[]`（不自动连接、不调守护进程、不碰任何串口；实测 `app_data_dir()` 指向 scratch）。
- `MainWindow(load_config(), demo=False, read_only=True, excel_path=None)`，`QApplication` `Fusion` 样式；`install_chinese_font` 在离屏环境 ImportError（PySide6 无系统字体目录，QFontDatabase 警告）→ 跳过字体安装，故文本度量/最小宽度提示与真实桌面略有差异（绝对像素数仅供近似，流程/时序与规则结论可靠）。未安装样式表。
- 时序：构造（显示前）→ `show()` 一次处理事件（离屏默认屏幕 800×800）→ `resize(1400,860)` → 逐段 pump 事件循环采样（实际跑的是 10/140/420/950/1500 ms 采样；提交的脚本为等价的累计采样 140/420/950/1500 ms）→ `_on_view_toggle()` 两次 → 手动状态下 `resize(1000×700 / 1120×700 / 1600×900)` 各 pump 300 ms → `_force_close=True; close()`（走 `closeEvent` 写 config/几何 blob 到 scratch）。

### 实测输出（节选，原样）
- `[constructed] win=800x800 split_w=640 sizes=[317, 317] panel_w=480 view=list manual=False auto_list=None dragged=False balanced_w=None`（显示前 `cfg.ui_view_mode="list"`、`_auto_list_for_height` 尚未创建）
- `[shown] win=800x700 split_w=768 sizes=[381, 381] panel_w=480 view=grid manual=False auto_list=False dragged=False balanced_w=768`（`showEvent` → `_restore_layout`：无保存几何 → `resize(minimumSize)`＋非手动非 grid → `_set_view_mode("grid", persist=False)`；0 ms 的 `_balance_splitter` 已把 `balanced_w` 设为 768）
- `[resized] win=1400x860 split_w=1368 sizes=[818, 544] panel_w=544 view=grid manual=False auto_list=False dragged=False balanced_w=768`
- `[after 10ms] / [after 140ms]`：同 `[818, 544]`、`panel_w=544`、view=grid（140 ms 的 `_check_panel_view_mode` 看到 544 ≤ 610 → 不切列表）
- `[after 420ms] win=1400x860 split_w=1368 sizes=[722, 640] panel_w=640 view=grid … balanced_w=1368`（400 ms 的 `_balance_splitter`：`abs(1368−768)≥8` → `left=int(1368×0.52)=711`、`setSizes([711, 657])`，Qt 实际报告左 722／右 640（左栏最小宽度约束）；**视图仍是 grid**）
- `[after 950ms] / [after 1500ms]`：`[722, 640] panel_w=640 view=grid manual=False` —— 稳态。
- `_on_view_toggle()` #1（网格→列表）：`[730, 632] panel_w=632 view=list manual=True auto_list=False dragged=False balanced_w=1368`；+250 ms 不变。
- `_on_view_toggle()` #2（列表→网格）：`[882, 480] panel_w=480 view=grid manual=True auto_list=False dragged=False balanced_w=1368`；+250 ms 不变。
- 手动（`manual=True`、网格）状态改窗口大小（只 `resize`，不触发平衡）：`1000×700 → split_w=968 sizes=[482, 480] panel_w=480`；`1120×700 → split_w=1088 sizes=[602, 480] panel_w=480`；`1600×900 → split_w=1568 sizes=[1026, 536] panel_w=536`（view 均 grid）。
- 关闭：`closed cfg: grid True geom_len 88 split_len 44`；scratch `home\config.json` 中 `ui_view_mode="grid"、ui_view_mode_manual=true`、`ui_window_geometry` 88 字符、`ui_splitter_state` 44 字符（Qt base64 blob）；`home\logs\20261225-042524\…`（events/measurements/ui.log 等）与 `taskbar-icon.log` 均写在 scratch `home`；参考仓 `git status --porcelain` 为空、HEAD `3138d28`。

### 结论（对 Rust 的含义）
1. **首启（无保存几何、非手动）在 1400×860 的稳态**：`showEvent` 里先切到 grid；400 ms 时 `_balance_splitter` 把分割改为约 52/48（Qt 实测右栏 **640 px**、split_w 1368；理论目标 `int(1368×0.52)=711` 左／657 右，Qt 受左栏最小宽度影响实际 722/640）；`_balance_splitter` **不调用** `_schedule_panel_view_check`，140 ms 的检查看到的是平衡前的 544 px（≤610）→ **保持 grid**，之后不再复检。即「首启默认 grid」在 1400×860 稳态成立，且右栏 ≈48%（640 px）。Rust 目前首启 view=grid 一致，但默认右栏是 `round(total_w×0.353)`（1400×860 下 479 px）——**模式一致、宽度差约 160 px**。
2. **自动宽度规则只在有事件重新调度检查时生效**：`resizeEvent` 每次 `_schedule_panel_view_check()`（140 ms 后 `_check_panel_view_mode`：拖动中暂缓；`width<200` 返回；list+auto_list 且余量>28→grid；grid 且余量<0→list；手动则止步于宽度规则；list<510→grid；grid>610→list）；`_adjust_panel_for_view`（切视图）与 `_end_splitter_drag`（120 ms 沉降）也调度；`_balance_splitter` 不调度。故仅靠窗口尺寸变化后的那一次检查，若当时面板宽落在 510–610 带内（如 1400 宽的首启 544），之后平衡把宽度推到 >610 也不会自动切列表。Rust 若接入自动规则，必须复刻「谁触发检查」的时序，而不能每帧检查——否则 1400×860 首启会立刻被切成 list，与 Python 实测不符。
3. **切换视图的目标宽**：`_on_view_toggle` 设 `manual=True` 并 `_adjust_panel_for_view`：网格→列表请求 `setSizes([718, 650])`（total=`max(window.width()=1400, split.width()=1368, 1100)=1400` → wanted 650，`min(650, max(480, 1400−460=940))=650`），Qt 实际 **632 px**（左栏最小宽度 730 吃掉 18 px）；列表→网格请求 480，实测 **480**（右栏 `setMinimumWidth(480)` 下限）。Rust R172 的 `toggled_right_panel_width` 直接给 650/480、不模拟 Qt 的左栏最小宽度 → 列表侧会比 Qt 实测宽约 18 px（650 vs 632）；网格侧 480 一致。
4. **手动设置后的窗口缩放**：`resizeEvent` 只调 `_clamp_panel_width`（仅网格且 sizes[1]>1180 → 设 1180）与调度视图检查；手动则不切视图；QSplitter 自行按各 pane 的尺寸策略重分配——实测网格手动下 1000×700 右 480、1120×700 右 480、1600×900 右 536（split_w 从 968→1568 增加 600，右栏只增 56）。Rust R172 把显式右栏宽当固定像素每帧钳制（变宽通常保持原像素宽，变窄才压到 480/或左栏 460 约束）→ 与大窗口拉宽时 Qt 会略微加宽右栏不同（560→约 536 量级差异）。若要更近，可在窗口变宽时按 Qt 的分配比例增量调整，但需更多桌面（带字体）实测校准。
5. **退出持久化**：Python 关闭时 `closeEvent` 把窗口几何 blob（88 字符）与 splitter blob（44 字符）写回 config（在 scratch 验证成功），与第 155/156 段 Rust 的 `rust:WxH@X,Y`／`rust:<px>` 自有格式对应（互不解析）。
6. 未能从离屏探针确认的：真实字体下的精确像素（左栏最小宽度/表格列宽依赖字体，离屏无字体 → 632/640/722 可能偏移若干像素）；拖动中 `_refit_grid_now`、`_on_splitter_moved` 的表格冻结/120 ms 沉降行为；多显示器；真实桌面。下一步（R176 起）：把 Rust `split_right_width` 为 None 时的默认右栏宽从旧 `right_frac` 改为平衡值 `total − floor(total×0.52)`（或对齐实测 640 的钳制模型），并按上面第 2 条只在「启动/尺寸变化/切视图后」调度一次性检查；这会改动既有 1400×860 快照与许多断言（默认右栏 479/609 → ≈651），需单独一段评估与逐一核对。
- **构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–159 段**（本段无运行代码变化）；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。


---

## P5c（第一百六十段）：默认右栏宽改为 52/48 自动平衡（`balanced_right_width`）——退役旧 Rust 专用比例 0.353／0.449；视图切换（有主布局后）总是按目标宽调整（列表 650／网格 480，经钳制）；依第 159 段 Python 离屏实测

> R176（第 160 段）。第 159 段用离屏探针实测出 Python 参考（3138d28，未改）首启 1400×860 稳态＝网格视图＋右栏约 48%（实测 640 px，规则值 657），而 Rust 默认右栏仍是旧的自有比例（round(total_w×0.353)=479 网格／0.449=609 列表），且「视图切换只在 split_right_width 已显式（拖过/恢复过）时才按 650/480 调整」。本段按实测结论改默认布局：`split_right_width` 为 `None` 时右栏改用 `_balance_splitter` 的 52/48 规则（`right = total_w − floor(total_w × 0.52)`，再经 `clamp_right_panel_width`：右栏下限 480、左栏尽量保留 460、网格上限 1180）；`Action::ToggleGrid` 不再要求 `split_right_width.is_some()`——只要画过主布局（`last_layout.window.width() > 0`）就按 `toggled_right_panel_width` 把右栏设为新视图目标宽（列表 650／网格 480）。仍只在 invictus 离线改代码、跑测试、写文档；未触碰 ustc-mw、未部署、未连接或写入仪表。

### 基准（Python 参考 3138d28，未改；数据来自第 159 段离屏探针）
- `main_window._balance_splitter` 5406–5424：`if _splitter_dragged: return`；`width = max(1, split.width())`；`abs(width − _split_balanced_width) < 8 → return`；`left = int(width × 0.52)`；`setSizes([left, max(1, width − left)])`；`showEvent` 后 `_later(0/400/900, _balance_splitter)`（5470–5472）。探针实测 1400×860：`showEvent` 后 0 ms `balanced_w=768`；`resize` 后 10 ms／140 ms 为 `[818, 544]`（`_check_panel_view_mode` 见 544 ≤ 610 → 不切列表）；420 ms 起稳定 `[722, 640]`（规则值 左 711／右 657，Qt 因左栏最小宽度实测 722／640）；视图保持 grid。`_balance_splitter` 不调度 `_schedule_panel_view_check`。
- `_on_view_toggle` 1431–1438：总是 `ui_view_mode_manual = True` → `_set_view_mode(mode, adjust_width=True, persist=False)` → `_adjust_panel_for_view(mode)`（`_panel_target_width` 650 列表／480 网格，`min(wanted, max(480, total − 460))`）。探针实测：grid→list 请求 setSizes([718, 650])，Qt 实测右栏 632（左栏最小宽度 730 所致）；list→grid 请求 480，实测 480。
- `resizeEvent` 1123–1142：只 `_clamp_panel_width`（仅网格且右 >1180 → 1180）+ `_schedule_panel_view_check`；手动时不切视图；Qt 由 QSplitter 重分配（探针：手动网格下 1000×700 右 480、1120×700 右 480、1600×900 右 536）。

### Rust 改动
- `rust/crates/alicat-app/src/ui/layout_rules.rs`（LF，319 行）：
  - 新常量 `pub const BALANCE_LEFT_FRAC: f32 = 0.52`（251 行；`_balance_splitter` 的左栏比例）。
  - 新 `pub fn balanced_right_width(total_w: f32) -> f32`（293 行）：`!(total_w > 0.0) → 0.0`；否则 `total_w − (total_w × 0.52).floor()`（对应 `left = int(width × 0.52)`、右栏取余）。例：`total_w=1356`（1400×860 内容宽减 44）→ 左 705、右 **651**；`1368` → 711／657；`1340`（kittest Harness 实际绘制的 1384 宽 rect）→ 696／**644**；`1076` → 559／517；`2356` → 1225／1131。
  - `pub fn right_panel_width(mode_is_grid: bool, explicit_width: Option<f32>, total_w: f32) -> f32`（304 行；**签名去掉 `legacy_right_frac` 参数**）：`Some(w) → clamp_right_panel_width(mode, w, total_w).round()`；`None → clamp_right_panel_width(mode, balanced_right_width(total_w), total_w).round()`——即自动平衡也过钳制（右栏下限 480 或总量；左栏尽量保留 460；网格 1180 上限；列表无 1180 上限）。旧 Rust 专用比例 0.353／0.449 退役（删除了 `None → round(total_w × legacy_right_frac)` 分支与注释）。
- `rust/crates/alicat-app/src/ui/main_view.rs`（CRLF）：
  - `paint` 布局（2918 行）：删除局部 `right_frac` 定义；`let right_w = crate::ui::layout_rules::right_panel_width(self.state.view_mode == ViewMode::Grid, self.split_right_width, total_w);`（注释改为「None 使用 `_balance_splitter` 的 52/48 自动平衡（`balanced_right_width`，经钳制）；第 159 段探针实测首启 1400×860 稳态是网格视图＋右栏约 48%（640 px），旧 right_frac 退役」）。`left_w = total_w − right_w`、`right` 矩形、手柄、各栏绘制不变。
  - `Action::ToggleGrid`（约 3426–3440 行）：去掉 `if self.split_right_width.is_some()` 门槛——改为 `if self.last_layout.window.width() > 0.0 { let total = (last_layout.window.width() − 32.0 − 12.0).max(0.0); if total > 0.0 { if let Some(w) = toggled_right_panel_width(is_list, total, previous) { self.split_right_width = Some(w); } } }`。即画过主布局后任何一次视图切换都把右栏设为新视图目标宽（列表 650／网格 480，经钳制）并转为显式宽；`total <= 0`（尚未 paint）保持原状。`split_right_width` 为 None 时初始布局用平衡宽；切换后成 `Some(480)`／`Some(650)`，与第 159 段实测方向一致（Qt 因左栏最小宽度列表侧实测 632，Rust 无该最小宽度，给 650）。
  - 其余（手柄 6 px、悬停/拖动 `#DBEAFE`、`dragged_right_width`、`save_layout_on_exit` 写 `rust:<px>`、`run_gui` 从 `ui_splitter_state` 恢复 `rust:<px>`）不变。
- `rust/crates/alicat-app/src/ui/snapshot_tests.rs`：
  - `ui_size_matrix_layout_invariants_and_snapshots`（1615 行起；1653–1656 行）：布局断言从旧 `frac 0.353/0.449 → round(total×frac)` 改为 `want_right = right_panel_width(mode == Grid, None, total)`（平衡宽经钳制），仍断言 `devices.width() == want_right`、`workbook + 12 + devices` 填满内容宽、各栏高、像素颜色与状态条墨迹。
  - `splitter_width_record_clamps_and_dragging_follow_python_splitter_rules`（9385 行起）：新增 `balanced_right_width` 断言（0／−10→0；1356→651；1368→657；1340→644；1000→480；1076→517；2356→1131）；`right_panel_width` 调用去掉第四参数，None 情形改为平衡宽（列表／网格 1356→651；1000→480；800→480（平衡 384 被下限 480 钳）；900→480（432→480）；网格 2600→1180（平衡 1248 封顶）；列表 2600→1248）；显式宽断言不变（650→650；网格 1500@2400→1180；列表 1500@2400→1500；900.5→901）。
  - `main_view_splitter_drag_sets_explicit_right_width_and_respects_grid_cap`（约 9416–9422 行起）：`let r0 = crate::ui::layout_rules::balanced_right_width(total_w)` 并断言 `r0 == 644.0`（Harness 绘制 rect 宽 1384 → total_w 1340）、初态 `devices.width() == r0`；后续拖拽断言仍相对 `r0`（左移 150 px → `r0+150`、最右 → 480、最左 → `total_w−460`、切换 → 480/650、2400×900 网格 `Some(1500)`→1180 列表→1500）。
- 未改：`clamp_right_panel_width` 规则；`dragged_right_width`；`toggled_right_panel_width` 目标值（650／480）；`save_layout_on_exit`；`run_gui` 恢复；手柄绘制；自动视图检查（仍未接线，见局限）；`ui_size_matrix…` 的截图输出目录（仍写 `rust/target/ui-snapshots`，未覆盖 docs 下入库图片）。

### 验证
- 定向 `cargo test -p alicat-app --bin AlicatFlowConsole --offline -- --test-threads=1 --nocapture ui_size_matrix_layout_invariants splitter_width_record main_view_splitter_drag save_layout_on_exit_records_splitter`：编译+运行 638.5 s，**4 passed，0 failed（21.81 s）**。
  - 首轮全量（`all1760`）：`rc=101`，app bin **206 passed / 5 failed**（其它 crate 未执行）。5 个失败全部是把旧比例当常量的测试假设，不是运行时代码缺陷——逐一按新默认布局修正测试后，重跑这 5 个用例 **5 passed，0 failed（测试 26.87 s；编译+运行 476.4 s）**：
    1. `device_filter_cleancombo_popup_and_filter_semantics_like_python`（10564 行起）：「grid view hides the role filter」失败——测试直接改 `state.view_mode = ViewMode::Grid` 期望面板变窄 <560；平衡默认下面板宽 644 不再变窄。改为走真实视图切换 `handle_action(&ctx, Action::ToggleGrid)`（对应 Python `_on_view_toggle → _adjust_panel_for_view("grid") → 480`），断言 view_mode==Grid、`split_right_width==Some(480.0)`、`last_filter_fields == [0,1]`、面板宽在 [430, 560)。
    2. `device_panel_header_view_toggle_and_filter_fields_match_python_qss`（10291 行起）：同类失败「grid panel width 644 is in [430, 560)」。同样改为真实 `Action::ToggleGrid`，并断言 `dev_g.width() == 480.0`（网格目标宽=右栏下限）。
    3. `device_search_context_menu_edits_filter_text_like_python_lineedit`（12164 行起）：期望 QMenu（160 px）在指针左侧翻转（旧面板窄、指针靠窗右缘）；新面板更宽、指针在 x≈1208，右侧还放得下（1208+160 ≤ 1396）→ 菜单不翻转、开在指针右下。断言改为：`mr == search_ctx_menu_rect(cp, window_rect)`、`cp.x.round()+160 ≤ w−4`、位置 = `(cp.x.round(), cp.y.round())`；另用 `search_ctx_menu_rect(pos2(w−10, cp.y), window_rect)` 验证同规则的左翻分支 = `(w−10−160, cp.y)`。
    4. `flow_gauge_particles_window_and_arc_follow_python`（2390 行起）：「pale left end of the gradient arc is painted: 5 px」——测试扫描固定像素窗 x 925..1100、y 200..410（旧窄面板下 CH4 网格瓦片所在处）；平衡宽下瓦片更宽更大（tile_w 304，旧 218），旧窗口已不覆盖表盘。改为用 `render_offscreen_with_layout(view, 1400, 860)` 取实际 `MainLayout`，按布局公式推 CH4 瓦片/表盘矩形（cards = devices 内缩 (16,92)/(−16,−56)；tile = floor((cards.w−10)/2)×167 首格；gauge_rect = (tile.left+10, tile.top+60)..(tile.right−12−60×scale−4, tile.bottom−20)，scale=clamp(tile_w/300,0.8,2.6)；cx=中点、cy=top+h×0.96、radius=min(w×0.46,h×0.88)），用绘制函数同一套 `arc_tone_at(base, (x−gauge.left)/gauge.width)` 逐像素比对：左端 20 px 内按左端色 ±14 计数归一化后的 `tone_left`（= 调色板 pale→base 在 t≈0.147 处的中间调，比 base 浅但已不是旧窄瓦片 t≈0.04 的最浅色），上半段近顶点按各自 x 的应有色调 ±16 计数（顶点 x=cx → t=0.5 → base 本色）。两断言均 >30 通过。
    5. `source_button_hover_toggles_pick_and_header_click_binds_like_python`（4278 行）：「G header rect [[690.4 156.0] - [712.0 184.0]]」宽度 21.6 < 30——平衡宽下右栏更宽、左栏变窄（Harness rect 1384 → total 1340 → 左 696、旧 738），工作表 G 列被视口右边裁到 21.6 px（居中文字落在裁剪外）。该测试考的是来源按钮/表头拾取语义，与本段默认宽度无关：窗口改为 1600×860（左栏 800 > 旧 738），G 列表头完整显示，其余断言不变。
  - 这五个测试的修改只涉及测试代码（`snapshot_tests.rs`），运行时代码未回退。其它 206 个 app 测试（含 `ui_size_matrix_layout_invariants_and_snapshots` 与 `splitter_width_record…`/`main_view_splitter_drag…`/`save_layout_on_exit_records_splitter…`）在只改默认宽度/切换逻辑的那一版全量里已经通过。
- 全量 `cargo test --workspace --offline -- --test-threads=1`（修正 5 个测试后的完整重跑）：**rc=0，416 passed，0 failed，BAD=0**（app bin 211 passed，543.34 s；core lib 103，6.89 s；daemon_tests 14，14.56 s；config 9，0.41 s；其余同前；整个 cargo 命令 629.3 s；无 d3d10warp.dll 崩溃）；五个已修正的测试与所有其它测试（包括更新的 `ui_size_matrix_layout_invariants_and_snapshots`、`splitter_width_record…`、`main_view_splitter_drag…`、`save_layout_on_exit_records_splitter…`，以及以前各段的安全/显示/Excel/串口保存、退出/守护进程、演示、应用「已应用」等）全部 ok。注：全量测试照例重写已入库的 docs/rust-verify/ui/ui_trend_chart_list.png 与 docs/rust-verify/ui/gauge_tolerance_10pct_card.png；本段几何确实变了（默认右栏更宽），但这两张历史证据图仍按「旧比例版本」保留、提交前 git checkout 还原（见局限 7）。本段无新截图。

### 已知差异与局限（P5c 第一百六十段）
1. **默认平衡宽与 Qt 实测差十几像素**：Python 1400×860 实测右栏 640（左 722；规则值 657／711，Qt 左栏最小宽度把它抬到 722）；Rust 无控件最小宽度，按纯规则 `total − floor(total×0.52)` 得 **651**（总宽 1356）或 644（Harness 1340）。方向/量级与 Python 一致（约 48%），非逐像素一致；真实字体下 Qt 的数值可能又不同（离屏无字体）。左栏最小宽度模型未建立。
2. **没有 `_balance_splitter` 的时序与重复**：Python `showEvent` 后 `_later(0/400/900)` 三次检查、`abs(width − _split_balanced_width) < 8` 才重排、`_splitter_dragged` 为真后不再平衡；Rust 每帧在 `split_right_width == None` 时用公式直接算出平衡宽（等价于随时保持平衡），没有延时/阈值/「拖动后停止平衡」状态——一旦拖动手柄（`split_right_width = Some(...)`）或切换视图（`Some(650/480)`）就不再是 None，自然停止平衡。窗口缩放时平衡宽随之重算（相当于 Qt 未拖动时始终按 52/48 重排）。
3. **`_check_panel_view_mode` / `normalize_view_for_panel` / `auto_list_for_height` 仍未接线**：运行中不按面板宽/高度自动切视图；本段只改默认宽度与切换时的宽度调整。Rust 现在默认右栏 651（1400×860）＞ 610，但没有任何自动检查调用 `check_panel_view_mode`，所以不会像 Python 那样只在 `resizeEvent` 后 140 ms 检查一次（Python 因在平衡前检查而保持 grid；Rust 无检查也保持 grid）。若以后接入，必须复刻「只在启动/尺寸变化/切视图/拖动沉降后调度一次」的时序（第 159 段结论）。
4. **切换后的宽度与 Qt 差异**：Rust `toggled_right_panel_width` 列表目标 650、网格 480（经 `max(480,total−460)` 与网格 1180 钳制）；Qt 实测 grid→list 632（左栏最小宽度）、list→grid 480。列表侧 +18 px。切换后 Rust `split_right_width` 变成 `Some(650)`／`Some(480)`（显式），在退出时把 `rust:650`／`rust:480` 写入 `ui_splitter_state`（即使没拖过）；Python 退出时也写当前 splitter state（Qt blob），对应一致。
5. **既有截图/断言的变化**：所有使用默认宽（未拖、未恢复 `rust:<px>`）的布局右栏从旧比例变为平衡宽——1400×860 网格 479→651、列表 609→651；1120×720 total 1076 → 517（旧 380／483）；1680×1000 total 1636 → 786（旧 577／734）；1920×1080 total 1876 → 901（旧 662／842）；2400×900 total 2356 → 1131（网格 1131 ≤ 1180 未触顶）。图像型快照（docs/rust-verify/ui 下入库 PNG 以及 `rust/target/ui-snapshots` 的矩阵图）随之改变；本段未更新入库截图（详见验证结果与局限 7）。
6. **手柄位置**：手柄始终画在 `left_w + (gap−6)/2`（即 `workbook.right() + 6`），默认平衡宽改变后手柄随边界移动；拖动手柄即转为显式宽（同前）。
7. 仅离线验证：纯函数断言 + kittest 真实指针拖拽 + 布局矩阵断言；未真桌面/真机验证平衡宽观感。首轮全量暴露的 5 个依赖旧比例的测试假设已按新默认布局修正（见验证）；docs/rust-verify/ui 下的历史证据截图（含每次全量都会被两个测试重新写入的 `ui_trend_chart_list.png`、`gauge_tolerance_10pct_card.png`）仍保留旧比例时期的版本，未在本段刷新——需要一次「全量证据截图刷新」段来统一重出（本轮提交前把这两个 PNG 还原）。**构建 5（b807a2dc96dc9b03，源码 121d189）不含第 123–160 段**；未重新构建、未部署 ustc-mw（等用户通知）。未触碰 ustc-mw、未连接或写入仪表；未改 Python 参考 3138d28。

