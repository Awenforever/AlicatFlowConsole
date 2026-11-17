
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "transport.py"
text = p.read_text(encoding="utf-8")
old = """                text = buf.decode("ascii", errors="replace")
                lines = [row.strip() for row in re.split(r"[\\r\\n]+", text)]
                lines = [row for row in lines if row]"""
new = """                text = buf.decode("ascii", errors="replace")
                # The capability table is padded with control bytes (0x08 is
                # common) for the LCD layout; they would end up inside the
                # variable names and make every lookup miss.
                text = re.sub(r"[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f]", " ",
                              text)
                lines = [re.sub(r"\\s+", " ", row).strip()
                         for row in re.split(r"[\\r\\n]+", text)]
                lines = [row for row in lines if row]"""
assert old in text, "sanitise anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")

p2 = root / "alicat_console" / "protocol.py"
t2 = p2.read_text(encoding="utf-8")
old2 = """    for row in rows:
        text = (row or "").strip()
        if not text:
            continue"""
new2 = """    for row in rows:
        text = re.sub(r"[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\x7f]", " ", row or "")
        text = re.sub(r"\\s+", " ", text).strip()
        if not text:
            continue"""
assert old2 in t2, "parse anchor"
t2 = t2.replace(old2, new2, 1)
p2.write_text(t2, encoding="utf-8")
print("control bytes stripped")
