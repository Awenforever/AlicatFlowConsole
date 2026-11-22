"""The mac file dialog provider returns painted icons, not shell ones."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig, DeviceSnapshot  # noqa: E402


class MacFileDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        from alicat_console.app import APP_STYLE

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)

    def test_provider_paints_folder_and_file_icons(self):
        from PySide6.QtCore import QFileInfo

        from alicat_console.ui.file_dialog import MacIconProvider

        provider = MacIconProvider()
        with tempfile.TemporaryDirectory() as folder:
            directory = provider.icon(QFileInfo(folder))
            self.assertFalse(directory.isNull())
            path = Path(folder) / "note.txt"
            path.write_text("x", encoding="utf-8")
            document = provider.icon(QFileInfo(str(path)))
            self.assertFalse(document.isNull())

if __name__ == "__main__":
    unittest.main()
