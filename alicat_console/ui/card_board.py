"""The card board: list and grid layout of device cards."""
from __future__ import annotations
import time
from PySide6.QtCore import (
    QEasingCurve, QEvent, QParallelAnimationGroup, QPoint, QPropertyAnimation,
    Qt, QTimer, Signal,
)
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QApplication, QGridLayout, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)
from .deferred import later as _later
from .drag_handle import DragHandle

class CardBoard(QWidget):
    """List stack or grid, both drag-reorderable.

    The grid is always two columns; the tile grows from the 300 px design to
    its maximum, and past that the panel switches to the list instead of
    leaving a wide empty cell.
    """

    DESIGN_W = 300.0
    DESIGN_H = 222.0
    GRID_GAP = 8
    GRID_COLS = 2
    MAX_CELL_W = 520
    GRID_CARD_MIN = 300.0
    GRID_CARD_MAX = 460.0

    order_changed = Signal(list)

    def __init__(self, mode: str = "list", parent=None):
        super().__init__(parent)
        self.mode = mode if mode in ("list", "grid") else "list"
        # Annotated as the concrete widget; the type is only for readers,
        # the dict holds whatever card the board was built with.
        self.cards: dict[str, QWidget] = {}
        self._order: list[str] = []
        self._drag_id: str | None = None
        self._drag_original_order: list[str] = []
        self._drag_active_id: str | None = None
        self._dragging_id: str | None = None
        self._pending_drag_id: str | None = None
        self._drag_press = QPoint()
        self._anim_group: QParallelAnimationGroup | None = None
        self._relayouting = False
        self._drag_timer = QTimer(self)
        self._drag_timer.setInterval(30)
        self._drag_timer.timeout.connect(self._drag_tick)
        if self.mode == "grid":
            self._layout = QGridLayout(self)
            self._layout.setContentsMargins(0, 0, 0, 0)
            self._layout.setSpacing(8)
            self._layout.setAlignment(Qt.AlignTop)
        else:
            self._layout = QVBoxLayout(self)
            self._layout.setContentsMargins(0, 0, 0, 0)
            self._layout.setSpacing(8)
            self._layout.addStretch(1)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._grid_cols = 2
        # Column changes are applied once the drag settles: rebuilding the grid
        # on every pixel of a splitter drag removed and re-added every card,
        # which showed up as the cards vanishing for a frame.
        self._grid_relayout = QTimer(self)
        self._grid_relayout.setSingleShot(True)
        self._grid_relayout.setInterval(90)
        self._grid_relayout.timeout.connect(self._apply_pending_columns)

    def _reset_horizontal_scroll(self) -> None:
        """A tile that was focused can leave the hidden h-scroll off-centre.

        The scroll bar is hidden (the grid is meant to fit the panel), so an
        offset is invisible in the UI but shows up as one tile at the far right
        with blank space to its left.
        """
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                widget.horizontalScrollBar().setValue(0)
                return
            widget = widget.parentWidget()

    def _budget_width(self) -> int:
        """Width the panel actually offers, not the width the tiles demand.

        Reading self.width() fed the layout's own result back in: cards forced
        a wide board, the wide board asked for more columns, and one tile grew
        without bound on a maximised window.
        """
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                return max(1, widget.viewport().width())
            widget = widget.parentWidget()
        return max(1, self.width())

    def _columns(self) -> int:
        # Two columns is the operator's hard boundary for this board: more
        # devices stack downwards, never sideways.
        return self.GRID_COLS if self.mode == "grid" else 1

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.mode == "grid":
            cols = self._columns()
            if getattr(self, "_splitter_dragging", False):
                # While the operator drags the divider only the cell size
                # changes; re-ordering tiles mid-drag is what made them blink.
                self._sync_grid_heights(cols)
                return
            self._sync_grid_heights(cols)
            if cols != self._grid_cols:
                self._grid_relayout.start()

    def _apply_pending_columns(self) -> None:
        cols = self._columns()
        if cols == self._grid_cols:
            return
        self._grid_cols = cols
        self._apply_order()

    def _sync_grid_heights(self, cols: int, budget: int | None = None) -> None:
        """Size every tile from one cell width, so its ratio never changes.

        ``budget`` is the width the panel offers.  A splitter drag passes the
        post-move width explicitly: reading the scroll viewport at that
        instant still returns the pre-move value, which left the last step
        one fit behind and read as the tiles jumping on release.
        """
        gap = self.GRID_GAP
        budget = self._budget_width() if budget is None else max(1, int(budget))
        cell = (budget - (cols - 1) * gap) / max(1, cols)
        # A tile wider than this stops reading as a card; the panel switches
        # to the list view instead (see DevicePanel.LIST_AUTO_WIDTH).
        cell = min(cell, self.MAX_CELL_W)
        width = int(round(cell))
        scale = max(0.85, min(2.6, cell / self.DESIGN_W))
        for card in self.cards.values():
            size_changed = card.width() != width
            if size_changed:
                card.setFixedWidth(width)
            # Height comes from the width the card really has: using the
            # board's guess here is what left a blank band under a tile when
            # the two disagreed.
            real_height = int(round(card.width() * self.DESIGN_H
                                    / self.DESIGN_W))
            if card.height() != real_height:
                card.set_grid_height(real_height)
            if hasattr(card, "set_ui_scale"):
                # From the target cell, not the card's current width: the old
                # order painted new-sized tiles with the previous scale, which
                # read as "the contents shrink, then grow".
                new_scale = scale
                changed = abs(getattr(card, "_applied_scale", 0.0) - new_scale) > 0.005
                if size_changed or changed:
                    try:
                        card.set_ui_scale(new_scale)
                        card._applied_scale = new_scale
                    except Exception as exc:  # noqa: BLE001 - one tile must not stop the rest
                        import logging
                        logging.getLogger(__name__).warning(
                            "card %s could not apply scale %.3f: %s",
                            card.device.id, new_scale, exc)

    def normalize_scales(self) -> None:
        """Re-apply one scale to every tile after a resize or DPI change.

        A screenshot showed two columns at different interior scales even
        though their boxes matched.  Whatever left a tile behind (a failed
        apply, a deferred polish, a monitor DPI change), this forces every
        card back to the same metrics once the resize has settled.
        """
        if self.mode != "grid" or not self.cards:
            return
        for card in self.cards.values():
            card._applied_scale = 0.0
        self._sync_grid_heights(max(1, self._grid_cols or self._columns()))
        self._enforce_grid_geometry()

    def _enforce_grid_geometry(self) -> None:
        """Give every tile the same cell geometry, whatever just happened.

        The layout plus the drag animation could leave a tile at a different
        size or a few pixels lower than its neighbours (the operator saw two
        columns with different card sizes).  After any relayout this stamps
        the exact rectangle for every index, so a tile can never drift.
        """
        if self.mode != "grid":
            return
        cols = max(1, self._grid_cols or self._columns())
        gap = self.GRID_GAP
        budget = self._budget_width()
        cell = int(round((budget - (cols - 1) * gap) / max(1, cols)))
        if cell <= 0:
            return
        height = int(round(cell * self.DESIGN_H / self.DESIGN_W))
        for index, device_id in enumerate(self._order):
            card = self.cards.get(device_id)
            if card is None:
                continue
            row, col = divmod(index, cols)
            card.setGeometry(col * (cell + gap), row * (height + gap),
                             cell, height)

    def add_card(self, card: QWidget) -> None:
        self.cards[card.device.id] = card
        self._order.append(card.device.id)
        card.drag_handle.installEventFilter(self)
        card.installEventFilter(self)
        if self.mode == "grid":
            self._layout.addWidget(card, 0, 0)
        else:
            self._layout.insertWidget(max(0, self._layout.count() - 1), card)

    def clear_cards(self) -> None:
        for card in list(self.cards.values()):
            self._layout.removeWidget(card)
            card.deleteLater()
        self.cards.clear()
        self._order.clear()

    def set_order(self, order: list[str]) -> None:
        clean = [d for d in order if d in self.cards]
        clean.extend(d for d in self.cards if d not in clean)
        self._order = clean
        self._apply_order()
        if self.mode == "grid":
            # A rebuild (Excel import, device add/remove) recreates cards at
            # their design size.  The board never resizes in that path, so
            # without this pass the new tiles kept different heights and
            # scales until the window was resized by hand.
            self._sync_grid_heights(max(1, self._grid_cols or self._columns()))
            self._enforce_grid_geometry()

    def _apply_order(self, animate: bool = False) -> None:
        if self._relayouting:
            return
        self._relayouting = True
        try:
            self._apply_order_inner(animate)
        finally:
            self._relayouting = False

    def _apply_order_inner(self, animate: bool) -> None:
        # One transaction: without this the cards are painted between the
        # removeWidget loop and the re-add, which is the blank frame.
        self.setUpdatesEnabled(False)
        try:
            self._apply_order_inner_body(animate)
        finally:
            self.setUpdatesEnabled(True)
            self.update()

    def _apply_order_inner_body(self, animate: bool) -> None:
        self._stop_animation()
        old_geometry = {
            device_id: card.geometry() for device_id, card in self.cards.items()
        }
        for card in self.cards.values():
            self._layout.removeWidget(card)
        if self.mode == "grid":
            cols = self._columns()
            self._grid_cols = cols
            for i, device_id in enumerate(self._order):
                # Fill the grid cell instead of centring a fixed-width card:
                # the panel width is the budget the operator gave us.
                self._layout.addWidget(
                    self.cards[device_id], i // cols, i % cols
                )
        else:
            for i, device_id in enumerate(self._order):
                self._layout.insertWidget(i, self.cards[device_id])
        self._layout.setEnabled(True)
        self._layout.activate()
        self.updateGeometry()
        if self.mode == "grid":
            self._reset_horizontal_scroll()
            _later(0, self._reset_horizontal_scroll)
            self._enforce_grid_geometry()
        if animate and len(self.cards) > 1:
            QApplication.processEvents()
            target = {
                device_id: card.geometry() for device_id, card in self.cards.items()
            }
            self._animate_cards(old_geometry, target)

    def _animate_cards(self, old: dict, target: dict) -> None:
        self._layout.setEnabled(False)
        group = QParallelAnimationGroup(self)
        for device_id, card in self.cards.items():
            if device_id not in old or device_id not in target:
                continue
            card.setGeometry(old[device_id])
            animation = QPropertyAnimation(card, b"geometry", group)
            animation.setDuration(145)
            animation.setEasingCurve(QEasingCurve.OutCubic)
            animation.setStartValue(old[device_id])
            animation.setEndValue(target[device_id])
            group.addAnimation(animation)
        group.finished.connect(self._finish_animation)
        self._anim_group = group
        group.start()

    def _finish_animation(self) -> None:
        self._anim_group = None
        self._layout.setEnabled(True)
        self._layout.activate()
        self._enforce_grid_geometry()
        self.updateGeometry()

    def _stop_animation(self) -> None:
        if self._anim_group is not None:
            self._anim_group.stop()
            self._anim_group.deleteLater()
            self._anim_group = None
        self._layout.setEnabled(True)

    def _target_index(self, device_id: str, x: int, y: int) -> int:
        rest = [d for d in self._order if d != device_id]
        if not rest:
            return 0
        if self.mode == "list":
            slot_h = max(self.cards[d].height() for d in rest) + 8
            index = int((y + 4) // slot_h)
            return max(0, min(len(rest), index))
        slot_w = max(self.cards[d].width() for d in rest) + 8
        slot_h = max(self.cards[d].height() for d in rest) + 8
        cols = self._columns()
        col = min(cols - 1, max(0, int(x // slot_w)))
        row = max(0, int((y + 4) // slot_h))
        return max(0, min(len(rest), row * cols + col))

    def _drag_tick(self) -> None:
        device_id = self._drag_active_id
        if not device_id or device_id not in self.cards:
            return
        pos = self.mapFromGlobal(QCursor.pos())
        if not self.rect().contains(pos):
            return
        target = self._target_index(device_id, pos.x(), pos.y())
        current = self._order.index(device_id)
        if target == current:
            return
        rest = [d for d in self._order if d != device_id]
        target = min(target, len(rest))
        new_order = rest[:target] + [device_id] + rest[target:]
        if new_order != self._order:
            self._order = new_order
            self._apply_order(animate=True)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if isinstance(obj, DragHandle):
            etype = event.type()
            if (etype == QEvent.Type.MouseButtonPress
                    and event.button() == Qt.LeftButton):
                card = obj.parentWidget()
                if hasattr(card, "device") and hasattr(card, "set_drag_active"):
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

    # -- in-place reorder (list view) ---------------------------------
    def _begin_inplace_drag(self, device_id: str) -> None:
        if not device_id or device_id not in self.cards:
            return
        self._dragging_id = device_id
        self._drag_candidate = None
        self._drag_candidate_at = 0.0
        self._drag_last_y = self.mapFromGlobal(QCursor.pos()).y()
        self._drag_original_order = list(self._order)
        card = self.cards[device_id]
        card.set_drag_active(True)
        card.raise_()

    def _drag_move(self, global_pos) -> None:
        device_id = self._dragging_id
        if not device_id or device_id not in self.cards:
            return
        pos = self.mapFromGlobal(global_pos)
        card = self.cards[device_id]
        if self._anim_group is None:
            # Follow the pointer while the slot is stable; the layout snaps
            # the card back whenever a reorder animation starts.
            dy = pos.y() - self._drag_last_y
            if dy:
                card.move(card.x(), card.y() + dy)
        self._drag_last_y = pos.y()
        target = self._target_index(device_id, pos.x(), pos.y())
        current = self._order.index(device_id)
        if target == current:
            self._drag_candidate = None
            self._autoscroll(global_pos)
            return
        # Hysteresis: a boundary wobble must not flip two cards back and
        # forth.  The new slot only commits after it is held for 90 ms.
        now = time.monotonic()
        if target != self._drag_candidate:
            self._drag_candidate = target
            self._drag_candidate_at = now
            self._autoscroll(global_pos)
            return
        if now - self._drag_candidate_at < 0.09:
            self._autoscroll(global_pos)
            return
        rest = [d for d in self._order if d != device_id]
        target = min(target, len(rest))
        new_order = rest[:target] + [device_id] + rest[target:]
        if new_order != self._order:
            self._order = new_order
            self._drag_candidate = None
            self._apply_order(animate=True)
            self.cards[device_id].raise_()
        self._autoscroll(global_pos)

    def _autoscroll(self, global_pos) -> None:
        area = self._scroll_area()
        if area is None:
            return
        bar = area.verticalScrollBar()
        if bar.maximum() <= bar.minimum():
            return
        local = area.viewport().mapFromGlobal(global_pos)
        if local.y() < 28:
            bar.setValue(bar.value() - 18)
        elif local.y() > area.viewport().height() - 28:
            bar.setValue(bar.value() + 18)

    def _scroll_area(self):
        widget = self.parentWidget()
        while widget is not None:
            if isinstance(widget, QScrollArea):
                return widget
            widget = widget.parentWidget()
        return None

    def _finish_inplace_drag(self) -> None:
        device_id = self._dragging_id
        if not device_id:
            return
        self._dragging_id = None
        card = self.cards.get(device_id)
        if card is not None:
            card.set_drag_active(False)
        changed = self._order != self._drag_original_order
        if changed:
            self.order_changed.emit(list(self._order))
        # The card is moved by hand while dragging, so its geometry no longer
        # matches its layout slot.  Without an explicit re-apply it keeps the
        # few pixels of drift it was dropped at — the "small misalignment" the
        # operator saw after letting go.
        self._stop_animation()
        self._apply_order(animate=changed)
        self._drag_original_order = []


    def _drop_at(self, device_id: str, x: int, y: int) -> None:
        target = self._target_index(device_id, x, y)
        rest = [d for d in self._order if d != device_id]
        target = min(target, len(rest))
        new_order = rest[:target] + [device_id] + rest[target:]
        if new_order != self._order:
            self._order = new_order
            self._apply_order(animate=True)
            self.order_changed.emit(list(self._order))
