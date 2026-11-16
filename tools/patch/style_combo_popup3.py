def style_combo_popup(combo, configure_window: bool = False) -> None:
    """Make one combo popup a rounded card: no shadow, no square corners.

    ``configure_window`` is only safe before the popup has ever been shown;
    it removes the native drop-shadow style.  At show time the popup is only
    re-masked, because rewriting window flags on a visible window hides it.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QFrame

    try:
        view = combo.view()
        popup = view.window()
    except RuntimeError:
        return
    if popup is None or popup is combo:
        return
    if getattr(view, "_flat_delegate", False) is False:
        delegate_cls = _rounded_item_delegate()
        view.setItemDelegate(delegate_cls(view))
        view._flat_delegate = True
        view.setMouseTracking(True)
    if configure_window:
        popup.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        popup.setAttribute(Qt.WA_TranslucentBackground, False)
    popup.setStyleSheet("QFrame { background: #FFFFFF; border: 1px solid #EAECF0;"
                        " border-radius: 10px; }")
    view.setFrameShape(QFrame.NoFrame)
    view.setStyleSheet(
        "QAbstractItemView { background: #FFFFFF; border: 1px solid #EAECF0;"
        " border-radius: 10px; outline: 0; padding: 5px;"
        " selection-background-color: transparent;"
        " selection-color: #101828; }"
        "QAbstractItemView::item { border: none; border-radius: 7px;"
        " padding: 6px 10px; min-height: 20px; background: transparent; }"
        "QAbstractItemView::item:hover { background: #F5F8FF; color: #1D4ED8; }"
        "QAbstractItemView::item:selected {"
        " background: #EFF4FF; color: #1D4ED8; border: none; }"
    )
    round_popup(popup)
    popup._round_mask = True
    popup.update()

