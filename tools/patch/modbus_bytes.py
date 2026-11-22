from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'alicat_console' / 'modbus.py'
t = p.read_text(encoding='utf-8')
old = '''    def registers(self) -> tuple[int, int]:
        return self.high, self.low'''
assert old in t
new = '''    def registers(self) -> tuple[int, int]:
        return self.high, self.low

    def registers_to_bytes(self) -> bytes:
        return struct.pack(">HH", self.high, self.low)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('registers_to_bytes added')