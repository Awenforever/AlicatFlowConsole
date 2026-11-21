
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\daemon.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


sub("import argparse\nimport json\nimport logging\nimport socket\nimport threading\nimport time",
    "import argparse\nimport json\nimport logging\nimport pickle\nimport socket\nimport struct\nimport threading\nimport time")

sub('''        self._server: socket.socket | None = None''',
    '''        self._server: socket.socket | None = None
        self._rpc_server: socket.socket | None = None
        self._rpc_client: socket.socket | None = None
        self._engine_lock = threading.RLock()
        self.rpc_port = 0''')

sub('''        self.port = self._server.getsockname()[1]
        self._threads = [
            threading.Thread(target=self._serve, name="alicatd-accept",
                             daemon=True),
            threading.Thread(target=self._poll_loop, name="alicatd-poll",
                             daemon=True),
        ]''',
    '''        self.port = self._server.getsockname()[1]
        self._rpc_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._rpc_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._rpc_server.bind((self.host, 0))
        self._rpc_server.listen(1)
        self.rpc_port = self._rpc_server.getsockname()[1]
        self._threads = [
            threading.Thread(target=self._serve, name="alicatd-accept",
                             daemon=True),
            threading.Thread(target=self._serve_rpc, name="alicatd-rpc",
                             daemon=True),
            threading.Thread(target=self._poll_loop, name="alicatd-poll",
                             daemon=True),
        ]''')

sub('''        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass''',
    '''        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
        for sock in (self._rpc_server, self._rpc_client):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass''')

sub('''    def resume(self) -> None:''',
    '''    # ------------------------------------------------------------------- rpc
    def _serve_rpc(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._rpc_server.accept()
            except OSError:
                return
            self._rpc_client = conn
            threading.Thread(target=self._rpc_session, args=(conn,),
                             name="alicatd-rpc-client", daemon=True).start()

    def _rpc_session(self, conn: socket.socket) -> None:
        try:
            while not self._stop.is_set():
                header = self._recv_exact(conn, 4)
                if not header:
                    break
                size = struct.unpack(">I", header)[0]
                body = self._recv_exact(conn, size)
                if not body:
                    break
                try:
                    request = pickle.loads(body)
                except Exception:
                    self._rpc_reply(conn, {"ok": False, "error": "bad request"})
                    continue
                reply = self._dispatch(request)
                self._rpc_reply(conn, reply)
        except OSError:
            pass
        finally:
            with self._lock:
                if self._rpc_client is conn:
                    self._rpc_client = None
            try:
                conn.close()
            except OSError:
                pass

    @staticmethod
    def _recv_exact(conn: socket.socket, size: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < size:
            try:
                part = conn.recv(size - len(chunks))
            except OSError:
                return b""
            if not part:
                return b""
            chunks.extend(part)
        return bytes(chunks)

    @staticmethod
    def _rpc_reply(conn: socket.socket, payload: dict) -> None:
        body = pickle.dumps(payload, protocol=4)
        try:
            conn.sendall(struct.pack(">I", len(body)) + body)
        except OSError:
            pass

    def _dispatch(self, request: dict) -> dict:
        """Run one Engine method in this process.

        The engine object keeps its own connection, retry and safety logic;
        the window simply calls it across the process boundary instead of
        owning the COM port itself.
        """
        name = str(request.get("method", ""))
        args = request.get("args") or []
        kwargs = request.get("kwargs") or {}
        if name.startswith("_") or name not in self.ALLOWED:
            return {"ok": False, "error": f"method not allowed: {name}"}
        try:
            with self._engine_lock:
                attribute = getattr(self.engine, name)
                result = attribute(*args, **kwargs) if callable(attribute) \\
                    else attribute
            return {"ok": True, "result": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc),
                    "type": type(exc).__name__}

    def resume(self) -> None:''')

sub('''    def __init__(self, cfg, bus, host: str = "127.0.0.1",''',
    '''    ALLOWED = {
        "connect", "disconnect", "reconnect", "poll_all", "snapshot_list",
        "snapshots", "connected", "read_only", "apply_condition",
        "manual_setpoint", "shut_all", "change_gas", "change_units",
        "tare_device", "scan", "set_read_only", "last_write_note",
    }

    def __init__(self, cfg, bus, host: str = "127.0.0.1",''')
p.write_text(t, encoding='utf-8')
print('rpc layer added')
