from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
doc = root / 'docs' / '基线-2026-11-19.md'
t = doc.read_text(encoding='utf-8')
t = t.replace('# 基线 · 2026-11-19', '# 基线 · 2026-11-19（第二版：菜单栏 46 px）')
t = t.replace('| 提交 | `4888324` |', '| 提交 | `a3934d0` + 工具栏调整 |')
t = t.replace('| 标签 | `baseline-2026-11-19` |', '| 标签 | `baseline-2026-11-19-r2` |')
t = t.replace('| exe SHA256 | `1737AA65134D10BAF12FFFC91834A9C61644A87ACFFB95E66338A0E053530F91` |',
              '| exe SHA256 | `8575E77A3738768AD00FF9CD47F23233F52989B153208790EA9BA16513D33CAC` |')
t = t.replace('- 网格视图标准布局（本次重构必须保持它的视觉）',
              '- 网格视图标准布局（本次重构必须保持它的视觉）' + chr(10) + '- 顶部菜单栏高度 46 px（36 → 46，2026-11-19 追加）')
t = t.replace('git checkout baseline-2026-11-19', 'git checkout baseline-2026-11-19-r2')
doc.write_text(t, encoding='utf-8')
print('baseline doc updated')