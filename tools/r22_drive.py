
"""Round-22 real-window driver: exercise the four operations on a timeline."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import QApplication

from alicat_console.app import APP_STYLE, _setup_logging
from alicat_console.config import app_data_dir, load_config
from alicat_console.ui.fonts import install_chinese_font
from alicat_console.ui.main_window import MainWindow
from alicat_console.ui.theme import install_popup_rounding

OUT = Path(os.environ["R22_OUT"])
OUT.mkdir(parents=True, exist_ok=True)
LOG = OUT / "timeline.log"


def log(msg: str) -> None:
    stamp = time.strftime("%H:%M:%S")
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"{stamp} {msg}\n")


def main() -> int:
    _setup_logging()
    from r22_popup_probe import PopupProbe

    probe = PopupProbe(OUT / "windows.jsonl", os.getpid())
    probe.start()
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    install_chinese_font()
    app.setStyleSheet(APP_STYLE)
    install_popup_rounding(app)

    cfg = load_config(os.environ.get("R22_CONFIG") or None)
    excel = os.environ.get("R22_EXCEL") or cfg.excel.path
    window = MainWindow(cfg, demo=True, excel_path=excel, read_only=False)
    window.resize(1680, 1010)
    window.show()
    log("window-shown")

    shots = OUT / "shots"
    shots.mkdir(exist_ok=True)

    def snap(tag: str) -> None:
        try:
            window.grab().save(str(shots / f"{tag}.png"))
            log(f"snap {tag}")
        except Exception as exc:                     # pragma: no cover
            log(f"snap-failed {tag} {exc}")

    def step_grid() -> None:
        try:
            if getattr(window.view_btn, "mode", "list") != "grid":
                window._on_view_toggle()
                log("view-toggle grid")
        except Exception as exc:
            log(f"view-toggle-failed {exc}")
        snap("00-grid")

    def step_particles() -> None:
        # Consecutive frames of the same gauge: a still cannot show motion,
        # but three frames 120 ms apart do show the burst pattern.
        for i in range(3):
            snap(f"06-particles-{i}")

    def step_select() -> None:
        if window.conditions:
            window.select_index(2)
            log("select-row-2")
            snap("01-selected")

    def step_source() -> None:
        device = window._devices[0] if window._devices else None
        if device is None:
            return
        window._on_source_drag_started(device.id)
        log(f"source-drag-start {device.id}")
        header = window.table.horizontalHeader()
        rect = header.rect()
        target = header.mapToGlobal(QPoint(max(4, rect.width() // 3),
                                          max(4, rect.height() // 2)))
        log(f"source-target {target.x()},{target.y()}")
        QTimer.singleShot(260, lambda: finish_source(device.id, target))
        snap("02-pick-active")

    def finish_source(device_id: str, target: QPoint) -> None:
        window._on_source_drag_finished(device_id, target)
        log(f"source-drag-release {device_id}")

    def step_double_apply() -> None:
        rows = getattr(window, "_row_conditions", [])
        if not rows or window.read_only:
            log("apply-skipped")
            return
        window._on_cell_double_clicked(1, 0)
        log("double-click-apply row1")
        snap("03-double-apply")

    def step_apply() -> None:
        window.apply_current()
        log("apply-current")
        snap("04-applied")

    def step_alarm_probe() -> None:
        alarms = {d: getattr(s, "alarms", ()) for d, s in window._device_states.items()}
        live = {d: a for d, a in alarms.items() if a}
        log(f"alarm-probe {json.dumps({k: list(v) for k, v in live.items()}, ensure_ascii=False)}")

    def step_records() -> None:
        snap("05-late")
        log(f"log-lines {len(getattr(window.log_panel, 'entries', []))}")
        try:
            lines = window.log_view.toPlainText().splitlines()
            (OUT / "run-log.txt").write_text("\n".join(lines), encoding="utf-8")
        except Exception as exc:
            log(f"log-dump-failed {exc}")

    def finish() -> None:
        probe.stop()
        log(f"probe-events {len(probe._events)}")
        log("finish")
        window.stop_worker()
        window.session.close()
        app.quit()

    QTimer.singleShot(900, step_grid)
    QTimer.singleShot(1500, step_select)
    QTimer.singleShot(5000, step_particles)
    QTimer.singleShot(3000, step_source)
    QTimer.singleShot(6500, step_double_apply)
    QTimer.singleShot(11000, step_apply)
    QTimer.singleShot(16000, step_alarm_probe)
    QTimer.singleShot(20000, step_alarm_probe)
    QTimer.singleShot(24000, step_records)
    QTimer.singleShot(27000, finish)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
