
from pathlib import Path
path = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\dialogs.py")
lines = path.read_text(encoding="utf-8").splitlines()
start = next(i for i, l in enumerate(lines) if l.startswith("class DeviceConfigDialog("))
end = next(i for i, l in enumerate(lines) if l.startswith("class DiagnosticsDialog("))
print("removing lines", start + 1, "to", end, "count", end - start)
kept = lines[:start] + lines[end:]
# The new implementation lives in its own module; import it where the old
# class used to be exported from.
import_line = "from .device_dialog import DeviceConfigDialog  # noqa: E402  (new modal)"
anchor = next(i for i, l in enumerate(kept) if l.startswith("from .theme import"))
kept.insert(anchor + 1, import_line)
path.write_text("\n".join(kept) + "\n", encoding="utf-8")
print("written", len(kept), "lines")
