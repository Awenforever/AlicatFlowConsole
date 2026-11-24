# FlowVision 设备通信与核心能力清单（Alicat.Core · new 版）

> 读者：负责复刻/对接 FlowVision 设备层与协议层的 agent。
> 范围：`runtime/flowvision/re/decompiled/new` 的 `Alicat.Core`（协议/设备/动作/混气）＋与 `old` 的差异。
> 证据格式：`文件:行号`，路径相对 `decompiled/new`（注明 old 的除外）。
> 只读静态分析，未运行程序、未接实机；标注【未确认】处需实机或抓包复核。

## 0. 五条最关键结论

1. **协议族只有三种，不是按商业型号分支**：`DeviceType` 仅 `Alicat / BASIS / CODA / Unknown`（`Alicat.Core/Alicat.Core.Devices/DeviceType.cs:3-9`）。全树检索 EPC / MCR / MC / MCD 均 0 命中。能力判定靠**固件版本＋寄存器位＋型号附加串（Adders）**，见 §5。
2. **CODA 是 Modbus RTU 主站，寄存器号 1-based 且访问时减一**：`ReadInteger(reg)` → `ReadInteger(slave, reg-1)`（`Alicat.Core/Alicat.Core.Devices/CODADevice.cs:509-537`），写同理（`:544-562`）。**例外**：特殊命令寄存器 999 与存在性探测寄存器 2052 用绝对地址（`:564-576`）。照抄手册 1-based 编号会整体错一位。
3. **old 不是第二套协议实现**：`old` 的工程引用二进制 `Alicat.Core.dll`（`old/FlowVision2.0.csproj:94-96`），old 内检索 `$$R` / `??G` / `CFG` / `DV` 全为 0。故 old/new 无重复协议代码；new 是把 Core 展开并新增 BASIS、CODA、GasMixing、Modbus、ControlOptimization。
4. **确有“核心已实现、界面未接入”的死代码**：`Alicat.Core.Actions.GasMixing` 全套动作与 `MixModule` 20 ms 轮询在 Core 完整可用，但 `Alicat.WPF`、`FlowVision2` 中 `MixModule|GasMix|PPB` 引用为 **0**（grep）。混气 UI 不存在。
5. **动作集合与需求清单不一致**：`Actions` 内检索 `Unit` **0 命中** → **没有 set-units 动作**；也没有 PID/ramp 动作、通用 pause/resume、非混气设备的 alarm-limits 动作。这些只在命令层（`Measurement.WriteDefaultUnit`、`Control.WriteSetpointMaxRampRate`、`PID.Write`）与 UI 对话框里。详见 §6、§9。

## 1. 版本对照与“重复/过时”判断

| 对象 | old | new | 判断 |
|---|---|---|---|
| 协议核心 | 二进制 `Alicat.Core.dll`（`old/FlowVision2.0.csproj:94-96`） | `Alicat.Core` 源码，netstandard2.1（`Alicat.Core/Alicat.Core.csproj:5`） | 非重复；new 是唯一可读协议实现 |
| UI | FlowVision2.0 单工程 | 拆为 `Alicat.WPF` + `FlowVision2`，两者仍引用 `Alicat.Core.dll`（`new/FlowVision2/FlowVision2.csproj:104-106`、`new/Alicat.WPF/Alicat.WPF.csproj:94-96`） | 复刻以 Core 为准 |
| Modbus | old 无 `Modbus` 命中 | `ModbusConnection` + NModbus（`Alicat.Core/Alicat.Core.csproj:33-34`） | new 新增，CODA 主通道 |
| 气体混合 | 无 | `Commands.GasMixing` + 混气动作 | new 新增，无 UI（结论 4） |
| 固件烧写 | old 有 Bootloader 对话框 | Core 内 `Bootloader` 全实现，含 R23/R24 互斥校验（`Alicat.Core/Alicat.Core.Commands/Bootloader.cs:386-390`） | 功能重复但 new 更完整 |
| 终端/串口日志 | old `TerminalView` | `SerialLogger` CSV（`Alicat.Core/Alicat.Core.Services/SerialLogger.cs:29-52`） | new 更结构化，old 终端为调试遗留 |

## 2. 传输层（Connection）

| 项 | 值 / 行为 | 证据 |
|---|---|---|
| 行结束符 | `"\r"` | `Alicat.Core/Alicat.Core.Devices/Connection.cs:16` |
| 默认超时 | 500 ms | 同上 `:18` |
| 无线（BLE）超时 | 900 ms | `:20` |
| 存在性探测超时 | 250 ms | `:22` |
| 表命令超时 | 1200 ms | `:24` |
| 串口参数 | 8N1、无握手、DTR/RTS 关闭 | `Alicat.Core/Alicat.Core.Devices/SerialPortConnection.cs:63-77` |
| 打开时序 | 打开→清缓冲→写 3 个换行→等 100 ms→清缓冲 | 同上 `:124-146` |
| 每次写前 | 清收发缓冲 | 同上 `:155-170` |
| 读行算法 | 轮询 ReadExisting，10 ms 空闲等待，超时抛 `TimeoutException`（附已收内容） | `Alicat.Core/Alicat.Core.Devices/BufferedConnection.cs:75-127` |
| 失步恢复 | 读超时/表中断 → MarkDesynchronized → DrainCore 静默排空 | `Connection.cs:66-68, 399-405`；`BufferedConnection.cs:47-73` |
| 非法字符 | 0-7、14-31、127 删除；8-12 替换为空格 | `Connection.cs:26-30, 439-441` |
| 事务串行化 | 单一 AsyncQueue | `Connection.cs:40, 97-99` |
| 轮询互斥 | PollTurns 队列 | `Connection.cs:42, 80-83` |
| 事务语义 | 写→读一行；可改超时/保留换行/无线模式 | `Connection.cs:97-174` |

