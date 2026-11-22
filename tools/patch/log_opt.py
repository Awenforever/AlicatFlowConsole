
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'log_panel.py'
t = p.read_text(encoding='utf-8')

# 1) running counts
old = '''        self.entries: list[LogEntry] = []'''
assert old in t
t = t.replace(old, '''        self.entries: list[LogEntry] = []
        self._counts = {"ALL": 0, "COND": 0, "INFO": 0, "WARN": 0, "ERROR": 0}
        self._tabs_state = None
        self._styled_filter = None''', 1)

# 2) increment on append, decrement on trim
old = '''        self.entries.append(entry)
        if len(self.entries) > self.max_entries:'''
assert old in t
t = t.replace(old, '''        self.entries.append(entry)
        self._counts["ALL"] += 1
        if level in self._counts:
            self._counts[level] += 1
        if len(self.entries) > self.max_entries:''', 1)

old = '''            for old in dropped:
                self._drop_row(old)'''
assert old in t
t = t.replace(old, '''            for old in dropped:
                self._counts["ALL"] -= 1
                if old.level in self._counts:
                    self._counts[old.level] -= 1
                self._drop_row(old)''', 1)

# 3) clear resets counts
old = '''    def clear(self) -> None:
        self.entries.clear()'''
assert old in t
t = t.replace(old, '''    def clear(self) -> None:
        self.entries.clear()
        self._counts = {"ALL": 0, "COND": 0, "INFO": 0, "WARN": 0, "ERROR": 0}
        self._tabs_state = None''', 1)

# 4) update_tabs uses running counts and skips unchanged work
start = t.index('''        counts = {
            "ALL": len(self.entries), "COND": 0, "INFO": 0,
            "WARN": 0, "ERROR": 0,
        }''')
end = t.index('''    def clear(self) -> None:''')
new = '''        counts = self._counts
        labels = {
            "ALL": "全部", "COND": "工况", "INFO": "信息",
            "WARN": "告警", "ERROR": "错误",
        }
        state = (self.filter, tuple(counts[key] for key in labels))
        if state == self._tabs_state:
            return
        self._tabs_state = state
        restyle = self._styled_filter != self.filter
        self._styled_filter = self.filter
        for key, button in self.tab_buttons.items():
            text = f"{labels[key]} {counts[key]}"
            if button.text() != text:
                button.setText(text)
            button.setToolTip("")
            button.setChecked(key == self.filter)
            if restyle:
                button.setStyleSheet(
                    "background:#D6E6FF; color:#0B4FD8; font-weight:700;"
                    " border:none; border-radius:10px; padding:2px 7px;"
                    " font-size:10.8px;"
                    if key == self.filter else
                    "background:#F6F8FB; color:#667085; font-weight:600;"
                    " border:none; border-radius:10px; padding:2px 7px;"
                    " font-size:10.8px;"
                )

'''
t = t[:start] + new + t[end:]

# 5) row frame style moves to the one-time container stylesheet
old = '''        row.setStyleSheet(
            "QFrame#logRow { background:transparent; border:none; }"
            "QFrame#logRow:hover { background:#F8FAFC; }"
        )'''
assert old in t
t = t.replace(old, '', 1)

old = '''        self._content.setStyleSheet("QWidget#logContent { background:#FFFFFF; }")'''
assert old in t
t = t.replace(old, '''        self._content.setStyleSheet(
            "QWidget#logContent { background:#FFFFFF; }"
            "QFrame#logRow { background:transparent; border:none; }"
            "QFrame#logRow:hover { background:#F8FAFC; }"
        )''', 1)
p.write_text(t, encoding='utf-8')
print('log append path optimised')
