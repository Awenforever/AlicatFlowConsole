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
## 真桌面验收（2026-12-02 首次完成）

之前十几轮我都写着「无桌面会话可用」——**这是错的**。`qwinsta` 显示 `invictus` 有 `console  king_  1  Active`，
而 agent 自己就在 **session 1**（`(Get-Process -Id $PID).SessionId` → 1）。也就是说：真实桌面一直可拍，
只是我没查过。

用 `windows-real-desktop-control` 技能（agent 已在交互会话时可直接调用其 payload）：

```
pythonw run_app.py --demo            # 在真桌面启动一份演示实例
drive-and-shot.ps1 -Out shot.png -WindowTitle 'Alicat Manifold Vision' -WindowOnly -SettleMs 1500
```

结果：

```
png: 3840x1995, 413 KB, lit=100% uniform=81.5%
session=1 interactive=True locked=false screens=DISPLAY1 3840x2160
```

证据存档：`docs/evidence/real-desktop-2026-12-02.png`（+ 同名 `.json` 报告）。

照片上能看到（4K 真实字体、无豆腐块）：

- 无边框窗口 + 红黄绿三键，标题栏「Alicat Manifold Vision · v0.3.0」；
- 工具栏：打开 Excel / 重新加载 / 扫描设备 / 全局设置 / 诊断 / 演示模式 / 只读模式 / 帮助 / 关于；
- 左：实验工况表（空表提示「尚未导入 Excel……」）；右：MFC 设备监控 3/3 在线，三张卡片各带趋势线、
  「实际流量 0.000 / 设定流量 0.0000」、温度 24.0 °C、压力 101.3 kPa；
- 左下：运行日志（全部 10 / 信息 10 / 警告 0 / 错误 0）；右下：上一工况 / 下一工况 / 应用 / 自动步进 / 全部归零；
- 状态栏：轮询 200 ms、内存 527 MB。

### 诚实说明

- 这是**演示模式**实例（3 台模拟设备）。日志里「设备连接 / 表压零点」那些行是模拟器输出，不是真的连了仪器。
- 实例在用户桌面上存在约 2 分钟（01:16–01:19），随后强制结束（不走 `closeEvent`，以免写用户的配置）；
  事后检查 `%APPDATA%\AlicatFlowConsole` **没有**新文件。
- 它在仓库里留下一个 `alicat-log-6cmdbjhz/` 会话日志目录，属于收尾清理清单里的 `alicat-log-*`。

### 遗留

对话框（设置/设备/诊断/帮助）的真桌面截图需要移动用户指针，本次未做；这些对话框由离屏基线（逐像素）覆盖。

### 对话框的真桌面截图（2026-12-02 补）

不移动用户指针也能拍到对话框：用 `runtime/dialog_shot.py` 在真桌面启动窗口，2.5 秒后**用 QTimer 打开对话框**
（模态循环会让它留在屏幕上），另一个进程用 `drive-and-shot.ps1 -WindowTitle ... -WindowOnly` 抓窗口。

| 对话框 | 窗口尺寸 | 证据 |
|---|---:|---|
| 全局设置 | 1620×1202 | `docs/evidence/real-desktop-2026-12-02-settings.png` |
| 设备设置 | 1260×930 | `docs/evidence/real-desktop-2026-12-02-device.png` |
| 帮助 | 1470×960 | `docs/evidence/real-desktop-2026-12-02-help.png` |

三张都与离屏基线**结构一致**：设置页的设备表（CH4/C2H4/N2/Air，串口 bus1，在线，延迟 16/15/16 ms）、
五个分页（串口/Excel/安全/显示/运行）、已配置串口、系统检测到的串口（COM3/COM1/COM4）；
设备页的仪表回读芯片（气体 CH4 · 单位 SCCM · 固件 A 10v05 · 控制变量 mass_flow · 状态 正常）、身份/数据来源/测量三块。

抓完立即结束进程（不触发 `closeEvent`，不写用户配置）；事后检查没有遗留 pythonw 进程。

### 工况表与两种卡片视图的真桌面截图（2026-12-02 补）

加载示例工况表（318 条、6 个 sheet）并选中第 4 条后抓窗口：

| 画面 | 尺寸 | 证据 |
|---|---:|---|
| 工况表 + **网格**卡片 | 1680×1050 | `docs/evidence/real-desktop-2026-12-02-cards-grid.png` |
| 工况表 + **列表**卡片 | 1680×1050 | `docs/evidence/real-desktop-2026-12-02-cards-list.png` |