传输实现 5 种：`SerialPortConnection`、`ModbusConnection`、`BlueGigaConnection`（BLE 服务 `C5E69884-105C-41A2-AB07-ECD590E24814`，`Alicat.Core/Alicat.Core.Devices/BlueGigaConnection.cs:19-25`）、`USConvertersConnection`（BLE 服务 `0003ABCD-...-00805F9B0131`，`Alicat.Core/Alicat.Core.Devices/USConvertersConnection.cs:20`）、`ComboSerialPortAdapter`（NModbus IStreamResource 适配，`Alicat.Core/Alicat.Core.Devices/ComboSerialPortAdapter.cs:7-95`）。

**陷阱**：`Device` 构造函数遇到 `SerialPortConnection` 会自动替换为 `ModbusConnection`（`Alicat.Core/Alicat.Core.Devices/Device.cs:174-177`）。老 ASCII 设备在 new 里也跑在 Modbus 连接对象上（但走 ASCII 事务），调试勿被类型名误导。

## 3. 三种协议族的帧格式

| 协议族 | 请求帧 | 应答帧 | 证据 |
|---|---|---|---|
| Alicat 老 ASCII（`Device`） | `<ID><空格><命令>\r`；裸帧读取 = `<ID>\r` | 一行，`\r` 结束；表命令多行 | `Device.cs:395-403` |
| BASIS ASCII | `<ID><命令>\r`（**无空格**） | 一行；扩展协议为 `TEXT <int> [...]` | `BASISDevice.cs:479-492` |
| CODA ASCII | `<ASCIIID><命令>\r`（如 `A` + `CFG P`） | 一行；`?` 表示被拒 | `CODADevice.cs:596-599`；`Alicat.Core/Alicat.Core.Commands.CODA/ASCIIControl.cs:216-218` |
| CODA Modbus RTU | 从站 = `byte.Parse(DeviceID)`，NModbus 生成功能码（读保持/写多寄存器） | 标准 RTU；异常码 → `SlaveException` | `CODADevice.cs:257, 509-576`；`Alicat.Core/Alicat.Core.Devices/ModbusConnection.cs:101-103` |
| MixModule | 同 Alicat 老 ASCII，命令前缀 `MX...` / `QMXS` | 一行，定长 token 序列 | `Alicat.Core/Alicat.Core.Commands.GasMixing/Mix.cs:38-95` |

**帧解析要点**

- 老设备数据帧是**定宽 token**：`VisibleString` 逐段切；EmulateBlueBoard/BASIS 中气体字段（ID 703）特殊定宽 7 字符，HighResolution 为 6 字符（`Alicat.Core/Alicat.Core.Commands/Measurement.cs:559-585`）。
- 列清单：6v+ 用 `??D+`（`Alicat.Core/Alicat.Core.Commands/DataFrame.cs:181-183`）；老固件用寄存器位推断（同文件 `:56-153`）。
- 帧格式：`Registers.Read(87)` bit128 → EmulateBlueBoard；6v+ 再看 `Read(96)` bit32 → HighResolution（`DataFrame.cs:184-200`）。
- 占位 `---` → `None`（`Alicat.Core/Alicat.Core.Data/MeasurementUtil.cs:101-105`）；数值提取用正则去非数字（`:37-51`）。
- 条数不符抛异常：`Expected exactly {N} measurements, but found {M}`（`Measurement.cs:549-557`）。

## 4. 命令 / 寄存器矩阵

### 4.1 Alicat 老 ASCII 命令（`Device`）

| 命令组 | 帧 | 作用 | 实机 |
|---|---|---|---|
| 寄存器读 | `$$R<n>` | 读寄存器 n，应答 `<ID> <n>=<int>` | 是 |
| 寄存器写 | `$$W<n>=<v>` | 写寄存器（float 用 ToStringFull） | 是 |
| 设备信息 | `??M*`（表）、`??M4/5/6/7/9` | 型号/序列/制造日期/校准日期/软件版本 | 是 |
| 版本 | `ve` | 现代版本串（BLE 用无线模式） | 是 |
| 数据帧 | 裸 `<ID>` | 读一帧 | 是 |
| 气体表 | `??G*` | 气体列表 | 是 |
| 量程/单位 | `FPF <statID> [unitID]` | 读某统计量量程与单位 | 是 |
| 默认单位写 | `FPS 1 0 0 <statGroup> <unitID>` | 6v+ 改默认单位 | 是 |
| 按需测点 | `DV 1 <id>[:unit] ...` | 自定义帧，最多 13 个 | 是 |
| 流量平均 | `DCA 4` / `DCA 4 <ms>`（≥10.5） | 流量平均时间常数 | 是 |
| 压力平均 | `DCA 2` / `DCA 2 <ms>`（≥10.5） | 压力平均时间常数 | 是 |
| 去皮 | `$$V`（流量）、`$$P`（压力） | 500 ms 超时 | 是 |
| 总量清零 | `$$T` | 清累积 | 是 |
| 屏幕锁 | `$$L` / `$$U` | 锁/解锁面板 | 是 |
| 设点 | 纯数字行（64000 counts 制） | 见 §4.4 | 是 |
| 斜坡 | `SR` / `SR <rate> <unitID>`（≥7.11） | 设点斜坡 | 是 |
| 批总量 | `TB 1` / `TB 1 <v>`（≥4.29） | 批量目标 | 是 |
| 改 ASCII ID | `@=<char>` | 改字符地址 | 是 |
| 改波特率 | `W17=<编码>` | 见 §4.5 | 是 |
| 版本表 | `??D+` | 帧列定义（6v+） | 是 |
| 控制优化 | `LCTR/LCTCS/LCTCF/LCRC/QLGTP` | PID 自整定/响应分析 | 是 |
| 固件烧写 | `FIRMWARE UPDATE`、`R`、`*W17=16640` | 进 Bootloader/查状态 | 是（高风险） |

