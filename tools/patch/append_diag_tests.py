from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_diagnostics.py"
text = p.read_text(encoding="utf-8")
extra = (root / "tools" / "patch" / "diag_tests2.py").read_text(encoding="utf-8")
text = text.replace(chr(10) + 'if __name__ == "__main__":', extra + chr(10) + 'if __name__ == "__main__":', 1)
if "import os" not in text.split("import unittest")[0]:
    text = text.replace("import unittest", "import os" + chr(10) + "import unittest", 1)
p.write_text(text, encoding="utf-8")
print("tests appended")