照片上可见（真字体、真 DPI）：

- 表头 Sheet / 序号 / 压力 P (kPa) / 稀释剂 / 总烃 XF / CH4 (mol%)，第 4 行高亮、左侧行指示条、右上「4 / 318」；
- 右侧「4/4 在线」：网格模式四张仪表盘卡片（CH4·A、C2H4·B、N2·C、CH4·D，弧线量程 500/250/2000 SCCM），
  列表模式为「实际流量 / 设定流量 / 等待数据 / 温度 24.0 °C / 压力 101.3 kPa / 流速 —」；
- 日志「已加载 318 条工况，6 个 sheet」「设备连接 …·在线」，状态栏「当前工况 #4/318 · 稀释剂 N2 3:1（富甲烷）· 轮询 200 ms · 内存 339 MB」。

说明：脚本参数写的是 `table`/`grid`，但持久化配置里本来就是网格模式，所以第一次抓到的正是**网格**、切一次后是**列表**——
文件名按**实际看到的内容**命名，不按参数名。抓完立即强杀，`runtime/config.json` 的修改时间仍是 01:06:01（未被改写）。

## 内存调查结案（2026-12-02，第 158–159 轮）

第 158 轮看到「5 分钟活动浸泡 130.7 → 210.5 MB」，当时记为未解决。第 159 轮查清了：

### 三个对照实验

| 实验 | 结果 |
|---|---|
| 空转 140 s（加载 318 条工况、5 Hz 轮询，无操作） | 工作集 95.5 → 95.8 MB，**持平** |
| 连续开 20 次设置对话框（真实事件循环外） | 工作集 +1.1 MB、提交 +1.0 MB，**开 8 次后稳定** |
| 定时器驱动、`app.exec()` 真实事件循环 160 s（79 次操作，含 16 次开设置对话框） | 98.6 → 100.2 MB，**前 40 秒涨约 3 MB 后持平**，提交 292.9 → 293.3 MB 完全持平 |

### 结论

**真实运行下没有泄漏。** 那个「5 分钟涨 80 MB」是我自己探针的假象：探针用 `processEvents()` 紧循环驱动，
而 `deleteLater()` 依赖的 `DeferredDelete` 事件在这种循环里**不会被派发**——于是每次关掉的对话框都还挂着，
当然越积越多。用真实事件循环（`QTimer` + `app.exec()`）重测，内存是平的。

### 仍然保留的修复

第 158 轮的改动依然正确且必要：对话框此前**根本没有人调用 `deleteLater()`**，其控件树会一直挂在窗口下，
直到窗口关闭。现在由 `MainWindow._exec_dialog()` 显式释放，实测「开 6 次」的控件增量从 **+1830 → +0**。
新增 `tests/test_dialog_teardown.py`（2 项）把「开 3 次设置/诊断对话框后控件数不得显著增长」固化为回归测试。

### 教训

用 `processEvents()` 循环做长时间浸泡会**制造**内存泄漏假象；浸泡必须跑在真实事件循环里。

### 复核发现并修掉一个真实缺陷：视觉基线「冷启动」抖动（2026-12-02 复核）

用户复核时第一次跑全量验收，**视觉逐像素失败**（6.5 s，比正常的 3.2 s 慢一倍）；立刻重跑又通过。

原因是冷进程的首次渲染：字体与 Qt 样式缓存尚未就绪，同一场景第一次渲染出来的字形抗锯齿与之后不同。
这与第 145 轮把 `card_grid` 移出基线是同一类现象，只是这次命中了一个正常场景。

**修法（不放宽容差）**：比较之前先完整渲染一遍并丢弃结果，再做逐像素比较。

- 真实改动是确定的，两遍渲染都会不一样 → 仍然失败；
- 冷缓存只影响第一遍 → 被丢弃。

验证：

| 项目 | 结果 |
|---|---|
| 连续 3 次全量验收 | 3/3 全绿（6 checks, 0 failed） |
| 变异测试（把 `status_healthy.png` 1 个像素改洋红） | 仍**失败**并报出差异，随后恢复（git 干净） |
| 视觉检查耗时 | 3.2 s → 5.3 s（多一遍渲染的代价） |

