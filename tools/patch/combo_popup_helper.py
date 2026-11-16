def style_combo_popup(combo) -> None:
    """Round and de-shadow one combo's popup, right now.

    Called from FlatCombo.showPopup() so the styling does not depend on the
    popup's Show event reaching the application filter (it arrives on the
    private container, which is easy to miss).
    """
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QAbstractItemView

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
    popup.setStyleSheet(
        "QFrame { background:#FFFFFF; border:1px solid #EAECF0;"
        " border-radius:10px; }"
        "QAbstractItemView { background:transparent; border:none;"
        " outline:0; padding:5px; selection-background-color: transparent;"
        " selection-color: #101828; }"
        "QAbstractItemView::item { border:none; border-radius:7px;"
        " padding:6px 10px; min-height:20px; }"
        "QAbstractItemView::item:hover { background:#F5F8FF; color:#1D4ED8; }"
        "QAbstractItemView::item:selected {"
        " background:#EFF4FF; color:#1D4ED8; border:none; }"
    )
    round_popup(popup)
    popup._round_mask = True
    popup.update()

