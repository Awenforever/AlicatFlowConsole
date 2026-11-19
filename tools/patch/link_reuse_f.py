from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '        self._diagnostics_dialog = dialog' + chr(10) + '        dialog.exec()'
assert old in t, 'dialog anchor'
new = chr(10).join([
    '        # The self test runs inside this process, which already owns the',
    '        # ports; hand it the live transports so it reports the real link',
    '        # instead of "拒绝访问".',
    '        dialog.live_transports = self._live_transports',
    '        self._diagnostics_dialog = dialog',
    '        dialog.exec()',
])
t = t.replace(old, new, 1)

anchor = '    def open_diagnostics(self) -> None:'
assert anchor in t
helper = chr(10).join([
    '    def _live_transports(self) -> dict:',
    '        """Port id to transport for every port this window already holds."""',
    '        worker = getattr(self, "worker", None)',
    '        engine = getattr(worker, "engine", None) if worker is not None else None',
    '        bus = getattr(engine, "bus", None) if engine is not None else None',
    '        transports = getattr(bus, "transports", None)',
    '        return dict(transports) if isinstance(transports, dict) else {}',
    '',
])
t = t.replace(anchor, helper + anchor, 1)
p.write_text(t, encoding='utf-8')
print('window provides live transports')