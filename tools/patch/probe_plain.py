from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        probe = QFont("Microsoft YaHei UI")
        probe.setPixelSize(17)
        probe.setBold(True)'''
assert old in t, 'probe anchor'
new = '''        probe = QFont("Microsoft YaHei UI")
        probe.setPixelSize(17)
        # Not bold: the baseline measured the plain metrics and the weight was
        # applied by the stylesheet at paint time, so a bold probe added 5 px.
        probe.setBold(False)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('probe is not bold')