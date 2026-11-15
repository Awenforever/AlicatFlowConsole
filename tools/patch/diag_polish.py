
from pathlib import Path
root = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"
import pathlib
p = pathlib.Path(root) / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")

# ports table: show purpose and hide meaningless None:None
old = '''        self.port_table = QTableWidget(0, 4)
        use_rounded_scrollbars(self.port_table)
        self.port_table.setHorizontalHeaderLabels(
            ["端口", "描述", "VID:PID", "序列号"])'''
new = '''        self.port_table = QTableWidget(0, 5)
        use_rounded_scrollbars(self.port_table)
        self.port_table.setHorizontalHeaderLabels(
            ["端口", "描述", "VID:PID", "序列号", "用途"])'''
assert old in text
text = text.replace(old, new, 1)

old_fill = '''        self.port_table.setRowCount(len(self._ports))
        for row, info in enumerate(self._ports):
            values = (
                info.get("device", ""),
                info.get("description", ""),
                f"{info.get('vid')}:{info.get('pid')}",
                info.get("serial_number", ""),
            )'''
new_fill = '''        self.port_table.setRowCount(len(self._ports))
        owners: dict[str, str] = {}
        for port in self.cfg.ports:
            name = (port.port or "").strip().upper()
            if name:
                owners[name] = port.id
        for row, info in enumerate(self._ports):
            device = str(info.get("device", ""))
            vid, pid = info.get("vid"), info.get("pid")
            vidpid = (f"{vid:04X}:{pid:04X}"
                      if isinstance(vid, int) and isinstance(pid, int) else "—")
            purpose = owners.get(device.strip().upper(), "未使用")
            values = (
                device,
                info.get("description", ""),
                vidpid,
                info.get("serial_number", "") or "—",
                purpose,
            )'''
assert old_fill in text
text = text.replace(old_fill, new_fill, 1)

text = text.replace(
    "        self.tabs.addTab(self.port_table, \"串口\")", "        self.tabs.addTab(self.ports_page, \"串口\")", 1)

# wider device name column
text = text.replace(
    "        widths = [130, 44, 70, 46, 92, 74, 74, 66, 74, 66, 56, 66, 44, 66, 240]",
    "        widths = [176, 46, 74, 48, 96, 78, 78, 68, 78, 68, 58, 70, 46, 70, 220]",
    1)
p.write_text(text, encoding="utf-8")
print("polish applied")
