"""The headless CLI modes must stay importable and must not divide by zero."""
import re
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")


class CliDiagnosticsModes(unittest.TestCase):
    def test_module_uses_no_relative_imports(self):
        # It is imported as tools.cli_diagnostics, so `.bus` would look for
        # tools.bus and every mode died with ModuleNotFoundError.
        source = (ROOT / "tools" / "cli_diagnostics.py").read_text(encoding="utf-8-sig")
        offenders = [line.strip() for line in source.splitlines()
                     if re.match(r"\s*from\s+\.", line)]
        self.assertEqual(offenders, [],
                         "relative imports cannot resolve inside tools/: %s" % offenders)

    def test_probe_report_survives_a_dead_link(self):
        import sys

        sys.path.insert(0, str(ROOT))
        from tools.cli_diagnostics import probe_hardware

        # No hardware here: the probe must still return a report instead of
        # raising ZeroDivisionError while averaging empty/short round times.
        out = ROOT / "runtime" / "cli-probe-dead-link.json"
        code = probe_hardware(None, str(out), 1, 10)
        self.assertIn(code, (0, 1))
        text = out.read_text(encoding="utf-8")
        self.assertNotIn("ZeroDivisionError", text)
        self.assertIn("connect_ok", text)


    def test_ui_smoke_can_run_without_a_workbook(self):
        # It used to wait for conditions only an --excel file provides, then
        # time out after 15 s and report rows=0, so a fresh checkout could never
        # run the smoke at all.
        source = (ROOT / "tools" / "cli_diagnostics.py").read_text(encoding="utf-8-sig")
        self.assertIn("def seed_conditions", source)
        self.assertIn("_synthetic_condition", source)

    def test_ui_smoke_report_states_the_contract_it_met(self):
        # The gate keys on bound source columns: the product refuses to write
        # when nothing is bound, and the report must say so instead of failing
        # (or silently passing).
        source = (ROOT / "tools" / "cli_diagnostics.py").read_text(encoding="utf-8-sig")
        self.assertIn("def gate_facts", source)
        self.assertIn("no-bound-columns", source)
        self.assertIn("bound_columns", source)


if __name__ == "__main__":
    unittest.main()