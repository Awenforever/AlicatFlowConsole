
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "dialogs.py"
text = p.read_text(encoding="utf-8")
old = '''        safety = QLabel(
            "本程序不是安全仪表，不能替代物理急停和硬件联锁。")
        safety.setWordWrap(True)
        safety.setStyleSheet(
            "background:#FFF6ED; color:#B54708; border-radius:8px;"
            " padding:7px 10px; font-size:12px;")
        layout.addWidget(safety)

'''
if old not in text:
    raise SystemExit("safety block not found")
text = text.replace(old, "", 1)
p.write_text(text, encoding="utf-8")
print("safety banner removed")
