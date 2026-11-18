from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "bus.py"
t = p.read_text(encoding="utf-8")
old = """            transport = SerialTransport(
                port_cfg, self.raw_logger, read_only=self.read_only
            )"""
new = """            # The session sink takes (port_id, direction, text); the transport
            # only knows the direction.  Passing the raw callable straight
            # through raised TypeError on every frame and the except around
            # it swallowed that, which is why 通信原帧 stayed empty.
            sink = None
            if self.raw_logger is not None:
                def sink(direction: str, text: str, _pid=port_id) -> None:
                    self.raw_logger(_pid, direction, text)
            transport = SerialTransport(
                port_cfg, sink, read_only=self.read_only
            )"""
assert old in t, "transport anchor"
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("raw sink bound to port id")