
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_alerts.py"
text = p.read_text(encoding="utf-8")

old = """                if mode == "grid":
                    # The strip's slot exists from the start; no alert means
                    # no text, not a missing slot.
                    self.assertFalse(card.alert.isVisible())
                else:
                    self.assertFalse(card.alert_band.isVisible())"""
new = """                # The slot exists from the start in BOTH views: no alert means
                # no text, not a missing band.
                self.assertFalse(card.alert.isVisible())
                self.assertTrue(card.alert_band.isVisible())
                if mode == "list":
                    self.assertEqual(card.alert_band.height(),
                                     card.ALERT_RESERVE)"""
assert old in text, "quiet anchor"
text = text.replace(old, new, 1)

old2 = """        band = card.alert_band.geometry()
        self.assertGreater(band.top(), card.height() - 40)
        self.assertEqual(card.alert.parent(), card.alert_band)"""
new2 = """        band = card.alert_band.geometry()
        # The band is the last row of the card, inside the reserved strip.
        self.assertGreaterEqual(band.top(),
                                card.height() - card.ALERT_RESERVE - 2)
        self.assertLessEqual(band.bottom(), card.height())
        self.assertEqual(card.alert.parent(), card.alert_band)"""
assert old2 in text, "band anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("alert tests updated for the reserved row")
