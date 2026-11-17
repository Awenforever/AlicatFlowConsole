"""Pure presentation-state tests shared by the list and grid views."""
from __future__ import annotations

import unittest

from alicat_console.config import default_config, migrate
from alicat_console.models import Condition, DeviceConfig, DeviceSnapshot
from alicat_console.supply import SupplyWarning
from alicat_console.ui.view_state import (
    build_device_view_state, condition_status, format_measurement, velocity_mps,
)


def make_device() -> DeviceConfig:
    return DeviceConfig(
        id="mfc", label="CH4", gas="CH4", port_id="bus1", unit_id="A",
        unit="SCCM", role="fuel", full_scale=500.0, max_setpoint=500.0,
        pipe_diameter_mm=10.0,
    )


def make_snap(**overrides):
    values = dict(
        device_id="mfc", unit_id="A", online=True, setpoint=196.7,
        mass_flow=196.5, volumetric_flow=196.5, pressure=101.3,
        temperature=24.0, gas="CH4", control_variable="mass_flow",
    )
    values.update(overrides)
    return DeviceSnapshot(**values)


class DisplayFormatTests(unittest.TestCase):
    def test_adaptive_measurement_display(self):
        self.assertEqual(format_measurement(196.69983), "196.700")
        self.assertEqual(format_measurement(65.566609), "65.567")
        self.assertEqual(format_measurement(0.026226644), "0.026227")
        self.assertEqual(format_measurement(0.0), "0")
        self.assertEqual(format_measurement(None), "—")

    def test_velocity_uses_existing_area_formula(self):
        self.assertAlmostEqual(velocity_mps(196.5, "SCCM", 10.0), 0.0417, places=4)
        self.assertIsNone(velocity_mps(196.5, "SCCM", 0.0))


class DeviceStateTests(unittest.TestCase):
    def test_stable_state(self):
        state = build_device_view_state(make_device(), make_snap())
        self.assertTrue(state.online)
        self.assertEqual(state.connection, "online")
        self.assertEqual(state.flow_state, "stable")
        self.assertEqual(state.role_label, "燃料")
        self.assertIsNotNone(state.velocity)

    def test_offline_never_exposes_stale_measurements(self):
        state = build_device_view_state(
            make_device(), make_snap(online=False, mass_flow=None,
                                     volumetric_flow=None, pressure=None,
                                     temperature=None, setpoint=None,
                                     error="no heartbeat", retry_count=1),
        )
        self.assertFalse(state.online)
        self.assertEqual(state.connection, "reconnecting")
        self.assertIsNone(state.actual)
        self.assertIsNone(state.temperature)
        self.assertIn(state.status_text, ("重连中", "离线"))

    def test_supply_warning_is_separate_from_online(self):
        state = build_device_view_state(
            make_device(), make_snap(mass_flow=196.5),
            supply_warning=SupplyWarning("warning", "实际仅 35% 设定值"),
        )
        self.assertTrue(state.online)
        self.assertEqual(state.status_tone, "warn")
        self.assertIn("疑似供气异常", state.warning_text)

    def test_unknown_role_uses_generic_label(self):
        device = make_device()
        device.role = "something-else"
        state = build_device_view_state(device, make_snap())
        self.assertEqual(state.role, "unknown")
        self.assertEqual(state.role_label, "未分类")


class ConditionStatusTests(unittest.TestCase):
    def setUp(self):
        self.cond = Condition(
            index=0, condition_id="c", sheet="s", pressure_kpa=101.325,
            mixture="m", sequence="1", source_row=2, block_index=1,
            raw={}, targets={},
        )

    def test_pending_and_applied_are_distinct(self):
        pending = condition_status(
            self.cond, 0, current=0, applied=None, history=set(),
            executing=None, state="ready",
        )
        self.assertEqual(pending.key, "pending")
        applied = condition_status(
            self.cond, 0, current=0, applied=0, history={0},
            executing=None, state="ready",
        )
        self.assertEqual(applied.label, "已应用")

    def test_executing_overrides_history(self):
        status = condition_status(
            self.cond, 0, current=0, applied=0, history={0},
            executing=0, state="applying",
        )
        self.assertEqual(status.label, "执行中")

    def test_shut_does_not_fake_completion(self):
        status = condition_status(
            self.cond, 0, current=0, applied=0, history={0},
            executing=None, state="shut",
        )
        self.assertEqual(status.label, "已归零")


class RoleMigrationTests(unittest.TestCase):
    def test_default_profile_gets_explicit_roles(self):
        cfg = default_config()
        migrate(cfg)
        self.assertEqual({d.id: d.role for d in cfg.devices}, {
            "ch4_main": "fuel",
            "c2h4_500": "fuel",
            "n2_250": "diluent",
            "ch4_coflow": "coflow",
        })

    def test_unknown_role_is_not_inferred_from_gas(self):
        cfg = default_config()
        cfg.profile_name = "custom"
        cfg.devices[0].role = "unknown"
        cfg.devices[0].gas = "H2"
        migrate(cfg)
        self.assertEqual(cfg.devices[0].role, "unknown")


if __name__ == "__main__":
    unittest.main()


class SupplyDeviationTests(unittest.TestCase):
    """A supply warning never hides the flow-deviation statistic."""

    def _state(self, actual: float, settle: str = ""):
        device = make_device()
        snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                              online=True, gas=device.gas, setpoint=475.0,
                              mass_flow=actual, pressure=101.3,
                              temperature=24.0)
        warning = SupplyWarning(severity="warning",
                                text="实际仅 67% 设定值；检查气源压力")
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
