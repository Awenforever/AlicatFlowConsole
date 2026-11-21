# 守护进程（alicatd）：为什么拆、怎么用

> 读者：开发者 / 需要判断"为什么界面崩了设备还能安全"的操作员。

## 为什么

GUI 无法保证自己不卡：一次阻塞的对话框、一次 Excel 解析、一次 Windows 卡顿，
都会让轮询停住。轮询一停，设定值就停在原地——**这是实验事故**。

所以串口必须由独立进程持有：`alicatd`。界面的生死不再决定设备的状态。

## 现在的行为（P1 里程碑，已实现）

| 事件 | daemon 的反应 |
|---|---|
| 启动 | 打开串口、按 200 ms 轮询、监听 127.0.0.1:8766 |
| 界面连接 | 立即推送 hello（设备列表）与 state |
| 界面静默 ≥3 s | **安全停机**：逐台 `S0` → `HC`，之后保持只读轮询 |
| 安全停机期间收到写命令 | 拒绝，回复 `safe stop active; resume first` |
| 界面重新连接并 hello | 解除安全停机（resume） |
| 只读模式 | 永不写设备，安全停机只记一条日志 |
| 断电/拔线 | 由现有 Engine 的重连与 LinkWatchdog 处理 |

## 协议

一行一个 JSON，双向：

```
客户端 → 守护: {"cmd":"hello"} {"cmd":"state"} {"cmd":"zero_all"}
              {"cmd":"hold_all"} {"cmd":"set","device":"...","value":12.5}
              {"cmd":"stop"}
守护 → 客户端: {"type":"hello","port":...,"devices":["A","B","F"]}
              {"type":"state","devices":[{...}],"safe_stopped":false}
              {"type":"ack",...} {"type":"error","message":"..."}
```

## 运行

```
python -m alicat_console.daemon --config <配置> --port 8766 [--read-only] [--demo]
```

## 尚未完成（下一步）

1. 界面改为"连接 daemon"而不是自己开串口（引擎适配层 + 设置项）；
2. 安全停机策略可选：`zero`（默认，归零关阀）或 `hold`（保持上次设定）；
3. 崩溃后 daemon 保持运行，界面重启即接管（不再需要重新扫描）；
4. 与 `tools/supervisor` 合并为一套启动策略（daemon 常驻，界面随用随开）。

## 资源占用

- 一个 socket 线程 + 一个轮询线程；
- 每 200 ms 一次 `poll_all`，状态字典按设备数线性增长，不缓存历史；
- 无 GUI 依赖，可单独跑在后台。
