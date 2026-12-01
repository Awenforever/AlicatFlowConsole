import json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT)); os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from alicat_console.config import load_config
app=QApplication.instance() or QApplication([])
mod=sys.argv[1] if len(sys.argv)>1 else "alicat_console.ui.compact_device_dialog"
cls=getattr(__import__(mod,fromlist=["DeviceConfigDialog"]),"DeviceConfigDialog")
cfg=load_config(ROOT/"config.rig.json"); dev=cfg.devices[0]
mapping=next((m for m in cfg.excel.mappings if m.device_id==dev.id),None)
dlg=cls(cfg,dev,mapping,[]); dlg.show(); app.processEvents()
print(json.dumps({"module":mod,"size":[dlg.width(),dlg.height()],"title":dlg.windowTitle(),
 "attrs":{a:hasattr(dlg,a) for a in ("device","mapping","result_device","result_mapping","save_btn","apply_btn")}} ,ensure_ascii=False))
dlg.close(); app.processEvents()
