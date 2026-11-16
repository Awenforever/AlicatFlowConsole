from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
text = text.replace('            self.condition_title.setMinimumWidth(\n'
                    '                self.condition_title.sizeHint().width())\n', "", 1)
text = text.replace('        # The strip does not always re-activate after a text change, which left\n'
                    '        # this label narrower than its own text and clipped the counter.\n'
                    '        self.condition_title.setMinimumWidth(\n'
                    '            self.condition_title.sizeHint().width())\n', "", 1)
p.write_text(text, encoding="utf-8")
print("remaining setMinimumWidth:", text.count("condition_title.setMinimumWidth"))