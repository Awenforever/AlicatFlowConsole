from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tests' / 'test_field_fixes.py'
text = '''"""Regressions for the fixes made after the first week on real hardware."""
import json
import tempfile
import unittest
from pathlib import Path

from alicat_console.models import DeviceSnapshot


class SessionFileTests(unittest.TestCase):
    def _session(self):
        from alicat_console.session import SessionLogger

        session = SessionLogger("t" + next(tempfile._get_candidate_names()))
        return session

    def test_session_json_is_written(self):
        session = self._session()
        try:
            session.write_session_meta({"version": "1.2.3", "ports": []})
            payload = json.loads((session.dir / "session.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["version"], "1.2.3")
        finally:
            session.close()

    def test_measurements_roll_and_old_generations_are_dropped(self):
        session = self._session()
        try:
            session.MAX_MEASUREMENT_BYTES = 1200
            snap = DeviceSnapshot(device_id="d", unit_id="A", online=True)
            for _ in range(400):
                session.measurement("", snap)
            names = sorted(item.name for item in session.dir.iterdir())
            rolled = [name for name in names if name.startswith("measurements.")]
            self.assertTrue(rolled, "no generation was created")
            self.assertLessEqual(len(rolled), 3, "generations are not capped")
            self.assertIn("measurements.csv", names)
        finally:
            session.close()


class LinkCheckReuseTests(unittest.TestCase):
    class _Transport:
        is_open = True
        resolved_port = "COM99"

        def transact(self, command):
            unit = command.strip()[-1]
            if unit != "B":
                raise RuntimeError("no answer")
            return "B +014.84 +017.80 +000.00 +000.00 +000.00 +000000.0    CH4"

    def test_a_port_already_open_is_reused_not_reopened(self):
        from alicat_console.linkcheck import check_link

        class Port:
            id = "p1"
            port = "COM99"
            baud = 19200

        reports = check_link([Port()], ["A", "B"], live={"p1": self._Transport()},
                             units_by_port={"p1": {"B"}})
        report = reports[0]
        self.assertTrue(report.reused)
        self.assertTrue(report.opened)
        self.assertIn("复用当前连接", report.verdict())
        answered = [poll for poll in report.polls if poll.get("bytes")]
        self.assertEqual(len(answered), 1)
        foreign = [poll for poll in report.polls if poll.get("not_on_this_port")]
        self.assertEqual(foreign[0]["unit"], "A")
        self.assertEqual(foreign[0]["error"], "")


class ZeroWindowTests(unittest.TestCase):
    def test_a_pressurised_start_is_used_as_measured(self):
        from alicat_console.config import load_config
        from alicat_console.engine import Engine

        class Bus:
            port_errors = {}

            def connect(self):
                pass

            def disconnect(self):
                pass

        cfg = load_config("config.rig.json")
        engine = Engine(cfg, Bus())
        engine.ZERO_WINDOW_S = 0.0
        engine._capture_zero("d", 44.8)
        zero = engine._capture_zero("d", 44.8)
        self.assertAlmostEqual(zero, 44.8, places=3)
'''
p.write_text(text, encoding='utf-8')
print('field fix tests written')