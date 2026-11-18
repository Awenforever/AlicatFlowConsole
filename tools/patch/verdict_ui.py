
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "ui" / "view_state.py"
text = p.read_text(encoding="utf-8")
old = """        hint = physics_hint("""
new = """        hint, hint_warning = physics_hint("""
assert old in text
text = text.replace(old, new, 1)
old2 = """            unit_pair=pair,
        )"""
new2 = """            unit_pair=pair,
        )
    else:
        hint_warning = False"""
assert old2 in text
text = text.replace(old2, new2, 1)
old3 = """        physics_hint=hint,
    )"""
new3 = """        physics_hint=hint,
        physics_warning=hint_warning,
    )"""
assert old3 in text
text = text.replace(old3, new3, 1)
old4 = """    # Derived physics for the card's reserved strip (empty when not flowing).
    physics_hint: str = \"\""""
new4 = """    # Derived physics for the card's reserved strip (empty when not flowing).
    physics_hint: str = ""
    # True when the strip carries a problem, not just information.
    physics_warning: bool = False"""
assert old4 in text
text = text.replace(old4, new4, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "ui" / "main_window.py"
t2 = p2.read_text(encoding="utf-8")
old5 = """        if hint_text and not has_alert:
            # Neutral: this is information about the running point, not a fault.
            self.alert.setStyleSheet(
                "background:#EEF4FF; color:#316CF4;"
                " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )
        else:"""
new5 = """        if hint_text and not has_alert:
            warning = bool(getattr(state, "physics_warning", False))
            self.alert.setStyleSheet(
                ("background:#FEF3E2; color:#B54708;" if warning
                 else "background:#EEF4FF; color:#316CF4;")
                + " border-radius:6px; padding:0px 7px; font-size:9.5px;"
            )
        else:"""
assert old5 in t2
t2 = t2.replace(old5, new5, 1)
p2.write_text(t2, encoding="utf-8")
print("mismatch turns the strip amber")
