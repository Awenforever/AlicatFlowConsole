from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'Modbus-寄存器速查.md'
t = p.read_text(encoding='utf-8')
t += '''

## 范围限制

- 一次会话使用一种协议：所有启用设备所在端口同为 ASCII 或同为 Modbus 时自动选择；混合协议（同一连接里两种端口）不在当前范围。
- `set_gas` 仍抛错：改气体编号会改标定气体，必须先在台架读取设备侧气体编号表确认映射。
'''
p.write_text(t, encoding='utf-8')
print('scope documented')
