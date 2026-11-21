
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tests\\test_daemon.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


sub('''    def _client(self, port):
        sock = socket.create_connection(("127.0.0.1", port), timeout=2.0)
        sock.settimeout(2.0)
        self.addCleanup(sock.close)
        return sock

    def _read_json(self, sock):
        return json.loads(sock.makefile("r", encoding="utf-8").readline())''',
    '''    def _client(self, port):
        sock = socket.create_connection(("127.0.0.1", port), timeout=2.0)
        sock.settimeout(2.0)
        self.addCleanup(sock.close)
        return sock

    def _lines(self, sock):
        return sock.makefile("r", encoding="utf-8")

    def _read_json(self, stream):
        line = stream.readline()
        self.assertTrue(line, "daemon closed the connection")
        return json.loads(line)

    def _wait_for(self, stream, kind, timeout=6.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            payload = self._read_json(stream)
            if payload.get("type") == kind:
                return payload
        self.fail(f"no {kind} payload within {timeout}s")''')

sub('''        sock = self._client(daemon.port)
        sock.sendall(b'{"cmd":"hello"}\\n')
        hello = json.loads(sock.makefile("r", encoding="utf-8").readline())
        self.assertEqual(hello["type"], "hello")
        self.assertIn("A", hello["devices"])

        sock.sendall(b'{"cmd":"state"}\\n')
        stream = sock.makefile("r", encoding="utf-8")
        for _ in range(3):
            line = stream.readline()
            if not line:
                break
            payload = json.loads(line)
            if payload.get("type") == "state":
                self.assertTrue(payload["devices"])
                return
        self.fail("no state payload received")''',
    '''        sock = self._client(daemon.port)
        stream = self._lines(sock)
        hello = self._read_json(stream)
        self.assertEqual(hello["type"], "hello")
        self.assertIn("A", hello["devices"])

        sock.sendall(b'{"cmd":"state"}\\n')
        payload = self._wait_for(stream, "state")
        self.assertTrue(payload["devices"])''')

sub('''        sock = self._client(daemon.port)
        sock.sendall(b'{"cmd":"hello"}\\n')
        self._read_json(sock)
        deadline = time.time() + 6.0
        while time.time() < deadline and not daemon._safe_stopped:
            time.sleep(0.1)
        self.assertTrue(daemon._safe_stopped, "daemon never entered safe stop")''',
    '''        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello
        sock.sendall(b'{"cmd":"hello"}\\n')
        deadline = time.time() + 6.0
        while time.time() < deadline and not daemon._safe_stopped:
            time.sleep(0.1)
        self.assertTrue(daemon._safe_stopped, "daemon never entered safe stop")''')

sub('''        sock = self._client(daemon.port)
        sock.sendall(b'{"cmd":"zero_all"}\\n')
        payload = self._read_json(sock)
        self.assertEqual(payload["type"], "ack")''',
    '''        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello on attach
        sock.sendall(b'{"cmd":"zero_all"}\\n')
        payload = self._wait_for(stream, "ack")
        self.assertEqual(payload["type"], "ack")''')

sub('''        sock = self._client(daemon.port)
        sock.sendall(b'{"cmd":"hello"}\\n')
        self._read_json(sock)
        deadline = time.time() + 6.0
        while time.time() < deadline and not daemon._safe_stopped:
            time.sleep(0.1)
        device = daemon.cfg.devices[0]
        sock.sendall((json.dumps({"cmd": "set", "device": device.id,
                                  "value": 1.0}) + "\\n").encode())
        line = sock.makefile("r", encoding="utf-8").readline()
        self.assertIn("safe stop", line)''',
    '''        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello
        deadline = time.time() + 6.0
        while time.time() < deadline and not daemon._safe_stopped:
            time.sleep(0.1)
        device = daemon.cfg.devices[0]
        sock.sendall((json.dumps({"cmd": "set", "device": device.id,
                                  "value": 1.0}) + "\\n").encode())
        payload = self._wait_for(stream, "error")
        self.assertIn("safe stop", payload["message"])''')

sub('''        sock = self._client(daemon.port)
        sock.sendall(b'{"cmd":"hello"}\\n')
        self._read_json(sock)
        deadline = time.time() + 5.0''',
    '''        sock = self._client(daemon.port)
        stream = self._lines(sock)
        self._read_json(stream)  # hello
        deadline = time.time() + 5.0''')
p.write_text(t, encoding='utf-8')
print('daemon tests use one buffered reader per socket')
