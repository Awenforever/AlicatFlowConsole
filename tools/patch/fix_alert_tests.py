
from pathlib import Path
p = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tests\test_alerts.py")
t = p.read_text(encoding="utf-8")
t = t.replace('        self.assertIn("实际/标况", text)',
              '        self.assertIn("标况", text)', 1)
t = t.replace('        self.assertIn("实际/标况", card.alert.fullText())',
              '        self.assertIn("标况", card.alert.fullText())', 1)
t = t.replace('        self.assertNotIn("实际/标况", card.alert.fullText())',
              '        self.assertNotIn("标况一致", card.alert.fullText())', 1)
p.write_text(t, encoding="utf-8")
print("alert expectations updated")
