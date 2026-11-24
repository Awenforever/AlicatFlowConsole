"""Hold-time column and steady-state summary contracts."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.dwell import (
    SummaryRecorder, find_dwell_column, parse_dwell_seconds,
)


class DwellColumnTests(unittest.TestCase):
    def test_chinese_and_english_headers_are_found(self):
        self.assertEqual(find_dwell_column(["压力", "保温(秒)", "CH4"]), "保温(秒)")
        self.assertEqual(find_dwell_column(["Hold (s)", "CH4"]), "Hold (s)")
        self.assertEqual(find_dwell_column(["dwell", "x"]), "dwell")

    def test_a_sheet_without_a_hold_column_reports_none(self):
        self.assertEqual(find_dwell_column(["压力", "CH4", "N2"]), "")

    def test_seconds_are_parsed_from_numbers_and_text(self):
        self.assertEqual(parse_dwell_seconds(30), 30.0)
        self.assertEqual(parse_dwell_seconds("30s"), 30.0)
        self.assertEqual(parse_dwell_seconds("45 秒"), 45.0)
        self.assertEqual(parse_dwell_seconds("1:30"), 90.0)
        self.assertIsNone(parse_dwell_seconds(None))
        self.assertIsNone(parse_dwell_seconds(""))
        self.assertIsNone(parse_dwell_seconds("abc"))

    def test_negative_hold_is_rejected(self):
        self.assertIsNone(parse_dwell_seconds(-5))


class SummaryRecorderTests(unittest.TestCase):
    def test_mean_and_spread_come_from_the_samples(self):
        rec = SummaryRecorder("20kPa · 1:1 · #3", 12.0)
        rec.add_sample("d1", 1.0, 1.0, unit_id="A", unit="SLPM", target=1.0)
        rec.add_sample("d1", 2.0, 1.0)
        rec.add_sample("d1", 3.0, 1.0)
        rows = rec.rows()
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertAlmostEqual(row["mean"], 2.0)
        self.assertEqual(row["min"], 1.0)
        self.assertEqual(row["max"], 3.0)
        self.assertEqual(row["samples"], 3)
        self.assertAlmostEqual(row["deviation_pct"], 100.0)

    def test_offline_devices_without_samples_produce_no_row(self):
        rec = SummaryRecorder("x", 5.0)
        rec.window("d2", target=0.5)
        self.assertEqual(rec.rows(), [])

    def test_zero_target_reports_no_deviation(self):
        rec = SummaryRecorder("x", 5.0)
        rec.add_sample("d3", 0.0, 0.0, target=0.0)
        self.assertEqual(rec.rows()[0]["deviation_pct"], "")


class SessionSummaryTests(unittest.TestCase):
    def test_the_summary_file_gets_one_row_per_device(self):
        from alicat_console.session import SessionLogger

        home = Path(tempfile.mkdtemp(prefix="alicat-summary-"))
        logger = SessionLogger(home)
        rec = SummaryRecorder("cond-1", 6.0)
        rec.add_sample("d1", 9.0, 9.0, unit_id="A", unit="SCCM", target=9.0)
        logger.condition_summary(rec.condition_name, rec.rows(), 6.0)
        logger.close()
        text = (home / "condition_summary.csv").read_text(encoding="utf-8-sig")
        self.assertIn("mean", text.splitlines()[0])
        self.assertIn("cond-1", text)
        self.assertIn("d1", text)


if __name__ == "__main__":
    unittest.main()
