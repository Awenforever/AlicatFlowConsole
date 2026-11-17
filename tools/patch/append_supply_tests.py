
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_view_state.py"
text = p.read_text(encoding="utf-8")
block = (root / "tools" / "patch" / "supply_dev_tests.py").read_text(encoding="utf-8")
text = text.rstrip("\n") + "\n" + block
p.write_text(text, encoding="utf-8")
print("supply deviation tests appended")
