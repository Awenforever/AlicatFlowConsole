from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
old = '### 观察（未改）'
new = '### 观察（操作员已决定：保持现状）'
assert old in t
t = t.replace(old, new, 1)
t += '''

宽面板下列表行内趋势图随宽度拉伸（面板 1572 时约 1180px），操作员确认**保持现状**：有流量时它是长 sparkline，0 流量时看起来空属预期，不做多列重排。
'''
p.write_text(t, encoding='utf-8')
print('decision recorded')