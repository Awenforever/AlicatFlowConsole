import json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication,QTabWidget
from alicat_console.config import load_config
app=QApplication.instance() or QApplication([])
mod=sys.argv[1] if len(sys.argv)>1 else "alicat_console.ui.compact_diagnostics"
cls=getattr(__import__(mod,fromlist=["DiagnosticsDialog"]),"DiagnosticsDialog")
cfg=load_config(ROOT/"config.rig.json")
dlg=cls(cfg,lambda: [],None,None,read_only=True)
dlg.show(); app.processEvents(); dlg.refresh(); app.processEvents()
out={"module":mod,"class":cls.__name__,"size":[dlg.width(),dlg.height()],
     "tabs":[[t.tabText(i) for i in range(t.count())] for t in dlg.findChildren(QTabWidget)],
     "attrs":{a:hasattr(dlg,a) for a in ("summary","link_panel","link_btn","tare_btn","repair_btn","timer")}}
print(json.dumps(out,ensure_ascii=False))
dlg.grab().save(str(ROOT/"runtime"/"diagnostics-smoke.png"))
dlg.close(); app.processEvents()
