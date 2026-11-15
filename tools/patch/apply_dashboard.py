
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
target = root / "alicat_console" / "ui" / "dialogs.py"
lines = target.read_text(encoding="utf-8").splitlines()
start = next(i for i, l in enumerate(lines) if l.startswith("    def _refresh_dashboard("))
end = next(i for i, l in enumerate(lines) if l.startswith("    # ------------------------------------------------------------------")
           and i > start)
block = (root / "tools" / "patch" / "dashboard_block.py").read_text(encoding="utf-8").splitlines()
print("replacing", start + 1, "..", end, "with", len(block))
out = lines[:start] + block + [""] + lines[end:]
text = "\n".join(out) + "\n"
text = text.replace("                 parent=None, stats_provider=None):",
                    "                 parent=None, stats_provider=None, snapshot_for=None):")
text = text.replace("        self._stats_provider = stats_provider",
                    "        self._stats_provider = stats_provider\n"
                    "        # Called with a device id → that device's latest snapshot (or None).\n"
                    "        self._snapshot_for = snapshot_for")
target.write_text(text, encoding="utf-8")
print("lines now", len(text.splitlines()))
