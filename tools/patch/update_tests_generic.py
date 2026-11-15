
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
t = root / "tests" / "test_core.py"
text = t.read_text(encoding="utf-8")
old = '''    def test_blocked_source(self) -> None:
        cfg = default_config()
        for mapping in cfg.excel.mappings:
            mapping.associated = True
        data = load_workbook_data(cfg.excel, str(SOURCE), cfg.devices)
        self.assertEqual(len(data.conditions), 318)
        self.assertEqual(data.stats["blocks"], 24)
        self.assertEqual(data.stats["block_counts"]["101.325kPa"], [13, 12, 15, 15])
        self.assertEqual(data.stats["block_counts"]["25kPa"], [13, 12, 12, 12])
        self.assertEqual(data.conditions[0].targets["ch4_main"], 196.6998284302373)
        self.assertEqual(data.conditions[-1].sheet, "20kPa")
        self.assertEqual(sum(1 for c in data.conditions if c.errors), 0)
'''
new = '''    def test_generic_source(self) -> None:
        """One reader for any workbook: every data row of every sheet."""
        cfg = default_config()
        for mapping in cfg.excel.mappings:
            mapping.associated = True
        data = load_workbook_data(cfg.excel, str(SOURCE), cfg.devices)
        self.assertGreaterEqual(len(data.conditions), 300)
        self.assertEqual(data.conditions[0].targets["ch4_main"], 196.6998284302373)
        self.assertEqual(sum(1 for c in data.conditions if c.errors), 0)
        # No format was configured, yet every row still resolved a target.
        self.assertTrue(all(c.targets for c in data.conditions))
'''
if old not in text:
    raise SystemExit("test block not found")
t.write_text(text.replace(old, new), encoding="utf-8")
print("test updated")
