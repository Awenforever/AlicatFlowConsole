
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


sub('''        old_devices = list(self.cfg.devices)
        old_ports = list(self.cfg.ports)''',
    '''        old_devices = list(self.cfg.devices)
        old_ports = list(self.cfg.ports)
        # What is on the wire right now, so an apply that changes nothing new
        # does not tear the live session down.
        baud_by_port = {p.id: p.baud for p in old_ports}
        before_signature = {
            (d.unit_id.upper(), d.port_id, baud_by_port.get(d.port_id))
            for d in old_devices if d.enabled
        }''')

sub('''        self._append_log(
            "INFO",
            f"扫描选中 {len(new_devices)} 台设备；正在建立连接。",
        )
        self.connect_clicked()''',
    '''        self._append_log(
            "INFO",
            f"扫描选中 {len(new_devices)} 台设备；正在建立连接。",
        )
        baud_by_port = {p.id: p.baud for p in self.cfg.ports}
        after_signature = {
            (d.unit_id.upper(), d.port_id, baud_by_port.get(d.port_id))
            for d in self.cfg.devices if d.enabled
        }
        if self.connected and after_signature == before_signature:
            # Nothing on the wire changed: keep the healthy links, do not
            # reopen ports just because a dialog was accepted.
            self._append_log(
                "INFO",
                "设备与端口均未变化，保持现有连接不重连。",
            )
            self.show_toast("设备未变化，已保持现有连接", "info", 2600)
            return
        self.connect_clicked()''')

p.write_text(t, encoding='utf-8')
print('unchanged applies keep the live session')
