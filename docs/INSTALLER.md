# 安装包（Windows）

> 读者：需要把 Alicat Manifold Vision 装到台架机器上的人。用途：说明安装包产物、它做了什么，
> 以及「未知发布者」提示与证书的关系。

## 产物

| 文件 | 说明 |
|---|---|
| `dist/installer/AlicatFlowConsole-Setup-0.4.0.exe` | 单文件安装器（内嵌完整程序），已签名 |
| 程序目录内 `AlicatFlowConsole-uninstall.exe` | 随程序一起装出的卸载器（8 MB，不依赖 Qt） |

安装器界面为自绘 macOS 风格向导：居中图标、产品名与版本、一块设置卡片、右下「取消 / 安装」。

## 安装器做了什么

1. 把内嵌的 `payload.zip` 解压到安装目录；
2. 在安装目录写 `data-path.txt`，程序据此把配置与日志写到可写位置；
3. 创建桌面与开始菜单快捷方式（桌面路径从 `User Shell Folders` 读取，支持重定向到 D: 盘）；
4. 向 `HKCU/HKLM\...\Uninstall\AlicatFlowConsole` 写入「应用和功能」条目；
5. 导入发行者证书：根证书进 `Root`，签名证书进 `TrustedPublisher`；
6. 以上步骤都能被卸载器逆序撤销。

安装目录使用产品名：用户级 `%LOCALAPPDATA%\Programs\Alicat Manifold Vision`，
机器级 `C:\Program Files\Alicat Manifold Vision`。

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