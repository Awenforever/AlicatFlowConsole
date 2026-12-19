"""Capture the P0 visual reference set from the Python/PySide6 application.

Run with the reference checkout's venv while the working directory / script
location is the rust-rewrite worktree:

    <reference-checkout>\\.venv\\Scripts\\python.exe tools\\rust\\capture_ref.py

Everything is rendered offscreen (QT_QPA_PLATFORM=offscreen, Fusion, the app's
own theme.qss and bundled fonts), so no window appears on the operator desktop
and no serial port is opened.  Output: docs/rust-ref/*.png + manifest.json.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

OUT = ROOT / "docs" / "rust-ref"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    from alicat_console.ui.fonts import install_chinese_font

    install_chinese_font()
    app.setStyleSheet((ROOT / "assets" / "theme.qss").read_text(encoding="utf-8"))

    from golden_scenes import scenes

    manifest = []

    def save(name: str, image) -> None:
        path = OUT / (name + ".png")
        ok = image.save(str(path))
        if not ok:
            raise RuntimeError("could not save " + str(path))
        manifest.append({
            "name": name,
            "file": path.name,
            "width": image.width(),
            "height": image.height(),
        })
        print("saved", path.name, image.width(), "x", image.height())

    def pump(count: int = 4) -> None:
        for _ in range(count):
            app.processEvents()

    # 1) The scenes the project already uses as its golden baseline.
    for name, image in scenes(app):
        save(name, image)

    # 2) Main-window states in demo mode (no hardware, deterministic data).
    from alicat_console.config import load_config
    from alicat_console.ui.main_window import MainWindow

    win = MainWindow(load_config(None), demo=True)
    win.setAttribute(Qt.WA_DontShowOnScreen, True)
    win.show()
    # The offscreen platform clamps a top-level window to its 800x800 screen
    # on show; resizing again afterwards restores the real reference geometry.
    win.resize(1400, 860)
    pump(8)
    print("main window size", win.size().toTuple())
    save("main_demo_empty", win.grab().toImage())

    # Give the demo worker a moment to produce snapshots.
    for _ in range(8):
        time.sleep(0.05)
        pump(2)
    save("main_demo_connected", win.grab().toImage())

    book = sorted((ROOT / "data").glob("*.xlsx"))[0]
    win.load_excel(str(book))
    pump(6)
    save("main_demo_excel", win.grab().toImage())
    win.select_index(0)
    pump(4)
    save("main_demo_excel_selected", win.grab().toImage())

    win.view_btn.click()
    pump(6)
    save("main_demo_excel_grid", win.grab().toImage())
    win.view_btn.click()
    pump(6)

    win.action_readonly.trigger()
    pump(4)
    save("main_demo_readonly", win.grab().toImage())
    win.action_readonly.trigger()
    pump(4)

    win._force_close = True
    win.close()
    pump(4)

    (OUT / "manifest.json").write_text(
        json.dumps({"platform": "offscreen", "style": "Fusion",
                    "window_size": [1400, 860],
                    "source": "Python/PySide6 reference @ 3138d28",
                    "scenes": manifest},
                   ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    print("total", len(manifest), "scenes ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
