from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\element_ink.py')
t = p.read_text(encoding='utf-8')
t = t.replace('    image = card.grab().toImage()',
              '    print(f"    card {card.width()}x{card.height()} requested {width_px}" + chr(10) +
              '          f" ui_scale={getattr(card, "_ui_scale", None)}"' + chr(10) +
              '          f" gauge_scale={getattr(getattr(card, "gauge", None), "scale", None)}")' + chr(10) +
              '    image = card.grab().toImage()')
p.write_text(t, encoding='utf-8')
print('probe prints effective scale')