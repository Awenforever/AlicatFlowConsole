from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new, count=1):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, count)


# role mark
sub("        self.role_emoji = RoleEmoji()",
    """        self.role_emoji = RoleEmoji()
        self._scaled(lambda s: self.role_emoji.setFixedSize(
            self._px(23, s), self._px(25, s)))""")

# gas button type scales with the card
sub('''        self.gas_button.setStyleSheet(
            "QToolButton#gasButton { border:none; background:transparent;"
            " font-weight:700; font-size:17px; color:#182235; padding:0 1px; }"''',
    '''        self._scaled(lambda s: self.gas_button.setStyleSheet(
            "QToolButton#gasButton { border:none; background:transparent;"
            f" font-weight:700; font-size:{round(17 * s, 1)}px;"
            " color:#182235; padding:0 1px; }"
            "QToolButton#gasButton:hover { color:#316CF4; }"))''')

# the three header buttons
sub("        self.source_btn.setFixedSize(20, 20)",
    """        self._scaled(lambda s: self.source_btn.setFixedSize(
            self._px(20, s), self._px(20, s)))""")
sub("        self.source_btn.setIconSize(QSize(15, 15))",
    """        self._scaled(lambda s: self.source_btn.setIconSize(
            QSize(self._px(15, s), self._px(15, s))))""")
sub("        self.settings_btn.setIconSize(QSize(15, 15))",
    """        self._scaled(lambda s: self.settings_btn.setIconSize(
            QSize(self._px(15, s), self._px(15, s))))""")
sub("        self.settings_btn.setFixedSize(20, 20)",
    """        self._scaled(lambda s: self.settings_btn.setFixedSize(
            self._px(20, s), self._px(20, s)))""")

p.write_text(t, encoding='utf-8')
print('header metrics hooked')