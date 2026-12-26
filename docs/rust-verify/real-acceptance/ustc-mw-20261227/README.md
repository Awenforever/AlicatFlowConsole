# ustc-mw 真实桌面：构建 8 离线状态截图（2026-12-27 05:43，100% DPI）

- 构建 8 = `b3e52956e2d84034145057f1daa8211303cfc7a13cc3e4f0d6c2d66616f8776d`（40,590,880 B，R255 网格 + R255b 列表修复，含 R245 压力换算）。05:41 用会话 1 计划任务 `dsh-alicat-inst8` 运行 `setup.exe --silent --scope machine -Wait` 静默部署到 ustc-mw：rc=0，安装 exe 40,590,880 B / mtime 05:41:38 / sha256 `b3e52956…f8776d`；**config 前后 5976 B / `f1787d3a535c30d5…` / mtime 2026-12-21 02:05:53 未变**；无进程、无 tare-history。
- 05:43 用户已解锁（LogonUI=0）时以正常配置启动构建 8（无 `--demo`；`--control-port 47531`；pid 100840，session 1，hwnd 26159760，rect 270,66–1390,766 → client **1120×700**，AppliedDPI=96 → 100%），仪表仍离线：

| 文件 | 内容 |
|---|---|
| `01-build8-offline-1120x700.png` | 完整窗口（1120×699）。工具栏 打开 Excel / 重新加载(灰) / 扫描设备 / 全局设置 / 诊断 / 演示模式 / 只读模式 / 帮助 / 关于；左「实验工况表」0/0 尚未导入 Excel；「运行日志」全部 8·工况 0·信息 2·告警 6·错误 0：05:43:03 告警 设备连接 He A·COM3·Unit A·离线（命令 "A" 失败：等待响应超时（0.45s））、CH4 B·COM4·Unit B·离线（命令 "B" 失败：等待响应超时（0.45s））、串口已打开但没有设备响应；将继续按…；05:43:04 告警 上次运行未正常退出，已重新接管设备，设定值请确认后再继续。（toast 同类）；右「MFC 设备监控」**0/2 在线**、两张卡 He·Unit A 与 CH4·Unit B，均「重连中」；底部状态栏 轮询 200 ms · 绿色·333 MB。 |
| `02-build8-offline-cards-zoom.png` | 右栏两卡放大 2×：标题蓝色水滴 He▾ + Unit A / 绿色火焰 CH4▾ + Unit B（14.5px 档）、右 齿轮 + 3 竖条 + 拖拽点、「重连中」灰胶囊；身份轨贴左边框（连接中脉动色）；`设定 — slipm / sccm`；空表盘（仅浅灰轨）中心 **—** + 单位；右侧迷你表指针在起点、左下有设备色窗口扇区标记（离线设备 full_scale=0 → 无满量程文字，与 Python `f"{full_scale:g} {unit}" if full_scale>0 else ""` 一致）；底部 **红 thermometer — ℃ / 紫 pressure — kPa / 蓝 wind —**；与 Python `tests/card_reference/grid-offline/connecting` 金样的结构（灰轨、无彩色弧、破折号读数、重连中徽标）一致。 |

- 清理：停 pid 100840；删任务 `dsh-alicat-u8a/u8s`（rc=0）；删 `C:\Users\wmw\AppData\Local\Temp\alicat-gui-b8`（6 项）复查不存在；无进程；exe 仍构建 8 `b3e52956…`；config `f1787d3a…` 未变；无 tare-history；LogonUI=0。`C:\ProgramData\AlicatFlowConsole\session.running` 存在（强制结束遗留，下次启动的崩溃恢复告警来源，R232 已记录）。
- 未做：真实仪表读数（仪表离线；`--probe-hardware` 04:05:22 仍 ok=false online=0）；设备在线窗口项（GUI 链路自检点击、控制口 gas/set/zero 路径）。

