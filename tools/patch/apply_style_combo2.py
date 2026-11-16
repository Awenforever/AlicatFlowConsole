from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "theme.py"
text = p.read_text(encoding="utf-8")
start = text.index("def style_combo_popup(combo) -> None:")
end = text.index("def install_popup_rounding(app) -> None:")
block = (root / "tools" / "patch" / "style_combo_popup2.py").read_text(encoding="utf-8")
text = text[:start] + block + text[end:]
# round_popup must keep the translucency the caller asked for
text = text.replace("    widget.setAttribute(Qt.WA_TranslucentBackground, False)",
                    "    widget.setAttribute(Qt.WA_TranslucentBackground, True)", 1)
p.write_text(text, encoding="utf-8")
print("style_combo_popup rewritten")