## 卡片渲染矩阵（2026-12-02，第 2 轮）

`tests/card_reference/` 存放**原版实现**（提交 `7ec9a9a^`）渲染的 56 张卡片：
列表/网格 × 正常/告警/离线/连接中 × 多尺寸 × 悬停/静止。`tools/check_card_matrix.py`
用当前代码重渲染同一矩阵并逐像素比较，已接入验收门禁（`card matrix` 一项，约 4 s）。

两棵树必须用**同一份样式表**（`tests/card_reference/style.qss`）和**同一个设备身份**，否则
比的是主题漂移和铭牌文字，不是实现差异。

### 这一轮从矩阵里查出来的真问题

| 现象 | 根因 | 修法 |
|---|---|---|
| 网格卡片上/右边框缺失、网格布局全乱 | `drag_handle.py` 在精简重构时丢了 `set_scale`，`_apply_metrics` 抛 `AttributeError`，`resizeEvent` 中断在 `_sync_border_geometry()` 之前 | 恢复原版 `DragHandle`（含 `set_scale`） |
| 交互过的按钮变白字 | `dialogs.qss` 的 `QPushButton:default { color:#FFFFFF }`：Qt 会把 `:default` 移到刚按下的按钮，伪状态优先于普通选择器 | 删除该规则（确认键已用 `objectName=primary`） |
| 关掉设置后底部仍显示「打开全局设置」 | `QAction.setStatusTip()` 写进状态栏消息区并留在那里 | 不再设置任何 status tip |
| 任务栏图标粉色底 | 原 `.ico` 只有透明红标，外壳按主题补底 | 重做 `assets/alicat.ico`（16–256 px，纯白圆角底 + 红标），另存 `alicat_mark_white.png` |

### 性能基线（按恢复后的实现重设，并保留对照）

| 指标 | 原版实现 | 紧凑卡片基线 | 现在 | 新基线 |
|---|---:|---:|---:|---:|
| 轮询周期 | 4.60 ms | 0.419 ms | **0.96 ms** | 1.2 ms |
| 窗口构造 | 414 ms | 153 ms | **208 ms** | 240 ms |
| 首次显示 | 126 ms | 128 ms | **216 ms** | 260 ms |
| 日志追加 | — | 0.0162 ms | 0.016 ms | 不变 |

轮询比原版快 4.8×、构造快 2×；首显示比原版慢 90 ms（原版把卡片构建放在构造期）。
这条取舍经用户确认后写入基线，门禁继续用于防止未来退化。

## 第 3 轮（2026-12-02）— 网格卡片随面板自适应

### 查到的真问题

板卡（`CardBoard`）本身是滚动区的子控件，宽度由内容撑开；面板变宽时**卡片被拉长填满**，而板卡不再收到
`resizeEvent`，于是格子尺寸不再按「面板宽度」重算。实测（离线、1900 px 窗口）：

    修复前：board 855，卡片 423/424/423（格子公式算的是 1108 宽的面板）
    修复后：board 1108，卡片 520/520/520/520（命中 MAX_CELL_W 上限，填满且不溢出）

两处补齐：

1. `_balance_splitter()` 设完比例后安排一次 `_resync_board_geometry()`——格子是按平衡前的面板宽度算的；
2. `_check_panel_view_mode()` 里也调一次——面板宽度是它读到的第一手数据。

### 真桌面复核（`docs/evidence/real-desktop-2026-12-02-grid-wide.png`）

2400×1300 窗口、4 台设备、网格模式：2×2 四张卡片完整显示（CH4 500 SCCM / C2H4 500 / N2 250 / CH4 2000），
每张都有 100 % 弧线、量程标签、仪表指针、温度/压力/流速行，无裁切、无溢出。

### 一个必须说清的插曲

我第一次抓的「宽窗口截图」看起来右列被切掉——**那是我的抓图脚本自己造成的**：脚本只 `resize(2400,1300)`
没有移动窗口，窗口停在 x≈295，右边缘落到屏幕外。把窗口移到 (0,0) 后重抓，布局完好。应用本身没有问题。

### 第 3 轮补充：图标与打包复核（2026-12-02）

`assets/alicat.ico` 已重做为 7 个尺寸（16/24/32/48/64/128/256），实测像素：

    256x256 frame: corner=(0,0,0,0) 圆角外透明 / inside=(255,255,255,255) 纯白底 / 中心=红色标记

