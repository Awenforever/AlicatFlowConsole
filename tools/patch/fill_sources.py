    def _fill_sources(self) -> None:
        mapped = self.mapping is not None
        current = self.mapping.column if mapped else ""
        associated = bool(self.mapping.associated) if mapped else False
        auto = bool(getattr(self.mapping, "auto_associated", False)) if mapped else False
        self.source_combo.clear()
        if not self.available_columns:
            # No workbook is open, so there is nothing to bind to.  Showing a
            # remembered column from an old file looked like the dialog had
            # guessed a source; keep the saved value untouched instead.
            self.source_combo.addItem("尚未加载 Excel", current if associated else "")
            self.source_combo.setCurrentIndex(0)
            self.source_combo.setEnabled(False)
            return
        self.source_combo.setEnabled(True)
        self.source_combo.addItem("未关联（不喂数据）", "")
        choices = list(self.available_columns)
        if current and current not in [letter for letter, _header in choices]:
            header = self.mapping.header if self.mapping else current
            choices.append((current, header or f"列 {current}"))
        for letter, header in choices:
            label = f"{letter} — {header}"
            if auto and associated and letter == current:
                label += "（演示自动）"
            self.source_combo.addItem(label, letter)
        # Only an association the operator (or demo mode, marked as such) made
        # counts; a remembered letter alone is not a binding.
        index = 0
        if associated and current:
            index = max(0, self.source_combo.findData(current))
        self.source_combo.setCurrentIndex(index)