证据：`Alicat.Core/Alicat.Core.Commands/Registers.cs:42,68,95`；`ManufactureInfo.cs:65,175,235-239`；`Gas.cs:29,60`；`Measurement.cs:224,315,484`；`Flow.cs:24,46,58`；`Pressure.cs:37,60,72`；`Totalizer.cs:57`；`Screen.cs:26-31`；`Control.cs:250,299,363`；`Alicat.Core/Alicat.Core.Devices/Device.cs:358,374`；`ControlOptimization.cs:43,97,112,132,149`；`Bootloader.cs:119,627`。

### 4.2 CODA Modbus 寄存器（1-based，访问时 -1）

| 寄存器 | 类型 | 作用 | 证据 |
|---|---|---|---|
| 1012 | float | 主设点写 | `Alicat.Core/Alicat.Core.Commands.CODA/Control.cs:219` |
| 1015 | float | 批量总量大小 | `Alicat.Core/Alicat.Core.Commands.CODA/Totalizer.cs:58` |
| 1018 | float | 阀门直驱（0..1） | `Control.cs:318` |
| 1106 / 1114 / 1118 | float | 质量 / 体积 / 标准体积满量程 | `Alicat.Core/Alicat.Core.Commands.CODA/Flow.cs:30,36,42` |
| 1110 | float | 流量平均（一阶滤波系数） | `Flow.cs:47,63` |
| 1112 | float | 密度 | `Alicat.Core/Alicat.Core.Commands.CODA/Measurement.cs:51,510` |
| 1120 / 1122 / 1124 | float | P / I / D 增益 | `Control.cs:83,281-283` |
| 1126 | float | 阀门偏置 | `Control.cs:136,289` |
| 1128 | float | 上电设点（%） | `Control.cs:337` |
| 1130 | int | 设点源（1=模拟） | `Control.cs:142` |
| 1131 | int | 阀门覆盖（5=直驱） | `Control.cs:90,169` |
| 1132 | int | 回路控制变量（0/1/2） | `Control.cs:90` |
| 1133 | int | 是否控制器；单位块起点（连读 6 个） | `Control.cs:86,126`；`Measurement.cs:254` |
| 1134/1135/1138/1144 | int | 各默认单位 ID | `Measurement.cs:344,385,405,411,423,432` |
| 1137 | int | 总量类型（0 质量 / 1 体积 / 2 标准体积） | `Alicat.Core/Alicat.Core.Commands.CODA/Totalizer.cs:24` |
| 1139 | float | STP 温度 | `Measurement.cs:62,516` |
| 1141 | int | 当前气体 ID | `Measurement.cs:60` |
| 1142 | float | 大气压 | `Measurement.cs:448` |
| 1150-1152 | 3×uint16 | 固件版本三段 | `Alicat.Core/Alicat.Core.Commands/ManufactureInfo.cs:344-350` |
| 1153-1154 | 2×uint16 | 序列号（BCD 反转拼装） | `:323-338` |
| 1155 | uint32 | 用途不明【未确认】 | `:47` |
| 1201-1202 | 2×uint16 | 去皮运行标志 / 状态位 | `Alicat.Core/Alicat.Core.Commands.CODA/Tare.cs:66`；`CODADevice.cs:457` |
| 1203-1216 | 14×float | **整块测量快照** | `Alicat.Core/Alicat.Core.Commands.CODA/Measurement.cs:134,211` |
| 1219 | float | 阀门驱动 ×100 得 % | `Control.cs:140` |
| 1229 | float | 标准体积流量 | `Measurement.cs:175,180` |
| 999（绝对） | 2×uint16 | **特殊命令口**（cmd, arg） | `CODADevice.cs:564-571` |
| 2052（绝对） | - | 存在性探测 | `:573-576` |

**特殊命令表**（`SpecialCommand(cmd, arg)`）：

| cmd | arg | 作用 | 证据 |
|---|---|---|---|
| 4 | 1 / 0 | 开始 / 中止去皮 | `Alicat.Core/Alicat.Core.Commands.CODA/Tare.cs:42,61` |
| 5 | 0 | 总量清零 | `Alicat.Core/Alicat.Core.Commands.CODA/Totalizer.cs:64` |
| 11 | 0/1/2 | 设回路控制变量 | `Control.cs:234` |
| 12 | 0 | 保存到 EEPROM | `Control.cs:338`；`Measurement.cs:494` |
| 15 | 0 / 1 | 总量暂停 / 恢复 | `Totalizer.cs:69,74` |
| 16 | 0..5 | 阀门覆盖（取消/关/开/保持/直驱） | `Control.cs:229,233,303,307` |
| 17 | 1 | 保存 PID / 阀门偏置 | `Control.cs:284,290` |
| 18 | 0 / 1 | 设点源 数字 / 模拟 | `Control.cs:240` |
| 32767 | id | 改 Modbus 从站号 | `Alicat.Core/Alicat.Core.Commands/ManufactureInfo.cs:359` |
| 32768 | baudIndex | 改波特率 | `:367` |

