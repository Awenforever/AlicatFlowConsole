"""Render the reference images acceptance compares against.

Run once per intentional visual change; the PNGs live in tests/golden/.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
# The reference must use the same font the app installs, or every Chinese
# glyph renders as a tofu box and the baseline stops proving anything about
# text.
from alicat_console.ui.fonts import install_chinese_font  # noqa: E402

install_chinese_font()
app.setStyleSheet((ROOT / "assets/theme.qss").read_text(encoding="utf-8"))

GOLDEN = ROOT / "tests" / "golden"
GOLDEN.mkdir(parents=True, exist_ok=True)


def main() -> int:
    from golden_scenes import scenes

    count = 0
    for name, image in scenes(app):
        path = GOLDEN / (name + ".png")
        image.save(str(path))
        print(path.name, path.stat().st_size, "bytes")
        count += 1
    print("%d scenes" % count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
