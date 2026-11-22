from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'Modbus-寄存器速查.md'
t = p.read_text(encoding='utf-8')
old = '- 待做：真机只读验证（台架）；`set_gas` / `set_units` / `scan` 的 Modbus 版本；混合协议总线。'
new = '''- 待做（离线可做）：`set_gas`（附录 D 气体编号表 + 旧式寄存器）、`set_units`（命令 65300+读数偏移）、`scan` 的 Modbus 从站扫描、混合协议总线。
 - 待做（必须台架）：只读读 1202 起 40 个寄存器核对 Reading 类型映射；写设定值/关阀验证。'''
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('remainder listed')
