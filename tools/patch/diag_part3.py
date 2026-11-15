    # -- actions -------------------------------------------------------
    def _repairable(self) -> bool:
        return any(f.fix in ("restart", "reconnect", "port")
                   for f in self._findings)

    def _apply_fix(self, finding: Finding) -> None:
        if finding.fix == "port":
            self._apply_port_fix(finding.data.get("port_fix"))
        elif finding.fix in ("restart", "reconnect"):
            self._restart()
        elif finding.fix == "open_settings":
            if self._on_open_settings is not None:
                self._on_open_settings()
        elif finding.fix == "open_device":
            device_id = finding.data.get("device_id")
            if device_id and self._on_open_device is not None:
                self._on_open_device(device_id)
        self.refresh()

    def _apply_port_fix(self, port_fix) -> bool:
        if port_fix is None or not port_fix.new_port:
            return False
        target = next((p for p in self.cfg.ports if p.id == port_fix.port_id),
                      None)
        if target is None:
            return False
        target.port = port_fix.new_port
        if self._on_save_config is not None:
            self._on_save_config()
        if self.session is not None:
            try:
                self.session.log(
                    "INFO",
                    f"诊断修复：串口组 {port_fix.port_id} 的 "
                    f"{port_fix.old_port} 改为 {port_fix.new_port}。")
            except Exception:
                pass
        return True

    def _restart(self) -> None:
        if self._on_restart is not None:
            self._on_restart()
        elif self._on_reconnect is not None:
            self._on_reconnect()

    def auto_repair(self) -> None:
        """Fix what can be fixed without guessing, then reconnect."""
        fixed: list[str] = []
        for finding in self._findings:
            if finding.fix != "port":
                continue
            port_fix = finding.data.get("port_fix")
            if self._apply_port_fix(port_fix):
                fixed.append(f"{port_fix.old_port}→{port_fix.new_port}")
        self._restart()
        self.refresh()
        if fixed:
            self.summary.setText("已修复：" + "、".join(fixed) + "；正在重连…")
        else:
            self.summary.setText("已发起重连；没有可自动更正的端口。")

    # -- reports -------------------------------------------------------
    def _report_text(self) -> str:
        lines = [
            f"诊断报告  Alicat 多气体工况控制台 {__version__}",
            f"生成时间  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        ]
        snaps = self._snap_list()
        online = sum(1 for s in snaps if s.online)
        lines.append(f"设备      {online}/{len(snaps)} 在线")
        lines.append("")
        lines.append("== 问题 ==")
        if self._findings:
            for finding in self._findings:
                lines.append(f"[{finding.severity}] {finding.title}")
                if finding.detail:
                    lines.append(f"        {finding.detail}")
        else:
            lines.append("没有发现需要处理的问题。")
        lines.append("")
        lines.append("== 系统串口 ==")
        if self._ports:
            for info in self._ports:
                lines.append(
                    f"{info.get('device', '')} | {info.get('description', '')} | "
                    f"VID:PID={info.get('vid')}:{info.get('pid')} | "
                    f"S/N={info.get('serial_number', '')}")
        else:
            lines.append("未发现系统串口。")
        lines.append("")
        lines.append("== 设备 ==")
        lines.append(" | ".join(self.HEADERS))
        for row in range(self.device_table.rowCount()):
            values = [self.device_table.item(row, c).text()
                      if self.device_table.item(row, c) else ""
                      for c in range(len(self.HEADERS))]
            lines.append(" | ".join(values))
        lines.append("")
        lines.append("== 配置 ==")
        lines.append(config_as_json(self.cfg))
        return "\n".join(lines)

    def _copy_report(self) -> None:
        QGuiApplication.clipboard().setText(self._report_text())
        self.summary.setText("报告已复制到剪贴板")

    def _export_report(self) -> None:
        default = f"diagnostics-{datetime.now().strftime('%Y%m%d-%H%M%S')}.txt"
        path, _ = QFileDialog.getSaveFileName(
            self, "导出诊断报告", default, "文本文件 (*.txt)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(self._report_text())
            self.summary.setText(f"报告已保存：{path}")
        except OSError as exc:
            self.summary.setText(f"保存失败：{exc}")

    def _open_log_dir(self) -> None:
        folder = getattr(self.session, "dir", None)
        if folder is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
