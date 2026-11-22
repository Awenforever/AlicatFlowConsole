from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
# remove the duplicate handler block (later definition wins and breaks the existing flow)
start = t.index('    def _on_splitter_moved(self, _pos: int, _index: int) -> None:', t.index('    @staticmethod' + chr(10) + '    def _apply_demo_labels'))
end = t.index('    def set_demo_mode(self, checked: bool) -> None:', start)
t = t[:start] + t[end:]
# integrate the board flag into the existing handler
old = '''        if not self._splitter_dragging:
            self._splitter_dragging = True'''
new = '''        if not self._splitter_dragging:
            self._splitter_dragging = True
            board = getattr(self, "card_board", None)
            if board is not None:
                board._splitter_dragging = True'''
assert old in t
t = t.replace(old, new, 1)
old2 = '''        self._splitter_dragging = False
        self.table.setUpdatesEnabled(True)'''
new2 = '''        self._splitter_dragging = False
        board = getattr(self, "card_board", None)
        if board is not None:
            board._splitter_dragging = False
        self.table.setUpdatesEnabled(True)'''
assert old2 in t
t = t.replace(old2, new2, 1)
# drop the now unused timer wiring
t = t.replace('''        self._split_release = QTimer(self)
        self._split_release.setSingleShot(True)
        self._split_release.setInterval(220)
        self._split_release.timeout.connect(self._finish_split_drag)
        split.splitterMoved.connect(self._on_splitter_moved)
''', '', 1)
p.write_text(t, encoding='utf-8')
print('duplicate handler removed, flag integrated')