

class CardUnitTests(unittest.TestCase):
    """One unit per card: list row, dial and full-scale caption must agree."""

    @classmethod
    def setUpClass(cls):
        from alicat_console.ui.main_window import DeviceCard, _fmt_flow

        cls.DeviceCard = DeviceCard
        cls.fmt_flow = staticmethod(_fmt_flow)

    def _device(self, unit="SCCM"):
        from alicat_console.config import DeviceConfig

        return DeviceConfig(id="d1", label="N2", gas="N2", unit=unit,
                            full_scale=500.0, decimals=3, unit_id="C",
                            port_id="COM9", role="unknown")

    def _snap(self, unit_label, actual=0.018, setpoint=0.026):
        from alicat_console.models import DeviceSnapshot

        return DeviceSnapshot(device_id="d1", unit_id="C", online=True,
                              gas="N2", setpoint=setpoint, mass_flow=actual,
                              pressure=101.3, temperature=24.0,
                              unit_label=unit_label)

    def test_list_row_follows_the_readback_unit(self):
        card = self.DeviceCard(self._device("SCCM"), 0, view_mode="list")
        card.resize(600, 0)
        card.update_snapshot(self._snap("SLPM"), 0.026)
        APP.processEvents()
        self.assertEqual(card.unit.text(), "slpm")
        self.assertEqual(card.setpoint_unit.text(), "slpm")
        card.deleteLater()

    def test_grid_caption_matches_its_dial(self):
        card = self.DeviceCard(self._device("SCCM"), 0, view_mode="grid")
        card.resize(340, 260)
        card.set_grid_height(260)
        card.update_snapshot(self._snap("SLPM"), 0.026)
        APP.processEvents()
        self.assertTrue(card.grid_range.text().endswith("slpm"))
        self.assertEqual(card.gauge.unit, "slpm")
        card.deleteLater()

    def test_small_readings_get_three_decimals(self):
        self.assertEqual(self.fmt_flow(0.012), "0.012")
        self.assertEqual(self.fmt_flow(0.0), "0.000")
        self.assertEqual(self.fmt_flow(47.5), "47.5")
