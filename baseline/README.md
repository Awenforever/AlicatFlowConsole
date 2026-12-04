# 冻结基线：AlicatFlowConsole 0.4.0（2026-12-04）

> 读者：接手这个仓库的人、以及准备改动 UI/性能的人。用途：说明「当前这一版」作为参照物到底是什么，
> 以及怎么证明你手上的包就是它。

## 这一版是什么

| 项 | 值 |
|---|---|
| 版本 | 0.4.0 |
| 提交 | 109c22f（标签 milestone-baseline-2026-12-04） |
| 归档 | AlicatFlowConsole-v0.4.0-win64.zip |
| 归档 SHA-256 | 4C4F5CEE1509DCA62E365E89B9D513CA29FC36C29DAA12CEE42814D336EAADEA |
| 解压后体积 | 118.9 MB |
| 字体 | 6 个子集字面（Inter x3 + Invictus Sans SC 400/500/600），合计 16.5 MB |

## 验证它就是这一版

1. 哈希对得上：Get-FileHash .\AlicatFlowConsole-v0.4.0-win64.zip -Algorithm SHA256
2. 打包版自检：dist\AlicatFlowConsole\AlicatFlowConsole.exe --self-test --config config.rig.json --output st.json
   （期望 ok=true / online=3 / apply_ok=true / shut_ok=true / excel_conditions=318）
3. 验收门禁：.venv\Scripts\python.exe tools\acceptance_check.py --bench（期望 7 checks, 0 failed）

## 这一版锁定了什么

- 卡片渲染：tests/card_reference/ 里 56 张原版渲染图，矩阵逐像素比对（列表/网格 x 正常/告警/离线/连接中 x 多尺寸 x 悬停）。
- 字体：子集字面覆盖界面全部 700+ 汉字，渲染与原字面逐像素一致（tests/test_subset_fonts.py）。
- 体积：包体 118.9 MB / zip 48.7 MB，tests/test_bundle_budget.py 守住 150 MB 上限。
- 性能：tests/bench_baseline.json 里的阈值（窗口构造 240 ms、首显示 260 ms、轮询 1.2 ms 等）。
  注意：本机常被其它任务占满（取样时 window ctor 从 226 ms 波动到 1021 ms），
  门禁是唯一权威——空载时稳定通过，负载高时会失败，重跑即可。
- 交互：tests/ 下 400+ 项单测，含提示条、按钮配色、启动顺序、版本单源等回归。

## 与上一个基线的差别

| | v0.2.0（旧） | v0.4.0（本基线） |
|---|---:|---:|
| zip | 39.1 MB | 48.7 MB |
| 卡片 | 精简卡片 | 原版 DeviceCard（粒子/指针/量程/设备色边框） |
| 字体 | 全量 6 字重 33.8 MB | 子集 3 字重 16.5 MB |
| 依赖 | 含 PIL/numpy | 已剔除 |
| 验收 | 无渲染矩阵 | 56 例矩阵 + 400+ 单测 |

体积比旧基线大是因为功能变多（原版卡片、诊断、Excel 双向同步），不是退步。
