
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# --- log flood: one line per outage, one line on recovery ------------------
sub('alicat_console/worker.py',
    '''                if self._connected and (now - self._last_poll) >= interval:
                    try:
                        self._do_poll()
                    except Exception as exc:
                        self.log.emit("WARN", f"轮询异常：{exc}")''',
    '''                if self._connected and (now - self._last_poll) >= interval:
                    try:
                        self._do_poll()
                        if getattr(self, "_poll_failures", 0):
                            count = self._poll_failures
                            self._poll_failures = 0
                            self._poll_error = ""
                            self.log.emit(
                                "INFO", f"轮询恢复（此前连续失败 {count} 次）。")
                    except Exception as exc:
                        text = str(exc)
                        self._poll_failures = getattr(self, "_poll_failures", 0) + 1
                        if text != getattr(self, "_poll_error", ""):
                            # A different failure is a new event; an identical
                            # one repeating every poll is the same outage and
                            # must not fill the log with a thousand copies.
                            self._poll_error = text
                            self.log.emit(
                                "WARN",
                                f"轮询异常：{text}（相同错误只记一次，恢复时汇总）")''')

sub('alicat_console/worker.py',
    '''        self._connected = False''',
    '''        self._connected = False
        self._poll_failures = 0
        self._poll_error = ""''')
print('poll errors are aggregated')
