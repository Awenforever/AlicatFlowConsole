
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
    '''        self.port_table = QTableWidget(len(self.cfg.ports), 6)
        self.port_table.setHorizontalHeaderLabels([
            "ID", "COM 口", "波特率", "VID", "PID", "USB 序列号",
        ])''',
    '''        self.port_table = QTableWidget(len(self.cfg.ports), 7)
        self.port_table.setHorizontalHeaderLabels([
            "ID", "COM 口", "波特率", "VID", "PID", "USB 序列号", "协议",
        ])''')

sub('alicat_console/ui/dialogs.py',
    '''            for column, value in enumerate((p.id, p.port, p.baud, p.vid,
                                           p.pid, p.serial_number)):
                item = _item(value)
                item.setTextAlignment(Qt.AlignCenter)
                self.port_table.setItem(row, column, item)''',
    '''            for column, value in enumerate((p.id, p.port, p.baud, p.vid,
                                           p.pid, p.serial_number)):
                item = _item(value)
                item.setTextAlignment(Qt.AlignCenter)
                self.port_table.setItem(row, column, item)
            combo = QComboBox()
            combo.addItems(["ASCII", "Modbus"])
            combo.setCurrentText("Modbus"
                                 if getattr(p, "protocol", "ascii").lower() == "modbus"
                                 else "ASCII")
            combo.view().setStyleSheet(POPUP_STYLE)
            self.port_table.setCellWidget(row, 6, combo)''')

# collect: add protocol
t = read('alicat_console/ui/dialogs.py')
assert 'ports.append(PortConfig(' in t
old = '''            ports.append(PortConfig(
                id=pid,
                port=text(1),
                baud=int(float(text(2) or "19200")),
                vid=text(3), pid=text(4), serial_number=text(5),
            ))'''
assert old in t
new = '''            combo = self.port_table.cellWidget(row, 6)
            protocol = "modbus" if (combo is not None
                                    and combo.currentText().lower() == "modbus") else "ascii"
            ports.append(PortConfig(
                id=pid,
                port=text(1),
                baud=int(float(text(2) or "19200")),
                vid=text(3), pid=text(4), serial_number=text(5),
                protocol=protocol,
            ))'''
t = t.replace(old, new, 1)
write('alicat_console/ui/dialogs.py', t)
print('protocol selector in settings')
