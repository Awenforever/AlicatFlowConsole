from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        self.condition_title.setText(
            f"当前工况 #{self.current_index + 1}/{len(self.conditions)}"
        )"""
new = """        self.condition_title.setText(
            f"当前工况 #{self.current_index + 1}/{len(self.conditions)}"
        )
        # The strip does not always re-activate after a text change, which left
        # this label narrower than its own text and clipped the counter.
        self.condition_title.setMinimumWidth(
            self.condition_title.sizeHint().width())"""
assert old in text, "anchor not found"
text = text.replace(old, new, 1)
old2 = '            self.condition_title.setText("尚未加载工况")'
new2 = ('            self.condition_title.setText("尚未加载工况")\n''        '

        '            self.condition_title.setMinimumWidth(\n'

        '                self.condition_title.sizeHint().width())')
assert old2 in text, "anchor2 not found"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("condition title width pinned")