exe 用 `build.ps1` 重新打包（PyInstaller 会把这个 ico 嵌进 exe）；打包前必须先结束占用的实例，
否则 `PermissionError: [WinError 32] 另一个程序正在使用此文件`。

重新打包后无头自检（`--self-test`）：`EXIT=0`，`ok=true`，`online=3`，`apply_ok=true`，`shut_ok=true`。

注意：**开发运行**（`python run_app.py`）的任务栏图标是 Python 自己的图标——`force_taskbar_icon()` 从
`sys.executable` 取图标。只有打包后的 exe 才会显示新的白底 Alicat 图标。

## 第 4 轮（2026-12-02）— 关掉对话框后仍挂着的提示条

用户原话：「指的是全局设置窗口都关掉了，底部状态栏还显示『打开全局设置』」。

### 复现（进程内，真实路径）

    action: True  widget: True
    after dwell:        popup=True   toast=False
    after open+close:   popup=True   toast=False     ← 提示条还在
    statusBar message:  ''

### 根因

那个「打开全局设置」不是状态栏消息，是**自绘的扁平提示条**（`TooltipPopup`，顶层窗口）。
`TooltipController` 只在鼠标移开、或 `resizeEvent`/重建板卡时取消它；**打开模态对话框时没有任何人取消**，
于是提示条一直浮在窗口上，对话框关掉后看起来就像状态栏残留。

### 修法

1. `TooltipController.hide_now()`：公开的「取消待定 + 收起已显示提示条」；
2. `MainWindow._exec_dialog()` 在 `exec()` 之前调用它——所有对话框（设置/设备/诊断/扫描/帮助/关于/两个 Excel 导入/文件选择器）都走这一个入口。

### 复测

    after dwell:      popup=False   （探针的假光标触发了取消）
    after open+close: popup=False   ← 修好

并新增 `tests/test_tooltip_clears.py`（2 项，确定性、不依赖真实鼠标）：

- `hide_now()` 能把已显示的提示条收起并清空待定文本；
- 打开设置对话框后提示条不再可见。

### 第 5 轮修正：按钮变白的真正出处（2026-12-02）

第 2 轮我删掉了 `assets/dialogs.qss` 里的 `QPushButton:default { color:#FFFFFF }`，**那只是三份拷贝之一**。
真正的源头在 `alicat_console/ui/theme.py` 的全局样式里：

```css
QPushButton#primary, QPushButton:default { background:#316CF4; color:#FFFFFF; ... }
```

Qt 会把 `:default` 状态给「最后一个被按下的按钮」，于是**任何**普通按钮按下后都变成蓝色主按钮、文字转白。

### 变异对照（同一探针，同一个 ghost 按钮）

| 样式 | 常态墨色 | 被设为 `:default` 后 |
|---|---:|---:|
| 修复前（含 `QPushButton:default` 蓝色规则） | 200（#344054） | **397（蓝底白字）** |
| 修复后 | 200 | **200（仍是深色）** |

（墨色 = 按钮截图里最小的 RGB 之和：200 ≈ #344054 深灰，397 ≈ #316CF4 蓝底。）

新增 `tests/test_button_ink.py`（2 项，像素级）：

- ghost 按钮被设为 `:default` 后墨色必须仍 < 260（不再白字）；
- `objectName=primary` 的确认键仍然是蓝底（红通道 < 120、蓝通道 > 200）。

### 启动动画变化：字体装得太晚（2026-12-03）

用户反馈「启动动画会发生变化，似乎是字体问题；除了进度条和底下的加载字都不要变化」。

**实测定位**：`app.py` 里 splash 在字体之前创建——

```
400  app = QApplication(...)
409  splash = StartupSplash(); splash.show()      ← 此时还没有中文字体
427  install_chinese_font()                        ← 6.4 ms 之后才装
```

于是启动画面的标题/logo 用回退字体渲染，和原版不一样。

**修法**：把 `app.setStyle("Fusion")` 与 `install_chinese_font()` 提到 splash 创建之前（字体安装代价实测 **6.4 ms**）。

**验证**：同一份 `splash_render.py` 在两棵树渲染三个进度状态并逐像素比对——

| 进度 | 差异像素 |
|---:|---:|
| 6（读取配置） | **0** |
| 60（加载界面） | **0** |
| 100（完成） | **0** |

