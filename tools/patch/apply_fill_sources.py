from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
target = root / "alicat_console" / "ui" / "device_dialog.py"
text = target.read_text(encoding="utf-8")
start = text.index("    def _fill_sources(self) -> None:")
end = text.index("    def _refresh_readback(self) -> None:")
block = (root / "tools" / "patch" / "fill_sources.py").read_text(encoding="utf-8")
target.write_text(text[:start] + block + "\n" + text[end:], encoding="utf-8")
print("patched", len(target.read_text(encoding="utf-8").splitlines()), "lines")