### 4.3 BASIS ASCII 命令（legacy v1 / expanded v2）

| 命令组 | v1（legacy） | v2（expanded） | 证据 |
|---|---|---|---|
| 版本 | `RV` / `VE` | 同 | `Alicat.Core/Alicat.Core.Commands/ManufactureInfo.cs:105-117` |
| 协议切换 | `P` / `P2` / `P 1` | 同 | `Alicat.Core/Alicat.Core.Commands.BASIS/DataFrame.cs:104-125` |
| 序列号 | `RN` / `SN` | 同 | `ManufactureInfo.cs:109,116` |
| 数据帧 | 裸 `<ID>` | `DV 255` | `DataFrame.cs:139` |
| 帧结构 | 5 字段 | 6 字段（≥2.8）/ 实际读 8 字段 | `:31-81` |
| 气体 | 帧内文本 / `G<id>` | `GS`、`GS <id>`、`GS *` / `GS <id>` | `Alicat.Core/Alicat.Core.Commands.BASIS/Gas.cs:59-99,184` |
| 设点 | counts（4000 制） | `S <value>` | `Alicat.Core/Alicat.Core.Commands.BASIS/Control.cs:327-334` |
| 设点源 | `RS` / `WS=<A|D|U>` | `LSS` / `LSS <A|S|U>` | `:61-97, 246-295` |
| PI 增益 | `RX`/`RY` / `WX=`/`WY=` | `LCG` / `LCG <P> <I>` | `Alicat.Core/Alicat.Core.Commands.BASIS/PID.cs:27-91` |
| 去皮 | `V`（3 s 超时） | `V` | `Alicat.Core/Alicat.Core.Commands.BASIS/Flow.cs:59-68` |
| 自动去皮 | `RE` / `WE=0|1` | `ZCA` / `ZCA <0|1>` | `Alicat.Core/Alicat.Core.Commands.BASIS/Tare.cs:16-38` |
| 流量平均 | `RA` / `WA=` | `DCA` / `DCA <n>` | `Flow.cs:17-57` |
| STP 温度 | `RR` / `WR=` | `RT` / `RT <C>` | `Alicat.Core/Alicat.Core.Commands.BASIS/STP.cs:39-84` |
| 总量 | `TC`、`TB`、`T` | 同（≥2.8） | `Alicat.Core/Alicat.Core.Commands.BASIS/Totalizer.cs:21-55` |
| 阀门保持 | - | `HPUR` / `HPUR <pct>` / `C` | `BASIS/Control.cs:365-379` |
| 斜坡 | - | `SR` / `SR <rate> <unit>`（≥3.0） | `:337-352` |
| 满量程 | `F`（解析 SCALE:） | `FPF 0/1/2` | `Alicat.Core/Alicat.Core.Commands.BASIS/Measurement.cs:266-324` |
| 改从站号 | `WM=<id>`（<2.8） | `MA <id>`（≥2.8） | `BASISDevice.cs:663-679`；`BASIS/Config.cs:44-54` |
| 改 ASCII ID | - | `@=<char>`，失败退化为写寄存器 46 | `BASISDevice.cs:681-697` |
| 恢复出厂 | - | `FACTORY`（≥2.8） | `BASIS/Config.cs:56-62` |

### 4.4 设点归一化（三家不同，易错）

| 协议族 | 归一化 | 前置校验 | 证据 |
|---|---|---|---|
| Alicat 老 | `counts = round(v/scale*64000)`；Negative 取负；Bidirectional `round(v/scale*32000)+32000`；下限 0 | 必须控制器、设点源须数字、可被 PreventSetpointOverrange 拒 | `Alicat.Core/Alicat.Core.Commands/Control.cs:275-300` |
| BASIS | v2 直接 `S <value>`；v1 `round(v/scale*4000)` | 非控制器/模拟源/负值抛异常；% 单位按满量程折算 | `Alicat.Core/Alicat.Core.Commands.BASIS/Control.cs:307-335` |
| CODA | 直接写 float 寄存器 1012（**无 counts 换算**）；直驱写 1018 = pct/100 | 必须控制器、设点源须数字、3.x≥3.0.8 量程 ×2、负值/超量程拒绝 | `Alicat.Core/Alicat.Core.Commands.CODA/Control.cs:180-221` |

### 4.5 波特率与地址

