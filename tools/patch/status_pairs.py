from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "components.py"
text = p.read_text(encoding="utf-8")
# one gap between an icon and its text, everywhere in the footer
pairs = [
    ("        self.health_icon = self._icon_label(\"check_circle\", \"#12B76A\", 15)\n"
     "        row.addWidget(self.health_icon)\n"
     "        row.addSpacing(7)\n"
     "        self.condition_title = QLabel(\"尚未加载工况\")\n"
     "        self.condition_title.setObjectName(\"statusStrong\")\n"
     "        row.addWidget(self.condition_title)",
     "        self.condition_title = QLabel(\"尚未加载工况\")\n"
     "        self.condition_title.setObjectName(\"statusStrong\")\n"
     "        self.health_icon = self._icon_label(\"check_circle\", \"#12B76A\", 15)\n"
     "        row.addWidget(self._pair(self.health_icon, self.condition_title, 6))"),
    ("        self.pressure_icon = self._icon_label(\"pressure\", \"#3B82F6\", 14)\n"
     "        row.addWidget(self.pressure_icon)\n"
     "        row.addSpacing(5)\n"
     "        self.pressure_label = QLabel(\"压力 —\")\n"
     "        self.pressure_label.setObjectName(\"statusText\")\n"
     "        row.addWidget(self.pressure_label)",
     "        self.pressure_label = QLabel(\"压力 —\")\n"
     "        self.pressure_label.setObjectName(\"statusText\")\n"
     "        self.pressure_icon = self._icon_label(\"pressure\", \"#3B82F6\", 14)\n"
     "        row.addWidget(self._pair(self.pressure_icon, self.pressure_label))"),
    ("        self.mode_icon = self._icon_label(\"mode\", \"#8B5CF6\", 14)\n"
     "        row.addWidget(self.mode_icon)\n"
     "        row.addSpacing(5)\n"
     "        self.mode_label = QLabel(\"模式: 实际设备\")\n"
     "        self.mode_label.setObjectName(\"statusModePill\")\n"
     "        row.addWidget(self.mode_label)",
     "        self.mode_label = QLabel(\"模式: 实际设备\")\n"
     "        self.mode_label.setObjectName(\"statusModePill\")\n"
     "        self.mode_icon = self._icon_label(\"mode\", \"#8B5CF6\", 14)\n"
     "        row.addWidget(self._pair(self.mode_icon, self.mode_label))"),
    ("        self.device_icon = self._icon_label(\"device\", \"#0E9384\", 14)\n"
     "        row.addWidget(self.device_icon)\n"
     "        row.addSpacing(5)\n"
     "        self.conn_pill = QLabel(\"●\")\n"
     "        self.conn_pill.setStyleSheet(\"color:#98A2B3; font-size:9px;\")\n"
     "        self.conn_pill.setVisible(False)\n"
     "        self.device_label = QLabel(\"在线设备 0/0\")\n"
     "        self.device_label.setObjectName(\"statusText\")\n"
     "        row.addWidget(self.device_label)",
     "        self.conn_pill = QLabel(\"●\")\n"
     "        self.conn_pill.setStyleSheet(\"color:#98A2B3; font-size:9px;\")\n"
     "        self.conn_pill.setVisible(False)\n"
     "        self.device_label = QLabel(\"在线设备 0/0\")\n"
     "        self.device_label.setObjectName(\"statusText\")\n"
     "        self.device_icon = self._icon_label(\"device\", \"#0E9384\", 14)\n"
     "        row.addWidget(self._pair(self.device_icon, self.device_label))"),
    ("        self.hold_icon = self._icon_label(\"clock\", \"#7A5AF8\", 13)\n"
     "        row.addWidget(self.hold_icon)\n"
     "        row.addSpacing(5)\n"
     "        self.hold_label = QLabel(\"当前工况 —\")\n"
     "        self.hold_label.setObjectName(\"statusPill\")\n"
     "        row.addWidget(self.hold_label)",
     "        self.hold_label = QLabel(\"当前工况 —\")\n"
     "        self.hold_label.setObjectName(\"statusPill\")\n"
     "        self.hold_icon = self._icon_label(\"clock\", \"#7A5AF8\", 13)\n"
     "        row.addWidget(self._pair(self.hold_icon, self.hold_label))"),
]
for old, new in pairs:
    if old not in text:
        raise SystemExit("pair not found: " + old.splitlines()[0][:60])
    text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("footer pairs rebuilt")