# 为什么双击 exe 会弹「无法验证发布者」

> 读者：拿到打包产物的人。用途：判断弹窗来自哪里、怎么去掉、什么时候才必须签名。

## 弹窗的两个独立原因

| 弹出内容 | 触发条件 | 与本项目的关系 |
|---|---|---|
| `打开文件 - 安全警告`（带「发送方」一行） | 文件带 **Mark-of-the-Web**（`Zone.Identifier` 备用数据流） | 从浏览器/网盘/邮件/压缩包来的副本会带；本地 `git`/构建产物不带 |
| 「发行商：未知发布者」 | exe **没有 Authenticode 签名** | 我们从未签名，所以这一行恒定出现 |

实测（2026-12-02，`dist\AlicatFlowConsole\AlicatFlowConsole.exe`）：

```
Zone.Identifier       : 不存在（build.ps1 已 Unblock-File）
Authenticode          : NotSigned
E: 盘                 : 本地固定 NTFS，非网络盘；ZoneMap 无该路径
```

也就是说：**当前这份 exe 不会因为 MOTW 被拦，只有「未知发布者」是真实的**，而它只在带 MOTW 的副本上
才会连对话框一起出现。

## 去掉 MOTW（不需要签名）

```powershell
Get-ChildItem -LiteralPath 'dist\AlicatFlowConsole' -Recurse -File | Unblock-File
```

或右键文件 → 属性 → 勾选「解除锁定」→ 确定。
`build.ps1` 在打包末尾已经对 `dist` 递归执行 `Unblock-File`，并对 zip 单独执行一次；
所以 **`invictus` 上构建出的产物默认是干净的**。经过微信/QQ/网盘/邮件再转发的副本会重新带上标记。

## 什么时候必须签名

- 分发给**别人的机器**，且对方开启了 SmartScreen：无签名 + 无信誉 → 仍会被拦一次（对方可点「更多信息 → 仍要运行」）。
- 想彻底消除「未知发布者」：需要代码签名证书。自签名证书在**其他机器**上依然不受信，除非把根证书导入到那台机器的
  「受信任的根证书颁发机构」。
- 只在 `invictus` 自用：不需要签名，`Unblock-File` 足够。

## 构建脚本做了什么

`build.ps1` 在 PyInstaller 之后：复制文档/示例配置 → 可选签名（`ALICAT_SIGN_CERT` / `ALICAT_SIGN_THUMBPRINT`）
→ 打包 zip → **对 dist 与 zip 递归 `Unblock-File`** → 删除中间目录里的不可运行 exe。
