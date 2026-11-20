
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_control_port.py')
t = p.read_text(encoding='utf-8')
old = '''    def ask(self, payload):
        with socket.create_connection(("127.0.0.1", self.port), timeout=3) as s:
            s.sendall((json.dumps(payload) + "\\\\n").encode())
            data = b""
            while not data.endswith(b"\\\\n"):
                chunk = s.recv(65536)
                if not chunk:
                    break
                data += chunk
        return json.loads(data.decode())'''
assert old in t, 'ask anchor'
new = '''    def ask(self, payload):
        # QTcpServer needs the Qt event loop; a blocking recv here would
        # simply time out.
        s = socket.create_connection(("127.0.0.1", self.port), timeout=3)
        s.setblocking(False)
        s.sendall((json.dumps(payload) + "\\\\n").encode())
        data = b""
        deadline = time.time() + 4
        while time.time() < deadline and not data.endswith(b"\\\\n"):
            self.app.processEvents()
            try:
                chunk = s.recv(65536)
            except BlockingIOError:
                time.sleep(0.01)
                continue
            if not chunk:
                break
            data += chunk
        s.close()
        return json.loads(data.decode())'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('ask spins the event loop')
