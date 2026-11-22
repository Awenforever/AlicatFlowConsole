"""Bundled fonts must be found in every frozen layout, the macOS .app included.

PyInstaller reports sys._MEIPASS as Contents/Frameworks inside a .app bundle but
writes data (assets/) to the sibling Contents/Resources directory, so a loader
that only probes _MEIPASS finds nothing there and the UI silently falls back to
system faces.  These cases pin the probe list for each layout.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.ui import fonts


class FontPathTests(unittest.TestCase):
    def setUp(self):
        self.had_meipass = hasattr(sys, "_MEIPASS")
        self.saved_meipass = getattr(sys, "_MEIPASS", None)

    def tearDown(self):
        if self.had_meipass:
            sys._MEIPASS = self.saved_meipass
        elif hasattr(sys, "_MEIPASS"):
            del sys._MEIPASS

    def test_macos_app_bundle_probes_resources(self):
        sys._MEIPASS = "/tmp/Foo.app/Contents/Frameworks"
        dirs = fonts._font_dirs()
        self.assertIn(Path("/tmp/Foo.app/Contents/Resources/assets/fonts"), dirs)
        self.assertIn(Path("/tmp/Foo.app/Contents/Frameworks/assets/fonts"), dirs)

    def test_windows_onefolder_uses_meipass(self):
        sys._MEIPASS = r"E:\dist\AlicatFlowConsole\_internal"
        dirs = fonts._font_dirs()
        self.assertIn(Path(r"E:\dist\AlicatFlowConsole\_internal\assets\fonts"), dirs)

    def test_source_tree_is_always_probed(self):
        if hasattr(sys, "_MEIPASS"):
            del sys._MEIPASS
        self.assertIn(ROOT / "assets" / "fonts", fonts._font_dirs())

    def test_probe_list_has_no_duplicates(self):
        sys._MEIPASS = str(ROOT)
        dirs = fonts._font_dirs()
        self.assertEqual(len(dirs), len(set(dirs)))


if __name__ == "__main__":
    unittest.main()
