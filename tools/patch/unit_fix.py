
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\device_dialog.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# load through the data index, never through the display text
sub('''        self.unit_id_edit.setCurrentText((device.unit_id or "A").upper()[:1])''',
    '''        letter = (device.unit_id or "A").upper()[:1]
        # FlatCombo.setCurrentText only changes the painted text: the index and
        # the item data stay on the old value, which is how a saved device
        # silently turned into Unit A.
        index = self.unit_id_edit.findData(letter)
        self.unit_id_edit.setCurrentIndex(index if index >= 0 else 0)''')

# read what the operator actually sees
sub('''        unit_id = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
        dev = copy.deepcopy(device)''',
    '''        unit_id = str(self.unit_id_edit.currentText() or "").strip().upper()[:1]
        if not (unit_id and unit_id.isalpha()):
            unit_id = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
        dev = copy.deepcopy(device)''')

sub('''        unit_id = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
        label = self.label_edit.text().strip()''',
    '''        unit_id = str(self.unit_id_edit.currentText() or "").strip().upper()[:1]
        if not (unit_id and unit_id.isalpha()):
            unit_id = str(self.unit_id_edit.currentData() or "").strip().upper()[:1]
        label = self.label_edit.text().strip()''')
p.write_text(t, encoding='utf-8')
print('unit id reads the visible value')
