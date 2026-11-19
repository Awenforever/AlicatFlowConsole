from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')
start = t.index('class AdaptiveLabel(ElidedLabel):')
end = t.index('class Toast(QFrame):', start)
block = '''class AdaptiveLabel(QLabel):
    """A label that asks for its full text but paints it elided."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.setTextInteractionFlags(Qt.NoTextInteraction)

    def minimumSizeHint(self):  # noqa: N802 - Qt API
        hint = super().minimumSizeHint()
        hint.setWidth(0)
        return hint

    def paintEvent(self, event):  # noqa: N802 - Qt API
        text = self.text()
        metrics = self.fontMetrics()
        if metrics.horizontalAdvance(text) <= self.width():
            super().paintEvent(event)
            return
        painter = QPainter(self)
        elided = metrics.elidedText(text, Qt.ElideRight, max(0, self.width()))
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(self.rect(), int(self.alignment()), elided)
        painter.end()


'''
t = t[:start] + block + t[end:]
c.write_text(t, encoding='utf-8')
print('AdaptiveLabel rewritten as a painting label')