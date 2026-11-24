from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "docs" / "re-flowvision" / "01-final-list.md"
t = p.read_text(encoding="utf-8")
old = "## 3. UI 改动 residual（逐项待批，不实施）"
new = """## 3. 操作员决策（2026-11-24）与实施状态

| 决策 | 结果 |
|---|---|
| U1 Excel 保温列 + 自动步进 | **批准并已实施**：`dwell.py` 识别保温列（保温/保持/稳定/采样/hold/dwell/sample 等），`Condition.dwell_seconds` 落库；应用成功后按秒启动保温窗口，状态栏显示剩余与采样数；勾选“自动步进”时到点自动进入下一条并应用，可随时取消；归零会自动取消保温窗口 |
| U2 稳态摘要 | **批准并已实施**：每次保温结束写 `condition_summary.csv`（目标/均值/最小/最大/标准差/设定均值/偏差百分比/样本数/窗口秒），并在运行日志逐台打印一行 |
| U3 长时趋势 | **不实施**，采用 CSV 离线出图 |
| 调零范围 | 流量 `$$V` + 压力 `$$P` 都做（对齐 FlowVision Tare.All） |
| 单位写 | **移除设备侧写单位**，只做软件换算；`change_units` 只接受“设备已是该单位”的情况，其余明确拒绝并说明 |

新增测试：`tests/test_dwell.py`（8 项：列识别、秒数解析、均值/极差/标准差、零目标无偏差、离线无行、CSV 落盘）。

## 4. 剩余 UI residual（未批准，不实施）"""
assert old in t
t = t.replace(old, new, 1)
old2 = "| U3 | 长时趋势视图（多序列/时间窗/PNG/CSV 导出） | 长实验趋势对比 | 与现有 StreamBuffer/CSV 三份同源；维护成本高 | 可延后；先离线出图 |"
new2 = "| U3 | 长时趋势视图（多序列/时间窗/PNG/CSV 导出） | 长实验趋势对比 | 与现有 StreamBuffer/CSV 三份同源；维护成本高 | **已否决**：走 CSV 离线出图 |"
assert old2 in t
t = t.replace(old2, new2, 1)
old3 = "| U5 | 只读交互终端 | 排障 | 流式/独占/切 ID 风险 | 不建议 |"
new3 = "| U5 | 只读交互终端 | 排障 | 流式/独占/切 ID 风险 | 不建议 |\n| U7 | 保温/自动步进的界面细化（进度环、跳过按钮） | 使用体验 | 现有倒计时已够用 | 观察后再定 |"
assert old3 in t
t = t.replace(old3, new3, 1)
p.write_text(t, encoding="utf-8")
print("final list updated")
