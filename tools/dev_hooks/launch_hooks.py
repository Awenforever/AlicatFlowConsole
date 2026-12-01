"""Development-only launch hooks (capture, tracing, scripted scanning).

These were inline in alicat_console/app.py: ~150 lines of environment-gated
tooling in the production entry point.  They are moved here verbatim and the
entry point calls install_launch_hooks() when they are actually enabled.

Everything here is development/QA only: screen recording, window tracing, the
frame hider, scripted scan clicks, snapshot dumps and UI-frame captures.
"""
from __future__ import annotations

import os
import time


def _hooks_enabled() -> bool:
    """True when any hook's own switch is set.

    The cheap path (nothing set) must not import Qt helpers or dev modules, so
    a normal launch pays a single dictionary scan.
    """
    keys = ("ALICAT_PRESTART_CAPTURE", "ALICAT_TRACE_WINDOWS",
            "ALICAT_FLASH_DIR", "ALICAT_UI_FRAMES", "ALICAT_AUTO_SCAN",
            "ALICAT_SNAPSHOT")
    return any(os.environ.get(k) for k in keys)


def install_launch_hooks(app, window, args) -> None:
    """Run the development hooks that are switched on for this launch."""
    if not _hooks_enabled() and not any(
            getattr(args, name, False) for name in
            ("snapshot", "click_scan", "auto_scan", "show_scan")):
        return
    if os.environ.get("ALICAT_PRESTART_CAPTURE") == "1":
        try:
            from alicat_console.config import app_data_dir as _ad
            from tools.dev_hooks.scan_capture import start_scan_capture as _sc

            _sc(str(_ad() / "logs" / "prestart-frames"), 20.0)
        except Exception:
            pass
    if getattr(args, "click_scan", False):
        from PySide6.QtCore import QTimer as _ClickTimer, Qt as _Qt

        def _click_scan() -> None:
            from PySide6.QtTest import QTest

            button = window.toolbar.widgetForAction(window.action_scan)
            if button is not None:
                QTest.mouseClick(button, _Qt.LeftButton)
            window.action_scan.trigger()

        _ClickTimer.singleShot(2000, _click_scan)
    if getattr(args, "auto_scan", False):
        from PySide6.QtCore import QTimer as _ScanTimer

        def _auto_scan_cli() -> None:
            marker = os.environ.get("ALICAT_AUTO_SCAN_MARK")
            if marker:
                with open(marker, "a", encoding="utf-8") as fh:
                    fh.write("fired " + str(time.time()) + chr(10))
            window.scan_devices()
            if marker:
                with open(marker, "a", encoding="utf-8") as fh:
                    fh.write("returned " + str(time.time()) + chr(10))

        _ScanTimer.singleShot(8000, _auto_scan_cli)
    if getattr(args, "show_scan", False):
        from PySide6.QtCore import QTimer as _ShowTimer

        def _show_scan() -> None:
            from .ui.dialogs import DeviceScanDialog

            dialog = DeviceScanDialog(window.cfg, demo=window.demo,
                                      parent=None)
            window._dev_scan_dialog = dialog
            dialog.exec()

        _ShowTimer.singleShot(2000, _show_scan)
    _trace_dir = os.environ.get("ALICAT_TRACE_WINDOWS")
    if not _trace_dir:
        try:
            from .config import app_data_dir

            _trace_dir = str(app_data_dir() / "logs" / "window-trace")
        except Exception:
            _trace_dir = ""
    if _trace_dir:
        try:
            from tools.dev_hooks.window_trace import start_window_trace

            window._window_trace = start_window_trace(_trace_dir)
        except Exception:
            pass
    try:
        import os as _hos
        if _hos.environ.get("ALICAT_DISABLE_PREFRAME_HIDER") != "1":
            from tools.dev_hooks.frame_hider import start_frame_hider

            start_frame_hider(3600.0, "")
    except Exception:
        pass
    _snapshot_path = args.snapshot or os.environ.get("ALICAT_SNAPSHOT")
    if _snapshot_path:
        from PySide6.QtCore import QTimer as _SnapTimer

        def _snap() -> None:
            try:
                ok = window.grab().save(_snapshot_path)
                with open(_snapshot_path + ".ok", "w", encoding="utf-8") as fh:
                    fh.write(str(ok))
            except Exception as exc:  # noqa: BLE001
                with open(_snapshot_path + ".err", "w", encoding="utf-8") as fh:
                    fh.write(repr(exc))
            finally:
                app.quit()

        _SnapTimer.singleShot(3000, _snap)
    window._instance_lock = lock
    _flash_dir = os.environ.get("ALICAT_FLASH_DIR")
    if _flash_dir:
        from tools.dev_hooks.capture import flash_probe

        flash_probe(window, _flash_dir)
    _frames_dir = os.environ.get("ALICAT_UI_FRAMES")
    if _frames_dir:
        from tools.dev_hooks.capture import ui_scale_frames

        ui_scale_frames(window, _frames_dir)
    _install_heartbeat(app)
    # Automated screen-recording hook: the app itself opens the scan dialog so
    # external click automation cannot miss the button.  Used only by the
    # development capture script; it changes nothing in normal runs.
    if os.environ.get("ALICAT_AUTO_SCAN"):
        from PySide6.QtCore import QTimer as _QT
        from PySide6.QtWidgets import QApplication as _QA

        def _auto_scan() -> None:
            try:
                cap_dir = os.environ.get("ALICAT_AUTO_CAPTURE_DIR") or ""
                if cap_dir:
                    os.makedirs(cap_dir, exist_ok=True)
                    with open(os.path.join(cap_dir, "hook.txt"), "w",
                              encoding="utf-8") as fh:
                        fh.write("auto_scan fired\n")
            except Exception:
                pass
            # The development recorder must see the app: put it on top of any
            # other window first, then open the dialog the same way a click does.
            from PySide6.QtCore import Qt as _Qt
            capture_dir = os.environ.get("ALICAT_AUTO_CAPTURE_DIR") or ""
            watcher = None
            if capture_dir:
                try:
                    from alicat_console.dev_watch import WindowWatcher
                    watcher = WindowWatcher(capture_dir)
                    watcher.start()
                except Exception as exc:  # noqa: BLE001 - diagnostic only
                    import traceback
                    with open(os.path.join(capture_dir, "watcher-error.txt"),
                              "w", encoding="utf-8") as fh:
                        fh.write(repr(exc) + chr(10))
                        fh.write(traceback.format_exc())
            window.setWindowFlag(_Qt.WindowStaysOnTopHint, True)
            window.show()
            window.raise_()
            window.activateWindow()
            window._dev_watcher = watcher
            _QT.singleShot(0, lambda: [
                w.reject() for w in _QA.topLevelWidgets()
                if w.__class__.__name__ == "DeviceScanDialog"])
            window.scan_devices()

        _QT.singleShot(int(os.environ.get("ALICAT_AUTO_SCAN", "2")) * 1000,
                       _auto_scan)
        _QT.singleShot(int(os.environ.get("ALICAT_AUTO_SCAN", "2")) * 1000 + 5000, lambda: [
            w.reject() for w in _QA.topLevelWidgets()
            if w.__class__.__name__ == "DeviceScanDialog"])
        def _finish():
            watcher = getattr(window, "_dev_watcher", None)
            if watcher is not None:
                watcher.stop()
            app.quit()
        _QT.singleShot(int(os.environ.get("ALICAT_AUTO_SCAN", "2")) * 1000 + 5600,
                       _finish)
