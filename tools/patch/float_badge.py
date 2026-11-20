
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# no extra row: the badge floats in the gap that already exists
sub('''        self._top_row = top
        layout.addLayout(top)
        if self.is_grid:
            # State text lives on its own line, right aligned beneath the
            # action buttons: it never touches the name, the unit or the icons.
            status_row = QHBoxLayout()
            status_row.setContentsMargins(0, 0, 0, 0)
            status_row.addStretch(1)
            status_row.addWidget(self.status_badge, 0, Qt.AlignRight)
            layout.addLayout(status_row)''',
    '''        self._top_row = top
        layout.addLayout(top)''')

# the badge is absolutely placed in the free band under the buttons
sub('''    def _sync_border_geometry(self) -> None:''',
    '''    def _place_status_badge(self) -> None:
        """Float the state text in the blank under the action buttons.

        It is deliberately outside every layout: the tile's geometry must not
        change when a device goes offline, and the free band between the top
        row and the setpoint line is exactly where this label belongs.
        """
        badge = getattr(self, "status_badge", None)
        if badge is None or not getattr(self, "is_grid", False):
            return
        anchor = getattr(self, "drag_handle", None) or getattr(
            self, "settings_btn", None)
        if anchor is None:
            return
        badge.adjustSize()
        right = anchor.mapTo(self, QPoint(anchor.width(), 0)).x()
        top = anchor.mapTo(self, QPoint(0, anchor.height())).y() + 2
        badge.move(max(0, right - badge.width()), top)
        badge.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().resizeEvent(event)
        self._place_status_badge()

    def _sync_border_geometry(self) -> None:''')

# after the state text and visibility are settled, place it again
sub('''        self.status_badge.setVisible(True)''',
    '''        self.status_badge.setVisible(True)
        if self.is_grid:
            self._place_status_badge()''')
p.write_text(t, encoding='utf-8')
print('badge now floats in the existing gap')
