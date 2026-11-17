
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "BASELINE.md"
lines = p.read_text(encoding="utf-8").splitlines()

# split: header title, old v0.2.0 block (bullets), new v0.3.0 block, old 交付物, rest
title_end = 1                      # "# ..."
old_bullets = lines[2:6]           # 4 bullets of v0.2.0
new_block_start = 7                # "## 基线 v0.3.0..."
delivery_idx = next(i for i, l in enumerate(lines) if l.strip() == "## 交付物")
visual_idx = next(i for i, l in enumerate(lines) if l.strip() == "## 视觉基线")
new_block = lines[new_block_start:delivery_idx]
old_delivery = lines[delivery_idx:visual_idx]
rest = lines[visual_idx:]

new_block = [l for l in new_block]
while new_block and not new_block[-1].strip():
    new_block.pop()

rebuilt = [lines[0], ""]
rebuilt += new_block
rebuilt += ["", "## 历史基线 v0.2.0（2026-11-04）", ""]
rebuilt += old_bullets
rebuilt += ["", "### 交付物", ""]
rebuilt += [l for l in old_delivery if l.strip() and not l.startswith("## 交付物")]
rebuilt += [""]
rebuilt += rest
p.write_text("\n".join(rebuilt) + "\n", encoding="utf-8")
print("rebuilt; lines:", len(rebuilt))
