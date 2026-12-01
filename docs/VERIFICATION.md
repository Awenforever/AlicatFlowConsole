# 验收网的有效性（2026-12-02 实测）

> 读者：后续维护者。用途：证明 `tools/acceptance_check.py` 的每一项**真的会抓出对应缺陷**，
> 而不是「跑过了就算」。做法是对每一项注入一个已知缺陷，确认它失败，再复原。

## 方法

每次只注入一个缺陷，跑对应检查，记录退出码与报告，然后复原（`git status` 确认干净）。

## 结果

| 检查 | 注入的缺陷 | 结果 |
|---|---|---|
| `ruff F821/F811` | 新增一行 `return undefined_symbol_xyz` | **失败**：`F821 Undefined name` |
| `ruff F841` | 新增函数内 `unused_local = 1` | **失败**：`F841 Local variable ... never used` |
| 静态检查（装饰器） | `@staticmethod def method(self)` | **失败**：`takes self but is a staticmethod` |
| 视觉逐像素 | 把 `status_healthy.png` 的 1 个像素改成洋红 | **失败**：验收退出码 1 |
| 交互压力 | 把 18 个槽位中的一个改成调用不存在的方法 | **失败**：`select: AttributeError` |
| 基准闸门 | 把 `log append` 基线收紧 8 倍 | **失败**：`x7.26`（见第 114 轮记录） |
| 单测 | 任一断言不成立 | **失败**：退出码 1 |

干净状态下 5 项检查全部通过（交互压力单独跑也是退出码 0）。

## 顺带修掉的两个「假覆盖」

1. **参考图里是豆腐块**：`make_golden.py` 与 `acceptance_check.py` 都没有安装应用字体，
   所以参考图里所有中文都是 `□`，文本类回归看不见。现在两处都调用 `install_chinese_font()`。
2. **`visual_parity` 曾与 `golden_scenes.py` 脱节**：第 134 轮只改了生成脚本，
   `acceptance_check.py` 的改动没写进文件（`git log` 显示它停在 r114），
   于是新增的对话框参考图一直在生成、从未被比较。现在比较与生成共用同一份场景清单。

## 当前基线（9 个场景，严格逐像素）

    status_healthy / status_degraded / status_down / status_local
    log_panel / card_list / dialog_settings / dialog_device / dialog_help

两个不稳定场景被**移出**基线而不是放宽阈值：

- `card_grid`：223×165 里用 9 px 画字，跨进程抗锯齿不同（三次 0 px、一次 1,361 px）；
- `dialog_diagnostics`：内容含系统时间、检测到的串口、进程内存，天然每次不同。

两者仍由交互压力与各自的单元测试覆盖。

## 打包产物（2026-12-02 实测）

重构之后必须确认**发出去的 exe 还能用**，这不属于快速验收，但每个里程碑值得做一次：

```powershell
& .venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist-verify --workpath build-verify AlicatFlowConsole.spec
```

构建约 38 秒，产物 `dist-verify/AlicatFlowConsole/AlicatFlowConsole.exe`（6.3 MB）加依赖目录。
用 `Start-Process -Wait` 跑无头自检（窗口化 exe 没有 stdout，必须用 `--output` 取报告）：

    EXIT=0
    connect 已连接 3/3 台设备。   online 3
    apply_ok true（三个目标写入并回读一致）
    shut_ok true                  ok true

确认后 `dist-verify` 与 `build-verify` 立即删除（都是本次新建、未被 git 跟踪，删除前逐项校验路径在仓库内）。

## 复现

```
.venv\Scripts\python.exe tools\acceptance_check.py --bench    # 6 项：ruff / 静态 / 视觉 / 交互 / 基准 / 单测
.venv\Scripts\python.exe tools\make_golden.py                  # 有意改变外观后重建参考图
```