新增 `tests/test_startup_order.py`（2 项）：源码顺序断言「字体与 Fusion 样式必须先于 `StartupSplash()`」，
防止以后为了抢首帧又把顺序调回去。

### 2026-12-04：选中对比度、残留悬停、步进器、关于窗口

| 报告 | 根因 | 修法 | 证据 |
|---|---|---|---|
| 选中文字变白看不清 | 多处只写 `selection-background-color`（浅色），没写 `selection-color`，Qt 回退到调色板的 `HighlightedText`（白） | 给 `theme.qss` 输入框规则、`diagnostics.qss` 控制台补深色 `selection-color` | `tests/test_selection_and_hover.py` 遍历全部 QSS，断言「每个浅色选中背景都必须自带文字色」 |
| 对话框关掉后按钮还留着交互底色 | 打开模态对话框时按钮收不到 Leave 事件，`WA_UnderMouse` 一直为真 | `_clear_stuck_hover()`：对指针下的控件补发 Leave，并把工具栏按钮的 `WA_UnderMouse` 清掉；`_exec_dialog()` 前后各调一次 | 同一测试里断言「打上标记 → 调用后标记消失」 |
| 界面缩放选手动后倍数改不了 | 对话框 QSS 把 `QSpinBox/QDoubleSpinBox` 的上下按钮设成 `width:0; height:0`，数字框没有步进器，只能靠键盘输入 | 恢复 15×15 的步进器（保留扁平底色与 hover） | 探针在步进列测得 159 个深色像素（此前为 0） |
| 关于窗口排版不自然、路径不能改 | 单个「打开文件夹」按钮、两行路径挤在一起 | 重排：标题行（图标/名称/版本 + GitHub 链接）、说明行、路径卡片（每行：标签 + 可选中换行路径 + 「修改路径」「打开文件夹」两个图标按钮）、右下关闭 | 真桌面截图 `docs/evidence/real-desktop-2026-12-04-about.png` |

配套的数据能力（让「修改路径」真的有用）：

- `config.remembered_data_dir()` / `set_data_dir()`：程序旁写一个 `data-path.txt`，下次启动优先用它——数据目录可以搬走；
- `AppConfig.excel_backup_dir`：Excel 备份目录可指向别的磁盘，`_source_backup_dir()` 优先取它。

公开仓库：`https://github.com/Awenforever/AlicatFlowConsole`（main 已更新到当前历史，About 里的 GitHub 链接指向它）。

### 2026-12-04（第二轮）：关于窗口细节 + 版本号

| 反馈 | 处理 |
|---|---|
| GitHub 出现两个链接 | 合成一个扁平按钮：link 图标 + 「GitHub」文字，整块可点，悬停浅灰底 |
| 「修改路径」和「全局设置」图标一样 | 新增 `pencil` 字形（斜笔杆 + 笔尖），与设置齿轮、滑杆都不撞 |
| 「打开文件夹」按钮矮一头 | 两个按钮都 `setFixedSize(24, 24)` 且按 `AlignVCenter` 入行，之前是 QPushButton 默认内边距把高度撑开 |
| 两个按钮要有边框变无边框 | 改用 `_FLAT` 样式：无边框、透明底、悬停 `#EEF2F7`、按下 `#E4EAF2` |
| 文件对话框不是 macOS 风格 | 新增 `FolderPicker(MacDialog)`：圆角白底 `QTreeView`、品牌蓝选中（`#EAF2FF`/`#1D4ED8`）、红点标题栏、右下「取消 / 选择」、带「新建文件夹」；不再调用 Windows 原生对话框 |
| 版本号僵尸在 0.3.0 | `__version__` 升到 **0.4.0**；启动画面改为读 `__version__`（此前硬编码 `v0.3.0`）；`build.ps1` 的 zip 名改为从源码读取版本。新增 `tests/test_version_single_source.py`（3 项）防止再出现硬编码副本 |
| 排版更紧凑 | 外边距 20/18/20/14、间距 12、卡片内边距 12/9/10/9；去掉撑满的空 stretch，窗口按内容自适应（680×316 逻辑像素） |

### 2026-12-04：打包瘦身 211.5 MB → 125.3 MB（zip 96.5 → 52.3 MB）