| 项 | 值 | 证据 |
|---|---|---|
| 全部支持 | 2400/9600/19200/38400/57600/115200/230400/460800 | `Alicat.Core/Alicat.Core.Util/BaudRates.cs:5` |
| 标准 | 9600..115200 | `:7` |
| BASIS | 4800/9600/19200/38400/57600/115200 | `:9` |
| 兼容（老设备限制） | 9600/19200/38400/57600 | `:11` |
| 混气模块机间速率 | 码 1..6 → 2400..115200 | `Alicat.Core/Alicat.Core.Commands.GasMixing/Mix.cs:162-170` |
| 老设备改波特率 | `W17 = DeviceID[0]*256 + 240 + index`【编码含义未确认】 | `Alicat.Core/Alicat.Core.Devices/Device.cs:373-374` |
| BASIS 改波特率 | 写寄存器 21 = BaudRates.Basis 索引 | `BASISDevice.cs:643-652` |
| CODA 改波特率 | `SpecialCommand(32768, BaudRates.All 索引)` | `ManufactureInfo.cs:363-369` |
| 从站地址 | `byte`（0-255），CODA 用 `byte.Parse(DeviceID)` | `CODADevice.cs:257` |
| 兼容串限制 | 版本串含 `-E`/`-P` 时强制 CompatibleBaudsOnly | `Alicat.Core/Alicat.Core.Services/DeviceManager.cs:204-216` |

### 4.6 重试 / 超时 / 恢复（全部数值）

| 场景 | 策略 | 证据 |
|---|---|---|
| 事务超时 | 默认 500 ms（无线 900 ms），可 per-call 覆盖 | `Connection.cs:18-20, 132-135` |
| 表命令 | 1200 ms 或按期望行数提前结束；空表打 `<empty_table>` | `Connection.cs:24, 176-290` |
| 存在性检查 | `ExceptionUtil.Retry(2, 帧读取)`；Modbus 用 35 ms；再读寄存器 16 | `Device.cs:415-436` |
| 轮询失败 | 连续 5 次错误进入恢复 | `Device.cs:226-238`；`CODADevice.cs:361-373`；`BASISDevice.cs:304-316` |
| 恢复策略 | 初始 1 s 指数退避、上限 8 s、4 次探测、3 次“连接不存在” | `Alicat.Core/Alicat.Core.Devices/ReconnectPolicy.cs:22-28, 30-72` |
| 恢复失败 | 停轮询并推 DeviceUnreachableException | `Device.cs:242-251` |
| Modbus 串口自愈 | 枚举所有 COM 口逐个 Update 试探 | `Device.cs:282-305` |
| 固件烧写 | 默认 19200、编程超时 1000 ms、最多 3 次事务、R23/R24 互斥 | `Bootloader.cs:19-25, 386-390, 494-505` |
| 去皮（CODA） | 启动后 500 ms 轮询状态；动作层另加固定 10 s | `Alicat.Core/Alicat.Core.Commands.CODA/Tare.cs:40-57`；`Alicat.Core/Alicat.Core.Actions.Devices/TareAction.cs:31` |

## 5. 设备“型号/系列”支持与能力表

代码没有商业系列枚举。实际区分维度：

| 维度 | 取值 | 证据 |
|---|---|---|
| DeviceType | Alicat / BASIS / CODA / Unknown | `Alicat.Core/Alicat.Core.Devices/DeviceType.cs:3-9` |
| 固件世代 | `DeviceVersion` vs `ModernDeviceVersion`（含 Adders 附加串列表） | `Alicat.Core/Alicat.Core.Commands/ManufactureInfo.cs:464-478`（`/<adder>` 解析） |
| 类型探测 | Modbus 读 32768 成功→BASIS；否则读 21 成功→Alicat；都异常→CODA；ASCII 侧以 `R1`/`RV`/`VE`/`CFG SN` 兜底 | `Alicat.Core/Alicat.Core.Devices/ModbusConnection.cs:269-355` |
| 型号来源 | `??M*` 表 model/mdl 行；BASIS 固定 BASIS 或 BASIS2；CODA 为 CODA Controller / CODA Meter | `ManufactureInfo.cs:88-196` |

**能力闸门（可直接当能力表用）**

| 能力 | 闸门 | 证据 |
|---|---|---|
| 总量批量 | ≥4.29 且总量类型 ≠ None；含 MXM 附加串的机型除外（≥10v 走 `TB 1`） | `Alicat.Core/Alicat.Core.Commands/Control.cs:146-167` |
| 设点斜坡 | ≥7.11 | `:168-180, 235-251` |
| 控制优化（PID 自整定） | ≥10.13 | `:181` |
| 流量/压力平均改法 | ≥10.5 用 `DCA`，否则寄存器 47 | `Alicat.Core/Alicat.Core.Commands/Flow.cs:18-48`；`Pressure.cs:31-62` |
| 负/双向设点模式 | ≥6.14 | `Control.cs:253-267` |
| NTP 参考条件 | 6v+ 且支持 Normal 质量单位 | `Alicat.Core/Alicat.Core.Commands/STP.cs:30-38` |
| CODA 阀门覆盖 | ≥2.21.6 | `Alicat.Core/Alicat.Core.Commands.CODA/Control.cs:166-170` |
| CODA 直驱 / 阀门显示 | ≥2.21.21 或 ≥4.1.5 | `:106-113, 140, 316-319` |
| CODA 标准体积 / STP 温度 / 气体显示 | ≥2.26 或 ≥4.6 | `Alicat.Core/Alicat.Core.Commands.CODA/Measurement.cs:79-92, 165` |
| CODA ASCII 参数（DENS/GASID 等） | PreferASCII 且 ≥2.24 | `:46-61` |
| BASIS 扩展协议 | ≥2.8（协议 v2） | `Alicat.Core/Alicat.Core.Commands.BASIS/DataFrame.cs:107-125` |
| BASIS 气体表 `GS *` | ≥3.0.5 | `Alicat.Core/Alicat.Core.Commands.BASIS/Gas.cs:56-73` |
| COMPOSER 混合气 | ≥5；`GC` 组分查询 ≥9 | `Alicat.Core/Alicat.Core.Commands/Composer.cs:30-33, 56-59` |

