
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
targets = sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith("verify-"))
print("dirs:", len(targets))
for p in targets:
    print(" ", p.name, sum(1 for _ in p.rglob("*")))
