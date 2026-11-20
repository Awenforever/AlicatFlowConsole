
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. semantic role colours, independent of the card accent
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '''        mark_color = ("#B54708" if role == "unknown"
                      else dim_color(self.color, 0.18))
        mark_size = 12 if role == "unknown" else 16'''
assert old in t, 'mark anchor'
new = '''        # Fixed semantic colours: the card accent already encodes the device,
        # so the role glyph must encode the role.  Fuel is red, dilution is
        # blue, co-flow violet, and an unclassified channel amber.
        role_color = {
            "fuel": "#D92D20",
            "diluent": "#175CD3",
            "coflow": "#6941C6",
            "unknown": "#B54708",
        }.get(role, "#B54708")
        mark_color = role_color
        mark_size = 13 if role == "unknown" else 16'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 2. a diluent glyph that actually reads as "diluting into a stream"
p = ROOT / 'alicat_console' / 'ui' / 'icons.py'
t = p.read_text(encoding='utf-8')
old2 = '''    elif name == "diluent":
        for cx, cy, r in ((6.0, 12.0, 2.0), (11.0, 9.5, 2.7),
                          (14.0, 13.0, 1.4), (5.0, 6.5, 1.2)):
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.drawArc(QRectF(2.0, 2.0, 13.0, 13.0), 20 * 16, 95 * 16)'''
assert old2 in t, 'diluent anchor'
new2 = '''    elif name == "diluent":
        # One droplet joining a stream: that is what dilution looks like, and
        # it says something the old cluster of dots did not.
        stream = QPainterPath()
        stream.moveTo(1.6, 13.4)
        stream.cubicTo(5.0, 11.0, 7.2, 15.4, 10.4, 13.2)
        stream.cubicTo(12.6, 11.7, 14.2, 12.4, 16.4, 13.0)
        p.drawPath(stream)
        drop = QPainterPath()
        drop.moveTo(9.0, 2.2)
        drop.cubicTo(11.2, 5.0, 12.4, 6.6, 12.4, 8.4)
        drop.cubicTo(12.4, 10.2, 10.8, 11.2, 9.0, 11.2)
        drop.cubicTo(7.2, 11.2, 5.6, 10.2, 5.6, 8.4)
        drop.cubicTo(5.6, 6.6, 6.8, 5.0, 9.0, 2.2)
        p.drawPath(drop)'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('role colours and diluent glyph updated')
