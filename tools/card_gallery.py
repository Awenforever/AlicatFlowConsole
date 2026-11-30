"""Render current DeviceCard list/grid tiles as rewrite goldens."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from PySide6.QtWidgets import QApplication
    from alicat_console.config import load_config
    from alicat_console.ui.main_window import MainWindow

    out = ROOT / "artifacts" / "cards"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    window = MainWindow(load_config(None), demo=True)
    window.show()
    app.processEvents()
    record = {}
    for mode in ("list", "grid"):
        if window.cfg.ui_view_mode != mode:
            window._set_view_mode(mode, adjust_width=True)
            app.processEvents()
        record[mode] = []
        for device_id, card in window.card_board.cards.items():
            path = out / f"{mode}-{device_id}.png"
            card.grab().save(str(path))
            record[mode].append({
                "device": device_id,
                "width": card.width(),
                "height": card.height(),
                "image": str(path.relative_to(ROOT)),
            })
    (out / "manifest.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    window.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
