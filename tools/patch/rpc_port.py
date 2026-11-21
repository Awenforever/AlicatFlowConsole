
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'daemon.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''                 port: int = DEFAULT_PORT,
                 client_timeout_s: float = CLIENT_TIMEOUT_S,''',
'''                 port: int = DEFAULT_PORT,
                 rpc_port: int | None = None,
                 client_timeout_s: float = CLIENT_TIMEOUT_S,''')

sub('''        self.port = port''',
'''        self.port = port
        # The window talks RPC on port+1 by default, so the pair is predictable
        # (8766 status / 8767 engine) instead of a random ephemeral port.
        self._rpc_port_wanted = rpc_port''')

sub('''        self._rpc_server.bind((self.host, 0))''',
'''        wanted = (self._rpc_port_wanted if self._rpc_port_wanted is not None
                  else self.port + 1)
        try:
            self._rpc_server.bind((self.host, wanted))
        except OSError:
            self._rpc_server.bind((self.host, 0))''')

sub('''    print(f"alicatd listening on 127.0.0.1:{daemon.port}", flush=True)''',
'''    print(f"alicatd listening on 127.0.0.1:{daemon.port} "
          f"(rpc {daemon.rpc_port})", flush=True)''')
p.write_text(t, encoding='utf-8')
print('rpc port is now port+1')