> 【未确认】任务提到的 M/MC/MCR/EPC 系列与上述版本的映射，反编译代码中**没有任何映射表**；`FeatureProperties`（66 KB）只有统计量/单位/状态码表（`Alicat.Core/Alicat.Core.Data/FeatureProperties.cs:181-266, 1723-1728`），不含型号能力矩阵。

## 6. DeviceAction 清单（作用 / 参数 / 前置 / 失败 / 实机 / 重复判断）

基类：`UserAction.Run(token) → ActionSession`（`Alicat.Core/Alicat.Core.Actions/UserAction.cs:9-29`）；`DeviceAction` 仅持有 `UserValue<DeviceReference>`（`Alicat.Core/Alicat.Core.Actions.Devices/DeviceAction.cs:7-27`）；`ActionSession` 是冷 `IObservable<ActionProgress>` 包装（`Alicat.Core/Alicat.Core.Actions/ActionSession.cs:7-18`）。

| 动作类 | 作用 | 参数 | 前置/分支 | 失败处理 | 实机 | 重复/过时 |
|---|---|---|---|---|---|---|
| TareAction | 去皮 | device | BASIS→Flow.Tare；CODA→StartTare + 固定等 10 s；其他→Tare.All（流+压） | 无 try/catch，异常冒泡 | 是 | 与 BASISTareAction/CODATareAction 语义重叠 |
| SetGasAction | 换气 | device, Gas | CODA 仅发一条“不支持”进度，**无任何写操作** | 无 | 是 | 与 BASISChangeGasAction 重叠 |
| SetpointAction | 写设点 | device, UserValue<double>, MeasurementInfo | BASIS 走 double；CODA/其他走 Reading | 校验在命令层（非控制器/模拟源/负值/超量程抛异常） | 是 | 与 BASISSetpointAction/CODASetpointAction 重叠 |
| ResetTotalizerAction | 总量清零 | device | 三家分支 | 无 | 是 | 与 CODAResetTotalizerAction/MixResetTotalizerAction 重叠 |
| SetTotalizerBatchAction | 设批量 | device, UserValue<double>, Option<UnitOfMeasure> | BASIS 需 ≥2.7；CODA 走 float；其他走 Control.WriteReadTotalizerBatch | **捕获异常并推 Failure 进度**（唯一带失败语义的动作） | 是 | 无重复 |
| SerialCommandAction | 发原始命令 | device, string | 无，直接 device.Transact | 无；应答放进进度消息 | 是 | 逃生舱，建议保留 |
| DisplayDataFrameAction | 显示一帧 | device | 三家分支（CODA 用 Measurement.ReadAll 拼帧） | 无 | 是 | 与 CODADisplayDataFrameAction 重叠 |
| DisplayGasAction | 显示气体 | device | BASIS / 其他分支 | 无 | 是 | 无重复 |
| CODAPauseTotalizerAction / CODAResumeTotalizerAction | 暂停 / 恢复累积 | device | 仅 CODA，SpecialCommand(15,0/1) | 无 | 是 | **其他协议族无对应动作**（缺口） |
| CODATareAction / BASISTareAction | 强类型去皮 | 强类型 device | 直接命令层 | 无 | 是 | 语义重叠；**BASISTareAction 放错命名空间**（在 Actions.CODA，`Alicat.Core/Alicat.Core.Actions.CODA/BASISTareAction.cs:8`） |
| 混气动作（17 个） | 见 §8 | MixModuleReference + 各参数 | 见 §8 | 多为直通，异常冒泡 | 是（需 MixModule） | Core 内自洽；**UI 未接入** |
| AnalogOutputAction / DigitalOutputAction | 模拟 / 数字输出 | ioDevice, channel, value | 仅 IO 设备（AIOUSB），与 Alicat 无关 | 无 | 是（需 IO 硬件） | 无重复 |
| LogAction | 日志起停 / 单条 | LogReference, LogActionType | Start / Stop / WriteSingleEntry | 无 | 否（纯本地） | 无重复 |
| RunScriptAction | 跑子脚本 | ScriptReference | 递归订阅进度 | 无 | 否 | 无重复 |
| ConditionalAction / LoopCount / LoopCondition / LoopForever / DelayAction / DisplayMessage / DisplayNumericValue / DisplayConditionValue | 流程控制 | 条件 / 次数 / 时长 / 文本 | token 检查取消 | 无 | 否 | 无重复 |
| ChangeCustomNumericVariableAction / ChangeCustomDeviceVariableAction / ChangeCustomConditionVariableAction | 改变量 | 变量引用 + 值 | 变量需可解析 | 无 | 否 | 无重复 |

**缺口（对照任务清单）**：set units ✗（`Actions` 内 Unit 0 命中）、PID/ramp 动作 ✗（仅命令层）、通用 pause/resume ✗（仅 CODA）、非混气设备 alarm limits ✗、CODA 换气 ✗（动作层显式不做）。

## 7. 数据采集

