"""Render the reference images acceptance compares against.

Run once per intentional visual change; the PNGs live in tests/golden/.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
app.setStyle("Fusion")
app.setStyleSheet((ROOT / "assets/theme.qss").read_text(encoding="utf-8"))

GOLDEN = ROOT / "tests" / "golden"
GOLDEN.mkdir(parents=True, exist_ok=True)

LOG_ROWS = [
    ("INFO", "已加载 318 条工况，6 个 sheet。", "12:00:01"),
    ("WARN", "CH4: 疑似供气异常，实际仅 68% 设定值。", "12:00:02"),
    ("ERROR", "设备 A：通信超时。", "12:00:03"),
    ("COND", "手动设定 CH4 → 100.0 sccm。", "12:00:04"),
]


def pump(times=4):
    for _ in range(times):
        app.processEvents()


def render_status_strip():
    from alicat_console.ui.components import StatusStrip

    for state in ("healthy", "degraded", "down", "local"):
        strip = StatusStrip()
        strip.set_daemon_state(state, "")
        strip.resize(1100, 34)
        strip.show()
        pump()
        strip.grab().save(str(GOLDEN / ("status_%s.png" % state)))
        strip.close()
        pump(2)


def render_log_panel():
    from alicat_console.ui.log_panel import LogPanel

    panel = LogPanel()
    panel.resize(760, 320)
    panel.show()
    pump()
    for level, message, stamp in LOG_ROWS:
        panel.append(level, message, stamp)
    pump(6)
    panel.grab().save(str(GOLDEN / "log_panel.png"))
    panel.close()
    pump(2)


def render_cards():
    from alicat_console.config import load_config
    from alicat_console.ui.fast_card import FastDeviceCard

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
        pump()
        card.repaint()
        pump(2)
        card.grab().save(str(GOLDEN / ("card_%s.png" % mode)))
        card.close()
        pump(2)


if __name__ == "__main__":
    render_status_strip()
    render_log_panel()
    render_cards()
    for path in sorted(GOLDEN.glob("*.png")):
        print(path.name, path.stat().st_size, "bytes")
