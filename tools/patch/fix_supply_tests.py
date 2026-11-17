
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_view_state.py"
text = p.read_text(encoding="utf-8")
text = text.replace(
    'warning = SupplyWarning(text="实际仅 67% 设定值；检查气源压力")',
    'warning = SupplyWarning(severity="warning",\n'
    '                                text="实际仅 67% 设定值；检查气源压力")')
p.write_text(text, encoding="utf-8")

# the older alert test assumed a tile stays empty; it now carries the number
p2 = root / "tests" / "test_alerts.py"
text2 = p2.read_text(encoding="utf-8")
old = """        # Nothing short to say: the tile shows no text, but the tooltip keeps
        # the reason and the list view still prints it in full.
        self.assertEqual(card.alert.fullText(), "")
        self.assertIn("疑似供气异常", card.alert.toolTip())"""
new = """        # The supply sentence never fits, but its flow-deviation number does:
        # the tile shows the number, the tooltip keeps the full reason.
        text = card.alert.fullText()
        self.assertIn("流量偏差", text)
        self.assertNotIn("疑似供气异常", text)
        self.assertIn("疑似供气异常", card.alert.toolTip())"""
assert old in text2, "alert test anchor"
text2 = text2.replace(old, new, 1)
p2.write_text(text2, encoding="utf-8")
print("tests adapted")
