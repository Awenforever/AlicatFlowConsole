
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_device_cards.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "card_unit_tests.py").read_text(encoding="utf-8")
text = text.rstrip("\n") + "\n" + block
p.write_text(text, encoding="utf-8")
print("card unit tests appended")
