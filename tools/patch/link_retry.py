
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# linkcheck: warm up the port and retry once, so a lost first frame is not
# reported as a dead device
p = root / "alicat_console" / "linkcheck.py"
text = p.read_text(encoding="utf-8")

old = """            # 2. poll each unit and record exactly what comes back
            for unit in units:"""
new = """            # A meter silently drops the first frame after the port opens,
            # which is exactly how a live device got reported as dead.  Wake
            # the line up first, then give each unit two tries.
            try:
                handle.reset_input_buffer()
                handle.write((build_poll(units[0]) + "\\r").encode("ascii"))
                handle.flush()
                time.sleep(0.25)
                handle.reset_input_buffer()
            except Exception:
                pass
            # 2. poll each unit and record exactly what comes back
            for unit in units:"""
assert old in text, "warmup anchor"
text = text.replace(old, new, 1)

old2 = """                started = time.monotonic()
                try:
                    handle.reset_input_buffer()
                    handle.write((build_poll(unit) + "\\r").encode("ascii"))
                    handle.flush()
                    deadline = time.monotonic() + max(0.1, timeout_ms / 1000.0)
                    got = bytearray()
                    while time.monotonic() < deadline:
                        waiting = handle.in_waiting
                        if waiting:
                            got.extend(handle.read(waiting))
                            if got.endswith(b"\\r") or got.endswith(b"\\n"):
                                break
                        else:
                            time.sleep(0.01)"""
new2 = """                started = time.monotonic()
                try:
                    got = bytearray()
                    for attempt in range(2):
                        handle.reset_input_buffer()
                        handle.write((build_poll(unit) + "\\r").encode("ascii"))
                        handle.flush()
                        deadline = time.monotonic() + max(0.1, timeout_ms / 1000.0)
                        while time.monotonic() < deadline:
                            waiting = handle.in_waiting
                            if waiting:
                                got.extend(handle.read(waiting))
                                if got.endswith(b"\\r") or got.endswith(b"\\n"):
                                    break
                            else:
                                time.sleep(0.01)
                        if got:
                            entry_attempts = attempt + 1
                            break"""
assert old2 in text, "poll anchor"
text = text.replace(old2, new2, 1)

old3 = """                entry = {"unit": unit, "bytes": 0, "hex": "",
                         "ms": None, "error": ""}"""
new3 = """                entry = {"unit": unit, "bytes": 0, "hex": "",
                         "ms": None, "error": "", "attempts": 0}"""
assert old3 in text, "entry anchor"
text = text.replace(old3, new3, 1)

old4 = """                    entry["bytes"] = len(got)
                    entry["hex"] = _hex(bytes(got))"""
new4 = """                    entry["bytes"] = len(got)
                    entry["hex"] = _hex(bytes(got))
                    entry["attempts"] = entry.get("attempts", 0)"""
assert old4 in text, "entry2 anchor"
text = text.replace(old4, new4, 1)

# record the attempt that produced the answer
old5 = """                        if got:
                            entry_attempts = attempt + 1
                            break"""
new5 = """                        if got:
                            break"""
text = text.replace(old5, new5, 1)
p.write_text(text, encoding="utf-8")
print("link check warms up and retries")
