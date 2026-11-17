    # -- zero / tare -----------------------------------------------------

    def tare_device(self, device_id: str, confirm_zero_flow: bool = False,
                    min_interval_s: float = 600.0) -> tuple[bool, str]:
        """Re-zero one flow sensor (device command $T, prefixed by the unit id).

        Taring writes EEPROM: Alicat documents that repeated tares in quick
        succession can wear it out, and that a tare taken while the device is
        controlling or flowing records a wrong zero.  Both conditions are
        enforced here rather than in the UI, so no other caller can skip them.

        Nothing is sent unless every guard passes.
        """
        device = next((d for d in self.cfg.devices if d.id == device_id), None)
        if device is None:
            return False, f"{device_id}: no such device"
        if self.read_only:
            return False, f"{device.label}: 只读安全模式，未执行零点校验。"
        if not self.connected:
            return False, f"{device.label}: 尚未连接，无法零点校验。"

        snap = self.snapshots.get(device.id)
        if snap is None or not snap.online:
            return False, f"{device.label}: 设备离线，无法零点校验。"

        last = self._tare_at.get(device.id)
        if last is not None and (time.monotonic() - last) < min_interval_s:
            wait_s = int(min_interval_s - (time.monotonic() - last))
            return False, (f"{device.label}: 距上次调零不足 {int(min_interval_s)} 秒，"
                           f"请等待 {wait_s} 秒（保护 EEPROM）。")

        # Guard 1: not controlling.  A non-zero setpoint means the loop is
        # driving the valve, and a tare would bake in a wrong zero.
        zero_tol = max(1e-9, 0.001 * max(device.full_scale, 0.0))
        if snap.setpoint is not None and abs(snap.setpoint) > zero_tol:
            return False, (f"{device.label}: 设定值为 {snap.setpoint:g}，未归零；"
                           "调零前必须先把设定值归零并停止控制。")

        # Guard 2: no flow.  A tare on a flowing sensor records flow as zero.
        flow_floor = max(1e-9, 0.01 * max(device.full_scale, 0.0))
        flows = [v for v in (snap.mass_flow, snap.volumetric_flow) if v is not None]
        if flows and max(abs(v) for v in flows) > flow_floor:
            return False, (f"{device.label}: 流量读数 {max(abs(v) for v in flows):g}，"
                           "不为零；调零前必须关断气源。")
        if not confirm_zero_flow:
            return False, f"{device.label}: 未确认零流量，已取消。"

        before = (snap.mass_flow, snap.pressure, snap.temperature)
        try:
            answer = self.bus.tare_device(device)
        except Exception as exc:
            self._log("ERROR", f"{device.label}: 调零被拒绝：{exc}")
            return False, f"{device.label}: 调零被拒绝：{exc}"
        self._tare_at[device.id] = time.monotonic()
        self._log("INFO",
                  f"{device.label}: 已发送调零命令 {build_tare(device.unit_id)}，"
                  f"设备应答 {answer!r}")

        after_snap = self._poll_one(device)
        if not after_snap.online:
            return True, (f"{device.label}: 调零命令已发送，但回读失败"
                          f"（{after_snap.error}）。")
        self._log("INFO",
                  f"{device.label}: 调零后流量 {after_snap.mass_flow!r}"
                  f"（调零前 {before[0]!r}），压力 {after_snap.pressure!r}，"
                  f"温度 {after_snap.temperature!r}。")
        return True, (f"{device.label}: 调零完成，调零后流量 "
                      f"{after_snap.mass_flow!r}，压力 {after_snap.pressure!r} PSIA。")

