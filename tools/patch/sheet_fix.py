from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\side_cards.py')
t = p.read_text(encoding='utf-8')
t = t.replace("sheet = QImage(a.width() * 2 + 16, a.height() * 2 + 24, QImage.Format_ARGB32)",
              "sheet = QImage(a.width() * 4 + 16, a.height() * 2 + 24, QImage.Format_ARGB32)")
p.write_text(t, encoding='utf-8')
print('sheet widened')