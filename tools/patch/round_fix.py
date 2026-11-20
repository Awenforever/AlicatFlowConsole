
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. card header: never let the badge sit on top of the unit label
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:80]
    t = t.replace(old, new, 1)


sub('''            width = self.identity.fontMetrics().horizontalAdvance(unit_text) + 2
            self.identity.setMinimumWidth(width)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            top.addStretch(1)''',
    '''            width = self.identity.fontMetrics().horizontalAdvance(unit_text) + 2
            self.identity.setMinimumWidth(width)
            top.addSpacing(4)
            top.addWidget(self.identity, 0)
            # The badge is hidden when healthy, but its slot must stay: the
            # unit label used to run underneath a visible 离线 pill.
            self.status_badge.setFixedWidth(44)
            top.addSpacing(6)
            top.addStretch(1)''')

# the badge keeps its place when there is nothing to say
sub('''        show_badge = state.status_tone in ("warn", "error", "muted",
                                           "connecting")
        self.status_badge.setVisible(show_badge)''',
    '''        show_badge = state.status_tone in ("warn", "error", "muted",
                                           "connecting")
        if not show_badge:
            # Keep the reserved width: an appearing pill must not shove the
            # unit label sideways or draw over it.
            self.status_badge.setText("")
            self.status_badge.setStyleSheet("background:transparent;")
        self.status_badge.setVisible(True)''')

# 2. scan hint: keep the original sentence, replace only the instruction
p = ROOT / 'alicat_console' / 'ui' / 'dialogs.py'
t = p.read_text(encoding='utf-8')
old2 = '''        help_label = QLabel(
            '<span style="color:#475467;">勾选需要<b>连接</b>的设备，取消勾选需要'
            '<b>断开</b>的设备；</span>'
            '<span style="color:#1D4ED8; font-weight:600;">点击“应用连接”</span>'
            '<span style="color:#475467;">会自动连接已勾选的、断开未勾选的。</span>'
        )'''
assert old2 in t, 'hint anchor'
new2 = '''        help_label = QLabel(
            '<span style="color:#475467;">扫描所有串口的 Unit A–Z，读取气体、'
            'P/T、流量、固件与控制变量。<br></span>'
            '<span style="color:#475467;">勾选需要<b>连接</b>的设备，取消勾选需要'
            '<b>断开</b>的设备；</span>'
            '<span style="color:#1D4ED8; font-weight:600;">点击“应用连接”</span>'
            '<span style="color:#475467;">会自动连接已勾选的、断开未勾选的。</span>'
        )'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')

# 3. a little more white space left of the toolbar's first item
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old3 = '''        lead = QWidget(toolbar)
        lead.setFixedWidth(14)'''
assert old3 in t, 'lead anchor'
new3 = '''        lead = QWidget(toolbar)
        lead.setFixedWidth(30)'''
t = t.replace(old3, new3, 1)
p.write_text(t, encoding='utf-8')
print('badge slot, hint text and toolbar lead updated')
