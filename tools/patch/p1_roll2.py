from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
s = root / 'alicat_console' / 'session.py'
t = s.read_text(encoding='utf-8')

# drop the half-written helper
start = t.index('    def _roll(self, kind: str, handle, path: Path, writer, limit: int) -> None:')
end = t.index('    def write_session_meta(', start)
t = t[:start] + t[end:]

# remember the field lists so a roll can re-create the writers
t = t.replace('        self._event_writer.writeheader()',
              '        self._measurement_fields = list(self._measurement_writer.fieldnames)' + chr(10) +
              '        self._event_writer.writeheader()', 1)

helper = chr(10).join([
    '    def _roll_measurements(self) -> None:',
    '        if self._measurements.tell() < self.MAX_MEASUREMENT_BYTES:',
    '            return',
    '        self._rotate(self._measurements, self.measurements_path, "measurements")',
    '        self._measurements = self.measurements_path.open(',
    '            "w", newline="", encoding="utf-8-sig")',
    '        self._measurement_writer = csv.DictWriter(',
    '            self._measurements, fieldnames=self._measurement_fields)',
    '        self._measurement_writer.writeheader()',
    '',
    '    def _roll_raw(self) -> None:',
    '        if self._raw.tell() < self.MAX_RAW_BYTES:',
    '            return',
    '        self._rotate(self._raw, self.raw_path, "raw")',
    '        self._raw = self.raw_path.open("w", encoding="utf-8")',
    '',
    '    def _rotate(self, handle, path: Path, kind: str) -> None:',
    '        generation = self._rolled.get(kind, 0) + 1',
    '        self._rolled[kind] = generation',
    '        try:',
    '            handle.close()',
    '            path.replace(path.with_name(f"{path.stem}.{generation}{path.suffix}"))',
    '        except Exception:',
    '            pass',
    '',
])
t = t.replace('    def apply_result(self, result: ApplyResult) -> None:', helper + '    def apply_result(self, result: ApplyResult) -> None:', 1)

# call the rollers
t = t.replace('            self._measurement_writer.writerow({',
              '            self._roll_measurements()' + chr(10) +
              '            self._measurement_writer.writerow({', 1)
t = t.replace('            self._raw.write(', '            self._roll_raw()' + chr(10) + '            self._raw.write(', 1)
s.write_text(t, encoding='utf-8')
print('rotation wired')