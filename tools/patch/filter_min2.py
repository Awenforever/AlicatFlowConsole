from pathlib import Path
root = Path("E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """        self.device_search.addAction(icon("search", "#98A2B3", 14),
                                     QLineEdit.LeadingPosition)
        self.device_search.textChanged.connect(self._apply_device_filters)
        frow.addWidget(self.device_search, 1)"""
new = """        self.device_search.addAction(icon("search", "#98A2B3", 14),
                                     QLineEdit.LeadingPosition)
        self.device_search.textChanged.connect(self._apply_device_filters)
        # The filter row decides the panel minimum width.  Left at their
        # natural size the three combos plus the placeholder asked for about
        # 690 px, which the splitter could not honour next to the condition
        # table; the row then overflowed and the search box fell off the panel.
        for combo in (self.device_filter, self.status_filter, self.role_filter):
            combo.setMinimumWidth(88)
            combo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.device_search.setMinimumWidth(72)
        frow.addWidget(self.device_search, 1)"""
assert old in text, "filter anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("filter row can shrink")