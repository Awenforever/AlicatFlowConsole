import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel
from alicat_console.config import load_config
from alicat_console.models import DeviceSnapshot
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.main_window import CardBoard, DeviceCard

root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")

holder = QWidget()
box = QVBoxLayout(holder)
box.setContentsMargins(10, 10, 10, 10)
box.setSpacing(12)

def build(panel_width):
    tag = QLabel(f'网格视图 · 面板宽 {panel_width}px · 每行应为 2 个')
    tag.setStyleSheet('font-size:11px; color:#667085;')
    box.addWidget(tag)
    board = CardBoard('grid')
    board.setFixedWidth(panel_width)
    for index, device in enumerate(cfg.devices):
        device.pipe_diameter_mm = 3.18
        card = DeviceCard(device, index, view_mode='grid')
        card.set_pressure_unit('PSIA')
        share = {"ch4_fuel": 400.0, "he_diluent": 1.6, "air_coflow": 200.0}
        target = share.get(device.id, 100.0)
        snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id,
                              online=True, setpoint=target,
                              mass_flow=target * 0.997,
                              volumetric_flow=target * 0.944,
                              pressure=14.81, temperature=18.2, gas=device.gas)
        board.add_card(card)
        card.update_snapshot(snap, 400.0)
    board._apply_order()
    box.addWidget(board)
    return board

boards = [build(700), build(1000)]
holder.show()
app.processEvents()
for board in boards:
    print(f'board {board.width()}px -> columns {board._columns()}')
out = Path("docs/screens/grid-two-per-row.png")
print('saved=', holder.grab().save(str(out)))