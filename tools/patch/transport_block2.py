    def transact_lines(self, command: str, timeout_ms: int | None = None,
                       max_lines: int = 44, quiet_ms: int = 260) -> list[str]:
        """Read a multi-line answer (the ??D* capability table).

        Devices that lack VE/LV/LS still answer ??D*, and that table is the
        authoritative source for their units and ranges.  It must not go
        through _read_line: that helper stops at the first CR (truncating the
        table) and drops the byte that follows a terminator (which is the
        first character of the next row).
        """
        if self.read_only and not is_read_only_command(command):
            raise ReadOnlyViolation(
                f"只读安全模式禁止写入命令：{command!r}。"
            )
        timeout_s = max(0.05, (timeout_ms or self.cfg.timeout_ms) / 1000.0)
        quiet_s = max(0.02, quiet_ms / 1000.0)
        with self._lock:
            if not self.is_open:
                self.open()
            assert self.ser is not None
            try:
                self.ser.reset_input_buffer()
                self._log("TX", command)
                self.ser.write((command + "\r").encode("ascii", errors="strict"))
                self.ser.flush()
                buf = bytearray()
                started = time.monotonic()
                last_rx = 0.0
                while True:
                    waiting = self.ser.in_waiting
                    if waiting:
                        buf.extend(self.ser.read(waiting))
                        last_rx = time.monotonic()
                        if len(buf) > 65536:
                            raise TransportError("数据表响应过长，疑似串口噪声")
                        continue
                    now = time.monotonic()
                    # Finished when the device has gone quiet after sending
                    # something, or when the overall budget is spent.
                    if buf and (now - last_rx) >= quiet_s:
                        break
                    if not buf and (now - started) >= timeout_s:
                        raise TransportError(
                            f"等待响应超时（{timeout_s:.2f}s）")
                    time.sleep(0.01)
                text = buf.decode("ascii", errors="replace")
                lines = [row.strip() for row in re.split(r"[\r\n]+", text)]
                lines = [row for row in lines if row]
                if not lines:
                    raise TransportError("设备返回空响应")
                for row in lines:
                    self._log("RX", row)
                return lines[:max_lines]
            except (TransportError, serial.SerialException, OSError) as exc:
                self.last_error = str(exc)
                raise TransportError(f"命令 {command!r} 失败：{exc}") from exc

