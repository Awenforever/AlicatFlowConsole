    def _style_combo_popup(popup, view) -> None:
        """Rounded card, no shadow, no square corners, for one combo popup."""
        if getattr(view, "_flat_delegate", False) is False:
            delegate_cls = _rounded_item_delegate()
            view.setItemDelegate(delegate_cls(view))
            view._flat_delegate = True
            view.setMouseTracking(True)
        popup.setStyleSheet(
            "QFrame { background:#FFFFFF;"
            " border:1px solid #EAECF0;"
            " border-radius:10px; }"
            "QAbstractItemView { background:transparent;"
            " border:none; outline:0; padding:5px;"
            " selection-background-color: transparent;"
            " selection-color: #101828; }"
            "QAbstractItemView::item { border:none;"
            " border-radius:7px; padding:6px 10px;"
            " min-height:20px; }"
            "QAbstractItemView::item:hover {"
            " background:#F5F8FF; color:#1D4ED8; }"
            "QAbstractItemView::item:selected {"
            " background:#EFF4FF; color:#1D4ED8;"
            " border:none; }"
        )
        round_popup(popup)
        popup._round_mask = True
        popup.update()

    class _PopupFilter(QObject):
        def eventFilter(self, obj, event):
            try:
                is_window = bool(getattr(obj, "isWindow", None) and obj.isWindow())
                if event.type() == QEvent.Show and is_window:
                    if isinstance(obj, QMenu):
                        obj.setStyleSheet(POPUP_STYLE)
                    elif isinstance(obj, QComboBox):
                        popup = obj.view().window()
                        if popup is not obj:
                            _style_combo_popup(popup, obj.view())
                    else:
                        # The combo popup is its own QFrame window; the Show
                        # event arrives here, not on the QComboBox.
                        view = obj.findChild(QAbstractItemView) if hasattr(
                            obj, "findChild") else None
                        if view is not None:
                            _style_combo_popup(obj, view)
                            QTimer.singleShot(0, lambda w=obj: _apply_round_mask(w))
                elif event.type() == QEvent.Resize and is_window:
                    if getattr(obj, "_round_mask", False):
                        _apply_round_mask(obj)
            except RuntimeError:
                pass
            return False
