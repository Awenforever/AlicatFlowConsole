
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_alerts.py"
text = p.read_text(encoding="utf-8")
old = """                grown = card.height() - quiet
                if mode == "grid":
                    # A tile keeps one height: the alert uses the gap that is
                    # already there, so nothing on the card moves.
                    self.assertEqual(grown, 0)
                    self.assertTrue(card.alert.isVisible())
                else:
                    self.assertGreaterEqual(grown, 1)
                    self.assertLessEqual(grown, card._alert_band_height() + 1)"""
new = """                grown = card.height() - quiet
                # Neither view may change its height for an alert: a tile uses
                # the gap under the setpoint, a list row uses the blank band
                # it already reserves above the bottom padding.
                self.assertEqual(grown, 0)
                self.assertTrue(card.alert.isVisible())
                band = card.alert_band.geometry()
                self.assertLessEqual(band.bottom() + 1, card.height())"""
assert old in text, "test anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("alert height test updated")
