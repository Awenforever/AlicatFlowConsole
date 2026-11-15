    # -- data ----------------------------------------------------------
    def _snap_list(self) -> list[Any]:
        value = self._snapshots
        if callable(value):
            try:
                return list(value())
            except Exception:
                return []
        return list(value or [])

    @staticmethod
    def _fmt(value: Any, digits: int = 3) -> str:
        return "—" if value is None else f"{float(value):.{digits}f}"

    def _system_ports(self) -> list[dict]:
        try:
            return list(list_serial_port_info())
        except Exception:
            return []

    def _log_tail(self) -> str:
        if self.session is None:
            return "本次运行没有日志目录。"
        path = getattr(self.session, "raw_path", None)
        if path is None or not path.exists():
            return f"尚未产生通信原帧。
{getattr(self.session, 'dir', '')}"
        size = path.stat().st_size
        with path.open("rb") as handle:
            handle.seek(max(0, size - 40000))
            data = handle.read().decode("utf-8", errors="replace")
        return f"{path}

{data or '尚未产生通信原帧。'}"

    # -- refresh -------------------------------------------------------
    def refresh(self) -> None:
        snaps = self._snap_list()
        self._ports = self._system_ports()
        connected = bool(snaps)
        self._findings = analyze(
            self.cfg, snaps, self._ports,
            connected=connected, read_only=False)
        self._fill_kpis(snaps)
        self._fill_issues()
        self._fill_devices(snaps)
        self._fill_ports()
        self.log_text.setPlainText(self._log_tail())
        self.config_text.setPlainText(config_as_json(self.cfg))
        self.summary.setText(
            "更新于 " + datetime.now().strftime("%H:%M:%S")
            + (f" · {len(snaps)} 台设备在采集" if snaps else " · 未连接"))
        self.repair_btn.setEnabled(self._repairable())

    def _fill_kpis(self, snaps: list[Any]) -> None:
        online = sum(1 for s in snaps if s.online)
        self.kpi_online.setText(f"{online}/{len(snaps)}" if snaps else "0/0")
        errors = sum(1 for f in self._findings if f.severity == SEVERITY_ERROR)
        warns = sum(1 for f in self._findings if f.severity == SEVERITY_WARN)
        self.kpi_issues.setText(f"{errors} 错误 · {warns} 警告")
        latencies = [s.latency_ms for s in snaps
                     if s.online and s.latency_ms is not None]
        self.kpi_latency.setText(
            f"{sum(latencies) / len(latencies):.0f} ms" if latencies else "—")
        self.kpi_ports.setText(str(len(self._ports)))

    def _clear_issues(self) -> None:
        while self.issues_box.count() > 1:          # keep the trailing stretch
            item = self.issues_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _fill_issues(self) -> None:
        self._clear_issues()
        if not self._findings:
            card = QFrame()
            card.setObjectName("diagCard")
            box = QVBoxLayout(card)
            box.setContentsMargins(16, 14, 16, 14)
            box.setSpacing(4)
            head = QLabel("没有发现需要处理的问题")
            head.setObjectName("issueTitle")
            box.addWidget(head)
            note = QLabel("连接、端口和配置都通过了当前检查。")
            note.setObjectName("issueDetail")
            box.addWidget(note)
            self.issues_box.insertWidget(0, card)
            return
        for index, finding in enumerate(self._findings):
            self.issues_box.insertWidget(index, self._issue_card(finding))

    def _issue_card(self, finding: Finding) -> QFrame:
        colour, tint, label = SEVERITY_STYLE.get(
            finding.severity, SEVERITY_STYLE[SEVERITY_INFO])
        card = QFrame()
        card.setObjectName("diagCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(12)
        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background:{colour}; border-radius:4px;")
        row.addWidget(dot, 0, Qt.AlignTop)
        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(8)
        title = QLabel(finding.title)
        title.setObjectName("issueTitle")
        top.addWidget(title)
        chip = QLabel(label)
        chip.setStyleSheet(
            f"background:{tint}; color:{colour}; border-radius:7px;"
            " padding:1px 8px; font-size:10.5px; font-weight:600;")
        top.addWidget(chip)
        top.addStretch(1)
        text_box.addLayout(top)
        if finding.detail:
            detail = QLabel(finding.detail)
            detail.setObjectName("issueDetail")
            detail.setWordWrap(True)
            text_box.addWidget(detail)
        row.addLayout(text_box, 1)
        if finding.fix_hint:
            action = QPushButton(finding.fix_hint)
            action.setObjectName("issueAction")
            action.clicked.connect(
                lambda _checked=False, target=finding: self._apply_fix(target))
            row.addWidget(action, 0, Qt.AlignVCenter)
        return card

    def _fill_devices(self, snaps: list[Any]) -> None:
        devices = {d.id: d for d in self.cfg.devices if d.enabled}
        self.device_table.setRowCount(len(snaps))
        for row, snap in enumerate(snaps):
            dev = devices.get(snap.device_id)
            port = "—"
            if dev:
                port = next(
                    (p.port.strip() or p.id for p in self.cfg.ports
                     if p.id == dev.port_id),
                    dev.port_id or "—",
                )
            mismatch = bool(
                dev and snap.gas and dev.gas and not gas_matches(dev.gas, snap.gas)
            )
            gas = snap.gas or (dev.gas if dev else "—")
            if mismatch:
                gas = f"{dev.gas} → {snap.gas}"
            dev_pct = "—"
            if snap.mass_flow is not None and snap.setpoint is not None:
                base = abs(snap.setpoint) if abs(snap.setpoint) > 1e-12 else 1.0
                dev_pct = f"{abs(snap.mass_flow - snap.setpoint) / base * 100:.2f}"
            status = ", ".join(snap.status) if snap.status else "—"
            if snap.error:
                status += f" / {snap.error}"
            values = [
                dev.label if dev else snap.device_id, snap.unit_id, port,
                "是" if snap.online else "否", gas,
                self._fmt(snap.setpoint), self._fmt(snap.mass_flow), dev_pct,
                self._fmt(snap.volumetric_flow),
                self._fmt(snap.pressure, 2), self._fmt(snap.temperature, 1),
                self._fmt(snap.latency_ms, 1),
                str(snap.retry_count), snap.firmware or "—", status,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column in (0, len(values) - 1):
                    item.setToolTip(snap.raw or str(value))
                if column == 3:
                    item.setForeground(QColor("#067647" if snap.online
                                               else "#B42318"))
                self.device_table.setItem(row, column, item)

    def _fill_ports(self) -> None:
        self.port_table.setRowCount(len(self._ports))
        for row, info in enumerate(self._ports):
            values = (
                info.get("device", ""),
                info.get("description", ""),
                f"{info.get('vid')}:{info.get('pid')}",
                info.get("serial_number", ""),
            )
            for column, value in enumerate(values):
                self.port_table.setItem(row, column,
                                        QTableWidgetItem(str(value or "")))
        stale = [f for f in self._findings if f.fix == "port"]
        if stale:
            self.port_note.setText(
                f"{len(stale)} 个串口组的 COM 口在这台机器上不存在，可点上方「一键修复」。")
            self.port_note.setStyleSheet("font-size:11.5px; color:#B54708;")
        elif self._ports:
            self.port_note.setText(f"共 {len(self._ports)} 个系统串口。")
            self.port_note.setStyleSheet("font-size:11.5px; color:#667085;")
        else:
            self.port_note.setText("没有枚举到系统串口；请检查 USB 连接。")
            self.port_note.setStyleSheet("font-size:11.5px; color:#B54708;")
