
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# the link report should carry the machine power state too
p = root / "alicat_console" / "linkcheck.py"
text = p.read_text(encoding="utf-8")
old = """def link_check(cfg, output=None) -> dict:
    \"\"\"Configured ports only: the fast question is "why is nothing answering".\"\"\"
    units = sorted({d.unit_id for d in cfg.devices if d.enabled and d.unit_id})"""
new = """def link_check(cfg, output=None) -> dict:
    \"\"\"Configured ports only: the fast question is "why is nothing answering".\"\"\"
    from .power import describe, power_state

    units = sorted({d.unit_id for d in cfg.devices if d.enabled and d.unit_id})"""
assert old in text, "link_check anchor"
text = text.replace(old, new, 1)

old2 = """    payload["ok"] = any(item.responded() for item in reports)
    return payload"""
new2 = """    payload["ok"] = any(item.responded() for item in reports)
    machine = power_state()
    payload["machine_power"] = machine
    payload["machine_power_text"] = describe(machine)
    return payload"""
assert old2 in text, "payload anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")

# report shows it
p2 = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
t2 = p2.read_text(encoding="utf-8")
old3 = """def format_link_report(payload: dict) -> str:
    \"\"\"Plain-text report a person can act on.\"\"\"
    lines = []"""
new3 = """def format_link_report(payload: dict) -> str:
    \"\"\"Plain-text report a person can act on.\"\"\"
    lines = []
    if payload.get("machine_power_text"):
        lines.append(f"本机供电：{payload['machine_power_text']}")
        lines.append("")"""
assert old3 in t2, "report anchor"
t2 = t2.replace(old3, new3, 1)
p2.write_text(t2, encoding="utf-8")
print("power state included in the report")
