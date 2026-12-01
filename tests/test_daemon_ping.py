"""The footer's liveness ping may not freeze the window."""
import socket
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sys.path.insert(0, str(ROOT))


class DaemonPingTimeout(unittest.TestCase):
    def test_ping_gives_up_quickly_on_a_silent_peer(self):
        # A foreign process holding the port accepted the connection but never
        # answered; the footer's ping then froze the UI thread for the full
        # 20 s call budget, twice per read-only test.
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(2)
        port = server.getsockname()[1]
        try:
            from alicat_console.daemon_client import DaemonEngine

            engine = DaemonEngine(port=port)
            started = time.perf_counter()
            self.assertFalse(engine.ping())
            elapsed = time.perf_counter() - started
            engine.close()
            self.assertLess(elapsed, 3.0,
                            "ping must not inherit the 20 s call budget")
        finally:
            server.close()


if __name__ == "__main__":
    unittest.main()