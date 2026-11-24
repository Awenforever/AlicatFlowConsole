"""Derived physics, the pressure-aware supply judgement, and tare guards.

All expectations are arithmetic on the real readings captured on
100.97.69.64 (CH4 at 14.81 PSIA / 18.2 C), so a future change that silently
alters the model shows up here.
"""
from __future__ import annotations

import unittest

from alicat_console.models import DeviceConfig, DeviceSnapshot
from alicat_console.physics import (
    actual_density, flow_regime, physics_hint, reynolds, standard_ratio,
)
from alicat_console.protocol import build_tare
from alicat_console.supply import SupplyMonitor


class PhysicsTests(unittest.TestCase):
    def test_ch4_density_matches_the_hand_calculation(self):
        # 14.81 PSIA, 18.2 C: rho = P*M/(R*T) ~ 0.676 kg/m3
        self.assertAlmostEqual(actual_density("CH4", 14.81, 18.2), 0.676, places=3)

    def test_actual_over_standard_ratio(self):
        # The CCM-per-SCCM factor at this bench condition.
        self.assertAlmostEqual(standard_ratio(14.81, 18.2), 0.9448, places=4)

    def test_ratio_is_one_at_standard_conditions(self):
        self.assertAlmostEqual(standard_ratio(14.6959, 0.0), 1.0, places=3)

    def test_the_reference_temperature_matters_enough_to_document(self):
        # 0 C vs 25 C reference: 0.945 vs 1.031 at the bench condition.  If the
        # rig turns out to use 25 C, this test reminds us the number changes by
        # nearly 9 %, which is far more than a rounding difference.
        from alicat_console.physics import standard_ratio_25c

        self.assertAlmostEqual(standard_ratio(14.81, 18.2), 0.9448, places=4)
        self.assertAlmostEqual(standard_ratio_25c(14.81, 18.2), 1.0313,
                               places=4)

    def test_reynolds_regimes(self):
        self.assertEqual(flow_regime(100.0), "层流")
        self.assertEqual(flow_regime(3000.0), "过渡")
        self.assertEqual(flow_regime(9000.0), "湍流")
        self.assertEqual(flow_regime(None), "")

    def test_unknown_gas_yields_nothing_instead_of_a_guess(self):
        self.assertIsNone(actual_density("XYLENE", 14.8, 20.0))
        self.assertIsNone(reynolds("XYLENE", 1.0, 3.0, 0.7))

    def test_hint_is_empty_when_not_flowing(self):
        self.assertEqual(
            physics_hint("CH4", 0.0, 0.0, 14.81, 18.2, 3.18, 500.0, 0.0),
            ("", False))

    def test_hint_reports_a_verdict_and_reynolds(self):
        hint, warning = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 3.18,
                                     500.0, 1.12)
        self.assertIn("标况", hint)
        self.assertIn("偏差", hint)
        self.assertFalse(warning)
        # The card already prints 估算流速 in its meta row.
        self.assertNotIn("流速", hint)

    def test_a_disagreement_names_both_sides(self):
        hint, warning = physics_hint("CH4", 500.0, 516.0, 14.81, 18.2, 3.18,
                                     500.0, 1.12, unit_pair="CCM/SCCM")
        self.assertTrue(warning)
        self.assertIn("不一致", hint)
        self.assertIn("CCM/SCCM", hint)
        self.assertIn("实测", hint)
        self.assertIn("推算", hint)

    def test_measured_ratio_needs_two_real_readings(self):
        from alicat_console.physics import measured_ratio

        self.assertAlmostEqual(measured_ratio(4.7, 5.0), 0.94, places=6)
        self.assertIsNone(measured_ratio(0.0, 5.0))   # no volumetric reading
        self.assertIsNone(measured_ratio(4.7, 0.0))   # no mass reading
        self.assertIsNone(measured_ratio(None, 5.0))

    def test_agreement_reports_a_verdict_not_two_numbers(self):
        hint, warning = physics_hint("CH4", 500.0, 472.5, 14.81, 18.2, 3.18,
                                     500.0, 0.8, unit_pair="CCM/SCCM")
        self.assertFalse(warning)
        self.assertIn("一致", hint)
        self.assertIn("偏差", hint)
        self.assertNotIn("推算", hint)

    def test_a_25c_reference_shows_up_as_an_inconsistency(self):
        # A 25 C reference makes the meter report 516 CCM for 500 SCCM, which
        # is 9 % away from the 0 C prediction: the verdict must say so and the
        # strip must be allowed to colour itself accordingly.
        hint, warning = physics_hint("CH4", 500.0, 516.0, 14.81, 18.2, 3.18,
                                     500.0, 0.8, unit_pair="CCM/SCCM")
        self.assertTrue(warning)
        self.assertIn("9.2%", hint)

    def test_unit_pair_helper(self):
        from alicat_console.physics import flow_unit_pair

        self.assertEqual(flow_unit_pair("SCCM", "CCM"), "CCM/SCCM")
        self.assertEqual(flow_unit_pair("SLPM", "LPM"), "LPM/SLPM")
        self.assertEqual(flow_unit_pair("SCCM", ""), "")
        self.assertEqual(flow_unit_pair("SCCM", "SCCM"), "SCCM")

    def test_hint_leaves_the_missing_bore_to_the_caller(self):
        # The card reports a missing bore as its own warning; the hint must not
        # repeat it, or the one line says the same thing twice.
        hint, _ = physics_hint("CH4", 5.0, 4.7, 14.81, 18.2, 0.0, 500.0, None)
        self.assertNotIn("管径", hint)
        self.assertIn("标况", hint)


