
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        visual_gap = max(3, int(round(4 * s)))
        available = max(1, text_top - rect.y() - visual_gap)
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)), available))
        width = max(1, rect.width())
        short = min(width, mini_h)
        # centre y = 0.58h, arc end = centre + 0.46*min(w,h)*sin(60)
        painted_bottom = 0.58 * mini_h + 0.46 * short * 0.8660254'''
assert old in t
new = '''        # The operator asked for visual contact, not for a number in the
        # layout: the dial's lowest painted point must sit on the text top.
        visual_gap = 0
        available = max(1, text_top - rect.y() - visual_gap)
        mini_h = max(int(round(24 * s)), min(int(round(58 * s)), available))
        width = max(1, rect.width())
        short = min(width, mini_h)
        # 240-degree arc: both ends are 0.5*r below the centre (measured from
        # the rendered widget, not derived from sin(60) - that was the error).
        painted_bottom = 0.58 * mini_h + 0.23 * short'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('painted bottom corrected to 0.58h + 0.23*min(w,h), gap 0')
