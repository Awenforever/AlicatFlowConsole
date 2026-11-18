from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'diagnostics_dialog.py'
t = p.read_text(encoding='utf-8')

old = "        root.addWidget(self._build_tabs(), 1)"
new = "\n".join([
    "        root.addWidget(self._build_tabs(), 1)",
    "        # The link-check result belongs in the window: a modal box opened",
    "        # behind this dialog, so pressing 链路自检 looked like it did",
    "        # nothing at all.",
    "        self.link_panel = QPlainTextEdit()",
    "        self.link_panel.setReadOnly(True)",
    "        self.link_panel.setFont(_mono_font(10))",
    "        self.link_panel.setVisible(False)",
    "        self.link_panel.setMaximumHeight(190)",
    "        root.addWidget(self.link_panel)",
])
assert old in t, "root anchor"
t = t.replace(old, new, 1)

old2 = "\n".join([
    "        self.link_btn.setEnabled(False)",
    "        self.link_btn.setText(\"自检中…\")",
])
new2 = old2 + "\n" + "\n".join([
    "        self.link_panel.setPlainText(\"正在自检串口，约需 5-10 秒…\")",
    "        self.link_panel.setVisible(True)",
])
assert old2 in t, "start anchor"
t = t.replace(old2, new2, 1)

start = t.index('        dialog = QMessageBox(self)')
end = t.index('        dialog.exec()', start) + len('        dialog.exec()')
replacement = "\n".join([
    "        self.link_panel.setPlainText(text)",
    "        self.link_panel.setVisible(True)",
    "        verdict = \"全部正常\" if payload.get(\"ok\") else \"有端口未通过\"",
    "        self.summary.setText(\"链路自检：\" + verdict)",
])
t = t[:start] + replacement + t[end:]
p.write_text(t, encoding='utf-8')
print('T22 inline result applied')