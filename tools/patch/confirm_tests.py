
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "tests" / "test_round22.py"
text = p.read_text(encoding="utf-8")

helper = '''    def _confirm(self, answer: bool = True):
        """Answer the header-confirmation box without opening a real dialog."""
        from unittest import mock
        from PySide6.QtWidgets import QMessageBox
        button = (QMessageBox.StandardButton.Yes if answer
                  else QMessageBox.StandardButton.No)
        return mock.patch.object(QMessageBox, "question", return_value=button)

'''
anchor = "    def test_a_declared_unit_is_written_to_the_instrument(self):"
text = text.replace(anchor, helper + anchor, 1)

text = text.replace(
    '        notes = MainWindow._declared_from_header(\n'
    '            host, device, "C2H4 (SLPM)", column="E", interactive=False\n'
    '        )',
    '        with self._confirm():\n'
    '            notes = MainWindow._declared_from_header(\n'
    '                host, device, "C2H4 (SLPM)", column="E"\n'
    '            )')
text = text.replace(
    '        MainWindow._declared_from_header(\n'
    '            host, device, "CH4 (SLPM)", column="E", interactive=False)',
    '        with self._confirm():\n'
    '            MainWindow._declared_from_header(\n'
    '                host, device, "CH4 (SLPM)", column="E")')
text = text.replace(
    '        MainWindow._declared_from_header(hosts, device, "气体", column="F")',
    '        with self._confirm():\n'
    '            MainWindow._declared_from_header(hosts, device, "气体", column="F")')
text = text.replace(
    '        MainWindow._declared_from_header(host, device, "流量", column="G")',
    '        with self._confirm():\n'
    '            MainWindow._declared_from_header(host, device, "流量", column="G")')
p.write_text(text, encoding="utf-8")
print("tests use confirm helper")
