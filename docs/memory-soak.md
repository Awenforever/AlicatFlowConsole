# 内存占用调查与治理（2026-11-11）

## 1. 起因（Windows 日志，非推测）

- 2026-11-08 19:13:46 System 日志 Event 2004（低虚拟内存）：python.exe(24152) 74,337,136,640 B；python.exe(12692) 9,568,366,592 B。
- 19:14:26 / 19:14:27 两个 python 进程在 PySide6\Qt6Gui.dll 内 0xc0000005 崩溃。
- 启动于 11-07 23:35 与 11-08 16:41，按字节/时长约 3.8 GB/h。

## 2. 复现方法

tools/memory_probe.py：offscreen 真窗口 + 4 台模拟设备 + 真实轮询周期（200 ms / 5 Hz）+ 列表视图（监控曲线可见）+ 应用一个工况，连续运行。
每 10 秒写一行 CSV：时间、WorkingSet、PrivateBytes、Pagefile、句柄、GDI/USER、曲线点数（趋势缓冲 + 图表）、日志行数、QWidget 数、快照数。
每 10 分钟 dump tracemalloc Top 20 与 Qt 对象计数。

## 3. 修复前（60 分钟，memprobe-20261111-031022.csv）

| 指标 | 起始 | 结束 | 备注 |
| --- | --- | --- | --- |
| WorkingSet | 94.8 MB | 133.1 MB | 峰值 133.9 MB |
| PrivateBytes | 66.8 MB | 104.6 MB | |
| 曲线点数 | 272 | 14,400 | 3600×4，约 12 分钟填满后不再增长 |
| 图表点数 | 272 | 14,400 | 与趋势缓冲完全相等 → 每轮整份复制 |
| 日志行数 | 8 | 8 | 已有 1000 行硬上限 |
| QWidget | 484 | 484 | 不增长 |
| 句柄 | 275 | 263 | 不增长 |

首小时 +38.3 MB，主要是曲线缓冲填到 14,400 点；填满之后 29 分钟只增长 2.3 MB ≈ 4.7 MB/h。

结论：这条数据通路复现不出 3.8 GB/h（19.5 小时按 4.7 MB/h 仅约 90 MB）。74 GB 的成因不在轮询+曲线主路径上，因此治理重点是硬上限 + 看门狗，而不是假设某个已知泄漏点。

## 4. 已定位并修复的增长源

1. ui/main_window.py:6223 card.set_trend(...) → ui/trend.py:70 set_history() 里 self.points = list(points)：每轮、每张卡整份复制，最多 4×3600 个引用/100 ms。改为保留调用方缓冲（绘制本按可见窗口切片）。
2. ui/main_window.py:_append_trends 的 deque(maxlen=3600) 按点数而非时间，200 ms 轮询只覆盖 12 分钟。改为按时间（30 分钟）与硬上限（2400 点）取小值。
3. ui/log_panel.py:87 已有 max_entries=1000 并会重建行（实测持平），保留；看门狗在 shed 阶段压到 200 行。
4. QTimer 全部在构造期一次性创建并挂在 self 上，未发现回调内新建；单次 60 分钟运行 QWidget/句柄持平可佐证。
5. engine.connection_warnings 是整体替换而非累加，不增长。

## 5. 护栏

- 单实例：alicat_console/app.py 用 QLockFile(HOME/alicat-console.lock)，已有实例时提示并退出（demo/smoke 不加锁）。
- 内存看门狗 alicat_console/memory.py + MainWindow._check_memory()（5 s）：
  - > 1.5 GB：WARN 日志，轮询降到 1 Hz；
  - > 2.5 GB：停止曲线采集（_trend_shed）、曲线缓冲裁到 600 点、日志裁到 200 行、轮询降到 2 s，写 ERROR；
  - > 3 GB：写 logs/memory-diagnostics-*.json 后主动关闭窗口。
- 设置页 → 运行状态：当前内存、本次峰值、内存状态、曲线点数、日志行数、轮询周期 + 「重置缓冲」按钮。

## 6. 修复后验收

见 artifacts/after-summary.txt 与同目录 CSV；对照数字见交付报告。

## 7. 仍未解释的部分（诚实记录）

74 GB 的进程还伴随 AlicatFlowConsole.exe 67 GB / 23 GB 的历史事件，说明同机多开是放大因素之一（单实例锁即为此加）。若复测仍快速增长，下一步应在真实串口 + 反复应用工况 + 反复切换视图/悬停的交互负载下复测，而不是继续在静置轮询上找。
