from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 16. 目标收口（2026-11-22 14:30）

全部证据来自**打包后的 exe**（`runtime/frames-final/`）：

| 项 | 证据 |
|---|---|
| A 自绘文件对话框 | `file-dialog.png`（红黄绿 + 蓝色 Finder 文件夹）；`tests/test_mac_file_dialog.py` |
| B 高度不足切列表 | `short-window.png` + `frames.log` 行 `short-window view=list panel=866x245`；显式 `PANEL_MAX_WIDTH=1180` |
| C 按钮等高 | `frames.log` 行 `header settings=37 source=37 drag=37` |
| D 放大单调 | 19 张 `frame-NN-*.png` + `frames.log`：14.45 → 31.50 单调，520px 上限后封顶 |

另：控制口测试改用临时端口（本机 18765 被 DSH 占用）；`build.ps1` 结束前 `Unblock-File`，消除 Windows“发布者无法验证”弹窗。
'''
p.write_text(t, encoding='utf-8')
print('goal round recorded')