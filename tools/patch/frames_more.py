
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'app.py'
t = p.read_text(encoding='utf-8')
old = '''        try:
            from .ui.file_dialog import MacFileDialog'''
assert old in t
new = '''        try:
            card = next(iter(board.cards.values()))
            note(f"header settings={card.settings_btn.height()} "
                 f"source={card.source_btn.height()} "
                 f"drag={card.drag_handle.height()}")
        except Exception:
            pass
        try:
            window.setMinimumSize(900, 300)
            window.resize(1500, 380)
            for _ in range(12):
                QApplication.processEvents()
            note(f"short-window view={window.cfg.ui_view_mode} "
                 f"panel={window.right_panel.width()}x{window.right_panel.height()}")
            window.grab().save(str(out / "short-window.png"), "PNG")
        except Exception as exc:
            note(f"short-window check failed: {exc}")
        try:
            from .ui.file_dialog import MacFileDialog'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('exe probe logs header heights and short-window mode')
