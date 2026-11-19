"""Render the grid board at several panel widths, from a given source tree."""
import os
import sys
from pathlib import Path

tree = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
sys.path.insert(0, str(tree))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-board")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import CardBoard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)

cfg_path = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json"
cfg = load_config(cfg_path)
out_dir.mkdir(parents=True, exist_ok=True)

for width in (440, 700, 1100, 1600):
    board = CardBoard(mode="grid")
    board.resize(width, 700)
    for index, device in enumerate(cfg.devices):
        from alicat_console.ui.main_window import DeviceCard

        card = DeviceCard(device, index, view_mode="grid")
        board.add_card(card)
        snap = DeviceSnapshot(
            device_id=device.id, unit_id=device.unit_id, online=True,
            setpoint=0.0, mass_flow=0.0, volumetric_flow=0.0,
            pressure=0.0, temperature=24.0, gas=device.gas, gauge_zero=0.0)
        card.update_snapshot(snap, 0.0)
    board.show()
    for _ in range(8):
        app.processEvents()
    board._apply_order()
    for _ in range(8):
        app.processEvents()
    print(f"width {width}: cols={board._columns()} card={card.width()}x{card.height()}"
          f" scale={getattr(card, '_ui_scale', 1.0)}")
    board.grab().save(str(out_dir / f"board-{width}.png"))
    board.close()
