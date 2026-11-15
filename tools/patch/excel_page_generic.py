
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
target = root / "alicat_console" / "ui" / "dialogs.py"
text = target.read_text(encoding="utf-8")
start = text.index("        parse_card, parse_box = self._card(")
end = text.index("        layout.addWidget(parse_card)")
new = '''        parse_card, parse_box = self._card(
            "数据文件", "任何 Excel 都按同一套规则读：识别表头行，下面的行依次是一组工况")
        path = QLabel(self.cfg.excel.path or "尚未打开 Excel 文件")
        path.setObjectName("cardHint")
        path.setWordWrap(True)
        parse_box.addWidget(path)
        parse_box.addWidget(QLabel(
            "文件请从主窗口工具栏的「打开 Excel」加载或更换；这里只决定每台设备读哪一列。"))
'''
text = text[:start] + new + text[end:]
# kill the now-dead collect lines for the removed widgets
for line in (
    "        new.excel.layout = self.layout_combo.currentData() or \"auto\"\n",
    "        new.excel.header_token = self.header_token.text().strip()\n",
    "        new.excel.header_row = int(self.header_row.value())\n",
    "        new.excel.data_start_row = int(self.start_row.value())\n",
    "        new.excel.data_end_row = int(self.end_row.value()) or None\n",
    "        new.excel.pressure_column = self.pressure_col.text().strip().upper()\n",
    "        new.excel.mixture_column = self.mixture_col.text().strip().upper()\n",
    "        new.excel.sequence_column = self.sequence_col.text().strip().upper()\n",
    "        new.excel.condition_id_column = self.condition_col.text().strip().upper()\n",
):
    text = text.replace(line, "")
target.write_text(text, encoding="utf-8")
print("excel page simplified")