**根因**：`build.ps1` 用命令行参数调 PyInstaller，仓库里的 `AlicatFlowConsole.spec` **从未被使用**（死文件）。
于是 `datas=[('assets','assets')]` 把整个字体目录塞了进去，`excludes=[]` 让 PIL/numpy 跟着 openpyxl 一起进来。

**改动**（提交见下）：

| 项 | 前 | 后 | 省 |
|---|---:|---:|---:|
| Invictus Sans SC 字重 | 6 个（11 MB × 6 = 66 MB） | Regular + Semibold（22 MB） | **44 MB** |
| PIL（`_avif` 7.9 MB + 其余） | 11.3 MB | 0 | **11.3 MB** |
| numpy + OpenBLAS | 6.4 + 20.6 MB | 0 | **27 MB** |
| 其它（numpy.dist-info 等） | 0.4 MB | 0 | 0.4 MB |
| **合计** | **211.5 MB** | **125.3 MB** | **86.2 MB（−41%）** |

zip：96.5 MB → **52.3 MB**。

**字重取舍的实测依据**（`runtime/font_weight_test.py`）：界面只引用 400/500/600/700 四个权重，
而 400/600/700 在「全部字重」与「Regular+Semibold」两种装载下**度量完全一致**；
只有 500（Medium，仅 7 处引用）差 1 px 宽度。因此删 Thin/Ultralight/Light/Medium 四个字重。

**保留**：`opengl32sw.dll`（20.6 MB）。这是 Qt 的软件 OpenGL 回退，远程桌面/无显卡驱动的台架上
没有它就会启动失败——省这 20 MB 不值得冒打不开的风险。

**顺带修掉一个真 bug**：`--self-test` 在打包版里报 `NameError: load_workbook_data`
（它依赖 `from alicat_console.app import *` 的星号导入）。改为显式导入后，
打包版自检读到 **318 条工况 / 6 个 sheet / 3 台在线 / apply+shut ok**。

**门禁**：新增 `tests/test_bundle_budget.py`（3 项）——体积 < 150 MB、四个多余字重不得出现、
PIL/numpy 等不得回流。

### 2026-12-04（续）：字体子集化，118.9 MB / zip 48.7 MB

**方案**：保留整个 CJK 统一表意文字区（U+4E00–U+9FFF，20,992 字）+ ASCII/Latin-1/标点/全角，
丢掉这个控制台永远用不到的 2 万余字形。实测环境有 195 个系统字体家族（雅黑/黑体/宋体/微软正黑全在），
即使遇到未收录的字也会自动回退，不会出现方框。

**工具**：`tools/subset_fonts.py`（fontTools 4.69.1），输出到 `assets/fonts-subset/`。

| 字体 | 原始 | 子集后 |
|---|---:|---:|
| Inter-Regular / Medium / SemiBold | 0.34 MB × 3 | 0.11 MB × 3 |
| InvictusSansSC-Regular | 10.97 MB | **5.41 MB** |
| InvictusSansSC-Medium | 10.92 MB | **5.38 MB** |
| InvictusSansSC-Semibold | 10.90 MB | **5.37 MB** |
| **合计** | **33.8 MB** | **16.5 MB** |

**字重补回**：Medium 重新进包，界面 7 处 `font-weight:500` 不再回退到 Regular。

**渲染一致性**（同一段文字，原字体 vs 子集字体逐像素比对）：

```
按 Excel 工况表逐个下发设定值到多台质量流量控制器   diff=0
MFC 设备监控 · 4/4 在线                              diff=0
写入失败时 全部关断（安全）                          diff=0
0.000 sccm  24.0 °C  0.0 kPa                        diff=0
氩气 / 阈值 / 龘 / 鑫 / 玥                          diff=0
TOTAL differing pixels: 0
```

**构建接线**：`build.ps1` 在 PyInstaller 之前调用 `tools/subset_fonts.py`（有 fontTools 才跑，
否则用仓库里已提交的子集）；`AlicatFlowConsole.spec` 优先取 `assets/fonts-subset`。

**新增测试** `tests/test_subset_fonts.py`（3 项）：每个字重都有子集、子集必须小于原字体 70%、
**子集必须覆盖界面全部 700+ 个汉字**。

**体积**：211.5 MB → **118.9 MB**（−44%）；zip 96.5 MB → **48.7 MB**（−50%）。
打包版自检：318 条工况 / 6 sheet / 3 台在线 / apply+shut ok。
