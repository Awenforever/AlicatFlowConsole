# Rust 重写 · P5 报告（安装器 / 卸载器 / 诊断 / Modbus）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `7c79e44`（P4d 第二段）
> 按轮次追加：**P5a（安装/卸载核心 + 静默 CLI）**、**P5b（egui 向导）**、**P5c 第一段（Modbus 协议层 + demo_profile）** 已落地；其余见文末“剩余”与 STATUS.md。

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

