import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('ALICAT_SIM_ANOMALY', '0')
os.environ['ALICAT_FLOW_CONSOLE_HOME'] = os.path.join(ROOT, 'runtime-p2')
sys.path.insert(0, ROOT)
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow

app = QApplication([])
install_chinese_font()
win = MainWindow(load_config(), demo=True, excel_path=os.path.join(ROOT, 'data', '实验工况表.xlsx'))
win.show()

def go():
    if not win.connected or not win.cards:
        QTimer.singleShot(250, go); return
    win.cfg.ui_view_mode_manual = True
    win._set_view_mode('grid', adjust_width=False)
    app.processEvents()
    QTimer.singleShot(700, measure)

def measure():
    win._set_view_mode('grid', adjust_width=False)
    app.processEvents()
    for dev_id, card in list(win.cards.items())[:2]:
        rng = getattr(card, 'grid_range', None)
        mini = getattr(card, 'mini', None)
        g = card.gauge
        if rng is None or mini is None:
            print(dev_id, 'no-grid-widgets'); continue
        rg, mg = rng.geometry(), mini.geometry()
        print(dev_id, 'RANGE', rg.getRect(), 'MINI', mg.getRect(),
              'GAP', rg.y() - (mg.y() + mg.height()))
    sys.stdout.flush(); os._exit(0)

QTimer.singleShot(1500, go)
app.exec()
