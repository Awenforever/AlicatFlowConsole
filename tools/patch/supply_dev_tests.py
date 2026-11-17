

class SupplyDeviationTests(unittest.TestCase):
    """A supply warning never hides the flow-deviation statistic."""

    def _state(self, actual: float, settle: str = ""):
        device = make_device()
        snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                              online=True, gas=device.gas, setpoint=475.0,
                              mass_flow=actual, pressure=101.3,
                              temperature=24.0)
        warning = SupplyWarning(text="实际仅 67% 设定值；检查气源压力")
        return build_device_view_state(device, snap, target=475.0,
                                       supply_warning=warning,
                                       tolerance_pct=2.0, settle=settle)

    def test_deviation_accompanies_the_supply_warning(self):
        state = self._state(300.0)
        deviations = [line for line in state.alarms if line.startswith("流量偏差")]
        supplies = [line for line in state.alarms if line.startswith("疑似供气异常")]
        self.assertTrue(deviations)
        self.assertTrue(supplies)
        self.assertIn("36.8%", deviations[0])

    def test_settling_supply_warning_still_reports_the_number(self):
        state = self._state(470.0, settle="settling")
        deviations = [line for line in state.alarms if line.startswith("流量偏差")]
        self.assertTrue(deviations)
        self.assertIn("±2% 内", deviations[0])

    def test_no_warning_no_extra_deviation_line(self):
        device = make_device()
        snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                              online=True, gas=device.gas, setpoint=475.0,
                              mass_flow=474.0, pressure=101.3, temperature=24.0)
        state = build_device_view_state(device, snap, target=475.0,
                                        tolerance_pct=2.0, settle="")
        self.assertEqual([line for line in state.alarms
                          if line.startswith("流量偏差")], [])
