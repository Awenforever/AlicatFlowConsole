from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## 测试机迁移（2026-11-23 晚）

- 台架 `100.97.69.64` 已无法复电；设备实体转移至 **ustc-wmw**（见 `docs/ustc-wmw-测试机准备.md`）。
- FlowVision 旧版 2.0.23 与新版 2.2.1 已在 ustc-wmw 安装并启动测试通过；**逆向暂不开始**，等 residual 收尾后再说。
- AlicatFlowConsole 已部署到 ustc-wmw 并通过 `--self-test`；硬件到场后按 D1→D2→Modbus→D4 顺序跑。
'''
p.write_text(t, encoding='utf-8')
print('residual updated')
