"""Core tests (no Qt)."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME", str(ROOT / "runtime"))

from alicat_console.config import default_config
from alicat_console.demo_profile import DEMO_LABELS, apply_demo_labels
from alicat_console.engine import Engine
from alicat_console.errors import ReadOnlyViolation
from alicat_console.excel_loader import (
    _parse_number, load_workbook_data, retarget_conditions,
)
from alicat_console.models import (
    ApplyEntry, ApplyResult, Condition, MappingConfig, PortConfig,
)
from alicat_console.protocol import (
    DeviceRejectedError, UnitMismatchError, build_setpoint, format_frame,
    parse_frame,
)
from alicat_console.simulator import SimulatorBus
from alicat_console.session import SessionLogger
from alicat_console.supply import SupplyMonitor
from alicat_console.transport import SerialTransport, is_read_only_command


SOURCE = ROOT / "data" / "实验工况表.xlsx"
FLAT = ROOT / "data" / "实验工况表_flat.xlsx"


class ProtocolTests(unittest.TestCase):
    def test_standard_frame(self) -> None:
        line = "A +101.33 +025.00 +000.000 +196.700 +196.6998 CH4"
        frame = parse_frame(line, "A")
        self.assertEqual(frame.unit_id, "A")
        self.assertAlmostEqual(frame.pressure, 101.33)
        self.assertAlmostEqual(frame.setpoint, 196.6998)
        self.assertEqual(frame.gas, "CH4")
        self.assertEqual(frame.status, [])

    def test_totalizer_frame(self) -> None:
        line = "A +101.33 +025.00 +000.000 +196.700 +196.6998 +000123.4 CH4 HLD"
        frame = parse_frame(line, "A")
        self.assertAlmostEqual(frame.setpoint, 196.6998)
        self.assertEqual(frame.gas, "CH4")
        self.assertEqual(frame.status, ["HLD"])

    def test_status_codes(self) -> None:
        line = "B +060.00 +025.00 +010.000 +010.000 +010.000 N2 MOV VOV"
        frame = parse_frame(line, "B")
        self.assertEqual(frame.status, ["MOV", "VOV"])
        self.assertEqual(frame.critical_status, [])

    def test_wrong_unit(self) -> None:
        with self.assertRaises(UnitMismatchError):
            parse_frame("A +1 +1 +1 +1 +1 Air", "B")

    def test_rejected(self) -> None:
        with self.assertRaises(DeviceRejectedError):
            parse_frame("?", "A")

    def test_command(self) -> None:
        self.assertEqual(build_setpoint("a", 1.23456), "AS1.2346")

    def test_simulator_frame(self) -> None:
        line = format_frame("A", 101.3, 24.0, 0.0, 10.0, 10.0, "CH4")
        frame = parse_frame(line, "A")
        self.assertAlmostEqual(frame.setpoint, 10.0)
        self.assertEqual(frame.gas, "CH4")


class ExcelTests(unittest.TestCase):
    @unittest.skipUnless(SOURCE.exists(), "source workbook not present")
    def test_generic_source(self) -> None:
        """One reader for any workbook: every data row of every sheet."""
        cfg = default_config()
        # A fresh profile binds nothing; the test binds the columns the way an
        # operator would, by choosing a column per device.
        for mapping, column in zip(cfg.excel.mappings, ("H", "I", "J", "K")):
            mapping.column = column
        data = load_workbook_data(cfg.excel, str(SOURCE), cfg.devices)
        self.assertGreaterEqual(len(data.conditions), 300)
        self.assertEqual(data.conditions[0].targets["ch4_main"], 196.6998284302373)
        self.assertEqual(sum(1 for c in data.conditions if c.errors), 0)
        # No format was configured, yet every row still resolved a target.
        self.assertTrue(all(c.targets for c in data.conditions))

    @unittest.skipUnless(FLAT.exists(), "flat workbook not present")
    def test_flat_copy(self) -> None:
        cfg = default_config()
        cfg.excel.layout = "flat"
        cfg.excel.sheets = ["Conditions"]
        cfg.excel.header_row = 1
        cfg.excel.data_start_row = 2
        cfg.excel.pressure_column = "C"
        cfg.excel.mixture_column = "D"
        cfg.excel.sequence_column = "E"
        cfg.excel.condition_id_column = "A"
        cfg.excel.mappings = [
            MappingConfig(device_id="ch4_main", column="F"),
            MappingConfig(device_id="c2h4_500", column="G"),
            MappingConfig(device_id="n2_250", column="H"),
            MappingConfig(device_id="ch4_coflow", column="I"),
        ]
        data = load_workbook_data(cfg.excel, str(FLAT), cfg.devices)
        self.assertEqual(len(data.conditions), 318)
        self.assertEqual(data.conditions[0].condition_id, "101.325kPa|B1|1")
        self.assertAlmostEqual(data.conditions[0].targets["c2h4_500"], 65.566609, places=5)


class ExcelValueValidationTests(unittest.TestCase):
    def test_plain_and_thousands_numbers(self) -> None:
        self.assertEqual(_parse_number("12.5"), (12.5, "ok"))
        self.assertEqual(_parse_number("-3e2"), (-300.0, "ok"))
        self.assertEqual(_parse_number("1,234.5"), (1234.5, "ok"))

    def test_blank_is_distinct_from_malformed(self) -> None:
        self.assertEqual(_parse_number(None), (None, "blank"))
        self.assertEqual(_parse_number("   "), (None, "blank"))
        for bad in ("abc", "1,2", "12O", "NaN", "inf", "1e309",
                    "#VALUE!", "1.2.3", True):
            self.assertEqual(_parse_number(bad), (None, "invalid"), bad)


class EngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = default_config()
        self.bus = SimulatorBus(self.cfg.devices, latency_s=0)
        self.engine = Engine(self.cfg, self.bus)
        result = self.engine.connect()
        self.assertTrue(result.connected)

    def _condition(self) -> Condition:
        targets = {d.id: min(100.0, d.full_scale) for d in self.cfg.devices}
        return Condition(0, "T", "test", 101.3, "test", "1", 1, 1, dict(targets), targets)

    def test_apply_and_shut(self) -> None:
        result = self.engine.apply_condition(self._condition())
        self.assertTrue(result.success, result.message)
        self.assertEqual(len(result.entries), 4)
        for entry in result.entries:
            self.assertIsNotNone(entry.readback)
            self.assertLess(abs(entry.readback - entry.target), 0.001)
        shut = self.engine.shut_all()
        self.assertTrue(shut.success, shut.message)
        for snap in self.engine.snapshot_list():
            self.assertAlmostEqual(snap.setpoint or 0.0, 0.0)

    def test_one_out_of_range_target_writes_nothing(self) -> None:
        """A wrong recipe must be refused whole, never half-applied."""
        cond = self._condition()
        device = self.cfg.devices[0]
        before = {snap.device_id: snap.setpoint for snap in self.engine.snapshot_list()}
        cond.targets[device.id] = float(device.max_setpoint or device.full_scale) * 10.0
        result = self.engine.apply_condition(cond)
        self.assertFalse(result.success, result.message)
        self.assertIn("超出允许上限", result.message)
        self.assertEqual(result.entries, [],
                         "no device may be written when the recipe is refused")
        after = {snap.device_id: snap.setpoint for snap in self.engine.snapshot_list()}
        self.assertEqual(before, after, "setpoints must not move on a refused apply")

    def test_zero_targets_never_report_success(self) -> None:
        cond = self._condition()
        cond.targets.clear()
        cond.raw.clear()
        result = self.engine.apply_condition(cond)
        self.assertFalse(result.success)
        self.assertIn("关联", result.message)
        self.assertEqual(result.entries, [])

    def test_disabled_targets_never_report_success(self) -> None:
        for device in self.cfg.devices:
            device.enabled = False
        result = self.engine.apply_condition(self._condition())
        self.assertFalse(result.success)
        self.assertIn("已启用", result.message)
        self.assertEqual(result.entries, [])

    def test_shut_readback_mismatch_is_not_success(self) -> None:
        from types import SimpleNamespace
        self.bus.shut_device = lambda device: SimpleNamespace(
            setpoint=5.0, mass_flow=0.0, status=[], gas=None,
        )
        result = self.engine.shut_all()
        self.assertFalse(result.success, result.message)
        self.assertIn("回读", result.message)

    def test_offline_blocks_apply(self) -> None:
        self.bus.devices["n2_250"].online = False
        self.engine.poll_all()
        result = self.engine.apply_condition(self._condition())
        self.assertFalse(result.success)
        self.assertIn("离线", result.message)

    def test_failure_triggers_shut(self) -> None:
        self.bus.devices["c2h4_500"].fail_commands = 1
        result = self.engine.apply_condition(self._condition())
        self.assertFalse(result.success)
        self.assertTrue(self.engine.safe_latch)
        # Fail-safe should have attempted to zero all reachable devices.
        self.assertTrue(result.fail_safe_message)
        for snap in self.engine.snapshot_list():
            if snap.online:
                self.assertAlmostEqual(snap.setpoint or 0.0, 0.0)

    def test_overrange_blocks(self) -> None:
        cond = self._condition()
        cond.targets["n2_250"] = 999.0
        result = self.engine.apply_condition(cond)
        self.assertFalse(result.success)
        self.assertIn("超出", result.message)

    def test_gas_mismatch_blocks(self) -> None:
        self.bus.devices["ch4_main"].gas = "N2"
        self.engine.poll_all()
        result = self.engine.apply_condition(self._condition())
        self.assertFalse(result.success)
        self.assertIn("气体", result.message)

    def test_offline_retry_schedule_then_recover(self) -> None:
        self.bus.devices["n2_250"].online = False
        self.engine.poll_all()
        snap = self.engine.snapshots["n2_250"]
        self.assertFalse(snap.online)
        self.assertGreaterEqual(snap.retry_count, 1)
        self.assertIsNotNone(snap.next_retry_s)
        self.bus.devices["n2_250"].online = True
        self.engine._retry_state["n2_250"]["next"] = 0
        self.engine.poll_all()
        snap = self.engine.snapshots["n2_250"]
        self.assertTrue(snap.online)
        self.assertEqual(snap.retry_count, 0)


class ReadOnlyTests(unittest.TestCase):
    def test_command_whitelist(self) -> None:
        for cmd in ("A", "AVE", "ALV", "ALS", "A??D*", "A??M*"):
            self.assertTrue(is_read_only_command(cmd), cmd)
        for cmd in ("AS0", "AS100", "AHC", "AC", "AG2", "A@=B", "AW91=100"):
            self.assertFalse(is_read_only_command(cmd), cmd)

    def test_read_only_bus_blocks_writes(self) -> None:
        cfg = default_config()
        bus = SimulatorBus(cfg.devices, latency_s=0, read_only=True)
        engine = Engine(cfg, bus, read_only=True)
        result = engine.connect()
        self.assertTrue(result.connected)
        cond = Condition(0, "RO", "test", 101.3, "readonly", "1", 1, 1,
                         {"ch21": 0}, {"ch4_main": 50.0})
        apply_result = engine.apply_condition(cond)
        self.assertFalse(apply_result.success)
        self.assertIn("只读", apply_result.message)
        shut_result = engine.shut_all()
        self.assertFalse(shut_result.success)
        self.assertIn("只读", shut_result.message)
        # No write should have reached the simulator.
        self.assertEqual(bus.devices["ch4_main"].setpoint, 0.0)
        with self.assertRaises(ReadOnlyViolation):
            bus.set_setpoint(cfg.devices[0], 10.0)

    def test_transport_read_only_rejects_before_open(self) -> None:
        transport = SerialTransport(
            PortConfig(id="ro", port="COM_DOES_NOT_EXIST"), read_only=True
        )
        with self.assertRaises(ReadOnlyViolation):
            transport.transact("AS0")


class SupplyMonitorTests(unittest.TestCase):
    def test_stable_flow_has_no_warning(self) -> None:
        mon = SupplyMonitor()
        for t in range(0, 10):
            self.assertIsNone(mon.update("d", 500.0, 100.0, 100.0, float(t)))

    def test_decay_while_setpoint_unchanged_warns(self) -> None:
        mon = SupplyMonitor()
        self.assertIsNone(mon.update("d", 500.0, 100.0, 100.0, 0.0))
        for t in range(1, 6):
            mon.update("d", 500.0, 100.0, 100.0, float(t))
        # Setpoint stays 100; actual decays to 60.
        for t in range(6, 11):
            mon.update("d", 500.0, 100.0, 60.0, float(t))
        warning = mon.update("d", 500.0, 100.0, 55.0, 11.0)
        self.assertIsNotNone(warning)
        self.assertEqual(warning.severity, "warning")
        self.assertIn("供气", warning.text)

    def test_setpoint_change_resets(self) -> None:
        mon = SupplyMonitor()
        for t in range(0, 8):
            mon.update("d", 500.0, 100.0, 50.0, float(t))
        nice = mon.update("d", 500.0, 200.0, 200.0, 9.0)
        self.assertIsNone(nice)

    def test_zero_setpoint_clears(self) -> None:
        mon = SupplyMonitor()
        for t in range(0, 8):
            mon.update("d", 500.0, 100.0, 50.0, float(t))
        self.assertIsNone(mon.update("d", 500.0, 0.0, 0.0, 9.0))

    def test_recovery_clears_warning(self) -> None:
        mon = SupplyMonitor()
        for t in range(0, 8):
            mon.update("d", 500.0, 100.0, 50.0, float(t))
        self.assertIsNotNone(mon.update("d", 500.0, 100.0, 50.0, 8.0))
        self.assertIsNone(mon.update("d", 500.0, 100.0, 100.0, 9.0))


class SessionLogTests(unittest.TestCase):
    def test_ui_and_apply_logs(self) -> None:
        import csv
        import os
        from pathlib import Path

        old = os.environ.get("ALICAT_FLOW_CONSOLE_HOME")
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["ALICAT_FLOW_CONSOLE_HOME"] = tmp
            try:
                session = SessionLogger("log-test")
                session.ui_log("INFO", "已连接 4/4 台设备。", "12:00:00")
                cond = Condition(0, "c1", "101kPa", 101.3, "N2 3:1", "1", 1, 1,
                                 {"ch4_main": 10.0}, {"ch4_main": 10.0})
                result = ApplyResult(
                    True, "ok", cond, [ApplyEntry(
                        "ch4_main", "CH4", 10.0, 10.0, 9.8, "SCCM",
                        unit_id="A", actual_start=0.0,
                    )], 47.0, 12.0, timestamp="2026-11-03T12:00:00",
                )
                session.apply_result(result)
                session.close()
                ui_text = Path(tmp, "logs", "log-test", "ui.log").read_text("utf-8")
                self.assertIn("[12:00:00] INFO 已连接 4/4 台设备。", ui_text)
                with Path(tmp, "logs", "log-test", "apply_log.csv").open(
                    encoding="utf-8-sig", newline=""
                ) as fh:
                    rows = list(csv.DictReader(fh))
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["condition"], "101kPa · N2 3:1 · #1")
                self.assertEqual(rows[0]["actual_start"], "0.0")
                self.assertEqual(rows[0]["actual_end"], "9.8")
                self.assertEqual(rows[0]["unit_id"], "A")
            finally:
                if old is None:
                    os.environ.pop("ALICAT_FLOW_CONSOLE_HOME", None)
                else:
                    os.environ["ALICAT_FLOW_CONSOLE_HOME"] = old


class RetargetTests(unittest.TestCase):
    def _condition(self):
        from alicat_console.models import Condition
        cond = Condition(
            index=0, condition_id="T", sheet="s", pressure_kpa=101.3,
            mixture="m", sequence="1", source_row=2, block_index=1,
            raw={}, targets={}, source_values={"H": 12.5, "I": "test", "J": None},
        )
        return cond

    def test_only_associated_mappings_produce_targets(self) -> None:
        cond = self._condition()
        mappings = [
            MappingConfig(device_id="a", column="H", scale=2.0),
            MappingConfig(device_id="b", column="I", scale=1.0),
        ]
        retarget_conditions([cond], mappings)
        self.assertEqual(cond.targets, {"a": 25.0})

    def test_invalid_and_blank_values_are_skipped(self) -> None:
        cond = self._condition()
        mappings = [
            MappingConfig(device_id="b", column="I", scale=1.0),
            MappingConfig(device_id="c", column="J", scale=1.0),
        ]
        retarget_conditions([cond], mappings)
        self.assertEqual(cond.targets, {})

    def test_blank_zero_policy_fills_zero(self) -> None:
        cond = self._condition()
        mappings = [
            MappingConfig(device_id="c", column="J", scale=1.0, blank="zero",
                          ),
        ]
        retarget_conditions([cond], mappings)
        self.assertEqual(cond.targets, {"c": 0.0})

    def test_demo_associations_can_be_dropped(self) -> None:
        cond = self._condition()
        demo = [MappingConfig(device_id="a", column="H")]
        retarget_conditions([cond], demo)
        self.assertIn("a", cond.targets)
        retarget_conditions([cond], [
            MappingConfig(device_id="a", column="")
        ])
        self.assertEqual(cond.targets, {})


class DemoProfileTests(unittest.TestCase):
    def test_defaults_get_nameplate_labels(self) -> None:
        cfg = default_config()
        apply_demo_labels(cfg)
        labels = {d.id: d.label for d in cfg.devices}
        for device_id, label in DEMO_LABELS.items():
            self.assertEqual(labels[device_id], label)
        self.assertIn("470593", labels["c2h4_500"])
        self.assertIn("61953", labels["n2_250"])
        self.assertIn("MC-L-500", labels["ch4_main"])
        # Channels without a photographed nameplate must not invent a serial.
        self.assertNotRegex(labels["ch4_main"], r"#\d{5,}")
        self.assertNotRegex(labels["ch4_coflow"], r"#\d{5,}")

    def test_unknown_device_is_untouched(self) -> None:
        cfg = default_config()
        cfg.devices[0].id = "custom"
        cfg.devices[0].label = "自定义"
        apply_demo_labels(cfg)
        self.assertEqual(cfg.devices[0].label, "自定义")


if __name__ == "__main__":
    unittest.main()
