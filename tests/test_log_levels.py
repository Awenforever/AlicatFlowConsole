"""Log level classification (no Qt event loop needed)."""
from __future__ import annotations

import unittest

from alicat_console.ui.log_panel import classify_level


class ClassifyLevelTests(unittest.TestCase):
    def test_setpoint_changes_are_condition_level(self) -> None:
        for message in (
            "应用成功：101.325kPa · N2 3:1 (富甲烷) · #1，耗时 47 ms",
            "全部归零完成。",
            "部分归零：A: 超时",
            "手动设定 CH4 → 100.0 sccm。",
        ):
            self.assertEqual(classify_level("INFO", message), "COND", message)

    def test_plain_information_stays_information(self) -> None:
        for message in (
            "已加载 318 条工况，6 个 sheet。",
            "设备连接：CH4 · Unit A · 在线",
            "扫描完成：发现 4 台设备",
        ):
            self.assertEqual(classify_level("INFO", message), "INFO", message)

    def test_warning_alias_and_other_levels(self) -> None:
        self.assertEqual(classify_level("WARNING", "任意"), "WARN")
        self.assertEqual(classify_level("ERROR", "任意"), "ERROR")
        self.assertEqual(classify_level("DEBUG", "任意"), "DEBUG")
        # A warning that mentions a setpoint keeps its severity.
        self.assertEqual(classify_level("WARN", "手动设定失败"), "WARN")


if __name__ == "__main__":
    unittest.main()
