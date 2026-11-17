
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

# 1) DeviceSnapshot gains a data_table field
p = root / "alicat_console" / "models.py"
text = p.read_text(encoding="utf-8")
old = """    retry_count: int = 0
    next_retry_s: float | None = None"""
new = """    retry_count: int = 0
    next_retry_s: float | None = None
    # Parsed ??D* capability table: variable -> unit/min/max.  The only
    # identity source on firmwares that do not answer VE/LV/LS.
    data_table: dict = field(default_factory=dict)"""
assert old in text, "snapshot anchor"
text = text.replace(old, new, 1)

# 2) Frame exposes the totalizer (6th numeric field) when present
old2 = """    @property
    def pressure(self) -> float | None:"""
new2 = """    @property
    def total(self) -> float | None:
        \"\"\"Totalizer reading; only frames that carry a 6th number have one.\"\"\"
        return self.numeric[5] if len(self.numeric) > 5 else None

    @property
    def pressure(self) -> float | None:"""
assert old2 in text, "frame anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("models updated")
