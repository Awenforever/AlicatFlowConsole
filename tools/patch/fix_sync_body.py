
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

head = "    def _sync_pending_to_source(self) -> bool:\n"
start = text.index(head) + len(head)
end = text.index("    def _on_source_file_changed", start)

new_body = r'''        if not self._pending_edits:
            return True
        path = (self.workbook.path if self.workbook else self.cfg.excel.path) or ""
        if not path:
            self._append_log("ERROR", "链接同步失败：没有 Excel 文件路径。")
            return False
        count = len(self._pending_edits)
        source = Path(path)
        if self._source_is_locked(source):
            self._append_log(
                "ERROR",
                "链接同步已跳过：文件正被 Excel 打开。请先保存并关闭该文件。",
            )
            self._status_detail = "源 Excel 正被占用，未写入"
            self._refresh_status()
            return False
        try:
            wb = openpyxl.load_workbook(
                path, data_only=False, keep_vba=path.lower().endswith(".xlsm"))
        except Exception as exc:
            self._append_log("ERROR", f"链接同步失败（读取源文件）：{exc}")
            return False

        # A formula cell keeps its formula but loses the cached result when
        # openpyxl saves, so our own data_only reader would see a blank until
        # Excel recalculates.  Say so instead of silently blanking a column.
        formulas = []
        for (sheet, row, letter) in self._pending_edits:
            if sheet not in wb.sheetnames:
                continue
            cell = wb[sheet].cell(row=row,
                                  column=column_index_from_string(letter))
            if isinstance(cell.value, str) and cell.value.startswith("="):
                formulas.append(f"{sheet} {letter}{row}")

        target = source
        if formulas:
            preview = "、".join(formulas[:6])
            box = QMessageBox(self)
            box.setWindowTitle("该列是公式")
            box.setIcon(QMessageBox.Icon.Warning)
            box.setText(
                f"这次要写入的 {len(formulas)} 个单元格是公式：\n\n{preview}\n\n"
                "写回原文件后，公式结果要等 Excel 重新计算才可见。")
            overwrite = box.addButton("写入原文件",
                                      QMessageBox.ButtonRole.DestructiveRole)
            copy_btn = box.addButton("写入副本",
                                     QMessageBox.ButtonRole.AcceptRole)
            box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(copy_btn)
            box.exec()
            clicked = box.clickedButton()
            if clicked is overwrite:
                target = source
            elif clicked is copy_btn:
                target = source.with_name(f"{source.stem}.alicat{source.suffix}")
            else:
                self._append_log(
                    "INFO", "链接同步已取消，表格里的修改仍保留在本次会话。")
                return False

        backup = self._backup_source(target if target.exists() else source)
        applied = []
        try:
            for (sheet, row, letter), raw in self._pending_edits.items():
                if sheet not in wb.sheetnames:
                    continue
                number, status = _parse_number(raw)
                if status == "ok":
                    value = number
                elif status == "blank":
                    value = None
                else:
                    value = raw
                cell = wb[sheet].cell(row=row,
                                      column=column_index_from_string(letter))
                applied.append(f"{sheet} R{row} {letter}: {cell.value} -> {raw}")
                cell.value = value
            wb.save(target)
        except Exception as exc:
            self._append_log("ERROR", f"链接同步失败（表 → Excel）：{exc}")
            return False
        try:
            self._source_expected_mtime = os.path.getmtime(target)
        except OSError:
            self._source_expected_mtime = None
        self._pending_edits.clear()
        self._source_sync_guard = time.monotonic() + 1.0
        detail = "；".join(applied[:20])
        if len(applied) > 20:
            detail += f"；等共 {len(applied)} 处"
        self._append_log(
            "INFO",
            f"链接同步：表 → {target.name}，{count} 处修改（{detail}）"
            + (f"；写入前已备份 {backup.name}" if backup else ""),
        )
        return True

'''
text = text[:start] + new_body + text[end:]
p.write_text(text, encoding="utf-8")
print("body fixed")
