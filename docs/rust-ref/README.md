# Python 参考截图与 CLI 样例（Rust 重写 · P0 基线）

> 采集日期：2026-12-19 / 2026-12-20 凌晨（Asia/Shanghai）
> 采集对象：Python/PySide6 参考版 @ `3138d28`（`refactor/compact-card-2026-12-01`，工作树干净）
> 采集主机：invictus（Windows 11，100.126.54.11，king_）
> 采集脚本：`tools/rust/capture_ref.py`（本仓库，rust-rewrite/2026-12 分支）
> 用途：Rust（egui/eframe）版 UI 的「肉眼一致」并排审查参照物；不是要逐像素断言的基准（用户 2026-12-19 已定口径）。

## 怎么采的

- `QT_QPA_PLATFORM=offscreen`，Qt Fusion 风格 + 应用自己的 `assets/theme.qss`、内置字体（`install_chinese_font()`，与 `tools/acceptance_check.py` 的 visual parity 同样的初始化）。
- 用参考 checkout 的 `.venv\Scripts\python.exe` 运行；**不打开串口、不碰桌面、不影响任何仪器/进程**。
- 主窗口在 `MainWindow(load_config(None), demo=True)` 下渲染（演示模式 4 台模拟设备），加载 `data/实验工况表.xlsx` 后另存若干状态。
- offscreen 平台显示后会把顶层窗口钳到 800×800；脚本在 `show()` 之后再次 `resize(1400, 860)` 恢复参考几何（已用 `manifest.json` 校验每张尺寸）。
- 未在真实桌面重跑；扫描设备对话框（180 ms 后自动扫描，依赖硬件）与启动闪屏未纳入本次离屏采集，见 `docs/rust-verify/FEATURE-CHECKLIST.md` 的“待补参考”。

## 截图清单（15 张，`manifest.json` 有尺寸）

| 文件 | 尺寸 | 内容 |
|---|---|---|
| `status_healthy.png` / `status_degraded.png` / `status_down.png` / `status_local.png` | 1100×32 | 页脚状态栏：守护进程四态 + 状态文字 |
| `log_panel.png` | 760×320 | 运行日志面板（INFO/WARN/ERROR/COND 四条示例） |
| `card_list.png` | 599×116 | 设备卡片列表态（CH4，流动+告警，趋势曲线） |
| `dialog_settings.png` | 984×807 | 全局设置对话框 |
| `dialog_device.png` | 752×623 | 设备设置对话框 |
| `dialog_help.png` | 752×640 | 帮助对话框 |
| `main_demo_empty.png` | 1400×860 | 主窗口·演示空态（无 Excel、无设备） |
| `main_demo_connected.png` | 1400×860 | 主窗口·演示 4 台设备已连接（未加载 Excel） |
| `main_demo_excel.png` | 1400×860 | 主窗口·已加载 `实验工况表.xlsx` |
| `main_demo_excel_selected.png` | 1400×860 | 主窗口·选中第 1 工况行 |
| `main_demo_excel_grid.png` | 1400×860 | 主窗口·网格视图 |
| `main_demo_readonly.png` | 1400×860 | 主窗口·只读模式激活 |

（以 `manifest.json` 的文件名为准；上表若有个别笔误以实际文件为准。）

既有仓库内金色图也可作补充参考：`docs/goldens/*.png`（fast-card-prototype、fast-grid/list-integration、grid/list-SN565229/SN61953/SN66740）与 `tests/golden/*.png`（9 张旧像素基准，Rust 侧只作外观参照、不作逐像素断言）。

## CLI 样例（`docs/rust-ref/cli/`）

| 文件 | 生成命令（参考 checkout，仅无硬件模式） | 要点 |
|---|---|---|
| `gas-catalogue.json` | `python -m alicat_console --gas-catalogue --output docs/rust-ref/cli/gas-catalogue.json` | `app=AlicatFlowConsole`、`mode=gas-catalogue`、`source=内置气体表（取自 FlowVision 2，随程序分发）`、`count=127`、`first=[Air, Ar, CH4, CO, CO2, C2H6]`、`last=[FG-6, P-10, D2]` |
| `port-report.json` | `python -m alicat_console --port-report --port-report-json --config config.example.json`（见下） | `ports[]` 字段（port/present/device/serial/vid_pid/expected_serial/serial_matches/open_ok/error_kind/error/verdict）+ `present[]`（invictus 上 COM1、COM3、COM4）+ `likely_holders[]` |

port-report 实际命令：`python -m alicat_console --port-report --port-report-json --config config.example.json > docs/rust-ref/cli/port-report.json`（需 UTF-8 输出环境，例如 `set PYTHONIOENCODING=utf-8`）。port 为空是 `config.example.json` 默认占位，故报告 `absent`；Rust 版 P1 对齐的是字段结构与文案语义。

> 真机相关 CLI 样例（`--scan`、`--probe-hardware`、`--residual-check` 等）需要串口/授权，P0 不采；需要时按既有安全边界（只读、当窗授权、不通气、不动 ustc-mw 现有配置）另行采集并回填。

## 复现

```powershell
Set-Location 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console-rust'
$env:QT_QPA_PLATFORM = 'offscreen'
& '..\alicat-flow-console\.venv\Scripts\python.exe' tools\rust\capture_ref.py
```
（本机参考 checkout 的 venv 路径按实际环境替换；输出覆盖 `docs/rust-ref/`。）
