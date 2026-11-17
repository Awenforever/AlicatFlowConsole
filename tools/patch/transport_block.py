    def transact_lines(self, command: str, timeout_ms: int | None = None,
                       max_lines: int = 40, quiet_ms: int = 220) -> list[str]:
        """Read a multi-line answer (the ??D* capability table).

        Devices that lack VE/LV/LS still answer ??D*, and that table is the
        authoritative source for their units and ranges.  transact() stops at
        the first CR and would truncate it; this reads until the line goes
        quiet.
        """
        if self.read_only and not is_read_only_command(command):
            raise ReadOnlyViolation(
                f"只读安全模式禁止写入命令：{command!r}。"
            )
        timeout_s = max(0.05, (timeout_ms or self.cfg.timeout_ms) / 1000.0)
        lines: list[str] = []
        with self._lock:
            try:
                if not self.is_open:
                    self.open()
                assert self.ser is not None
                self.ser.reset_input_buffer()
                self._log("TX", command)
                self.ser.write((command + "\r").encode("ascii", errors="strict"))
                self.ser.flush()
                while len(lines) < max_lines:
                    try:
                        line = self._read_line(timeout_s)
                    except TransportError:
                        break
                    if line:
                        lines.append(line)
                        self._log("RX", line)
                    # The device streams the table back to back; a short quiet
                    # window is all that is needed to know it has finished.
                    deadline = time.monotonic() + max(0.02, quiet_ms / 1000.0)
                    while time.monotonic() < deadline:
                        if self.ser.in_waiting:
                            break
                        time.sleep(0.01)
                    else:
                        break
                return lines
            except (TransportError, serial.SerialException, OSError) as exc:
                self.last_error = str(exc)
                if not lines:
                    raise TransportError(f"命令 {command!r} 失败：{exc}") from exc
                return lines

