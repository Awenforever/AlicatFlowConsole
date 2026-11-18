
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "diagnostics_dialog.py"
text = p.read_text(encoding="utf-8")

# imports
old = "from PySide6.QtCore import Qt, QTimer"
new = "from PySide6.QtCore import Qt, QThread, QTimer, Signal"
assert old in text, "qtcore anchor"
text = text.replace(old, new, 1)

# button next to 零点校验
old2 = """        self.tare_btn = QPushButton("零点校验")"""
new2 = """        self.link_btn = QPushButton("链路自检")
        self.link_btn.setToolTip(
            "逐个串口做底层体检：适配器身份、能否打开、被动监听、逐台轮询，"
            "并把收到的字节以十六进制记录。")
        self.link_btn.clicked.connect(self._start_link_check)
        row.addWidget(self.link_btn)
        self.tare_btn = QPushButton("零点校验")"""
assert old2 in text, "button anchor"
text = text.replace(old2, new2, 1)

# handler
old3 = """    def _selected_device_id(self) -> str:"""
new3 = '''    def _start_link_check(self) -> None:
        if getattr(self, "_link_thread", None) is not None:
            return
        self.link_btn.setEnabled(False)
        self.link_btn.setText("自检中…")
        self._link_thread = LinkCheckThread(self.cfg, self)
        self._link_thread.report_ready.connect(self._on_link_report)
        self._link_thread.finished.connect(self._on_link_done)
        self._link_thread.start()

    def _on_link_done(self) -> None:
        self.link_btn.setEnabled(True)
        self.link_btn.setText("链路自检")
        thread = getattr(self, "_link_thread", None)
        self._link_thread = None
        if thread is not None:
            thread.deleteLater()

    def _on_link_report(self, payload) -> None:
        text = format_link_report(payload)
        if payload.get("error"):
            text += "\\n\\n自检本身出错：" + payload["error"]
        # Keep the artefact: a report someone can paste into a ticket.
        try:
            from ..config import logs_dir
            import json

            path = logs_dir() / "link-check.json"
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                            encoding="utf-8")
            text += f"\\n\\n报告已保存：{path}"
        except Exception:
            pass
        dialog = QMessageBox(self)
        dialog.setWindowTitle("链路自检")
        dialog.setIcon(QMessageBox.Information if payload.get("ok")
                       else QMessageBox.Warning)
        dialog.setText("链路正常" if payload.get("ok")
                       else "没有设备应答")
        dialog.setDetailedText(text)
        dialog.setInformativeText(text.splitlines()[0] if text else "")
        dialog.exec()

    def _selected_device_id(self) -> str:'''
assert old3 in text, "handler anchor"
text = text.replace(old3, new3, 1)
p.write_text(text, encoding="utf-8")
print("link check button wired into diagnostics")
