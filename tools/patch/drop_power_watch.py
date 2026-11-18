
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) main_window: drop the watcher entirely
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
start = text.index("    # -- machine power -------------------------------------------------")
end = text.index("    def open_diagnostics(self) -> None:")
text = text[:start] + text[end:]

old = """        self.worker.tare_finished.connect(self.on_tare_finished)
        self._power_timer = QTimer(self)
        self._power_timer.setInterval(30000)
        self._power_timer.timeout.connect(self._check_power)
        self._power_timer.start()
        self._check_power()"""
new = """        self.worker.tare_finished.connect(self.on_tare_finished)"""
assert old in text, "timer anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

# 2) linkcheck: no power field
p2 = root / "alicat_console" / "linkcheck.py"
t2 = p2.read_text(encoding="utf-8")
t2 = t2.replace("""    from .power import describe, power_state

    units = sorted""", "    units = sorted", 1)
old2 = """    payload["ok"] = any(item.responded() for item in reports)
    machine = power_state()
    payload["machine_power"] = machine
    payload["machine_power_text"] = describe(machine)
    return payload"""
new2 = """    payload["ok"] = any(item.responded() for item in reports)
    return payload"""
assert old2 in t2, "payload anchor"
t2 = t2.replace(old2, new2, 1)
p2.write_text(t2, encoding="utf-8")

# 3) diagnostics report: no power line
p3 = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
t3 = p3.read_text(encoding="utf-8")
old3 = """    lines = []
    if payload.get("machine_power_text"):
        lines.append(f"本机供电：{payload['machine_power_text']}")
        lines.append("")"""
new3 = """    lines = []"""
assert old3 in t3, "report anchor"
t3 = t3.replace(old3, new3, 1)
p3.write_text(t3, encoding="utf-8")
print("software power monitoring removed")
