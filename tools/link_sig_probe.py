"""Saving a device page must not touch a live link when only display fields changed."""
import os, sys, time
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = "E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console"
home = os.path.join(ROOT, "runtime", "linksig-" + time.strftime("%H%M%S"))
os.makedirs(home, exist_ok=True)
os.environ["ALICAT_FLOW_CONSOLE_HOME"] = home

import copy
from alicat_console.config import load_config
from alicat_console.ui.main_window import MainWindow

cfg = load_config(os.path.join(ROOT, "config.rig.json"))
before = copy.deepcopy(cfg)
cfg.devices[0].pipe_diameter_mm = 6.5
print("pipe only ->", MainWindow._link_config_changed(before, cfg))
cfg.devices[0].label = "改个名字"
print("label only ->", MainWindow._link_config_changed(before, cfg))
cfg.devices[0].unit_id = "Z"
print("unit id   ->", MainWindow._link_config_changed(before, cfg))
