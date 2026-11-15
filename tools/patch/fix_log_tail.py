
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
lines = p.read_text(encoding="utf-8").splitlines()

start = next(i for i, l in enumerate(lines) if l.strip().startswith("def _log_tail"))
end = next(i for i, l in enumerate(lines)
           if i > start and l.strip().startswith("# -- refresh"))
print("replacing", start + 1, "->", end)

block = [
    "    def _log_tail(self) -> str:",
    "        if self.session is None:",
    '            return "本次运行没有日志目录。"',
    '        path = getattr(self.session, "raw_path", None)',
    "        if path is None or not path.exists():",
    '            folder = getattr(self.session, "dir", "")',
    '            return f"尚未产生通信原帧。\\n{folder}"',
    "        size = path.stat().st_size",
    '        with path.open("rb") as handle:',
    "            handle.seek(max(0, size - 40000))",
    '            data = handle.read().decode("utf-8", errors="replace")',
    '        return f"{path}\\n\\n{data or \'尚未产生通信原帧。\'}"',
    "",
]
lines[start:end] = block
p.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("repaired")
