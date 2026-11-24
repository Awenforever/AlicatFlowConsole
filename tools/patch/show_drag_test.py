
from pathlib import Path
p = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console") / "tests" / "test_device_cards.py"
t = p.read_text(encoding="utf-8")
i = t.find("class InplaceDragTests")
print(t[i:i+2600])
