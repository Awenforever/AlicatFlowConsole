# ustc-wmw 测试机准备（2026-11-23）

台架 `100.97.69.64`（desktop-vilq6f0）已无法复电，设备实体转移至 `ustc-wmw`。本页记录新测试机的准备状态。

## 主机

| 项 | 值 |
|---|---|
| 名称 | ustc-wmw（DESKTOP-MGCJK2F） |
| 地址 | 100.69.4.101（ssh 别名 `ustc-wmw`，用户 `wmw`） |
| 系统 | Windows 11 专业版 10.0.26300 |
| 权限 | SSH 会话内为管理员 |
| 磁盘 | C: 剩余约 666 GB |
| 会话 | console 会话 1（wmw 已登录） |

## FlowVision 安装

| 版本 | 路径 | 状态 |
|---|---|---|
| 2.0.23（旧） | `C:\AlicatFlowVision\2.0.23\FlowVision2.0_x64.exe` | 启动测试通过（进程存活） |
| 2.2.1（新） | `C:\AlicatFlowVision\2.2.1\FlowVision2_x64.exe` | 启动测试通过（进程存活，WS ~156 MB） |

- 默认安装位置为每用户 `%LOCALAPPDATA%\Programs\FlowVision 2.0`；升级会把旧文件留在同目录，两版 exe 并存。
- 为便于后续逆向，两版已各复制一份到 `C:\AlicatFlowVision\<版本>`，互不干扰。
- 安装介质：`C:\Users\Administrator\Downloads\flowvision\`（FlowVision2_0_Latest.exe / FlowVision2_Latest.exe）。
- **历史干扰**：用户曾自行安装 FlowVision 后强杀进程并手工删除（未走卸载）。检查结果：注册表只剩一条 FlowVision 卸载项、目录无残留锁、当前两版均可启动；未发现需修复的损坏。

## AlicatFlowConsole 部署

- 发布包解压到 `C:\AlicatRig\AlicatFlowConsole`（exe 同级含 `_internal` 与字体）。
- `--self-test` 通过：模拟 4/4 设备连接、apply、shut。
- 待硬件到达后：枚举 COM → 生成 config → `--probe-hardware` → `--setpoint-check` → Modbus 只读/写/Hold → 10 分钟 daemon。
- D4（daemon“已恢复”提示）需要交互桌面会话；该机已有 console 会话 1，可在设备到场后做。
