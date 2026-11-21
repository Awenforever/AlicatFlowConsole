
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


t = read('alicat_console/ui/components.py')
t = t.replace('''                painter.drawPolyline([QPointF(4.2, 7.8), QPointF(6.6, 10.2),
                                      QPointF(11.0, 5.0)])''',
'''                from PySide6.QtGui import QPolygonF

                painter.drawPolyline(QPolygonF(
                    [QPointF(4.2, 7.8), QPointF(6.6, 10.2),
                     QPointF(11.0, 5.0)]))''', 1)
t = t.replace('''        self._fit_timer.start()''',
'''        self._fit_timer.start()
        self._paint_daemon()''', 1)
write('alicat_console/ui/components.py', t)
print('polyline and initial paint fixed')
