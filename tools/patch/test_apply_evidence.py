
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_transport.py"
text = p.read_text(encoding="utf-8")
addition = '''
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


'''
anchor = "class OpenFailureTests(unittest.TestCase):"
assert anchor in text
text = text.replace(anchor, addition + "\n" + anchor, 1)
p.write_text(text, encoding="utf-8")
print("apply evidence tests added")
