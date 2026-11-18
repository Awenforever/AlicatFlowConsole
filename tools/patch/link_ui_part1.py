
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")

# thread + report formatter at module level, before the dialog class
anchor = "class DiagnosticsDialog(QDialog):"
block = '''def format_link_report(payload: dict) -> str:
    """Plain-text report a person can act on."""
    lines = []
    for port in payload.get("ports", []):
        lines.append(f"{port['port_id']}（{port.get('resolved') or '未解析'}）")
        if port.get("adapter"):
            lines.append(f"  适配器：{port['adapter']}")
        if port.get("error"):
            lines.append(f"  打开失败：{port['error']}")
        lines.append(f"  结论：{port['verdict']}")
        lines.append(f"  被动监听：{port['listen_bytes']} 字节"
                     + (f"  [{port['listen_hex']}]" if port.get("listen_hex") else ""))
        for poll in port.get("polls", []):
            ms = f"{poll['ms']} ms" if poll.get("ms") else "无应答"
            detail = f"  [{poll['hex']}]" if poll.get("hex") else ""
            if poll.get("error"):
                detail = f"  错误：{poll['error']}"
            lines.append(f"    Unit {poll['unit']}：{poll['bytes']} 字节，{ms}{detail}")
        lines.append("")
    if not payload.get("ok"):
        lines.append("没有任何设备应答。适配器在、串口能打开、但收不到字节，"
                     "问题在适配器之后：仪表电源、或仪表侧的串口线。")
    return "\\n".join(lines).strip()


class LinkCheckThread(QThread):
    """Run the serial self test off the UI thread: it takes several seconds."""

    report_ready = Signal(object)

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg

    def run(self) -> None:  # noqa: D401 - Qt entry point
        try:
            from ..linkcheck import link_check

            payload = link_check(self.cfg)
        except Exception as exc:  # never let a thread die silently
            payload = {"ok": False, "ports": [],
                       "error": f"{type(exc).__name__}: {exc}"}
        self.report_ready.emit(payload)


'''
assert anchor in text, "dialog anchor"
text = text.replace(anchor, block + anchor, 1)
p.write_text(text, encoding="utf-8")
print("thread and formatter added")
