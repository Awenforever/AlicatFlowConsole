class PrimaryButton(QPushButton):
    """Blue action button whose hover/pressed states are drawn, not just styled.

    Qt's :hover pseudo-state only applies while the window is active, which in
    practice left the button looking dead.  The three states are set from
    enter/leave/press events so the feedback is always visible.
    """

    NORMAL = "#316CF4"
    HOVER = "#2557D6"
    PRESSED = "#1D45AC"

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setObjectName("primary")
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self._paint(self.NORMAL)

    def _paint(self, colour: str) -> None:
        self.setStyleSheet(
            f"QPushButton {{ background: {colour}; color: #FFFFFF;"
            " border: none; border-radius: 7px; padding: 6px 16px;"
            " font-size: 12px; font-weight: 600; }")

    def enterEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.HOVER)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.NORMAL)
        super().leaveEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.PRESSED)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._paint(self.HOVER if self.underMouse() else self.NORMAL)
        super().mouseReleaseEvent(event)

