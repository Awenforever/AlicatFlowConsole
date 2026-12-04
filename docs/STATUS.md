# Alicat Manifold Vision — 收尾状态（2026-12-02）

> 读者：接手或复查的人。用途：一屏看清「最终是什么样、拿什么证明、清理做了什么」。
> 过程细节：`docs/REFACTOR-2026-12-01.md`（161 轮）；验收能力：`docs/VERIFICATION.md`。

## 最终规模

| 项目 | 数值 |
|---|---:|
| 产品代码 | **70 个文件 · 20,958 逻辑行 · 24,550 物理行** |
| 起点（2026-12-01） | 22,679 逻辑行 · 31,262 物理行（物理行 −21%） |
| 单测 | 81 个文件 · 410 项 · 约 55 s |
| 提交 / 里程碑标签 | 532 / 141 |

## 性能（`tests/bench_baseline.json`，每次验收比对，允许 1.5× 余量）

| 指标 | 当前 | 起点 | 倍数 |
|---|---:|---:|---:|
| 窗口构造 | 153.0 ms | 518 ms | 3.4× |
| 首次显示 | 128.2 ms | 477 ms | 3.7× |
| 日志追加 | 0.0162 ms | 6.11 ms | **约 380×** |
| 日志追加（2k 行后） | 0.0168 ms | 随时间变慢 | 恒定 |
| 诊断刷新 | 1.47 ms | 41.47 ms | **28×** |
| 轮询周期 | 0.419 ms | — | — |
| 配置保存 | 3.9 ms | — | — |

其他实测：设备扫描确认 299 → 158 ms · 工况表填充 318 行 165.8 → 139.2 ms · 工作簿重载 900 → 约 2 ms ·
交互式打开 900 → 1.8 ms · 页脚守护进程探测 约 2000 → 0.5 ms · 单测套件 260 → 约 55 s。

## 证明（全部可复跑）

```
.venv\Scripts\python.exe tools\acceptance_check.py --bench      # 6 项验收
.venv\Scripts\python.exe tools\make_golden.py                   # 有意改外观后重建基线
.venv\Scripts\python.exe tools\clean_residue.py --summary       # 残留清单（只读）
```

| 检查 | 证明什么 | 变异测试 |
|---|---|---|
| ruff F821/F811/F841 | 未定义名、未用变量 | 注入未定义名/未用局部变量，均被抓 |
| 静态检查 | 装饰器签名、整段复制的函数体 | 注入 `@staticmethod def m(self)`，被抓 |
| 视觉逐像素 | 9 个场景逐像素一致 | 改 1 个像素，验收退出码 1 |
| 交互压力 | 318 条工况下 28 个交互槽位无异常 | 弄坏一个槽位，退出码 1 并报错 |
| 基准闸门 | 7 条热路径不慢于基线 1.5× | 收紧基线 8 倍，报 x7.26 |
| 单测 | 410 项行为断言 | 任一断言不成立即失败 |

## 打包产物（2026-12-02 重建于当前源码）

```
dist\AlicatFlowConsole\AlicatFlowConsole.exe        6.3 MB，onedir，带 _internal 依赖目录
dist\AlicatFlowConsole-v0.3.0-win64.zip             可分发包
dist\AlicatFlowConsole\AlicatFlowConsole-data\     该 exe 自己的配置与日志目录
```

- 无头自检：`EXIT=0`，`ok=true`，`online=3`，`apply_ok=true`，`shut_ok=true`（3/3 模拟设备）；
- GUI 启动：在 3840×1995 真实桌面上启动成功，首启状态为「尚未导入 Excel / 尚未扫描设备 / 0/0」；
- 截图：`docs/evidence/packaged-exe-2026-12-02.png`。

## 真桌面证据（`docs/evidence/`）

| 画面 | 尺寸 |
|---|---:|
| 主窗口 · 空表（4K） | 3840×1995 |
| 工况表 + 网格卡片 / + 列表卡片 | 1680×1050 ×2 |
| 全局设置 / 设备设置 / 帮助 | 1620×1202 / 1260×930 / 1470×960 |

## 运行期结论

- **无泄漏**：真实事件循环（`QTimer` + `app.exec()`）下跑 160 s、79 次操作（含 16 次开对话框），
  工作集 98.6 → 100.2 MB（前 40 s 涨约 3 MB 后持平），提交 292.9 → 293.3 MB 完全持平。
- **对话框显式释放**：`MainWindow._exec_dialog()` 关闭即 `deleteLater()`；开 6 次的控件增量 +1830 → **+0**。
- **日志有硬上限**：`max_entries = 1000`，淘汰最旧条目且计数不漂移（`tests/test_log_cap.py`）。

## 清理（2026-12-02，用户逐项拍板）

| 批次 | 内容 | 数量 | 回收 |
|---|---|---:|---:|
| 1 | `.vm22`、`.vm-share`、PyInstaller 解包、`alicat-log-*` 等 | 416 | **1,677.8 MB** |
| 2 | `runtime/` 下除 `config.json` 的全部 | 6,144 | **8,885.7 MB** |
| 3 | 测试生成的 `alicat-recovery/safety/scale/summary-*` 等 | 1,497 | 2.6 MB |
| 4 | 仓库根目录最后 20 个探针残留（含 `home/`） | 20 | <1 MB |

合计约 **10.3 GB**。每批都校验：绝对路径、落在仓库内、`git ls-files` 未被跟踪、删后 `git status` 干净；
`runtime/config.json` 保留且仍能解析（21 键）。删后 `--ui-smoke` 退出码 0、全量验收 6/6 绿。

## 已知限制

- Modbus 改气体命令**主动拒绝**（会写 EEPROM），是安全取舍而非缺口。
- `card_grid` 与 `diagnostics` 不入逐像素基线：前者 9 px 字抗锯齿跨进程不稳定，后者内容含时间/串口/内存。
- 冷启动约 376 ms 导入 + 150 ms 窗口构建，导入大头是 PySide 自省与 dataclasses，无大块可再懒加载。

## 当前基线（2026-12-04 冻结）

- 版本 0.4.0，提交 109c22f，标签 milestone-baseline-2026-12-04
- 归档 baseline/AlicatFlowConsole-v0.4.0-win64.zip（SHA-256 见 baseline/SHA256SUMS.txt）
- 包体 118.9 MB，zip 48.7 MB，字体子集 16.5 MB
- 细节与验证步骤见 baseline/README.md
