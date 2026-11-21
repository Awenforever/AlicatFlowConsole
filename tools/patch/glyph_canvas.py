
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'components.py'
t = p.read_text(encoding='utf-8')

start = t.index('    def _paint_daemon(self) -> None:')
end = t.index('    @staticmethod\n    def _icon_label(')
new = '''    def _paint_daemon(self) -> None:
        """One 15x15 canvas for all four states, drawn not assembled.

        The three live states share the same circle: green with a tick, red
        with a cross, amber/red without a glyph and blinking.  Drawing them
        here keeps the optical size identical; three separate icon files
        drifted in weight and centring.
        """
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

        size = 15
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        state = getattr(self, "_daemon_state", "local")
        if state == "local":
            colour = QColor("#98A2B3")
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(7.5, 7.5), 4.0, 4.0)
        else:
            if state == "healthy":
                colour = QColor("#12B76A")
            elif state == "down":
                colour = QColor("#D92D20")
            else:
                colour = QColor("#F79009" if self._daemon_blink else "#D92D20")
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(QPointF(7.5, 7.5), 7.0, 7.0)
            if state == "healthy":
                pen = QPen(QColor("white"), 1.8, Qt.SolidLine, Qt.RoundCap,
                           Qt.RoundJoin)
                painter.setPen(pen)
                painter.drawPolyline([QPointF(4.2, 7.8), QPointF(6.6, 10.2),
                                      QPointF(11.0, 5.0)])
            elif state == "down":
                pen = QPen(QColor("white"), 1.8, Qt.SolidLine, Qt.RoundCap)
                painter.setPen(pen)
                painter.drawLine(QPointF(4.8, 4.8), QPointF(10.2, 10.2))
                painter.drawLine(QPointF(10.2, 4.8), QPointF(4.8, 10.2))
        painter.end()
        self.health_icon.setPixmap(pix)
        self.health_icon.setFixedSize(size, size)

'''
t = t[:start] + new + t[end:]
p.write_text(t, encoding='utf-8')
print('daemon glyph drawn on one canvas')
