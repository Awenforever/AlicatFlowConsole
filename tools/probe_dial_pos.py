
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r164"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import DeviceConfig
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import DeviceCard
app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
device = DeviceConfig(id="d1", label="CH4", gas="CH4", unit="SCCM", full_scale=500.0,
                      decimals=3, unit_id="A", port_id="COM9", role="fuel")
card = DeviceCard(device, 0, view_mode="grid")
card.resize(340, 260); card.set_grid_height(260); card.show()
for _ in range(6): app.processEvents()
g = card.gauge
top_in_card = g.mapTo(card, g.rect().topLeft()).y()
print(f"card h={card.height()} gauge_top_in_card={top_in_card} gauge_h={g.height()} "
      f"centre={top_in_card + g.height() // 2} "
      f"scale_frame_bottom={card._scale_frame.mapTo(card, card._scale_frame.rect().bottomLeft()).y()} "
      f"meta_y={card.temp_label.mapTo(card, card.temp_label.rect().topLeft()).y()}")
born = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22"
card.grab().save(born + r"\grid-dial-up3.png")
