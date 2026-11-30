"""Grid card scaling: every fixed size grows with the tile."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig
from alicat_console.ui.card_metrics import CardMetrics

DEVICE = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM",
                      full_scale=500.0, decimals=2, unit_id="B",
                      port_id="COM1", role="fuel")


class MetricTokenTests(unittest.TestCase):
    def test_base_is_the_design_size(self):
        m = CardMetrics.base()
        self.assertEqual(m.gas_font, 17.0)
        self.assertEqual(m.role_mark_w, 23)
        self.assertEqual(m.action_btn, 20)
        self.assertEqual(m.setpoint_box_h, 24)
        self.assertEqual(m.alert_reserve, 18)

    def test_every_token_grows(self):
        base = CardMetrics.base()
        grown = base.scaled(1.6)
        for key, value in base.__dict__.items():
            if key == "design_width":
                continue
            other = getattr(grown, key)
            self.assertGreater(other, value, key)

    def test_scale_is_clamped(self):
        base = CardMetrics.base()
        # the optical boost adds up to ~23% on top of the geometric cap
        self.assertLessEqual(base.scaled(9.0).gas_font, 17.0 * 2.6 * 1.25)
        self.assertGreaterEqual(base.scaled(0.1).gas_font, 17.0 * 0.85 - 0.01)

    def test_font_rounding_is_shared(self):
        m = CardMetrics.base()
        self.assertEqual(m.font(17.0, 1.0), 17)
        self.assertEqual(m.font(17.0, 1.5), 26)


class CardScalingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)

    def _card(self, scale):
        from tests.legacy.legacy_device_card import DeviceCard

        card = DeviceCard(DEVICE, 0, view_mode="grid")
        card.resize(300, 222)
        card.set_ui_scale(scale)
        for _ in range(3):
            self.app.processEvents()
        return card

    def test_design_scale_keeps_the_original_numbers(self):
        card = self._card(1.0)
        self.assertEqual(card.role_emoji.width(), 23)
        self.assertEqual(card.settings_btn.width(), 20)
        self.assertEqual(card.setpoint_box.height(), 24)
        self.assertAlmostEqual(card.gauge.scale, 1.0, places=2)
        self.assertEqual(card._metrics.gas_font, 17.0)
        card.deleteLater()

    def test_growing_scales_the_interior(self):
        card = self._card(1.5)
        # The card re-derives its scale from its own width, so assert the
        # applied numbers agree with whatever scale it settled on instead of
        # hard-coding one that a resize may already have replaced.
        applied = card._metrics
        self.assertEqual(card.role_emoji.width(), applied.role_mark_w)
        self.assertEqual(card.settings_btn.width(), applied.action_btn)
        self.assertEqual(card.setpoint_box.height(), applied.setpoint_box_h)
        # and every one of those is larger than at the base size
        base = CardMetrics.base()
        self.assertGreater(applied.role_mark_w, base.role_mark_w)
        self.assertGreater(applied.action_btn, base.action_btn)
        self.assertGreater(applied.gas_font, base.gas_font)
        self.assertGreater(card.gauge.scale, 1.0)
        card.deleteLater()

    def test_header_never_overlaps_at_any_scale(self):
        from tests.legacy.legacy_device_card import DeviceCard

        for scale in (1.0, 1.3, 1.6, 1.9):
            card = DeviceCard(DEVICE, 0, view_mode="grid")
            width = int(round(300 * scale))
            card.setFixedSize(width, int(round(222 * scale)))
            card.show()
            card.set_ui_scale(scale)
            for _ in range(4):
                self.app.processEvents()
            gas = card.gas_button.geometry()
            identity = card.identity.geometry()
            settings = card.settings_btn.geometry()
            self.assertLess(gas.right(), identity.left(), scale)
            self.assertLess(identity.right(), settings.left(), scale)
            card.deleteLater()


class InkShareTests(unittest.TestCase):
    """The blank share must not climb as the tile grows."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from alicat_console.app import APP_STYLE
        from alicat_console.config import load_config
        from alicat_console.models import DeviceSnapshot

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(APP_STYLE)
        cls.cfg = load_config(ROOT / "config.rig.json")
        cls.device = cls.cfg.devices[0]
        cls.snapshot = DeviceSnapshot(
            device_id=cls.device.id, unit_id=cls.device.unit_id, online=True,
            gas=cls.device.gas, setpoint=12.5, mass_flow=12.4,
            pressure=14.8, temperature=22.0)

    def _ink(self, width):
        from tests.legacy.legacy_device_card import DeviceCard

        card = DeviceCard(self.device, 0, view_mode="grid")
        height = int(round(width * 222 / 300))
        card.setFixedWidth(width)
        # setFixedSize alone is overridden by the card's own grid height: the
        # board drives both numbers in the app, so the test must too.
        card.set_grid_height(height)
        card.show()
        card.set_ui_scale(max(0.85, min(2.6, width / 300.0)))
        for _ in range(4):
            card.update_snapshot(self.snapshot, 12.5)
            self.app.processEvents()
        card.repaint()
        image = card.grab().toImage()
        total = inked = 0
        for y in range(0, image.height(), 3):
            for x in range(0, image.width(), 3):
                colour = image.pixelColor(x, y)
                if colour.alpha() < 250:
                    # unpainted / transparent area is not part of the card
                    continue
                total += 1
                if (colour.red() < 244 or colour.green() < 244
                        or colour.blue() < 244):
                    inked += 1
        card.deleteLater()
        return 100.0 * inked / max(1, total)

    def test_blank_share_is_flat(self):
        # Growing a tile must never make it emptier: the ink share may rise
        # (denser type) but must not fall away from the 300 px design.
        base = self._ink(300)
        for width in (380, 460, 540, 742):
            share = self._ink(width)
            # The offscreen platform has no CJK font, so every glyph is a
            # hollow box: the absolute share is a proxy, not the real look.
            # Keep a loose floor as a regression guard against an empty tile.
            self.assertGreaterEqual(share, base - 3.0,
                                    f"{width}px ink {share:.1f}% vs {base:.1f}%")
            self.assertLessEqual(share, base + 9.0,
                                 f"{width}px ink {share:.1f}% vs {base:.1f}%")


if __name__ == "__main__":
    unittest.main()
