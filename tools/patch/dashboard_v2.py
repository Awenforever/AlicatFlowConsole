    def _build_dashboard(self) -> QFrame:
        """Permanent configuration summary for the devices, above the tabs.

        In a settings window the operator needs three facts per channel: which
        device it is, whether it is online, and whether it is bound to an Excel
        column.  Live flow values belong to the main window, not here.
        """
        card = QFrame()
        card.setObjectName("dashboardStrip")
        row = QVBoxLayout(card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("设备与数据源")
        title.setObjectName("cardTitle")
        head.addWidget(title)
        self._dash_hint = QLabel("")
        self._dash_hint.setObjectName("cardHint")
        head.addWidget(self._dash_hint)
        head.addStretch(1)
        add = QPushButton("添加设备")
        remove = QPushButton("删除设备")
        remove.setEnabled(False)
        head.addWidget(add)
        head.addWidget(remove)
        row.addLayout(head)

        columns = ("设备", "Unit", "串口", "来源列", "满量程", "状态", "")
        header = QHBoxLayout()
        header.setSpacing(10)
        for index, name in enumerate(columns):
            label = QLabel(name)
            label.setObjectName("dashColumn")
            if index == 0:
                header.addWidget(label, 1)
            elif index == len(columns) - 1:
                label.setFixedWidth(56)
                header.addWidget(label)
            else:
                label.setFixedWidth(84)
                header.addWidget(label)
        row.addLayout(header)

        self._dash_rows_layout = QVBoxLayout()
        self._dash_rows_layout.setContentsMargins(0, 0, 0, 0)
        self._dash_rows_layout.setSpacing(0)
        row.addLayout(self._dash_rows_layout)
        self._dash_rows: list[QWidget] = []

        def add_device() -> None:
            fn = getattr(self, "_add_device_fn", None)
            if fn is not None:
                fn()
                self._refresh_dashboard()

        def remove_device() -> None:
            fn = getattr(self, "_remove_device_fn", None)
            if fn is not None:
                fn()
                self._refresh_dashboard()

        add.clicked.connect(add_device)
        remove.clicked.connect(remove_device)
        self._dash_remove_btn = remove
        return card

    def _refresh_dashboard(self) -> None:
        while self._dash_rows_layout.count():
            item = self._dash_rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._dash_rows = []
        table = getattr(self, "device_table", None)
        if table is None:
            return
        mappings = {m.device_id: m for m in self.cfg.excel.mappings}
        bound = 0
        online = 0
        for row in range(table.rowCount()):
            def text(col: int) -> str:
                item = table.item(row, col)
                return item.text() if item else ""
            device_id = text(0)
            mapping = mappings.get(device_id)
            is_bound = bool(mapping and mapping.associated and mapping.column)
            bound += 1 if is_bound else 0
            snap = None
            if self._snapshot_for is not None:
                try:
                    snap = self._snapshot_for(device_id)
                except Exception:
                    snap = None
            is_online = bool(getattr(snap, "online", False))
            online += 1 if is_online else 0
            self._dash_rows_layout.addWidget(
                self._dashboard_row(row, device_id, text, mapping, is_bound,
                                    is_online))
        total = table.rowCount()
        self._dash_hint.setText(
            "{} 台 · 已绑定来源列 {} · 在线 {}".format(total, bound, online))
        self._dash_remove_btn.setEnabled(total > 1)

    def _dashboard_row(self, row: int, device_id: str, text, mapping,
                       is_bound: bool, is_online: bool) -> QWidget:
        holder = QFrame()
        holder.setObjectName("dashRow")
        line = QHBoxLayout(holder)
        line.setContentsMargins(8, 6, 8, 6)
        line.setSpacing(10)
        name = QLabel(text(1) or device_id)
        name.setObjectName("dashName")
        line.addWidget(name, 1)
        for width, value in ((84, text(4) or "?"),
                             (84, text(3) or "—"),
                             (84, mapping.column if is_bound else "未绑定"),
                             (84, "{} {}".format(text(6) or "—", text(5) or "")).strip()),
                             (84, "在线" if is_online else "离线")):
            label = QLabel(str(value))
            label.setObjectName("dashValue" if not (width == 84 and value == "未绑定")
                                else "dashWarn")
            label.setFixedWidth(width)
            line.addWidget(label)
        edit = QPushButton("设置")
        edit.setObjectName("dashAction")
        edit.setFixedWidth(56)
        edit.setCursor(Qt.PointingHandCursor)
        edit.clicked.connect(lambda _checked=False, dev=device_id: self._edit_device(dev))
        line.addWidget(edit)
        holder.mousePressEvent = lambda _event, r=row: self._select_dashboard_row(r)
        return holder
