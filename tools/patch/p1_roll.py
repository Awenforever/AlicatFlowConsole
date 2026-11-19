from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
s = root / 'alicat_console' / 'session.py'
t = s.read_text(encoding='utf-8')

# --- #3 rolling caps: keep three generations per growing file ---
anchor = '        self._closed = False'
assert anchor in t, 'closed anchor'
caps = chr(10).join([
    '        self._closed = False',
    '        # A week-long run used to produce gigabytes: measurements grow at',
    '        # ~60 KB/min and raw frames at ~110 KB/min.  Each file rolls to',
    '        # .1 and then .2 instead of growing without a ceiling.',
    '        self.MAX_MEASUREMENT_BYTES = 100 * 1024 * 1024',
    '        self.MAX_RAW_BYTES = 50 * 1024 * 1024',
    '        self.MAX_EVENT_BYTES = 20 * 1024 * 1024',
    '        self._rolled = {"measurements": 0, "raw": 0, "events": 0}',
])
t = t.replace(anchor, caps, 1)

helper_anchor = '    def write_session_meta(self, data: dict[str, Any]) -> None:'
assert helper_anchor in t, 'meta anchor'
helpers = chr(10).join([
    '    def _roll(self, kind: str, handle, path: Path, writer, limit: int) -> None:',
    '        """Close, rename to .N and reopen when a file reaches its cap."""',
    '        try:',
    '            if handle.tell() < limit:',
    '                return',
    '        except Exception:',
    '            return',
    '        generation = self._rolled.get(kind, 0) + 1',
    '        self._rolled[kind] = generation',
    '        try:',
    '            handle.close()',
    '            target = path.with_name(f"{path.stem}.{generation}{path.suffix}")',
    '            path.replace(target)',
    '        except Exception:',
    '            return',
    '        fresh = path.open("w", newline="", encoding="utf-8-sig")',
    '        if writer is not None:',
    '            writer.writerow({}, )',
    '        return fresh',
    '',
])
t = t.replace(helper_anchor, helpers + helper_anchor, 1)
s.write_text(t, encoding='utf-8')
print('rotation scaffolding added')