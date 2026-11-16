
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_alerts.py"
text = p.read_text(encoding="utf-8")
addition = '''
    def test_grid_tile_stays_quiet_when_only_the_supply_sentence_exists(self):
        card = self._card("grid", (340, 260))
        card._settle = types.SimpleNamespace(update=lambda *a, **k: "ok")
        card.update_snapshot(snapshot(475.0), 475.0,
                             supply_warning=types.SimpleNamespace(
                                 text="实际仅 67% 设定值；检查气源压力"))
        APP.processEvents()
        # Nothing short to say: the tile shows no text, but the tooltip keeps
        # the reason and the list view still prints it in full.
        self.assertEqual(card.alert.fullText(), "")
        self.assertIn("疑似供气异常", card.alert.toolTip())
        card.deleteLater()
'''
anchor = "    def test_grid_view_also_shows_the_alert(self):"
assert anchor in text
text = text.replace(anchor, addition + "\n" + anchor, 1)
p.write_text(text, encoding="utf-8")
print("grid supply-only test added")
