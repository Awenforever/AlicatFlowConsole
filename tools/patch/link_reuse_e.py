from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'diagnostics_dialog.py'
t = p.read_text(encoding='utf-8')

t = t.replace('    def __init__(self, cfg, parent=None):' + chr(10) + '        super().__init__(parent)' + chr(10) + '        self.cfg = cfg',
              '    def __init__(self, cfg, parent=None, live=None):' + chr(10) + '        super().__init__(parent)' + chr(10) + '        self.cfg = cfg' + chr(10) + '        self.live = live', 1)
t = t.replace('            payload = link_check(self.cfg)',
              '            transports = self.live() if self.live is not None else None' + chr(10) +
              '            payload = link_check(self.cfg, live=transports)', 1)

# dialog passes it through
t = t.replace('        self._link_thread = LinkCheckThread(self.cfg, self)',
              '        self._link_thread = LinkCheckThread(' + chr(10) +
              '            self.cfg, self, live=getattr(self, "live_transports", None))', 1)
p.write_text(t, encoding='utf-8')
print('thread wires live transports')