"""Serial transport behaviour against a fake port (no hardware needed).

These tests exercise the exact code path a real Alicat uses: command framing,
CR/LF handling, timeouts, retries, port-busy detection and the read-only
guard.  They run in milliseconds and are the regression net for the first
hardware session.
"""
from __future__ import annotations

import os
import sys
import unittest
from unittest import mock

os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      os.path.join(os.path.dirname(os.path.dirname(
                          os.path.abspath(__file__))), "runtime"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alicat_console.errors import (  # noqa: E402
    PortBusyError, PortNotFoundError, ReadOnlyViolation, TransportError,
)
from alicat_console.models import PortConfig  # noqa: E402
from alicat_console.protocol import (  # noqa: E402
    DeviceRejectedError, UnitMismatchError, parse_frame,
)
from alicat_console.transport import (  # noqa: E402
    SerialTransport, is_read_only_command,
)

FRAME_A = "A +101.33 +025.00 +000.000 +196.700 +196.6998 CH4"
FRAME_TOTAL = "A +101.33 +025.00 +000.000 +196.700 +196.6998 +000123.4 CH4 HLD"
FRAME_STATUS = "B +060.00 +025.00 +010.000 +010.000 +010.000 N2 MOV VOV"


class FakeSerial:
    """Minimal pyserial stand-in driven by a command -> response map."""

    def __init__(self, responses=None, *, raise_on_open=None,
                 garbage=None, long_response=False):
        self.responses = dict(responses or {})
        self.raise_on_open = raise_on_open
        self.garbage = garbage
        self.long_response = long_response
        self.is_open = False
        self.in_waiting = 0
        self.written: list[bytes] = []
        self._rx = b""

    # -- pyserial surface -------------------------------------------------
    def open(self) -> None:
        if self.raise_on_open is not None:
            raise self.raise_on_open
        self.is_open = True

    def close(self) -> None:
        self.is_open = False

    def reset_input_buffer(self) -> None:
        self._rx = b""

    def reset_output_buffer(self) -> None:
        pass

    def flush(self) -> None:
        pass

    def write(self, data: bytes) -> int:
        self.written.append(bytes(data))
        command = data.decode("ascii").strip()
        response = self.responses.get(command)
        if self.garbage is not None:
            self._rx = self.garbage.encode("ascii")
        elif self.long_response:
            self._rx = b"X" * 2100
        elif response is None:
            self._rx = b""
        elif response.endswith("\r") or response.endswith("\n"):
            self._rx = response.encode("ascii")
        else:
            # A real Alicat frame always ends with CR; the fake has to as well
            # or the transport would be right to call it a partial frame.
            self._rx = (response + "\r").encode("ascii")
        self.in_waiting = len(self._rx)
        return len(data)

    def read(self, size: int = 1) -> bytes:
        chunk, self._rx = self._rx[:size], self._rx[size:]
        self.in_waiting = len(self._rx)
        return chunk


def make_transport(responses=None, **fake_kwargs):
    cfg = PortConfig(id="p1", port="COM9", baud=19200, timeout_ms=120, retries=1)
    transport = SerialTransport(cfg)
    fake = FakeSerial(responses, **fake_kwargs)
    return transport, fake


def patched(fake):
    def factory(**_kwargs):
        fake.open()
        return fake

    return mock.patch("alicat_console.transport.serial.Serial", side_effect=factory)


class ReadOnlyGuardTests(unittest.TestCase):
    def test_poll_is_allowed(self):
        for command in ("A", "a", "B", "AVE", "ALV", "ALS", "A??D*", "A??M*"):
            self.assertTrue(is_read_only_command(command), command)

    def test_setpoint_and_shut_are_blocked(self):
        for command in ("AS5.0", "BSSHUT", "ASCANCEL", "AHLD"):
            self.assertFalse(is_read_only_command(command), command)

    def test_transport_refuses_a_write_command(self):
        transport, fake = make_transport({"AS5.0": FRAME_A})
        transport.read_only = True
        with patched(fake):
            with self.assertRaises(ReadOnlyViolation):
                transport.transact("AS5.0")
        self.assertEqual(fake.written, [])


class TransactTests(unittest.TestCase):
    def test_poll_round_trip_parses_a_frame(self):
        transport, fake = make_transport({"A": FRAME_A})
        with patched(fake):
            line = transport.transact("A")
        self.assertEqual(line, FRAME_A)
        frame = parse_frame(line, "A")
        self.assertAlmostEqual(frame.pressure, 101.33)
        self.assertAlmostEqual(frame.mass_flow, 196.700)
        self.assertEqual(frame.gas, "CH4")
        self.assertEqual(fake.written[0], b"A\r")

    def test_totalizer_frame_keeps_setpoint_and_status(self):
        transport, fake = make_transport({"A": FRAME_TOTAL})
        with patched(fake):
            frame = parse_frame(transport.transact("A"), "A")
        self.assertAlmostEqual(frame.setpoint, 196.6998)
        self.assertEqual(frame.status, ["HLD"])

    def test_crlf_terminator_is_consumed(self):
        transport, fake = make_transport({"B": FRAME_STATUS + "\r\n"})
        with patched(fake):
            line = transport.transact("B")
        self.assertEqual(line, FRAME_STATUS)
        # the trailing LF must not leak into the next response
        self.assertEqual(fake._rx, b"")

    def test_timeout_raises_after_retries_and_records_error(self):
        transport, fake = make_transport({"A": None})
        with patched(fake):
            with self.assertRaises(TransportError):
                transport.transact("A", timeout_ms=60, retries=1)
        self.assertIn("超时", transport.last_error)
        self.assertEqual(len(fake.written), 2)      # one retry

    def test_probe_timeout_keeps_the_port_open(self):
        transport, fake = make_transport({"A": None})
        with patched(fake):
            result = transport.probe("Z", timeout_ms=50)
            self.assertIsNone(result)
            self.assertTrue(transport.is_open)

    def test_oversized_response_is_rejected(self):
        transport, fake = make_transport({"A": FRAME_A}, long_response=True)
        with patched(fake):
            with self.assertRaises(TransportError):
                transport.transact("A", timeout_ms=120, retries=0)

    def test_rejected_device_answer_raises_protocol_error(self):
        transport, fake = make_transport({"A": "?"})
        with patched(fake):
            line = transport.transact("A")
        with self.assertRaises(DeviceRejectedError):
            parse_frame(line, "A")

    def test_answer_from_another_unit_is_rejected(self):
        transport, fake = make_transport({"A": FRAME_STATUS})   # answers as B
        with patched(fake):
            line = transport.transact("A")
        with self.assertRaises(UnitMismatchError):
            parse_frame(line, "A")



class ApplyEvidenceTests(unittest.TestCase):
    """The apply log must keep the command and the frame for a bench replay."""

    def test_entry_records_command_and_frame(self):
        from alicat_console.models import ApplyEntry, DeviceConfig, Frame
        from alicat_console.protocol import build_setpoint

        frame = Frame(unit_id="A", numeric=[101.3, 24.0, 0.0, 100.0, 100.0],
                      gas="CH4", status=[], raw="A +0101.30 +024.00 +014.5 +014.5 +100.0000 CH4")
        entry = ApplyEntry(device_id="d1", label="CH4", target=100.0,
                           readback=100.0, actual=14.5, unit="SCCM",
                           unit_id="A",
                           command=build_setpoint("A", 100.0, 4),
                           frame=frame.raw)
        self.assertEqual(entry.command, "AS100.0000")
        self.assertEqual(entry.frame, frame.raw)

    def test_apply_log_writes_both_columns(self):
        import csv
        import tempfile

        from alicat_console.models import ApplyEntry, ApplyResult
        from alicat_console.session import SessionLogger

        session = SessionLogger(tempfile.mkdtemp(prefix="alicat-log-"))
        try:
            result = ApplyResult(
                success=True, message="已应用", entries=[
                    ApplyEntry(device_id="d1", label="CH4", target=100.0,
                               readback=100.0, actual=14.5, unit="SCCM",
                               unit_id="A", command="AS100.0000",
                               frame="A +0101.30 +024.00 +014.5 +014.5 +100.0000 CH4"),
                ],
                timestamp="2026-11-17T12:00:00",
            )
            session.apply_result(result)
            path = session.dir / "apply_log.csv"
        finally:
            session.close()
        rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
        self.assertEqual(rows[0]["command"], "AS100.0000")
        self.assertIn("+100.0000", rows[0]["frame"])



class OpenFailureTests(unittest.TestCase):
    def test_busy_port_is_reported_as_port_busy(self):
        import serial
        transport, fake = make_transport(
            {}, raise_on_open=serial.SerialException("Access is denied"))
        with patched(fake):
            with self.assertRaises(PortBusyError):
                transport.open()

    def test_other_open_errors_are_transport_errors(self):
        import serial
        transport, fake = make_transport(
            {}, raise_on_open=serial.SerialException("could not open port"))
        with patched(fake):
            with self.assertRaises(TransportError) as ctx:
                transport.open()
        self.assertNotIsInstance(ctx.exception, PortBusyError)

    def test_auto_match_with_no_ports_is_port_not_found(self):
        cfg = PortConfig(id="p1", port="", vid="0483")
        with mock.patch("alicat_console.transport.list_serial_port_info",
                        return_value=[]):
            with self.assertRaises(PortNotFoundError):
                SerialTransport(cfg).open()


class ScanBaudTests(unittest.TestCase):
    def test_configured_baud_leads_the_candidate_list(self):
        from alicat_console.config import default_config
        from alicat_console.discovery import _candidate_bauds

        cfg = default_config()
        cfg.ports[0].port = "COM9"
        cfg.ports[0].baud = 38400
        bauds = _candidate_bauds(cfg, "COM9")
        self.assertEqual(bauds[0], 38400)
        self.assertEqual(len(bauds), len(set(bauds)))
        self.assertIn(19200, bauds)
        self.assertIn(9600, bauds)

    def test_unknown_port_starts_at_the_factory_default(self):
        from alicat_console.config import default_config
        from alicat_console.discovery import _candidate_bauds

        bauds = _candidate_bauds(default_config(), "COM42")
        self.assertEqual(bauds[0], 19200)


if __name__ == "__main__":
    unittest.main()
