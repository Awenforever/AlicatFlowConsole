    def read_data_table(self, device: DeviceConfig,
                        timeout_ms: int = 420) -> list[str]:
        """Fetch the ??D* capability table (multi-line) for one device.

        This is the only identity source a GP07 device answers, and it carries
        each variable's engineering unit.  Slow by nature (~1.5 KB of text), so
        call it at connect time, not in the poll loop.
        """
        t = self._transport(device)
        return t.transact_lines(
            build_data_frame_query(device.unit_id),
            timeout_ms=timeout_ms, max_lines=44, quiet_ms=260,
        )

