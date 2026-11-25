from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## 2026-11-25 清理轮（非 UI 收尾 + 12:51 清单）

**已改并待全量验证**

- 网格卡片告警条：改为先量仪表盘实际绘制顶部，空白够就用“设定值与仪表盘之间的空白”居中；不够就把条放进设定值行的右侧空白（不再压住设定值，也不再遮仪表盘/不增高卡片）。
- 切工况：先播左端指示条动画，再在动画结束后执行 apply，避免总线写入阻塞动画导致卡顿。
- 状态栏：右侧统计标签宽度随文本收紧（清掉旧的最小宽度），所有分隔符恢复等距。
- 串口协议下拉框改用 FlatCombo（此前的原生 QComboBox 是“丑下拉框”来源）。
- 来源列绑定声明单位后立即刷新单元格样式（超限染色/可编辑不必等下一轮刷新）。
- 崩溃策略收敛为两项（zero 默认 / keep），删除 hold；hard_shut 恒为 True；Excel 换算只做一次（绑定时的 scale）。

**仍需确认/未完成**

- 窗口底部被遮挡（Windows/桌面工具可用区差异）未复现；需在 wmw 真机截图确认后处理。
- 告警条位置已用 offscreen 截图验证；真机字体/缩放下的位置待目视确认。
- 超限单元格浅红/可编辑依赖真实 Excel 关联列，需用台账文件验证。

## wmw 实机状态（2026-11-25）

- FlowVision 2.0.23 与 2.2.1 均能启动（2.2.1 WS≈157 MB）。
- 串口：COM3（Prolific）、COM4（FTDI，S/N ABBCDSQPA）存在且能打开；**19200/9600 下设备均无任何回应**（listen=0、poll=0）。判断为 MFC 未上电或未接到这两只适配器；需现场确认电源与接线。
'''
p.write_text(t, encoding='utf-8')
print('docs updated')
