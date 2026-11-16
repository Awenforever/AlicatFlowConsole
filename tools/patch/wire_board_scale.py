from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = "        for card in self.cards.values():\n            if card.height() != height:\n                card.set_grid_height(height)"
new = ("        # One scale for the whole board, derived from the cell width, so the\n"
       "        # dial, numerals, icons and spacing grow together.\n"
       "        scale = max(0.86, min(1.45, cell / 300.0))\n"
       "        for card in self.cards.values():\n"
       "            if card.height() != height:\n"
       "                card.set_grid_height(height)\n"
       "            if hasattr(card, \"set_ui_scale\"):\n"
       "                card.set_ui_scale(scale)")
assert old in text, "sync anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("board scale wired")