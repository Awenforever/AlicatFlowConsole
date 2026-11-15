from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_diagnostics.py"
text = p.read_text(encoding="utf-8")
old = """        cfg.ports[0].serial_number = "B2"
        findings = analyze(cfg, [], USB_PORTS, connected=False)"""
new = """        cfg.ports[0].serial_number = "B2"
        cfg.ports.append(PortConfig(id="bus2", port="COM7"))
        findings = analyze(cfg, [], USB_PORTS, connected=False)"""
assert old in text
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("test fixed")