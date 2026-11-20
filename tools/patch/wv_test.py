
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_write_verification.py')
t = p.read_text(encoding='utf-8')
old = '''    def transact(self, command, timeout_ms=None, retries=None):
        self.commands.append(command)
        if command.startswith("F"):
            raise __import__("alicat_console.protocol", fromlist=["ProtocolError"]).ProtocolError(
                "响应含无效字节，疑似串口噪声")
        value = "+000.60" if self.confirm else "+000.00"
        return f"F +014.82 +018.9 {value} {value} {value}   C2H4"'''
assert old in t, 'fake anchor'
new = '''    def transact(self, command, timeout_ms=None, retries=None):
        self.commands.append(command)
        write = command.startswith("FS") or (
            command.startswith("F ") and len(command) > 2)
        if write:
            from alicat_console.protocol import ProtocolError
            raise ProtocolError("响应含无效字节，疑似串口噪声")
        value = "+000.60" if self.confirm else "+000.00"
        return f"F +014.82 +018.9 {value} {value} {value}   C2H4"'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('fake distinguishes write from poll')
