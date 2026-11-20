
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 1. a scanned device takes its role from its gas
sub('''                    unit=(getattr(item, "unit", "") or "SCCM").upper(),''',
    '''                    unit=(getattr(item, "unit", "") or "SCCM").upper(),
                    role=infer_role(item.gas or ""),''')

# 2. a device whose role was never chosen gets one from its gas
sub('''            if match is not None:
                match.port_id = port_cfg.id
                match.gas = item.gas or match.gas''',
    '''            if match is not None:
                match.port_id = port_cfg.id
                match.gas = item.gas or match.gas
                if (match.role or "unknown").lower() == "unknown":
                    match.role = infer_role(match.gas)''')

# 3. the unknown badge: same colour family, glyph scaled to the others
sub('''        self.role_mark.setPixmap(
            role_icon(role, dim_color(self.color, 0.18), 16).pixmap(16, 16)
        )''',
    '''        # "unknown" was drawn as a wide grey box, which read as a bigger
        # icon than the flame/droplet marks.  Same tint as the others, one
        # step smaller.
        mark_color = self.color if role == "unknown" else dim_color(self.color, 0.18)
        mark_size = 14 if role == "unknown" else 16
        self.role_mark.setPixmap(role_icon(role, mark_color, mark_size)
                                 .pixmap(mark_size, mark_size))''')

p.write_text(t, encoding='utf-8')
print('role inference and badge tweak applied')
