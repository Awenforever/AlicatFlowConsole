
import json, os, pathlib, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.config import load_config, save_config
home = pathlib.Path(os.environ["R22_OUT"]).parent / "home"
home.mkdir(parents=True, exist_ok=True)
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = str(home)
cfg = load_config(None)
cfg.ui_view_mode = "grid"
save_config(cfg)
print("cfg", cfg.ui_view_mode)
