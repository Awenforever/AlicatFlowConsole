from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 11. 第六轮（2026-11-22 09:35）

- 迷你对盘：按操作员要求再下移 8px（基准线 gap 由 1px 变 -7px，文字仍置顶）。
- macOS 风格：新增 `ui/mac_chrome.py`（`MacDialog` + 红黄绿三点 + 圆角 + 拖动标题条），全部 QDialog 子类改为继承它；扫描对话框自带的重复大标题隐藏。
  截图：`runtime/mac-settings2.png`、`runtime/mac-scan.png`。
- 字体：Windows 无 SF Pro/PingFang 且无法联网下载；改为按优先级选 `SF Pro Text → Inter → Segoe UI Variable → Segoe UI`，中文回落 `PingFang SC → Microsoft YaHei UI`，字距 -0.1px。若以后提供 Inter/PingFang 字体文件可直接放进 `assets/fonts` 打包；SF Pro/PingFang 受授权限制不能随软件分发。
- 扫描闪窗：对话框现在**没有原生标题栏**，普通窗口帧不可能再出现；会话 1 抓屏因前台焦点被 DSH 占用，未取到本窗口画面。
'''
p.write_text(t, encoding='utf-8')
print('round6 recorded')