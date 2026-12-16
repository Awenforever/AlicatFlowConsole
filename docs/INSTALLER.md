# 安装包（Windows）

> 读者：需要把 Alicat Manifold Vision 装到台架机器上的人。用途：说明安装包产物、它做了什么，
> 以及「未知发布者」提示与证书的关系。

## 证书现状（2026-12-04 核对）

| 存储 | 数量 | 证书 |
|---|---:|---|
| `CurrentUser\Root` | 1 | `1C2ADD83…` CN=Alicat Lab Root CA（到 2036-12-04） |
| `CurrentUser\TrustedPublisher` | 1 | `ACA01F11…` CN=Alicat Lab（到 2031-12-04） |
| `LocalMachine\Root` | 0 | 未使用机器级安装，没有写入 |

`dist/AlicatFlowConsole/AlicatFlowConsole.exe` 的签名状态：`Valid`。

**这些是这台构建机的状态，不是别人的。** 别人机器上装完会有他们自己的一份；
安装器卸载时会按 `install.json` 里记录的指纹精确删除，不会误删其它证书。

> 为什么强调这一点：2026 年 11 月做签名试验时，`invictus` 的根存储里累积了 10 个
> `CN=Alicat Flow Console Local Test CA` 的旧测试根，每个都等于「拿着它私钥签的东西机器都认」。
> 已按清单清理，只留当前链。**每次换证书都要把旧的从所有装过的机器上删掉。**

核对命令：

```powershell
Get-ChildItem Cert:\CurrentUser\Root, Cert:\CurrentUser\TrustedPublisher |
    Where-Object { $_.Subject -like '*Alicat*' } |
    Select-Object Thumbprint, Subject, NotAfter
```

## 产物

| 文件 | 说明 |
|---|---|
| `dist/installer/AlicatFlowConsole-Setup-0.4.0.exe` | 单文件安装器（内嵌完整程序），已签名 |
| 程序目录内 `AlicatFlowConsole-uninstall.exe` | 随程序一起装出的卸载器（8 MB，不依赖 Qt） |

安装器界面为自绘 macOS 风格向导（2026-12-16 用户 review 后重排）：

- 顶栏只保留红点，不显示标题文字；
- 居中显示 logo（取 `assets/alicat.ico` 最大帧 256px，按屏幕 DPR 缩放，不糊）、产品名与紧随其后的灰色小字 `v0.4.0`（不再单列「版本」一行）；
- 设置卡片只有一行安装位置（`C:\Program Files\Alicat Manifold Vision` + 蓝色链接式「更改」按钮，无固定高度、不截字）和一个勾选框「创建桌面与开始菜单快捷方式」；路径标签自适应宽度，只有真的放不下才中间省略，悬停看全路径；
- 正文、安装位置、按钮、勾选框统一 13px；勾选框为实心蓝底白勾（`assets/check.png`），未选为白底描边；
- 进度页隐藏页脚按钮；完成页为蓝色渐变圆角徽章内嵌白色四角星 + 「一切就绪」+ 勾选框「立即启动 Alicat Manifold Vision」（默认勾选，勾上后点「完成」即启动并关闭向导）+ 右下「完成」；不显示路径、没有副标题。

真桌面截图（valentines session 1，2026-12-16）：[`2026-12-16-installer-welcome.png`](evidence/2026-12-16-installer-welcome.png)、[`2026-12-16-installer-done.png`](evidence/2026-12-16-installer-done.png)。

## 安装器做了什么

1. 把内嵌的 `payload.zip` 解压到安装目录；
2. 在安装目录写 `data-path.txt`，程序据此把配置与日志写到可写位置；
3. 创建桌面与开始菜单快捷方式（桌面路径从 `User Shell Folders` 读取，支持重定向到 D: 盘）；
4. 向 `HKLM\...\Uninstall\AlicatFlowConsole` 写入机器级「应用和功能」条目；
5. 不再导入证书：界面没有「登记发行者证书」选项，`trust_certificate=False`；
6. 以上步骤都能被卸载器逆序撤销。

安装目录使用产品名，界面固定为机器级（所有用户，不再显示「仅为我安装 / 为所有用户安装」选择）：
`C:\Program Files\Alicat Manifold Vision`；快捷方式写入公共桌面（`C:\Users\Public\Desktop`）与公共开始菜单。
`setup.exe` 与 `AlicatFlowConsole-uninstall.exe` 的 manifest 均为 `requireAdministrator`，双击即弹 UAC。
`--silent` 仍保留 `--scope user|machine`（默认 user）与 `--no-cert`（默认仍尝试导入证书）用于自动化。

## 「未知发布者」与证书

exe 若未签名，Windows 一律显示「未知发布者」。本项目用**两级自签名链**签名：

```
Alicat Lab Root CA（CA=true，不带 EKU）        -> 导入 Root 存储
      └── Alicat Lab, Code Signing（EKU 1.3.6.1.5.5.7.3.3） -> 签 exe
```

要点：**根证书上不能带 EKU**。给根加 Server Authentication 会让子证书签名报 `CERT_E_WRONG_USAGE`。

### 一个必须知道的限制

往 `Root` 存储写证书，Windows 要求先弹一次授权对话框。因此：

