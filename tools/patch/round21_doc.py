from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 21. 弹窗尺寸、按钮顺序与性能审计（2026-11-22 20:05）

**弹窗**：`attach_mac_chrome` 现在按内容（含 QScrollArea 的滚动内容）计算首开尺寸并夹到屏幕可用区的 94%；尺寸手柄放进布局右下角（之前的 `resizeEvent` 实例赋值 Qt 不会调用，手柄一直停在 (0,0)）。设置/设备两个弹窗的底部按钮统一为 **取消 · 应用 · 保存**。

**性能**（`runtime/perf_probe.py`，本机冷启动，单位 ms）：

| 操作 | 耗时 |
|---|---|
| 配置加载 | 1.3–2.6 |
| 主窗口构造 | 1800–2300 |
| 主窗口显示 | 740–840 |
| 打开全局设置 | 880–950 |
| 打开设备设置 | 720–840 |
| 打开扫描窗 | 270–380 |
| 帮助 / 关于 | 195 / 142 |
| 网格↔列表切换 | 15–44 |
| 追加 50 行日志 | 710–860（约 14–17 ms/行） |

**已修根因**：

- `app_data_dir()` 每次都调用 `tempfile.gettempdir()`；本机该调用 707 ms（600+ 次 stat）。已改为直接读 `TEMP/TMP`，`app_data_dir` 实测 3.2 ms。
- 主窗口的全局事件过滤器对每个控件的每个事件都进入 Python（一次 30 行日志就 4900 次调用），现在只处理鼠标按下/移动两类事件。
- 审计中误把 `CardBoard.eventFilter`（真正负责卡片拖动的那份）当成重复定义删除，导致拖动失效；已恢复并用 `test_device_cards.InplaceDragTests` 验证。

**仍慢的根因（下一轮）**：

1. 主窗口构造 ~2 s：`_build_ui` 自身约 0.7–1 s，网格/列表两套看板在启动时都构建；应改为只建当前视图、另一套惰性构建。
2. 设置/设备弹窗 ~0.9 s：所有标签页内容一次性构建；应改为首次切换标签时惰性构建。
3. 日志行 ~15 ms/行：每行 7 次 `setStyleSheet`（Qt 逐行解析 CSS）＋独立控件；应改为全局 QSS + objectName，并批量插入。
'''
p.write_text(t, encoding='utf-8')
print('round21 recorded')