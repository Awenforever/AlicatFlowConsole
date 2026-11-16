def style_combo_popup(combo) -> None:
    """Give one combo popup a rounded card with no shadow and no square corners.

    Two mechanisms, because neither is reliable everywhere:
      * the popup window is made frameless + translucent and its own
        background is transparent, so only the rounded view shows;
      * the window is additionally masked to the same rounded rect, which is
        what removes the four white wedges on Windows.
    """
    from PySide6.QtCore import Qt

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
    popup.setWindowFlag(Qt.NoDropShadowWindowHint, True)
    popup.setAttribute(Qt.WA_TranslucentBackground, True)
    popup.setAttribute(Qt.WA_NoSystemBackground, True)
    popup.setStyleSheet(
        "QFrame { background: transparent; border: none; }"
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
    # The view paints the card, so the container must show through.
    view.setFrameShape(view.NoFrame)
    view.setStyleSheet(
        "QAbstractItemView { background: #FFFFFF; border: 1px solid #EAECF0;"
        " border-radius: 10px; outline: 0; padding: 5px;"
        " selection-background-color: transparent; }"
    )
    round_popup(popup)
    popup._round_mask = True
    popup.update()
