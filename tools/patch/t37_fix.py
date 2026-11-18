from pathlib import Path
p = Path('alicat_console/ui/help_dialog.py')
t = p.read_text(encoding='utf-8')
bad = '            heading.setStyleSheet("font-size:12px; font-weight:600; '
i = t.index(bad)
marker = 'color:#475467; padding-bottom:2px;")'
j = t.index(marker, i)
end = j + len(marker)
good = '            heading.setStyleSheet("font-size:12px; font-weight:600; color:#475467; padding-bottom:2px;")'
t = t[:i] + good + t[end:]
p.write_text(t, encoding='utf-8')
print('repaired')