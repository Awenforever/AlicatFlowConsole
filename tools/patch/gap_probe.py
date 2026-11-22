from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'runtime' / 'gap_measure.py'
t = p.read_text(encoding='utf-8')
old = '    gap = (min(text) - max(dial) - 1) / dpr'
new = ('    gap = (min(text) - max(dial) - 1) / dpr' + chr(10) +
       '    print("  rects mini", mini, "label", label, "text_top", min(text)/dpr, "dial_bottom", max(dial)/dpr)')
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe prints rects')