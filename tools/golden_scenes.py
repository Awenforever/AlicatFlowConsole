"""The scenes the pixel baseline compares, defined once.

```tools/make_golden.py``` writes them and ```tools/acceptance_check.py```
compares against them; keeping the list here is what stops the two from
drifting apart (a scene that only one side knows about proves nothing).
"""
from __future__ import annotations


LOG_ROWS = [
    ("INFO", "已加载 318 条工况，6 个 sheet。", "12:00:01"),
    ("WARN", "CH4: 疑似供气异常，实际仅 68% 设定值。", "12:00:02"),
    ("ERROR", "设备 A：通信超时。", "12:00:03"),
    ("COND", "手动设定 CH4 → 100.0 sccm。", "12:00:04"),
]


def _pump(app, times: int = 4) -> None:
    for _ in range(times):
        app.processEvents()


def scenes(app):
    """Yield (name, QImage) for every scene in the baseline."""
    from PySide6.QtWidgets import QApplication  # noqa: F401  (documented use)

    from alicat_console.config import load_config
    from alicat_console.ui.components import StatusStrip
    from alicat_console.ui.fast_card import FastDeviceCard
    from alicat_console.ui.log_panel import LogPanel

    for state in ("healthy", "degraded", "down", "local"):
        strip = StatusStrip()
        strip.set_daemon_state(state, "")
        strip.resize(1100, 34)
        strip.show()
        _pump(app)
        strip.repaint()
        _pump(app, 2)
        yield "status_" + state, strip.grab().toImage()
        strip.close()
        _pump(app, 2)

    panel = LogPanel()
    panel.resize(760, 320)
    panel.show()
    _pump(app)
    for level, message, stamp in LOG_ROWS:
        panel.append(level, message, stamp)
    _pump(app, 6)
    yield "log_panel", panel.grab().toImage()
    panel.close()
    _pump(app, 2)

    device = [d for d in load_config(None).devices if d.enabled][0]
    for mode, size in (("list", (599, 116)), ("grid", (223, 165))):
        card = FastDeviceCard(device, 0, "COM1", [], mode)
        card.resize(*size)
        card.show()
        card.actual_text = "100.000"
        card.temp_text = "22.3 °C"
        card.pressure_text = "21.5 kPa"
        card.velocity_text = "1.23 m/s"
        card._tone = "warn"
        card._alarms = ("流量偏差 4.1%",)
        card._trend = [(i * 0.2, 100.0 + (i % 5) * 0.4, 100.0) for i in range(24)]
        _pump(app)
        card.repaint()
        _pump(app, 2)
        yield "card_" + mode, card.grab().toImage()
        card.close()
        _pump(app, 2)

    yield from _dialog_scenes(app, load_config)


def _dialog_scenes(app, load_config):
    """The three dialogs an operator actually opens."""
    from pathlib import Path

    from alicat_console.ui.compact_device_dialog import DeviceConfigDialog
    from alicat_console.ui.compact_diagnostics import DiagnosticsDialog
    from alicat_console.ui.compact_settings import SettingsDialog

    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "config.example.json")
    device = [d for d in cfg.devices if d.enabled][0]
    mapping = next((m for m in cfg.excel.mappings
                    if m.device_id == device.id), None)
    from alicat_console.ui.help_dialog import HelpDialog

    # The scan dialog is deliberately absent: it starts scanning 180 ms after
    # showing, so its pixels depend on the hardware it finds.
    cases = [
        ("dialog_settings", lambda: SettingsDialog(cfg, [], None)),
        ("dialog_device", lambda: DeviceConfigDialog(cfg, device, mapping, [])),
        ("dialog_diagnostics", lambda: DiagnosticsDialog(cfg, [], None)),
        ("dialog_help", lambda: HelpDialog(None)),
    ]
    for name, factory in cases:
        dialog = factory()
        dialog.show()
        _pump(app, 6)
        dialog.repaint()
        _pump(app, 2)
        yield name, dialog.grab().toImage()
        dialog.close()
        _pump(app, 2)