| 项 | 事实 | 证据 |
|---|---|---|
| 模式 | **纯轮询**，无流式/推送；每轮读一帧 | `Device.cs:208-239`；`CODADevice.cs:337-374`；`BASISDevice.cs:286-317` |
| 默认周期 | 150 ms（三家一致） | `Device.cs:181`；`CODADevice.cs:259`；`BASISDevice.cs:267` |
| 周期算法 | `Looper`：跑完再补 `Rate - elapsed`，最小 1 ms；改周期节流 50 ms 重启 | `Alicat.Core/Alicat.Core.Timing/Looper.cs:85-108, 59-70` |
| 采集内容（老设备） | 一帧 ASCII，按列定义解析成 Measurement 列表 | `DataFrame.cs:201-207` |
| 采集内容（CODA） | 一次读 14 个 float 寄存器（1202 起实际地址），整块反转后配对；单位块缓存，UnitsNeedUpdate 时刷新 | `Alicat.Core/Alicat.Core.Commands.CODA/Measurement.cs:94-164` |
| 采集内容（BASIS） | v2 走 `DV 255`，8 字段定宽解析 | `Alicat.Core/Alicat.Core.Commands.BASIS/DataFrame.cs:137-145` |
| 批量一致性 | `BatchedMeasurements` 用 AsyncLocal 缓存同一日志/图表周期读数，按 13 个/批分组 | `Alicat.Core/Alicat.Core.Services/BatchedMeasurements.cs:17-93` |
| 单帧上限 | 自定义帧最多 13 个测点 | `Alicat.Core/Alicat.Core.Commands/Measurement.cs:311-315` |
| 时间戳 | `Log.Run` 在**读取前**取 `DateTime.Now`，写入 Time 列（ISO 或自定义格式），可选 Elapsed 列 | `Alicat.Core/Alicat.Core.Logs/Log.cs:167-188`；`CSVLog.cs:143-150` |
| 图表时间轴 | `Alicat.Core.Charts` 内 `DateTime|Timestamp|Stopwatch` **0 命中** → 相对时间，`XyDataSeries<TimeSpan,double>` 由 WPF 侧构造 | grep；`new/FlowVision2/FlowVision.Views/ChartView.xaml.cs:126` |
| 缓冲 | 无环形缓冲；仅 BatchedMeasurements 一次性缓存 + 读缓冲 Extra | `Alicat.Core/Alicat.Core.Devices/BufferedConnection.cs:11` |
| 单位换算 | 按类别静态换算表（基准单位 + 线性/仿射），温度仿射（°F/°C/K/°R） | `Alicat.Core/Alicat.Core.Data/UnitConversions.cs:36-357, 359-400` |
| counts / percent 伪单位 | 单位 ID 62 = counts（64000 满量程）、63 = percent；缺量程则按 ReadScale 换算 | `Alicat.Core/Alicat.Core.Commands/Measurement.cs:330-384`；`FeatureProperties.cs:1696-1720` |
| 异常帧 | 读超时→失步排空；定宽解析失败→ParseException；条数不符→异常；`---`→None；旧固件剥离状态码 | `Connection.cs:399-405`；`Measurement.cs:566-584`；`ManufactureInfo.cs:176-186` |
| 设备状态码 | 22 个：8EP/ADC/AOT/ATL/COM/EMO/EXH/HLD/LCK/LFP/MOT/MOV/OPL/OVR/POV/P2O/SVC/TMF/TOV/UFV/VOV/ZRO | `FeatureProperties.cs:1723-1728`；`Screen.IsLocked` 用 LCK（`Alicat.Core/Alicat.Core.Commands/Screen.cs:18-22`） |
| 原始报文抓取 | `SerialLogger` CSV：Data/Type/Connection/Time/Initial_Response_ms/Total_Response_ms | `Alicat.Core/Alicat.Core.Services/SerialLogger.cs:40-52` |

## 8. 气体混合（MixModule）与 COMPOSER

**关键判断**：混合算法在设备固件内，主机只做配置 + 状态解析。代码中没有 PPB/配比求解、没有闭环分配逻辑（`Alicat.WPF`、`FlowVision2` 对 `PPB|MixModule|GasMix` 0 命中；Core 内只有读写命令与解析）。