| 场景 | 结果 |
|---|---|
| 在桌面上双击 setup.exe | 正常导入，之后签名显示 `Valid` |
| 通过 SSH / 服务 / session 0 静默安装 | 系统返回 `ERROR_NOT_SUPPORTED (0x80070032)`，证书跳过 |

后者不会让安装失败：安装器把原因写进 `warnings` 并在完成页显示，其余步骤照常完成。

### 界面不提供证书登记（2026-12-16 决定）

2026-12-09 曾采用「登记发行者证书（仅限你控制的机器）」默认不勾选；2026-12-16 用户 review 真桌面截图后决定：
安装向导不再显示该选项，GUI 不导入任何证书（根证书与 TrustedPublisher 均不动）。

代价：以机器级（所有用户）安装到 Program Files 时，UAC 会显示「未知发布者」，除非目标机器已提前信任该发行者证书。这是可见但无害的一次提示，比在一台你不控制的机器上永久写入一个受信任根更轻。

需要发行者显示时，可在受控台架机上用 `--silent` 安装（历史行为仍会尝试导入）或按证书章节另行处理。

## 证书在有桌面的会话里确实能装（实测）

```
19:44:21  session 1
19:44:21  store opened
19:44:32  store added      <- 中间 11 秒是 Windows 的授权对话框
19:44:32  roots now 1
```

装好根证书与发行者证书之后：

```
19:45:04  signature Valid
19:45:04  signer CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN
```

也就是说：**「未知发布者」确实被消除**，前提是在桌面上运行安装器（会弹一次授权）。

在 SSH（session 0）里同一操作立即返回 `ERROR_NOT_SUPPORTED`，因为系统没有桌面可以放那个对话框。

> 注意：如果用计划任务之类的方式在后台跑安装器，授权对话框可能看不见，进程会停在证书这一步。
> 这种情况下请在桌面上手动双击安装包。

## 分发给别人：那个「打开文件 - 安全警告」到底怎么来的

两种弹窗常被混为一谈，其实触发条件完全不同：

| 弹窗 | 长什么样 | 触发条件 | 签名能消掉吗 |
|---|---|---|---|
| **A. 打开文件 - 安全警告** | 标题是「打开文件 - 安全警告」，有一行「发送方」，问「你确定要运行此软件吗」 | 文件带 **Mark-of-the-Web**（NTFS 数据流 `Zone.Identifier`），即 Windows 认为它「来自 Internet」 | **不能。** 签名只把「发行商」那一行从「未知发布者」变成 `Alicat Lab`，弹窗本身照旧 |
| **B. UAC 提权提示** | 盾牌图标，问「是否允许此应用对你的设备进行更改」 | 安装器固定为所有用户安装到 Program Files（manifest requireAdministrator），需要提权 | 能。目标机器已导入根证书后发行商显示 `Alicat Lab` 而不是「未知发布者」 |

**关键**：A 的唯一开关是那个数据流，不是签名。哪怕买 DigiCert 商业证书，A 照样弹，只是「发行商」显示真实公司名。

### 怎么传到对方机器，决定弹不弹

| 传输方式 | 会不会带 `Zone.Identifier` | 对方首次运行的体验 |
|---|---|---|
| U 盘 / 移动硬盘 | 不带 | 直接运行，无提示 |
| 局域网共享（`\\机器\共享`，Explorer 复制） | 不带 | 直接运行，无提示 |
| `scp` / `robocopy` / 内网 HTTP 下载（非浏览器） | 不带 | 直接运行，无提示 |
| 浏览器下载 / 微信 / QQ / 邮件附件 / 网盘 | **带** | 弹 A，需点「运行」 |

所以：**给别人装，用 U 盘或局域网共享最省事**——不弹窗、不需要证书、不需要对方改任何设置。

### 已经带了标记怎么办

对方可以右键那个 exe → **属性** → 底部勾选「解除锁定」 → 确定。一次操作，之后永久不再提示。

命令行等价物：

```powershell
Unblock-File .\AlicatFlowConsole-Setup-0.4.0.exe
```

`build.ps1` 第 94 行会对 `dist` 递归执行 `Unblock-File`（zip 单独再执行一次），所以 **`invictus` 上构建出来的产物默认是干净的**：

```
E:\...\dist\AlicatFlowConsole\AlicatFlowConsole.exe
  数据流 : :$DATA        <- 没有 Zone.Identifier
  签名   : Valid
```

> 排查技巧：Explorer 里看到的文件大小/时间如果和实际不符，按 F5 刷新——那多半是旧构建的缓存视图。
## 怎么确认装好了

```powershell
python tools/verify_trust.py
# session      : 1 (interactive: True)
# signature    : STATUS=Valid | SIGNER=CN=Alicat Lab, ...
# root trusted : True (1C2ADD...)
# publisher    : True (ACA01F...)
```

## 卸载

`uninstall.exe`（或「应用和功能」里的条目）会删除：程序文件、桌面与开始菜单快捷方式、
两个证书、「应用和功能」注册表项。配置与日志**默认保留**，勾选「同时删除配置、日志与 Excel 备份」才会一并删除。

当用户目录不可写时，安装器会把数据目录回退到安装目录下的 `data`，该目录随安装目录一起删除。
