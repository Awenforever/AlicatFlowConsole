"""Why is the grid identity empty in the frozen baseline tree?"""
import os
import sys
from pathlib import Path

tree = Path(sys.argv[1])
sys.path.insert(0, str(tree))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ALICAT_FLOW_CONSOLE_HOME",
                      r"C:\Users\king_\AppData\Local\Temp\alicat-ident")

from PySide6.QtWidgets import QApplication

from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()

CFG = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
device = CFG.devices[0]
card = DeviceCard(device, 0, view_mode="grid")
print("unit_id:", repr(device.unit_id))
print("_identity_grid:", repr(getattr(card, "_identity_grid", None)))
print("_identity_text:", repr(getattr(card, "_identity_text", None)))
print("identity text:", repr(card.identity.text()))
print("sizeHint:", card.identity.sizeHint(), "policy:", card.identity.sizePolicy().horizontalPolicy())
print("is_grid:", card.is_grid)
