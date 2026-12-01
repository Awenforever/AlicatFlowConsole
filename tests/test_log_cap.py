"""The log panel must stay bounded: an all-day run cannot grow it forever."""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from alicat_console.ui.log_panel import LogPanel


class LogPanelCap(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def make_panel(self) -> LogPanel:
        panel = LogPanel()
        panel.resize(760, 320)
        panel.show()
        self.app.processEvents()
        self.addCleanup(panel.close)
        return panel

    def test_entries_stay_at_the_cap(self) -> None:
        panel = self.make_panel()
        for index in range(3000):
            panel.append("INFO", "entry %d" % index, "12:00:00")
        self.app.processEvents()
        self.assertEqual(len(panel.entries), panel.max_entries)
        self.assertEqual(len(panel._visible), panel.max_entries)
        self.assertEqual(panel._counts["ALL"], panel.max_entries)
        # The newest entry survives; the oldest is the one evicted.
        self.assertIn("entry 2999", panel.entries[-1].message)
        self.assertNotIn("entry 0 ", [e.message for e in panel.entries])

    def test_eviction_keeps_level_counts_honest(self) -> None:
        panel = self.make_panel()
        for index in range(panel.max_entries + 250):
            level = "WARN" if index % 5 == 0 else "INFO"
            panel.append(level, "entry %d" % index, "12:00:00")
        self.app.processEvents()
        self.assertEqual(panel._counts["ALL"], len(panel.entries))
        warned = sum(1 for entry in panel.entries if entry.level == "WARN")
        self.assertEqual(panel._counts["WARN"], warned)


if __name__ == "__main__":
    unittest.main()