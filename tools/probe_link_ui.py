import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.app import APP_STYLE
from alicat_console.ui.fonts import install_chinese_font
app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
install_chinese_font()
app.setStyleSheet(APP_STYLE)
from alicat_console.ui.diagnostics_dialog import DiagnosticsDialog, format_link_report
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
cfg = load_config(root / "config.rig.json")
dlg = DiagnosticsDialog(cfg, lambda: [], None)
dlg.show()
app.processEvents()
print('link button:', dlg.link_btn.text(), 'enabled=', dlg.link_btn.isEnabled())
payload = {
  'ok': False,
  'ports': [
    {'port_id': 'bus_ch4', 'resolved': 'COM12',
     'adapter': 'USB Serial Port (COM12) · VID_0403&PID_6001 · ABBCDSQPA',
     'error': '', 'verdict': '串口可用但设备无任何回应',
     'listen_bytes': 0, 'listen_hex': '',
     'polls': [{'unit': 'B', 'bytes': 0, 'hex': '', 'ms': None, 'error': ''}]},
  ],
}
print('--- report ---')
print(format_link_report(payload))