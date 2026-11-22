
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

first = '''    def eventFilter(self, obj, event) -> bool:
        if isinstance(obj, DragHandle):
            etype = event.type()
            if (etype == event.Type.MouseButtonPress
                    and event.button() == Qt.LeftButton):
                card = obj.parentWidget()
                if isinstance(card, DeviceCard):
                    self._pending_drag_id = card.device.id
                    self._drag_press = event.globalPosition().toPoint()
                    obj.setCursor(Qt.ClosedHandCursor)
                    obj.grabMouse()
                    return True
            if etype == event.Type.MouseMove and (
                    self._pending_drag_id or self._dragging_id):
                if self._dragging_id is None:
                    if (event.globalPosition().toPoint()
                            - self._drag_press).manhattanLength() < 4:
                        return True
                    self._begin_inplace_drag(self._pending_drag_id)
                    self._pending_drag_id = None
                self._drag_move(event.globalPosition().toPoint())
                return True
            if etype == event.Type.MouseButtonRelease and (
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
assert first in t, 'first eventFilter block'
t = t.replace(first, '', 1)

second = '''    def eventFilter(self, obj, event) -> bool:
        if self._edge_filter(obj, event):
            return True
        if (event.type() == QEvent.Type.Resize
                and getattr(self, "table", None) is not None
                and obj is self.table.viewport()):'''
merged = '''    def eventFilter(self, obj, event) -> bool:
        etype = event.type()
        # Only four event kinds matter anywhere in this filter; every widget
        # event of every kind used to pay the full Python cost.
        if etype in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove,
                     QEvent.Type.MouseButtonRelease):
            if isinstance(obj, DragHandle):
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
            elif etype in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove):
                if self._edge_filter(obj, event):
                    return True
        if (event.type() == QEvent.Type.Resize
                and getattr(self, "table", None) is not None
                and obj is self.table.viewport()):'''
assert second in t, 'second eventFilter start'
t = t.replace(second, merged, 1)
p.write_text(t, encoding='utf-8')
print('eventFilter merged and gated')
