"""Offscreen smoke for SettingsDialog: structure and key values."""
import json, os, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT)); os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication, QTabWidget
from alicat_console.config import load_config

app=QApplication.instance() or QApplication([])
mod=sys.argv[1] if len(sys.argv)>1 else "alicat_console.ui.compact_settings"
cls=getattr(__import__(mod,fromlist=["SettingsDialog"]),"SettingsDialog")
cfg=load_config(ROOT/"config.rig.json")
dlg=cls(cfg, [], None)
dlg.show(); app.processEvents()
tabs=dlg.findChildren(QTabWidget)
out={"module":mod,"class":cls.__name__,"tabs":[ [t.tabText(i) for i in range(t.count())] for t in tabs ],
     "size":[dlg.width(),dlg.height()],"has_ports":hasattr(dlg,"port_table"),
     "has_scale":hasattr(dlg,"scale_mode"),"has_safety":hasattr(dlg,"poll_ms")}
print(json.dumps(out,ensure_ascii=False))
dlg.close(); app.processEvents()
