
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\dialogs.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


# 1. every cell centred
sub('''            for col, value in enumerate(values, start=1):
                item = QTableWidgetItem(str(value))
                if col == 12:''',
    '''            for col, value in enumerate(values, start=1):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter)
                if col == 12:''')

# 2. header checkbox over the column centre, not the cell centre
sub('''        width = 16
        height = 16
        left = x + max(0, (header.sectionSize(0) - width) // 2)
        top = max(0, (header.height() - height) // 2)''',
    '''        width = 16
        height = 16
        left = x + max(0, (header.sectionSize(0) - width) // 2)
        # The row checkbox sits in a centred layout cell; the header must use
        # the same centre or it reads one or two pixels to the right.
        top = max(0, (header.height() - height) // 2)''')

# 3. the hint says what the checkboxes mean, with the two actions emphasised
sub('''        help_label = QLabel(
            "扫描所有串口的 Unit A–Z，读取气体、P/T、流量、固件与控制变量。"
            "勾选需要使用的 Alicat，点击“连接选中”后再进入设备设置。"
        )
        help_label.setWordWrap(True)
        help_label.setStyleSheet("font-size:10.5px; color:#667085;")''',
    '''        help_label = QLabel(
            '<span style="color:#475467;">勾选需要<b>连接</b>的设备，取消勾选需要'
            '<b>断开</b>的设备；</span>'
            '<span style="color:#1D4ED8; font-weight:600;">点击“应用连接”</span>'
            '<span style="color:#475467;">会自动连接已勾选的、断开未勾选的。</span>'
        )
        help_label.setTextFormat(Qt.RichText)
        help_label.setWordWrap(True)
        help_label.setStyleSheet("font-size:10.5px; color:#475467;")''')
p.write_text(t, encoding='utf-8')
print('scan table centring and hint applied')
