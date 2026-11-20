"""Why does the app stop connecting after the counts change?"""
import os, sys, time, traceback
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pathlib
home = pathlib.Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime") / ("counts-" + time.strftime("%H%M%S"))
home.mkdir(parents=True, exist_ok=True)
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(home)

from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import config_path, load_config, save_config
from alicat_console.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(APP_STYLE)

cfg = load_config(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json")
save_config(cfg, config_path())
print("modes:", [(d.unit_id, d.setpoint_mode) for d in cfg.devices])
try:
    win = MainWindow(load_config(config_path()), demo=False)
    win.show()
    for _ in range(20):
        app.processEvents()
        time.sleep(0.05)
    print("worker:", win.worker)
    print("state:", win.state, "connected:", win.connected)
    print("log tail:", win.log_panel.messages()[-3:] if hasattr(win.log_panel, "messages") else "n/a")
except Exception:
    traceback.print_exc()
