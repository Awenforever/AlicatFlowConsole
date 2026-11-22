"""Damaged frames must never crash, never invent values, never drop a device."""
import os
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.protocol import (DeviceRejectedError, FrameNoiseError,
                                     ProtocolError, UnitMismatchError,
                                     parse_frame)

GOOD = "A +101.33 +025.00 +000.000 +196.700 +196.6998 CH4"


class FrameNoiseTests(unittest.TestCase):
    def test_good_frame_is_unchanged(self):
        frame = parse_frame(GOOD, "A")
        self.assertEqual(frame.unit_id, "A")
        self.assertEqual(frame.gas, "CH4")
        self.assertAlmostEqual(frame.pressure, 101.33, places=2)
        self.assertAlmostEqual(frame.mass_flow, 196.7, places=2)
        self.assertAlmostEqual(frame.setpoint, 196.6998, places=4)

    def test_merged_numbers_are_split_back(self):
        frame = parse_frame("A +101.33+025.00+000.000+196.700+196.6998 CH4", "A")
        self.assertEqual(len(frame.numeric), 5)
        self.assertAlmostEqual(frame.temperature, 25.0, places=2)

    def test_unit_glued_to_first_number(self):
        frame = parse_frame("A+101.33 +025.00 +000.000 +196.700 +196.6998 CH4", "A")
        self.assertAlmostEqual(frame.pressure, 101.33, places=2)

    def test_echo_before_the_answer_is_dropped(self):
        frame = parse_frame("A\r\nA +101.33 +025.00 +000.000 +196.7 +196.7 CH4", "A")
        self.assertAlmostEqual(frame.pressure, 101.33, places=2)
        self.assertEqual(frame.raw.startswith("A "), True)

    def test_stray_bytes_are_noise_not_data(self):
        with self.assertRaises(FrameNoiseError):
            parse_frame("A +101.33 \x03 +025.00 +000.000 +196.7 +196.7 CH4", "A")

    def test_truncated_frame_is_noise(self):
        with self.assertRaises(FrameNoiseError):
            parse_frame("A +101.33 +025", "A")

    def test_damaged_gas_field_is_noise(self):
        with self.assertRaises(FrameNoiseError):
            parse_frame("A +101.33 +025.00 +000.000 +196.700 +196.6998 C.H4", "A")

    def test_wrong_unit_still_reports_mismatch(self):
        with self.assertRaises(UnitMismatchError):
            parse_frame(GOOD, "B")

    def test_question_mark_is_a_rejection(self):
        with self.assertRaises(DeviceRejectedError):
            parse_frame("?", "A")

    def test_unknown_status_is_a_warning_not_a_crash(self):
        frame = parse_frame("A +101.33 +025.00 +000.000 +196.7 +196.7 CH4 XYZ", "A")
        self.assertTrue(any("XYZ" in w for w in frame.warnings))

    def test_mutated_frames_never_escape_the_error_types(self):
        rng = random.Random(20261121)
        alphabet = "0123456789+-. ACH4\r\n\x00\x07?XYZ/\\"
        for _ in range(1500):
            text = list(GOOD)
            for _ in range(rng.randint(1, 4)):
                op = rng.choice(("flip", "drop", "insert"))
                pos = rng.randrange(len(text))
                if op == "flip" and text:
                    text[pos] = rng.choice(alphabet)
                elif op == "drop" and len(text) > 1:
                    del text[pos]
                else:
                    text.insert(pos, rng.choice(alphabet))
            try:
                parse_frame("".join(text), "A")
            except (ProtocolError, FrameNoiseError, DeviceRejectedError,
                    UnitMismatchError):
                pass

    def test_a_single_bad_frame_does_not_take_the_device_offline(self):
        from alicat_console.config import load_config
        from alicat_console.engine import Engine
        from alicat_console.models import DeviceSnapshot

        cfg = load_config(ROOT / "runtime" / "cfg-wide.json")
        device = cfg.devices[0]
        calls = {"n": 0}

        class Bus:
            def poll_device(self, dev):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise FrameNoiseError("位翻转")
                return parse_frame(GOOD, dev.unit_id)

        engine = Engine(cfg, Bus())
        engine.snapshots[device.id] = DeviceSnapshot(
            device_id=device.id, unit_id=device.unit_id, online=True,
            mass_flow=1.0, pressure=101.0)
        snap = engine._poll_one(device)
        self.assertTrue(snap.online)
        self.assertNotIn("离线", snap.error or "")
        self.assertGreaterEqual(calls["n"], 2)


class DialectDefaultTests(unittest.TestCase):
    def test_new_devices_default_to_auto(self):
        from alicat_console.models import DeviceConfig

        device = DeviceConfig(id="d", unit_id="A", label="A", gas="He",
                              port_id="COM1")
        self.assertEqual(device.setpoint_mode, "auto")


class DialectProbeTests(unittest.TestCase):
    def _bus(self, reply=None, raises=False):
        from alicat_console.bus import AlicatBus

        bus = AlicatBus.__new__(AlicatBus)

        class Fake:
            def transact(self, command, retries=0):
                if raises:
                    raise RuntimeError("no answer")
                return reply

        bus._transport = lambda device: Fake()
        return bus

    def test_new_firmware_speaks_text(self):
        from alicat_console.models import DeviceConfig

        bus = self._bus("10v23.0-R24")
        self.assertEqual(
            bus.detect_setpoint_dialect(DeviceConfig(id="d", unit_id="B", label="B", gas="CH4", port_id="COM1")),
            "text")

    def test_gp_firmware_speaks_counts(self):
        from alicat_console.models import DeviceConfig

        bus = self._bus("?")
        self.assertEqual(
            bus.detect_setpoint_dialect(DeviceConfig(id="d", unit_id="A", label="A", gas="He", port_id="COM1")),
            "counts")

    def test_silence_speaks_counts(self):
        from alicat_console.models import DeviceConfig

        bus = self._bus(raises=True)
        self.assertEqual(
            bus.detect_setpoint_dialect(DeviceConfig(id="d", unit_id="A", label="A", gas="He", port_id="COM1")),
            "counts")


if __name__ == "__main__":
    unittest.main()
