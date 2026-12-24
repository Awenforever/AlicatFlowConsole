"""Offscreen probe of the Python reference (alicat_console @ 3138d28) main-window layout/panel rules.

Run from an environment with PySide6 (invictus venv: PySide6 6.9.3, Python 3.12):
  set PYTHONDONTWRITEBYTECODE=1
  set QT_QPA_PLATFORM=offscreen
  set ALICAT_FLOW_CONSOLE_HOME=<scratch>\home   (directory containing config.json)
  python python_offscreen_layout_probe.py <path to alicat-flow-console checkout>

config.json = config.example.json with ui_window_geometry="", ui_splitter_state="", ui_view_mode="list",
ui_view_mode_manual=false, ui_scan_confirmed=false, io_daemon=false, devices=[] — so the window neither restores a
saved layout nor touches hardware (no auto-connect, no daemon RPC). Every file the window writes on exit (config.json,
logs/<session>/…, taskbar-icon.log) lands under ALICAT_FLOW_CONSOLE_HOME; the reference checkout stays read-only.

The window is built like app.main does (Fusion style; the Chinese font install step is skipped on the offscreen
platform because PySide6 ships no system fonts there — text metrics/size hints therefore differ slightly from a real
desktop run). It is shown on Qt's default 800x800 offscreen screen, resized to 1400x860, sampled over 1.5 s, then
_on_view_toggle() is called twice and the window is resized to 1000x700 / 1120x700 / 1600x900.
Measurements from 2026-12-25 are recorded in docs/rust-verify/P5-REPORT.md (P5c 第一百五十九段).
"""
import os, sys, time

if len(sys.argv) < 2:
    sys.exit(__doc__)
repo = os.path.abspath(sys.argv[1])
sys.path.insert(0, repo)
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv[:1]); app.setStyle('Fusion')
from alicat_console.config import load_config, app_data_dir
from alicat_console.ui.main_window import MainWindow
print('app_data_dir', app_data_dir())

def snap(win, tag):
    sizes = win.main_split.sizes()
    print(f'[{tag}] win={win.width()}x{win.height()} split_w={win.main_split.width()} sizes={sizes} '
          f'panel_w={win._panel_width()} view={win.cfg.ui_view_mode} manual={win.cfg.ui_view_mode_manual} '
          f'auto_list={getattr(win, "_auto_list_for_height", None)} dragged={getattr(win, "_splitter_dragged", None)} '
          f'balanced_w={getattr(win, "_split_balanced_width", None)}', flush=True)

def pump(seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        app.processEvents(); time.sleep(0.01)

win = MainWindow(load_config(), demo=False, read_only=True, excel_path=None)
snap(win, 'constructed')
win.show(); app.processEvents(); snap(win, 'shown')
win.resize(1400, 860); app.processEvents(); snap(win, 'resized 1400x860')
for ms in (140, 420, 950, 1500):
    pump(ms / 1000.0 - (pump_elapsed if 'pump_elapsed' in globals() else 0.0))
    pump_elapsed = ms / 1000.0
    snap(win, f'~{ms}ms')
pump_elapsed = 0.0
print('--- _on_view_toggle #1 (grid -> list, manual=True, adjust_width=True)', flush=True)
win._on_view_toggle(); app.processEvents(); snap(win, 'toggle1 now'); pump(0.25); snap(win, 'toggle1 +250ms')
print('--- _on_view_toggle #2 (list -> grid)', flush=True)
win._on_view_toggle(); app.processEvents(); snap(win, 'toggle2 now'); pump(0.25); snap(win, 'toggle2 +250ms')
print('--- resizes with manual grid (width rule disabled)', flush=True)
for (w, h) in ((1000, 700), (1120, 700), (1600, 900)):
    win.resize(w, h); pump(0.3); snap(win, f'resized {w}x{h}')
win._force_close = True
try: win.close()
except Exception as e: print('close err', e)
app.processEvents()
print('closed cfg:', win.cfg.ui_view_mode, win.cfg.ui_view_mode_manual, 'geom_len', len(getattr(win.cfg, 'ui_window_geometry', '') or ''), 'split_len', len(getattr(win.cfg, 'ui_splitter_state', '') or ''), flush=True)
