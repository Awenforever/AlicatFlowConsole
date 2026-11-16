
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        sheet_columns = getattr(self, "_sheet_visible_columns", None)
        if sheet_columns is not None:
            visible = {
                str(letter).upper()
                for letters in sheet_columns.values() for letter in letters
            }
            source = [item for item in all_source if item[0].upper() in visible]
            known = {letter for letter, _header in source}
            for letter in sorted(visible - known):
                source.append((letter, f"列 {letter}"))"""
new = """        sheet_columns = getattr(self, "_sheet_visible_columns", None)
        if sheet_columns is not None:
            visible = {
                str(letter).upper()
                for letters in sheet_columns.values() for letter in letters
            }
            # display_columns keys a multi-sheet workbook as "sheet!H"; compare
            # the LETTER part, otherwise every header fell through to the
            # generic "列 H" name (the workbook headers looked deleted).
            def _letter_of(key: str) -> str:
                return str(key).split("!")[-1].upper()

            picked: dict[str, tuple[str, str]] = {}
            for key, header in all_source:
                letter = _letter_of(key)
                if letter not in visible:
                    continue
                current = picked.get(letter)
                label = (header or "").strip()
                if current is None or (not current[1].strip() and label):
                    picked[letter] = (letter, label)
            order = {}
            for index, letter in enumerate(sorted(picked)):
                order[letter] = index
            source = [picked[letter] for letter in
                      sorted(picked, key=lambda item: column_index_from_string(item))]
            known = set(picked)
            for letter in sorted(visible - known,
                                 key=column_index_from_string):
                source.append((letter, f"列 {letter}"))"""
assert old in text, "sheet filter anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("multi-sheet header filter fixed")
