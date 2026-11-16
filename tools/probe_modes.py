
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = r"C:\Users\king_\AppData\Local\Temp\alicat-r91"
from PySide6.QtWidgets import QApplication
from alicat_console.app import APP_STYLE
from alicat_console.config import default_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([]); app.setStyle("Fusion"); install_chinese_font(); app.setStyleSheet(APP_STYLE)
win = MainWindow(default_config(), demo=False,
    excel_path=r"E:\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\data\\实验工况表.xlsx".replace("\\\\", "\\"))
win.show()
for _ in range(20): app.processEvents()

def state(tag):
    for _ in range(12): app.processEvents()
    print(f"{tag:22} demo={win.demo:5} read_only={win.read_only:5} "
          f"demo_action={win.action_demo.isChecked():5} "
          f"ro_action={win.action_readonly.isChecked():5}")

state("initial")
win.set_read_only_mode(True); state("read_only on")
win.set_demo_mode(True); state("demo on (ro must clear)")
win.set_read_only_mode(True); state("read_only on (demo clears)")
win.set_demo_mode(False); state("demo off")
win.set_read_only_mode(False); state("all off")
