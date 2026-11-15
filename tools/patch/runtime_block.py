    def _build_runtime(self) -> QWidget:
        """Live memory and buffer state, plus the operator's reset switch."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        stats = (self._stats_provider or (lambda: {}))()
        level_text = {"ok": "正常", "warn": "偏高（已降频）",
                      "shed": "过高（已停止曲线采集）",
                      "exit": "超限"}.get(stats.get("level"), "正常")
        card, box = self._card("运行状态", "本进程的内存与缓冲")
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        rows = [
            ("当前内存", "{:.0f} MB".format(stats.get("memory_mb", 0)),
             "本次峰值", "{:.0f} MB".format(stats.get("peak_mb", 0))),
            ("工作集", "{:.0f} MB".format(stats.get("working_set_mb", 0)),
             "轮询周期", "{} ms".format(stats.get("poll_ms", 0))),
            ("曲线点数", str(stats.get("trend_points", 0)),
             "日志条数", str(stats.get("log_rows", 0))),
            ("内存状态", level_text, "", ""),
        ]
        for row, (k1, v1, k2, v2) in enumerate(rows):
            for column, (key, value) in enumerate(((k1, v1), (k2, v2))):
                if not key:
                    continue
                tag = QLabel(key)
                tag.setObjectName("fieldLabel")
                val = QLabel(str(value))
                val.setObjectName("readbackValue")
                grid.addWidget(tag, row, column * 2, Qt.AlignRight | Qt.AlignVCenter)
                grid.addWidget(val, row, column * 2 + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        box.addLayout(grid)
        box.addWidget(QLabel(
            "超过 1.5 GB 记一条告警并把轮询降到 1 Hz；超过 2.5 GB 停止曲线采集。"))

        reset = QPushButton("重置缓冲")
        reset.setToolTip("清空曲线历史与日志视图，内存状态回到正常")
        reset.clicked.connect(self.reset_buffers_requested.emit)
        row_box = QHBoxLayout()
        row_box.addWidget(reset)
        row_box.addStretch(1)
        box.addLayout(row_box)
        layout.addWidget(card)
        layout.addStretch(1)
        return w
