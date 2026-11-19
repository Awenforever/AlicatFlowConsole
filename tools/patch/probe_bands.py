from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\zoom_probe.py')
t = p.read_text(encoding='utf-8')
old = '''def diff(a: QImage, b: QImage) -> float:'''
new = '''def bands(a: QImage, b: QImage):
    out = []
    for lo, hi in ((0.0, 0.25), (0.25, 0.55), (0.55, 0.8), (0.8, 1.0)):
        y0, y1 = int(NORM_H * lo), int(NORM_H * hi)
        total = count = 0
        for y in range(y0, y1, 2):
            for x in range(0, NORM_W, 2):
                ca, cb = a.pixelColor(x, y), b.pixelColor(x, y)
                total += abs(ca.red() - cb.red()) + abs(ca.green() - cb.green()) + abs(ca.blue() - cb.blue())
                count += 1
        out.append(round(total / max(1, count * 3), 2))
    return out


def diff(a: QImage, b: QImage) -> float:'''
assert old in t
t = t.replace(old, new, 1)
old2 = '''    d = diff(base, img)'''
new2 = '''    d = diff(base, img)
    print(f"     bands {bands(base, img)}")'''
assert old2 in t
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('probe reports bands')