
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = ROOT / "alicat_console" / "ui" / "main_window.py"
t = p.read_text(encoding="utf-8")

# feed samples from the existing snapshot handler
old = """    def on_snapshots(self, snapshots: list[DeviceSnapshot]) -> None:"""
new = """    def set_auto_step(self, enabled: bool) -> None:
        \"\"\"Arm or disarm automatic advance between timed conditions.\"\"\"
        self._auto_step = bool(enabled)
        if enabled:
            self._append_log(
                "INFO", "已开启自动步进：每个工况按 Excel 保温列自动推进。")
            if self._dwell_recorder is None:
                self._maybe_start_dwell(self.current_index)
        else:
            self._append_log("INFO", "已关闭自动步进；当前工况继续保温。")

    def _maybe_start_dwell(self, index: int | None) -> None:
        \"\"\"Start the hold window for the condition that just applied.\"\"\"
        if index is None or index < 0 or index >= len(self.conditions):
            return
        condition = self.conditions[index]
        seconds = float(condition.dwell_seconds or 0.0)
        if seconds <= 0:
            return
        rows = {d.id: d for d in self.cfg.devices}
        recorder = SummaryRecorder(condition.display_name, seconds)
        for device_id, target in (condition.targets or {}).items():
            device = rows.get(device_id)
            recorder.window(
                device_id,
                unit_id=getattr(device, "unit_id", "") if device else "",
                unit=getattr(device, "unit", "") if device else "",
                target=target,
            )
        self._dwell_recorder = recorder
        self._dwell_condition = condition.display_name
        self._dwell_seconds = seconds
        self._dwell_deadline = time.monotonic() + seconds
        self._feed_dwell_samples()
        self._dwell_timer.start(int(seconds * 1000))
        self._dwell_ticker.start()
        self._update_dwell_status()

    def _feed_dwell_samples(self) -> None:
        recorder = self._dwell_recorder
        if recorder is None:
            return
        for device_id, window in recorder.windows.items():
            snap = self._last_snapshots.get(device_id)
            if snap is None or not snap.online:
                continue
            recorder.add_sample(
                device_id, snap.mass_flow, snap.setpoint,
                unit_id=snap.unit_id, unit=window.unit, target=window.target)

    def _update_dwell_status(self) -> None:
        if self._dwell_recorder is None:
            return
        remaining = max(0, int(round(self._dwell_deadline - time.monotonic())))
        self._status_detail = (
            f"保温 {self._dwell_condition} · 剩余 {remaining}s"
            f" · 已采样 {self._dwell_sample_count()}")
        self._refresh_status()

    def _dwell_sample_count(self) -> int:
        recorder = self._dwell_recorder
        if recorder is None:
            return 0
        return max((w.count for w in recorder.windows.values()), default=0)

    def _finish_dwell(self) -> None:
        recorder = self._dwell_recorder
        self._dwell_ticker.stop()
        if recorder is None:
            return
        self._dwell_recorder = None
        self._feed_dwell_samples()
        rows = recorder.rows()
        elapsed = max(0.0, float(recorder.seconds))
        if rows:
            try:
                self.session.condition_summary(
                    recorder.condition_name, rows, elapsed)
            except Exception as exc:  # noqa: BLE001 - logging must not break runs
                self._append_log("WARN", f"稳态摘要写入失败：{exc}")
            for row in rows:
                self._append_log(
                    "INFO",
                    f"{row['condition']} · {row['device_id']}: "
                    f"均值 {row['mean']:g}（{row['samples']} 点，"
                    f"{elapsed:g}s，极差 {row['max'] - row['min']:g}）")
        else:
            self._append_log(
                "WARN", f"{recorder.condition_name}: 保温期间没有采到样本。")
        if self._auto_step and not self.read_only:
            next_index = (self.current_index if self.applied_index is None
                          else self.current_index + 1)
            if 0 <= next_index < len(self.conditions):
                self.select_index(next_index)
                self.apply_current()
            else:
                self._append_log("INFO", "自动步进：已到最后一个工况。")
                self._auto_step = False
                if hasattr(self, "auto_step_btn"):
                    self.auto_step_btn.setChecked(False)

    def on_snapshots(self, snapshots: list[DeviceSnapshot]) -> None:"""
assert old in t
t = t.replace(old, new, 1)

# feed samples inside the handler right after it records snapshots
old = """    def on_snapshots(self, snapshots: list[DeviceSnapshot]) -> None:
        self._last_snapshots = {s.device_id: s for s in snapshots}"""
new = """    def on_snapshots(self, snapshots: list[DeviceSnapshot]) -> None:
        self._last_snapshots = {s.device_id: s for s in snapshots}
        if self._dwell_recorder is not None:
            self._feed_dwell_samples()"""
assert old in t
t = t.replace(old, new, 1)

# start a hold window after a successful apply
old = """            self._status_detail = detail
            self._set_state("ready", f"已生效 {result.duration_ms:.0f} ms")"""
new = """            self._status_detail = detail
            self._set_state("ready", f"已生效 {result.duration_ms:.0f} ms")
            self._maybe_start_dwell(target_index)"""
assert old in t
t = t.replace(old, new, 1)
p.write_text(t, encoding="utf-8")
print("dwell runtime wired")
