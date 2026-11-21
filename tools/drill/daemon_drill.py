"""End-to-end drill for the I/O daemon, on this machine, with the simulator.

Sequence: daemon owns the bus -> window attaches -> window is killed ->
daemon applies the configured crash policy -> window restarts -> daemon
resumes.  Every step is asserted; the verdict is written to a log so a failed
run leaves evidence.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))

HOME = ROOT / "runtime" / "drill-home"
HOME.mkdir(parents=True, exist_ok=True)
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(HOME)

from alicat_console.config import load_config  # noqa: E402
from alicat_console.daemon import IoDaemon  # noqa: E402
from alicat_console.simulator import SimulatorBus  # noqa: E402

STATUS_PORT = 8890
RPC_PORT = 8891
LOG = ROOT / "runtime" / "drill.log"
CFG = ROOT / "runtime" / "cfg-drill.json"


class SpyBus:
    def __init__(self, devices):
        self.inner = SimulatorBus(devices)
        self.shut: list[str] = []
        self.held: list[str] = []

    def connect(self):
        self.inner.connect()

    def poll_device(self, device):
        return self.inner.poll_device(device)

    def set_setpoint(self, device, value):
        return self.inner.set_setpoint(device, value)

    def shut_device(self, device):
        self.shut.append(device.id)
        return self.inner.shut_device(device)

    def hold_closed(self, device):
        self.held.append(device.id)
        return self.inner.hold_closed(device)


def note(text: str) -> None:
    line = f"{time.strftime('%H:%M:%S')} {text}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def start_window() -> subprocess.Popen:
    exe = ROOT / ".venv" / "Scripts" / "pythonw.exe"
    env = dict(os.environ, ALICAT_FLOW_CONSOLE_HOME=str(HOME))
    return subprocess.Popen(
        [str(exe), "-m", "alicat_console.app", "--demo", "--config", str(CFG)],
        cwd=str(ROOT), env=env)


def wait_for(predicate, timeout: float, what: str) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.2)
    note(f"FAIL: timeout waiting for {what}")
    return False


def run(policy: str) -> bool:
    LOG.write_text("", encoding="utf-8")
    base = json.loads((ROOT / "runtime" / "cfg-wide.json").read_text(encoding="utf-8-sig"))
    base["io_daemon"] = True
    base["io_daemon_port"] = RPC_PORT
    base["crash_policy"] = policy
    CFG.write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")

    cfg = load_config(CFG)
    bus = SpyBus(cfg.devices)
    daemon = IoDaemon(cfg, bus, port=STATUS_PORT, rpc_port=RPC_PORT)
    daemon.start()
    note(f"daemon up (status {daemon.port}, rpc {daemon.rpc_port}), policy={policy}")
    try:
        app = start_window()
        if not wait_for(lambda: daemon._rpc_client is not None,
                        40, "window attaching"):
            return False
        if not wait_for(lambda: daemon.engine.connected, 40,
                        "engine connected through the daemon"):
            return False
        note("window attached and polling through the daemon")

        app.kill()
        app.wait(timeout=10)
        note("window killed")
        time.sleep(5.0)
        note(f"daemon state: rpc={daemon._rpc_client is not None} "
             f"json={daemon._client is not None} busy={daemon._rpc_busy} "
             f"silent={time.monotonic() - daemon._client_seen:.1f}s "
             f"safe={daemon._safe_stopped} events={daemon.events[-3:]}")
        if policy == "zero":
            if not bus.shut or not bus.held:
                note(f"FAIL: policy zero did not write (shut={bus.shut}, held={bus.held})")
                return False
            note(f"policy zero applied: shut={len(bus.shut)} held={len(bus.held)}")
        elif policy == "keep":
            if bus.shut or bus.held:
                note("FAIL: policy keep wrote to the devices")
                return False
            note("policy keep: no writes, devices keep running")
        else:
            note(f"policy {policy}: shut={len(bus.shut)} held={len(bus.held)}")

        app2 = start_window()
        if not wait_for(lambda: daemon._rpc_client is not None, 40,
                        "window re-attaching"):
            return False
        if not wait_for(lambda: not daemon._safe_stopped, 15,
                        "daemon resuming after hello"):
            return False
        note("window re-attached; daemon resumed")
        time.sleep(3)
        app2.kill()
        app2.wait(timeout=10)
        note(f"RESULT {policy}: PASS")
        return True
    finally:
        daemon.stop()


if __name__ == "__main__":
    policy = sys.argv[1] if len(sys.argv) > 1 else "zero"
    ok = run(policy)
    raise SystemExit(0 if ok else 3)
