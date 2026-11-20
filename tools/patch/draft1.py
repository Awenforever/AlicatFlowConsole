
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\device_dialog.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# 1. draft storage
sub('''        self.result_device: DeviceConfig | None = None
        self.result_mapping: MappingConfig | None = None''',
    '''        self.result_device: DeviceConfig | None = None
        self.result_mapping: MappingConfig | None = None
        # One draft per device: switching chips must never lose what was typed
        # on the previous one, and saving must never write one device's form
        # into another.
        self._drafts: dict[str, DeviceConfig] = {}
        self._draft_mappings: dict[str, MappingConfig] = {}
        self._dirty: list[str] = []
        self.result_devices: list[DeviceConfig] = []
        self.result_mappings: list[MappingConfig] = []''')

# 2. apply button left of 保存
sub('''        self.save_btn = QPushButton("保存")
        self.save_btn.setObjectName("primary")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self.accept)
        footer.addWidget(self.save_btn)''',
    '''        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("ghost")
        self.apply_btn.setToolTip("把当前这一页写进草稿，切换设备不会丢")
        self.apply_btn.clicked.connect(self.apply_current)
        footer.addWidget(self.apply_btn)
        self.save_btn = QPushButton("保存")
        self.save_btn.setObjectName("primary")
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self.accept)
        footer.addWidget(self.save_btn)''')
p.write_text(t, encoding='utf-8')
print('draft fields and apply button added')
