
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
lines = p.read_text(encoding="utf-8").splitlines()
print("total lines:", len(lines))

start = next(i for i, l in enumerate(lines)
             if l.strip() == "count = len(self._pending_edits)")
end = next(i for i, l in enumerate(lines)
           if i > start and l.strip() == "return True")
print("block:", start + 1, "->", end + 1)

# everything after the injected block is the original final line of the file
tail = lines[end + 1:]
print("tail after block:", tail)
restored = lines[:start]
if tail:
    restored = restored + tail
p.write_text("\n".join(restored) + "\n", encoding="utf-8")
print("restored lines:", len(restored))
