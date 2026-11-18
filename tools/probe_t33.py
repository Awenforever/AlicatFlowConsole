import os, sys
from pathlib import Path
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from alicat_console.ui.main_window import _flow_visual
cases = [
    ('SLPM 2.0 满量程, 设定 0.050, 实际 0.050', 0.050, 0.050, 2.0, 2.0),
    ('SLPM 2.0 满量程, 设定 0.050, 实际 0.055', 0.055, 0.050, 2.0, 2.0),
    ('SLPM 2.0 满量程, 设定 0.000, 实际 0.008', 0.008, 0.000, 2.0, 2.0),
    ('SLPM 2.0 满量程, 设定 0.000, 实际 0.002', 0.002, 0.000, 2.0, 2.0),
    ('SCCM 500 满量程, 设定 400, 实际 402', 402.0, 400.0, 500.0, 2.0),
    ('SCCM 500 满量程, 设定 400, 实际 420', 420.0, 400.0, 500.0, 2.0),
]
for label, actual, setpoint, fs, tol in cases:
    colour, af, sf, text, perfect, alarm = _flow_visual(actual, setpoint, fs, tol, '#2F6FED')
    band = max(abs(setpoint) * tol / 100.0, fs * 0.005)
    print(f'{label:<44} -> {text:<6} band={band:.4f} err={abs(actual-setpoint):.4f}')