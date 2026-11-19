from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
anchor = '    def showEvent(self, event) -> None:'
assert anchor in t, 'showEvent anchor'
block = chr(10).join([
    '',
    '    def _log_geometry_once(self) -> None:',
    '        """One line of geometry facts, so a clipped panel can be explained',
    '        from the log instead of guessed at."""',
    '        if getattr(self, "_geometry_logged", False):',
    '            return',
    '        self._geometry_logged = True',
    '        split = getattr(self, "main_split", None)',
    '        sizes = split.sizes() if split is not None else []',
    '        panels = []',
    '        if split is not None:',
    '            for index in range(split.count()):',
    '                widget = split.widget(index)',
    '                panels.append('
    '                    f"{widget.__class__.__name__}:{widget.width()}"',
    '                    f"/min{widget.minimumSizeHint().width()}")',
    '        self._append_log(',
    '            "INFO",',
    '            f"窗口 {self.width()}x{self.height()} 分栏 {sizes} 面板 "',
    '            + " ".join(panels),',
    '        )',
    '',
])
t = t.replace(anchor, block + anchor, 1)

old = '        super().showEvent(event)'
assert old in t
new = old + chr(10) + '        from PySide6.QtCore import QTimer' + chr(10) + '        QTimer.singleShot(400, self._log_geometry_once)'
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('geometry logging added')