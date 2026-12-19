# Rust 重写 · P5 报告（安装器 / 卸载器 / 诊断 / Modbus）

> 日期：2026-12-20 · 分支 `rust-rewrite/2026-12` · 基线 `7c79e44`（P4d 第二段）
> 按轮次追加：**P5a（安装/卸载核心 + 静默 CLI）** 已落地；其余见文末“剩余”。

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

