
"""Exercise the new dialog: switching devices, validation, and save."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-dlg3"
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.dialogs import DeviceConfigDialog

app = QApplication([])
cfg = load_config(None)
dev = cfg.devices[0]
mapping = next((m for m in cfg.excel.mappings if m.device_id == dev.id), None)
dlg = DeviceConfigDialog(cfg, dev, mapping, [("E", "CH4 (mol%)"), ("H", "CH4 MFC (sccm)")], None)
dlg.show(); app.processEvents()

# 1. switching device reloads the fields
dlg._select_device(cfg.devices[1].id)
print("switched label:", dlg.label_edit.text(), "| unit id:", dlg.unit_id_edit.text(),
      "| role:", dlg.role_combo.currentData())
print("chips checked:", [b.isChecked() for b in dlg.device_buttons])

# 2. invalid input is reported inline, not via a modal
dlg.label_edit.setText("")
dlg.accept()
print("empty label ->", repr(dlg.feedback.text()), "| dialog open:", dlg.isVisible())

# 3. max setpoint above full scale is refused
dlg.label_edit.setText("测试设备")
dlg.full_scale.setValue(100.0)
dlg.max_setpoint.setValue(200.0)
dlg.accept()
print("max>fs ->", repr(dlg.feedback.text()))

# 4. a valid save returns both objects
dlg.max_setpoint.setValue(90.0)
dlg.unit_combo.setCurrentText("SLPM")
dlg.source_combo.setCurrentIndex(0)          # 未关联
dlg.accept()
print("accepted:", bool(dlg.result_device), bool(dlg.result_mapping))
print("result unit:", dlg.result_device.unit, "| column:", repr(dlg.result_mapping.column),
      "| associated:", dlg.result_mapping.associated)
print("dialog visible after accept:", dlg.isVisible())
