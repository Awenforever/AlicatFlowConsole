
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")
anchor = '            self._set_state("ready", f"已生效 {result.duration_ms:.0f} ms")'
if "_maybe_start_dwell(target_index)" not in t:
    assert anchor in t
    t = t.replace(anchor, anchor + "\n            self._maybe_start_dwell(target_index)", 1)
    p.write_text(t, encoding="utf-8")
    print("apply hook added")
else:
    print("apply hook present")

# shut_all should cancel any running hold window
old = """        self.applying = False
        self._status_detail = "正在归零\""""
if old in t:
    new = """        self.applying = False
        self._cancel_dwell("全部归零")
        self._status_detail = "正在归零\""""
    t = t.replace(old, new, 1)
    p.write_text(t, encoding="utf-8")
    print("shut cancels dwell")
