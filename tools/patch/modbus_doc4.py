from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'Modbus-寄存器速查.md'
t = p.read_text(encoding='utf-8')
old = '- 待做（离线可做）：`set_gas`（附录 D 气体编号表 + 旧式寄存器）、`set_units`（命令 65300+读数偏移）、`scan` 的 Modbus 从站扫描、混合协议总线。'
new = '- 已完成（离线）：`scan`（A–Z 从站扫描）、`set_units`（命令 65300+读数偏移，流/压力单位码取自附录 B）。'
assert old in t
t = t.replace(old, new, 1)
old2 = ' - 待做（必须台架）：只读读 1202 起 40 个寄存器核对 Reading 类型映射；写设定值/关阀验证。'
new2 = '''- 待做（必须台架）：只读读 1202 起 40 个寄存器核对 Reading 类型映射；写设定值/关阀/改单位验证；`set_gas` 需要先读设备侧气体编号表确认映射（写错会改标定气体），属于台架项。'''
assert old2 in t
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('docs updated')
