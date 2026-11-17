
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "discovery.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "scan_loop_block.py").read_text(encoding="utf-8")

start = text.index("        transport = None\n        opened = False")
end = text.index("        if stopped():\n            result.issues.append(\"扫描已取消。\")\n            break\n        time.sleep(0.02)")
text = text[:start] + block + "\n" + text[end:]

helper = '''def _probe_port(transport: SerialTransport, port: str, description: str,
                result: "DiscoveryResult", stopped: Callable[[], bool],
                progress: Callable[[str], None] | None) -> int:
    """Probe Unit A-Z on one open transport; return how many responded."""
    found = 0
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if stopped():
            result.issues.append("扫描已取消。")
            break
        try:
            line = transport.probe(letter, timeout_ms=150)
            if line is None:
                continue
            frame = parse_frame(line, letter)
        except Exception:
            continue
        if not frame.numeric:
            continue
        info_raw = _read_info(transport, letter)
        result.devices.append(DiscoveredDevice(
            port=port,
            description=description,
            unit_id=letter,
            gas=frame.gas,
            pressure=frame.pressure,
            temperature=frame.temperature,
            mass_flow=frame.mass_flow,
            setpoint=frame.setpoint,
            status=list(frame.status),
            firmware=info_raw.get("firmware", ""),
            control=info_raw.get("control", ""),
            manufacturer=info_raw.get("manufacturer", ""),
            setpoint_raw=info_raw.get("setpoint", ""),
            decimals=infer_setpoint_decimals(line, frame.setpoint_index),
            raw=line,
        ))
        found += 1
        if progress:
            progress(f"{port} @ {transport.cfg.baud}: 发现 Unit {letter} · {frame.gas}")
    return found


'''
anchor = "def scan_ports(cfg: AppConfig, demo: bool = False,"
text = text.replace(anchor, helper + anchor, 1)
p.write_text(text, encoding="utf-8")
print("scan loop restructured")
