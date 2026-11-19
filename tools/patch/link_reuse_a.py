from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'linkcheck.py'
t = p.read_text(encoding='utf-8')

# report gains a flag for "checked through the connection we already have"
old = chr(10).join([
    '    listen_bytes: int = 0',
    '    listen_hex: str = ""',
    '    polls: list[dict] = field(default_factory=list)',
])
assert old in t, 'report anchor'
new = chr(10).join([
    '    listen_bytes: int = 0',
    '    listen_hex: str = ""',
    '    polls: list[dict] = field(default_factory=list)',
    '    # True when the port was already open inside this process and the',
    '    # check reused that handle instead of fighting it for the COM name.',
    '    reused: bool = False',
])
t = t.replace(old, new, 1)

old_v = chr(10).join([
    '    def verdict(self) -> str:',
    '        if not self.opened:',
    '            return "串口打不开"',
])
assert old_v in t, 'verdict anchor'
new_v = chr(10).join([
    '    def verdict(self) -> str:',
    '        if not self.opened:',
    '            return "串口打不开"',
    '        prefix = "复用当前连接 · " if self.reused else ""',
    '        return prefix + self._verdict_text()',
    '',
    '    def _verdict_text(self) -> str:',
])
t = t.replace(old_v, new_v, 1)
t = t.replace('        if self.responded():' + chr(10) + '            return "链路正常"',
              '        if self.responded():' + chr(10) + '            return "链路正常"', 1)
p.write_text(t, encoding='utf-8')
print('report flag added')