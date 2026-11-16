from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """            self.view_btn.set_mode(mode)
            # Page flip: the destination board already exists (built at load
            # time or while idle), so nothing is destroyed or re-created.
            self.card_board = self._boards[mode]"""
new = """            self.view_btn.set_mode(mode)
            # Build the destination BEFORE it becomes visible: flipping first
            # and building after showed an empty panel for as long as the
            # rebuild took (that is the "cards disappear while dragging").
            if mode in self._dirty_boards:
                self._build_board(mode)
            self.card_board = self._boards[mode]"""
assert old in text, "view mode anchor"
text = text.replace(old, new, 1)
old2 = """            if mode in self._dirty_boards:
                self._build_board(mode)
            # A page flip inside a scroll area can leave the new page with a"""
new2 = """            # A page flip inside a scroll area can leave the new page with a"""
assert old2 in text, "dirty block anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("view flip builds first")