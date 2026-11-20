
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 1. first show: apply the saved layout, or start at the minimum grid
sub('''    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        QTimer.singleShot(0, self._balance_splitter)
        QTimer.singleShot(400, self._balance_splitter)
        QTimer.singleShot(900, self._balance_splitter)''',
    '''    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not getattr(self, "_layout_restored", False):
            self._layout_restored = True
            self._restore_layout()
        QTimer.singleShot(0, self._balance_splitter)
        QTimer.singleShot(400, self._balance_splitter)
        QTimer.singleShot(900, self._balance_splitter)

    def _restore_layout(self) -> None:
        """Saved window geometry and split ratio, or the first-run default.

        First launch opens the smallest grid the app allows; later launches
        come back exactly where the operator left the window.
        """
        from PySide6.QtCore import QByteArray

        saved_geometry = getattr(self.cfg, "ui_window_geometry", "") or ""
        saved_split = getattr(self.cfg, "ui_splitter_state", "") or ""
        if saved_geometry:
            self.restoreGeometry(QByteArray.fromBase64(saved_geometry.encode()))
            if saved_split:
                self.main_split.restoreState(
                    QByteArray.fromBase64(saved_split.encode()))
            # A restored ratio is the operator's own choice: keep the automatic
            # 52/48 balance from overwriting it on the next resize.
            self._splitter_dragged = True
            self._split_balanced_width = self.main_split.width()
            return
        self.resize(self.minimumSize())
        if getattr(self.cfg, "ui_view_mode", "list") != "grid":
            self._set_view_mode("grid", persist=False)''')

# 2. save on close, both exit paths
sub('''    def closeEvent(self, event) -> None:
        if (self._force_close or QApplication.closingDown()''',
    '''    def _save_layout(self) -> None:
        """Remember the window and the split ratio for the next launch."""
        try:
            self.cfg.ui_window_geometry = bytes(
                self.saveGeometry().toBase64()).decode("ascii")
            self.cfg.ui_splitter_state = bytes(
                self.main_split.saveState().toBase64()).decode("ascii")
            self._persist_config()
        except Exception:
            pass

    def closeEvent(self, event) -> None:
        self._save_layout()
        if (self._force_close or QApplication.closingDown()''')

p.write_text(t, encoding='utf-8')
print('layout persistence wired')
