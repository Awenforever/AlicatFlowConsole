    def _build_display(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        card, box = self._card("视图", "列表与网格共用的显示规则")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        grid.setColumnMinimumWidth(0, 110)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        def field(row: int, column: int, label: str, widget: QWidget) -> None:
            tag = QLabel(label)
            tag.setObjectName("fieldLabel")
            grid.addWidget(tag, row, column, Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(widget, row, column + 1)

        self.gauge_tolerance = QDoubleSpinBox()
        self.gauge_tolerance.setRange(0.1, 50.0)
        self.gauge_tolerance.setDecimals(1)
        self.gauge_tolerance.setSuffix(" %")
        self.gauge_tolerance.setValue(self.cfg.ui_gauge_tolerance_pct)

        self.trend_window = QSpinBox()
        self.trend_window.setRange(20, 300)
        self.trend_window.setSuffix(" s")
        self.trend_window.setValue(int(self.cfg.ui_trend_window_s))

        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)
        box.addLayout(grid)
        box.addWidget(QLabel(
            "满刻度假定为流量计满量程；实际值在容差内用设备身份色，超出时变暗，只有告警才用红色。"))
        layout.addWidget(card)
        layout.addStretch(1)
        return w
