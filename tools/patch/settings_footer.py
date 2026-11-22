
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


sub('alicat_console/ui/dialogs.py',
    '''        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.apply_btn = buttons.addButton("应用", QDialogButtonBox.ApplyRole)
        self.apply_btn.clicked.connect(self.apply_changes)
        buttons.button(QDialogButtonBox.Ok).setText("保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)''',
    '''        # Same footer order as the device dialog: 取消 · 应用 · 保存.
        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("ghost")
        self.apply_btn.clicked.connect(self.apply_changes)
        footer.addWidget(self.apply_btn)
        save = QPushButton("保存")
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self.accept)
        footer.addWidget(save)
        layout.addLayout(footer)''')
print('settings footer unified')
