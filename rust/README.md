# Alicat Manifold Vision — Rust 工作区（rust-rewrite/2026-12）

纯 Rust（egui / eframe）重写版：主程序 `AlicatFlowConsole`、I/O 守护进程 `--daemon`、安装器 `setup` / 卸载器 `uninstaller`，核心库 `alicat-core`。
逐阶段报告、快照与差距清单见 `../docs/rust-verify/`（`STATUS.md`、`P6-CUTOVER.md`、`FEATURE-CHECKLIST.md`、`ui/`）。

## 构建与测试

PowerShell 5.1（`cargo` 用全路径）：

    Set-Location <worktree>\rust
    & (Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe') test --workspace
    & (Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe') build -p alicat-app --bin AlicatFlowConsole
    & (Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe') build -p alicat-setup

测试：168 项（app bin 24、cli tests 14、core lib 51、config 9、daemon 11、discovery 11、engine 14、excel 5、protocol 17、setup lib 3 + installer 7 + wizard 2）。
wgpu 离屏渲染测试需串行（app bin 用 `--test-threads=1`；测试内部已有 RENDER_LOCK，但整 workspace 并行时多个 wgpu 设备同时创建可能崩溃，必要时单独跑 app bin）。

## 常用命令

    AlicatFlowConsole.exe --demo [--excel <xlsx>]             # 演示模式（模拟器 + 实验室铭牌）
    AlicatFlowConsole.exe [--config <json>] [--read-only]     # 真实模式（单实例锁；io_daemon 时先准备守护）
    AlicatFlowConsole.exe --daemon [--demo] [--read-only] [--daemon-port 8766]
    AlicatFlowConsole.exe --control-port 8899 [--demo]        # 127.0.0.1 JSON 行控制口（state/set/zero/gas）
    AlicatFlowConsole.exe --snapshot out.png [--demo] [--excel x.xlsx] [--ui-scale 1.25]
    AlicatFlowConsole.exe --self-test --excel <xlsx> [--demo] [--output out.json]
    AlicatFlowConsole.exe --gas-catalogue | --port-report [--port-report-json] | --scan
    AlicatFlowConsole.exe --probe-hardware [--demo] | --residual-check | --setpoint-check
    AlicatFlowConsole.exe --link-check | --link-check-live | --link-watch | --stream-probe <dev>
    AlicatFlowConsole.exe --modbus-probe | --modbus-setpoint-check | --modbus-hold-check | --modbus-tare-check
    setup.exe [--silent] [--scope user|machine] [--dir <dir>] [--output <json>] [--dry-side-effects]
    setup.exe --pack-payload <dir> --output payload.zip
    uninstaller.exe [--silent] [--dir <dir>] [--remove-data] [--output <json>] [--dry-side-effects]

写操作/通气类真机命令（--setpoint-check 写回、--modbus-hold-check、--modbus-tare-check、真实安装等）必须先获用户当窗授权；默认用 `--dry-side-effects`、`--demo` 与临时目录测试。

## 发布物暂存（staging）

    powershell -NoProfile -ExecutionPolicy Bypass -File packaging\build-release.ps1 [-Profile release|debug] [-SkipBuild] [-OutputDir <dir>]

脚本构建（或复用已有）二进制，将 `AlicatFlowConsole.exe`、`uninstaller.exe`（重命名为 `AlicatFlowConsole-uninstall.exe`）、`config.example.json` 以及仓库 `assets\alicat-root.cer` / `alicat-codesign.cer`（放到 `_internal\assets\`）放入 `<OutputDir>\AlicatFlowConsole\`，调用 `setup.exe --pack-payload` 生成 `payload.zip`（5 个文件），并把 `setup.exe`、`payload.zip`、`assets\alicat.ico` 放到 `<OutputDir>\installer\`。
未包含：Authenticode 代码签名、setup.exe/uninstaller.exe 的 ico 资源嵌入（ico 仅复制到 installer 目录）、旧 Python 版式之外的额外数据文件（字体与品牌标已内嵌进二进制）。真实安装（尤其会上链证书）前请先 `--dry-side-effects` 验证并在获授权后执行。

## 已知差距

见 `../docs/rust-verify/STATUS.md` 与 `../docs/rust-verify/P6-CUTOVER.md`：真桌面/真机/真实安装/部署切换须用户当窗授权；部分 UI 细节（扫描对话框、工作表侧栏、提示条、流动/告警态卡片、网格多尺寸矩阵、日志拖拽等）与代码签名链未完成。
