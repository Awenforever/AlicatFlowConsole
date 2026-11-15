        combo = FlatCombo()
        if not self.available_columns:
            # No workbook open: do not present a remembered column as if it
            # had been detected.  Keep its value so saving does not lose it.
            combo.addItem("尚未加载 Excel", "")
            combo.setEnabled(False)
        else:
            combo.addItem("未关联（不喂数据）", "")
            choices = list(self.available_columns)
            if m.column and m.column not in [c[0] for c in choices]:
                choices.append((m.column, m.header or m.column))
            for letter, header in choices:
                label = f"{letter} — {header}"
                if getattr(m, "auto_associated", False) and letter == m.column:
                    label += "（演示自动）"
                combo.addItem(label, letter)
            # A remembered column is not a binding: only select it when the
            # mapping is actually associated.
            index = 0
            if m.associated:
                index = max(0, combo.findData(m.column))
            combo.setCurrentIndex(index)