class SupplyPressureTests(unittest.TestCase):
    def _drive(self, mon, pressure, ratio=0.5, steps=14):
        warning = None
        for t in range(steps):
            warning = mon.update("d", 500.0, 100.0, 100.0 * ratio, float(t),
                                 pressure=pressure)
        return warning

    def test_falling_pressure_blames_the_supply(self):
        mon = SupplyMonitor()
        for t in range(6):
            mon.update("d", 500.0, 100.0, 100.0, float(t), pressure=44.0)
        warning = self._drive(mon, 20.0)
        self.assertIsNotNone(warning)
        self.assertIn("供气不足", warning.text)
        self.assertIn("降", warning.text)

    def test_steady_pressure_blames_the_downstream_path(self):
        mon = SupplyMonitor()
        for t in range(6):
            mon.update("d", 500.0, 100.0, 100.0, float(t), pressure=44.0)
        warning = self._drive(mon, 44.0)
        self.assertIsNotNone(warning)
        self.assertIn("下游", warning.text)

    def test_without_pressure_the_message_stays_generic(self):
        mon = SupplyMonitor()
        for t in range(6):
            mon.update("d", 500.0, 100.0, 100.0, float(t))
        warning = self._drive(mon, None)
        self.assertIsNotNone(warning)
        self.assertIn("供气", warning.text)


class TareTests(unittest.TestCase):
    def test_command_shape(self):
        # FlowVision 2.2.1: Flow.Tare sends $$V; $$T is the totalizer reset.
        self.assertEqual(build_tare("a"), "A $$V")
        self.assertEqual(build_tare(" B "), "B $$V")

    def test_pressure_tare_and_totalizer_reset_are_distinct(self):
        from alicat_console.protocol import build_pressure_tare, build_totalizer_reset

        self.assertEqual(build_pressure_tare("A"), "A $$P")
        self.assertEqual(build_totalizer_reset("A"), "A $$T")

    def test_tare_is_not_a_read_only_command(self):
        from alicat_console.transport import is_read_only_command

        self.assertFalse(is_read_only_command(build_tare("A")))

    def test_tare_refuses_a_read_only_engine(self):
        from alicat_console.engine import Engine

        cfg = _config()
        engine = Engine(cfg, bus=object(), read_only=True)
        ok, message = engine.tare_device("d1", confirm_zero_flow=True)
        self.assertFalse(ok)
        self.assertIn("只读", message)

    def test_tare_refuses_a_flowing_device(self):
        from alicat_console.engine import Engine

        cfg = _config()
        engine = Engine(cfg, bus=object())
        engine.connected = True
        engine.snapshots["d1"] = DeviceSnapshot(
            device_id="d1", unit_id="A", online=True, setpoint=100.0,
            mass_flow=100.0)
        ok, message = engine.tare_device("d1", confirm_zero_flow=True)
        self.assertFalse(ok)
        self.assertIn("设定值", message)

    def test_tare_refuses_without_an_explicit_zero_flow_confirmation(self):
        from alicat_console.engine import Engine

        cfg = _config()
        engine = Engine(cfg, bus=object())
        engine.connected = True
        engine.snapshots["d1"] = DeviceSnapshot(
            device_id="d1", unit_id="A", online=True, setpoint=0.0,
            mass_flow=0.0)
        ok, message = engine.tare_device("d1", confirm_zero_flow=False)
        self.assertFalse(ok)
        self.assertIn("未确认", message)

    def test_a_second_tare_inside_the_interval_is_refused(self):
        from alicat_console.engine import Engine

        cfg = _config()
        engine = Engine(cfg, bus=object())
        engine.connected = True
        engine.snapshots["d1"] = DeviceSnapshot(
            device_id="d1", unit_id="A", online=True, setpoint=0.0,
            mass_flow=0.0)
        engine._tare_at["d1"] = __import__("time").monotonic()
        ok, message = engine.tare_device("d1", confirm_zero_flow=True)
        self.assertFalse(ok)
        self.assertIn("EEPROM", message)


def _config():
    from alicat_console.models import AppConfig, PortConfig

    return AppConfig(
        profile_name="t",
        ports=[PortConfig(id="p", port="COM_NONE")],
        devices=[DeviceConfig(id="d1", label="CH4", gas="CH4", port_id="p",
                              unit_id="A", unit="SCCM", full_scale=500.0)],
    )


if __name__ == "__main__":
    unittest.main()