
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

anchor = '''    # -- in-place reorder (list view) ---------------------------------
    def _begin_inplace_drag(self, device_id: str) -> None:'''
assert anchor in t
card_filter = '''    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if isinstance(obj, DragHandle):
            etype = event.type()
            if (etype == QEvent.Type.MouseButtonPress
                    and event.button() == Qt.LeftButton):
                card = obj.parentWidget()
                if isinstance(card, DeviceCard):
                    self._pending_drag_id = card.device.id
                    self._drag_press = event.globalPosition().toPoint()
                    obj.setCursor(Qt.ClosedHandCursor)
                    obj.grabMouse()
                    return True
            if etype == QEvent.Type.MouseMove and (
                    self._pending_drag_id or self._dragging_id):
                if self._dragging_id is None:
                    if (event.globalPosition().toPoint()
                            - self._drag_press).manhattanLength() < 4:
                        return True
                    self._begin_inplace_drag(self._pending_drag_id)
                    self._pending_drag_id = None
                self._drag_move(event.globalPosition().toPoint())
                return True
            if etype == QEvent.Type.MouseButtonRelease and (
                    self._pending_drag_id or self._dragging_id):
                obj.releaseMouse()
                obj.setCursor(Qt.OpenHandCursor)
                self._pending_drag_id = None
                self._finish_inplace_drag()
                return True
        # Dragging the card body is intentionally inert: only the grip in the
        # header may reorder a device.
        return super().eventFilter(obj, event)

'''
t = t.replace(anchor, card_filter + anchor, 1)

# MainWindow filter: keep the type gate, no DragHandle branch
old = '''        if etype in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove):
            # Card drag is owned by CardBoard's own filter; this window-wide
            # filter only serves the resize edges.
            if not isinstance(obj, DragHandle) and self._edge_filter(obj, event):
                return True
'''
assert old in t
new = '''        if etype in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove):
            # Card drag is owned by CardBoard's own filter; this window-wide
            # filter only serves the resize edges.
            if self._edge_filter(obj, event):
                return True
'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('card drag filter restored')
