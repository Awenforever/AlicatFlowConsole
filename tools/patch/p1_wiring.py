
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, f"{path}: {old[:60]!r}"
    write(path, t.replace(old, new, 1))


# config fields: I/O daemon and crash policy (no UI yet)
sub('alicat_console/models.py',
    '''    ui_window_geometry: str = ""
    ui_splitter_state: str = ""''',
    '''    ui_window_geometry: str = ""
    ui_splitter_state: str = ""
    # P1: the window can be a client of alicatd instead of owning the ports.
    io_daemon: bool = False
    io_daemon_host: str = "127.0.0.1"
    io_daemon_port: int = 8767
    # What a lost window means for the rig: zero the setpoints and hold the
    # valves (safe) or keep the last setpoints running (continuous).
    crash_policy: str = "zero"''')

sub('alicat_console/config.py',
    '''        ui_view_mode=str(data.get("ui_view_mode", "list") or "list"),''',
    '''        ui_view_mode=str(data.get("ui_view_mode", "list") or "list"),
        io_daemon=bool(data.get("io_daemon", False)),
        io_daemon_host=str(data.get("io_daemon_host", "127.0.0.1")),
        io_daemon_port=int(data.get("io_daemon_port", 8767) or 8767),
        crash_policy=str(data.get("crash_policy", "zero") or "zero"),''')

# worker: pick the proxy when the config says the daemon owns the ports
sub('alicat_console/worker.py',
    '''            self.engine = Engine(self.cfg, bus, log_cb=self._engine_log,
                                 read_only=self.read_only)''',
    '''            if getattr(self.cfg, "io_daemon", False):
                from .daemon_client import DaemonEngine

                self.engine = DaemonEngine(
                    host=getattr(self.cfg, "io_daemon_host", "127.0.0.1"),
                    port=getattr(self.cfg, "io_daemon_port", 8767),
                    read_only=self.read_only)
            else:
                self.engine = Engine(self.cfg, bus, log_cb=self._engine_log,
                                     read_only=self.read_only)''')

# daemon honours the crash policy
sub('alicat_console/daemon.py',
    '''        for device in self.cfg.devices:
            if not device.enabled:
                continue
            try:
                self.bus.shut_device(device)
                self.bus.hold_closed(device)''',
    '''        policy = getattr(self.cfg, "crash_policy", "zero")
        for device in self.cfg.devices:
            if not device.enabled:
                continue
            if policy == "hold":
                try:
                    self.bus.hold_closed(device)
                except Exception as exc:
                    self._note(f"{device.unit_id}: hold failed: {exc}")
                continue
            try:
                self.bus.shut_device(device)
                self.bus.hold_closed(device)''')
print('config, worker and daemon policy wired')