| 命令 | 读写 | 语义 | 证据 |
|---|---|---|---|
| `QMXS 2` | 读 | 状态帧：status（bit6==2 混合中、bit8 报警、bit32 服务模式）、flags、压力/温度/流量/标准体积单位、气体数、进料源数、各气体 ID、报警开关、分析仪开关、压力/温度/流量/标准体积、分析仪 PPB、各气体 PPB、各进料源状态 | `Alicat.Core/Alicat.Core.Commands.GasMixing/Mix.cs:38-95` |
| `MXRS [state]` | 读写 | 期望状态：0 清报警并启动 / 1 停止 / 2 清报警 / 3 静音 / 4 服务模式 | `Mix.cs:96-108`；`DesiredMixState.cs:3-10` |
| `MXRFL` | 读 | 混气允许最小/最大流量 | `Mix.cs:109-120` |
| `MXRPA [min]` | 读写 | 定时去皮间隔（分钟） | `:121-133` |
| `MXRFU [s]` | 读写 | UFV/MOT 容差时间 | `:134-146` |
| `MXRD [0|1]` | 读写 | 动态混合开关（ForceDynamicMixing 强制同步） | `:147-159`；`Alicat.Core/Alicat.Core.Devices/MixModule.cs:73-82` |
| `MXDSR [code]` | 读写 | 机间波特率（码 1..6） | `:160-181` |
| `MXPM <gas>=<ppb>` / `<gas>=G<group>` / `<gas>=U` | 读写 | **混合目标**：定值 PPB / 分组跟随 / 跟踪 | `:182-225` |
| `MXSS` | 写 | 保存为上电配置 | `:228-231` |
| `LV` / `LV *` / `LV <statID>` | 读写 | 混气控制变量类型，并与主通道 Control.ReadType 交叉校验 | `MixControl.cs:41-84` |
| `S <v>`（≥5.9 且 reg96 bit4 清）或两行表 | 写 | 混气设点 | `MixControl.cs:85-114` |
| `MXRBP` / `MXREP` / `MXREV` | 读写 | 启动压力 / 停止压力 / 停止体积（模式 1=禁用，2=阈值+单位） | `:115-213` |
| `MXREA` | 读写 | 停止行为位掩码：bit1 停混气、bit2 清总量 | `:214-237` |
| `MXME [Y|N]` | 读写 | 报警总开关 | `Alicat.Core/Alicat.Core.Commands.GasMixing/MixAlarm.cs:24-37` |
| `MXV [v]` | 读写 | 报警标准体积 | `:38-51` |
| `MXPLS <gas> [min max]` | 读写 | **单气体报警上下限（PPB）**，写入前校验 min≤max | `:52-68`；`Alicat.Core/Alicat.Core.Actions.GasMixing/SetMixAlarmLimitsAction.cs:24` |
| `MXAC` | 读 | 分析仪配置（模式/气体号/量程） | `Alicat.Core/Alicat.Core.Commands.GasMixing/Analyzer.cs:19-30` |
| `MXGI` / `MXFSI` / `MXDI` / `MXDO` / `MXSP *` / `MXDFD` / `MXSPS` / `MXSLS` / `MXDMF` / `MXFSLPS` / `MXFSM` / `MXFSFRS` | 读写 | 组分气体表、进料源增删改、设备增删改、管路拓扑（`F1>D2`、`D1>D@`）、闪烁定位（15 s）、标签、单设备最小流量 %FS、进料源最小压力、进料源组分、进料源最大流量 | `MixComponent.cs:51-232, 235-381` |

**混气动作（17 个，全部直通命令层，无失败语义）**：StartMixing（MXRS 0）、StopMixing（1）、SetMixState、MixSetpoint、SetMixControlType、SetMixGasTargets、MixResetTotalizer、SetMixAlarmLimits、SetMixAlarmToggle、SetMixAlarmStandardVolume、SetMixFlowStartPressure、SetMixFlowStopPressure、SetMixFlowStopVolume、SetStopMixingOnFlowStop、SetResetTotalizerOnFlowStop、SetMixScheduledTareInterval、SetMixUFVMOTTolerance、SetMixDeviceToDeviceBaudRate（`Alicat.Core/Alicat.Core.Actions.GasMixing/*.cs`）。

轮询结构：MixModule 每 **20 ms** 一轮：QMXS → 2 个高优先命令 → 3 个低优先命令 → 动态混合开关纠偏（`Alicat.Core/Alicat.Core.Devices/MixModule.cs:63-97, 110-169`）。

**COMPOSER（混合气定义，与 MixModule 无关）**：气号 236..255；≥5 才支持；`??G<id>` 列表、`GC <id>` 查组分（≥9）、`GM <name> <id> <pct> <gasID> ...` 新增（≥2 组分，百分比截断 2 位）、`GD <id>` 删除（`Alicat.Core/Alicat.Core.Commands/Composer.cs:25-116`）。

## 9. 未确认 / 建议补测

1. **老设备 W17 波特率编码**【未确认】：`DeviceID[0]*256 + 240 + index` 与 Bootloader 的 `*W17=16640`（0x4100，低字节 0）不一致，需实机读回寄存器 17 才能确定 code 表。
2. **CODA 寄存器 1155**【未确认】：`ReadIntegerU32(1155)` 返回值用途不明（`Alicat.Core/Alicat.Core.Commands/ManufactureInfo.cs:47`）。
3. **CODA 14-float 块顺序**【部分确认】：靠代码内偏移反推（`Alicat.Core/Alicat.Core.Commands.CODA/Measurement.cs:129-163` 与单点读地址对齐），未在实机核对 word 顺序（高字在前）与 1203→1202 的 1-based 偏移；建议抓一次原始 RTU 帧。
4. **BASIS v2 帧字段数**【未确认】：代码同时存在 6 字段与 8 字段定义（`Alicat.Core/Alicat.Core.Commands.BASIS/DataFrame.cs:47-81`），实际走向取决于版本分支。
5. **Unknown 类型的后果**：`Registers.Read` 默认分支会向非 Modbus 设备发 `$$R`（`Alicat.Core/Alicat.Core.Commands/Registers.cs:39-44`）；若设备实为 CODA 而类型判定失败，会持续超时，无防护（代码事实，影响未实机验证）。
6. **无 UI 的混气与 IO**：Core 已实现但 UI 未接入，是“待上线”还是“已废弃”无法从代码判定（无注释、无 feature flag）。
7. **双 UI 目标不明**：`Alicat.WPF` 与 `FlowVision2` 均引用同一 `Alicat.Core.dll`；`FlowVision2` 为 WinExe、`Alicat.WPF` 为库，发布目标未从代码确认。

