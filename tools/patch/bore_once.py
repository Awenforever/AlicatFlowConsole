
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "physics.py"
text = p.read_text(encoding="utf-8")
old = """    if pipe_diameter_mm <= 0:
        parts.append("管径未配置")
    return " · ".join(parts), mismatch"""
new = """    # A missing bore is reported by the caller as a warning; repeating it here
    # would show the same fact twice in one line.
    return " · ".join(parts), mismatch"""
assert old in text, "hint tail anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "tests" / "test_physics_and_tare.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """    def test_hint_mentions_the_missing_bore_only_alongside_real_numbers(self):
        hint, _ = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 0.0, 500.0, None)
        self.assertIn("管径未配置", hint)
        self.assertIn("标况", hint)"""
new2 = """    def test_hint_leaves_the_missing_bore_to_the_caller(self):
        # The card reports a missing bore as its own warning; the hint must not
        # repeat it, or the one line says the same thing twice.
        hint, _ = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 0.0, 500.0, None)
        self.assertNotIn("管径", hint)
        self.assertIn("标况", hint)"""
assert old2 in t2, "test anchor"
t2 = t2.replace(old2, new2, 1)
p2.write_text(t2, encoding="utf-8")
print("duplicate bore notice removed")
