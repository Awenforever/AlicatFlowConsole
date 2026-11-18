from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# action before 关于
old = '        self.action_about = QAction("关于", self)'
new = chr(10).join([
    '        self.action_help = QAction("帮助", self)',
    '        self.action_help.setIcon(icon("about"))',
    '        self.action_help.triggered.connect(self.show_help)',
    '        self.action_about = QAction("关于", self)',
])
assert old in t, 'about action anchor'
t = t.replace(old, new, 1)

# add it to the toolbar right before 关于
start = t.index('        toolbar.addAction(self.action_about)')
t = t[:start] + '        toolbar.addAction(self.action_help)' + chr(10) + t[start:]

# a show_help slot next to show_about
start2 = t.index('    def show_about(self)')
slot = chr(10).join([
    "    def show_help(self) -> None:",
    "        from .help_dialog import HelpDialog",
    "",
    "        dialog = HelpDialog(self)",
    "        dialog.exec()",
    "",
    "",
])
t = t[:start2] + slot + t[start2:]
p.write_text(t, encoding='utf-8')
print('help wired into the toolbar')