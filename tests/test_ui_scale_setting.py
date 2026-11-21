"""The window scale setting must resolve and apply before Qt starts."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class ScaleSettingTests(unittest.TestCase):
    def test_manual_value_is_clamped(self):
        from alicat_console.app import resolve_ui_scale

        class Cfg:
            ui_scale_mode = "manual"
            ui_scale = 0.2

        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 0.9)
        Cfg.ui_scale = 5.0
        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.6)
        Cfg.ui_scale = 1.33
        self.assertAlmostEqual(resolve_ui_scale(Cfg()), 1.25)

    def test_auto_uses_the_desktop_width(self):
        import alicat_console.app as app_mod

        class Cfg:
            ui_scale_mode = "auto"

        original = app_mod._logical_desktop_width
        try:
            app_mod._logical_desktop_width = lambda: 1920.0
            self.assertAlmostEqual(app_mod.resolve_ui_scale(Cfg()), 1.0)
            app_mod._logical_desktop_width = lambda: 2560.0
            self.assertAlmostEqual(app_mod.resolve_ui_scale(Cfg()), 1.25)
            app_mod._logical_desktop_width = lambda: 900.0
            self.assertAlmostEqual(app_mod.resolve_ui_scale(Cfg()), 0.9)
        finally:
            app_mod._logical_desktop_width = original

    def test_config_round_trips_the_setting(self):
        import json
        import tempfile

        from alicat_console.config import load_config

        data = json.loads((ROOT / "runtime" / "cfg-wide.json")
                          .read_text(encoding="utf-8-sig"))
        data["ui_scale_mode"] = "manual"
        data["ui_scale"] = 1.25
        path = Path(tempfile.mkdtemp(prefix="alicat-scale-")) / "c.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        cfg = load_config(path)
        self.assertEqual(cfg.ui_scale_mode, "manual")
        self.assertAlmostEqual(cfg.ui_scale, 1.25)


if __name__ == "__main__":
    unittest.main()
