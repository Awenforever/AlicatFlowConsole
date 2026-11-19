from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'docs' / '残余项.md'
t = p.read_text(encoding='utf-8')
old = '4. **温度读数被省略**（`17.4 …`）'
assert old in t
addition = chr(10).join([
    '5. **零点带压判别（已撤回）**：曾按 80–110 kPa 判断读数是否在大气压范围，',
    '   但台架工作在变压舱内，读数是多少就是多少；该判别已删除，零点照实取窗口平均。',
    '',
])
t = t.replace(old, addition + old, 1)
p.write_text(t, encoding='utf-8')
print('residual doc updated')