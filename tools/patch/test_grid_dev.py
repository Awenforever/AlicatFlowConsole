
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_alerts.py"
text = p.read_text(encoding="utf-8")
addition = '''
    def test_grid_tile_shows_the_deviation_not_the_supply_sentence(self):
        card = self._card("grid", (340, 260))
        card._settle = types.SimpleNamespace(update=lambda *a, **k: "ok")
        card.update_snapshot(snapshot(475.0), 475.0,
                             supply_warning=types.SimpleNamespace(
                                 text="CH4 供气压力低于 50 kPa"))
        APP.processEvents()
        text = card.alert.fullText()
        self.assertIn("流量偏差", text)
        self.assertNotIn("疑似供气异常", text)
        card.deleteLater()
'''
anchor = "    def test_grid_view_also_shows_the_alert(self):"
assert anchor in text
text = text.replace(anchor, addition + "\n" + anchor, 1)
p.write_text(text, encoding="utf-8")
print("grid deviation test added")
