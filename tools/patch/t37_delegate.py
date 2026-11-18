from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'help_dialog.py'
t = p.read_text(encoding='utf-8')

# imports
t = t.replace('from PySide6.QtCore import Qt',
              'from PySide6.QtCore import QSize, Qt', 1)
t = t.replace('from PySide6.QtWidgets import (',
              'from PySide6.QtGui import QColor, QPainter', 1)
t = t.replace('    QListWidgetItem, QPushButton, QScrollArea, QVBoxLayout, QWidget,',
              '    QListWidgetItem, QPushButton, QScrollArea, QStyledItemDelegate,',
              1)
t = t.replace('    QListWidgetItem, QPushButton, QScrollArea, QStyledItemDelegate,',
              '    QListWidgetItem, QPushButton, QScrollArea, QStyledItemDelegate,', 1)
if 'QVBoxLayout, QWidget,' not in t:
    t = t.replace('    QListWidgetItem, QPushButton, QScrollArea, QStyledItemDelegate,',
                  '    QListWidgetItem, QPushButton, QScrollArea, QStyledItemDelegate,' + chr(10) + '    QVBoxLayout, QWidget,', 1)

delegate = chr(10).join([
    '',
    'class _IndexDelegate(QStyledItemDelegate):',
    '    """One rounded pill per row, drawn to the full row rect.',
    '',
    '    The stylesheet version sized the row but painted a 17 px highlight',
    '    inside it, which read as a box spilling into the neighbours.',
    '    """',
    '',
    '    ROW_HEIGHT = 30',
    '',
    '    def sizeHint(self, option, index):  # noqa: N802 - Qt API',
    '        base = super().sizeHint(option, index)',
    '        return QSize(base.width(), self.ROW_HEIGHT)',
    '',
    '    def paint(self, painter, option, index):  # noqa: N802 - Qt API',
    '        painter.save()',
    '        rect = option.rect.adjusted(3, 2, -3, -2)',
    '        if option.state & QStyle.State_Selected:',
    '            painter.setPen(Qt.NoPen)',
    '            painter.setBrush(QColor("#EEF4FF"))',
    '            painter.drawRoundedRect(rect, 6, 6)',
    '            painter.setPen(QColor("#1D4ED8"))',
    '        else:',
    '            painter.setPen(QColor("#475467"))',
    '        font = painter.font()',
    '        font.setPixelSize(12)',
    '        painter.setFont(font)',
    '        painter.drawText(rect.adjusted(8, 0, -8, 0),',
    '                         Qt.AlignVCenter | Qt.AlignLeft, index.data())',
    '        painter.restore()',
    '',
])
t = t.replace('class HelpDialog(QDialog):', delegate + 'class HelpDialog(QDialog):', 1)

# use it and drop the ::item rules
t = t.replace("        self.index.setUniformItemSizes(True)",
              "        self.index.setUniformItemSizes(True)" + chr(10) +
              "        self.index.setItemDelegate(_IndexDelegate(self.index))", 1)
old_qss = chr(10).join([
    'QListWidget#helpIndex::item {',
    '    border-radius: 6px; padding: 5px 8px; margin: 2px 3px;',
    '    color: #475467; font-size: 12px;',
    '}',
    'QListWidget#helpIndex::item:selected {',
    '    background: #EEF4FF; color: #1D4ED8;',
    '}',
])
assert old_qss in t, 'qss anchor'
t = t.replace(old_qss, '', 1)
p.write_text(t, encoding='utf-8')
print('delegate added')