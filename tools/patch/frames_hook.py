
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
anchor = 'def _install_heartbeat(app) -> None:'
assert anchor in t
body = '''def _ui_scale_frames(window, folder) -> None:
    """Diagnostic: widen the device panel step by step and grab each frame.

    Enabled by ALICAT_UI_FRAMES.  Runs inside the packaged exe so the evidence
    comes from the shipped binary, not from the source tree.
    """
    import time as _time
    from pathlib import Path as _Path

    from PySide6.QtCore import QTimer

    out = _Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    log = out / "frames.log"
    log.write_text("", encoding="utf-8")

    def note(text: str) -> None:
        with log.open("a", encoding="utf-8") as fh:
            fh.write(text + chr(10))

    def run() -> None:
        split = window.main_split
        total = split.width()
        board = window.card_board
        for index, width in enumerate(range(420, 1501, 60)):
            split.setSizes([max(200, total - width), width])
            for _ in range(6):
                window.repaint()
            card = next(iter(board.cards.values()), None)
            if card is None:
                break
            board.grab().save(str(out / f"frame-{index:02d}-{width}.png"), "PNG")
            metrics = card._metrics
            note(f"width={width} card={card.width()} "
                 f"scale={card._applied_scale:.3f} "
                 f"gas={metrics.gas_font:.2f} actual={metrics.actual_font:.2f} "
                 f"meta={metrics.meta_font:.2f}")
        try:
            from .ui.file_dialog import MacFileDialog

            dialog = MacFileDialog(window, "导出诊断报告", save=True)
            dialog.setNameFilters(["文本文件 (*.txt)"])
            dialog.resize(980, 640)
            dialog.show()
            QTimer.singleShot(300, lambda: (
                dialog.grab().save(str(out / "file-dialog.png"), "PNG"),
                dialog.reject()))
        except Exception:
            pass
        QTimer.singleShot(1200, lambda: QApplication.instance().quit())

    QTimer.singleShot(1800, run)


def _install_heartbeat(app) -> None:'''
t = t.replace(anchor, body, 1)
anchor2 = '    _install_heartbeat(app)'
assert anchor2 in t
t = t.replace(anchor2, '''    _frames_dir = os.environ.get("ALICAT_UI_FRAMES")
    if _frames_dir:
        _ui_scale_frames(window, _frames_dir)
''' + anchor2, 1)
p.write_text(t, encoding='utf-8')
print('frame probe hook added')
