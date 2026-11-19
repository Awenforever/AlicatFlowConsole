from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\proxy_compare.py')
t = p.read_text(encoding='utf-8')
t = t.replace('"proto-240.png"', '"bm-240.png"').replace('"proto-460.png"', '"bm-460.png"')
t = t.replace('"proto-diff.png"', '"bm-diff.png"').replace('"proto-large-norm.png"', '"bm-large-norm.png"')
p.write_text(t, encoding='utf-8')
print('compare points at the bitmap captures')