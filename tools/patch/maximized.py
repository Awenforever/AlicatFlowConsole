
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

p = root / "alicat_console" / "app.py"
text = p.read_text(encoding="utf-8")
old = """    window._instance_lock = lock
    window.show()"""
new = """    window._instance_lock = lock
    # The console is a full-desk tool: on a laptop panel the design width can
    # exceed the screen, and a window hanging off the edge looks broken.  Open
    # maximised so the window always matches what the screen actually offers.
    window.showMaximized()"""
assert old in text, "show anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("app opens maximised")
