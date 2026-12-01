"""Qt worker thread: all serial I/O happens here, never on the UI thread."""
from __future__ import annotations

import atexit
import os
import weakref
import queue
import time
from typing import Any

from PySide6.QtCore import QThread, Signal

from .linkwatch import LinkWatchdog
from .engine import Engine
from .models import AppConfig, ApplyResult, ShutResult, link_health
from .session import SessionLogger
from .simulator import SimulatorBus


# Every worker that has ever started.  A window that rebuilds its worker can
# drop the old reference, and Qt aborts the whole process at exit when a
# QThread is destroyed while still running ("QThread: Destroyed while thread
# is still running").  Stopping what is left at interpreter shutdown turns
# that abort into an orderly stop.
_LIVE_WORKERS: "weakref.WeakSet[EngineWorker]" = weakref.WeakSet()


def _stop_live_workers() -> None:
    for worker in list(_LIVE_WORKERS):
        try:
            worker.stop()
            worker.wait(3000)
        except Exception:
            pass


atexit.register(_stop_live_workers)


class EngineWorker(QThread):
    connected = Signal(object)          # ConnectionResult
    snapshots_changed = Signal(object)  # list[DeviceSnapshot]
    apply_finished = Signal(object)     # ApplyResult
    shut_finished = Signal(object)      # ShutResult
    scan_finished = Signal(object)      # list[dict]
    manual_finished = Signal(bool, str)
    units_finished = Signal(str, bool, str)
    gas_finished = Signal(str, bool, str)  # device_id, ok, message
    tare_finished = Signal(str, bool, str)   # device_id, ok, message
    state_changed = Signal(str, str)    # state, message
    log = Signal(str, str)              # level, message

    def __init__(self, cfg: AppConfig, session: SessionLogger,
                 demo: bool = False, read_only: bool = False, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.session = session
        self.demo = demo
        self.read_only = read_only
        self.engine: Engine | None = None
        self._queue: queue.PriorityQueue = queue.PriorityQueue()
        self._seq = 0
        self._stopping = False
        _LIVE_WORKERS.add(self)
        self._connected = False
        self._poll_failures = 0
        self._poll_error = ""
        self._last_poll = 0.0
        self._watchdog = LinkWatchdog(threshold_s=3.0)
        self._current_condition = ""
        self._busy = False
        self._connect_attempts = 0
        self._next_connect_retry = 0.0
        self.last_result: ApplyResult | None = None
        self.last_shut: ShutResult | None = None

    def _submit(self, priority: int, action: str, payload: Any = None) -> None:
        self._seq += 1
        self._queue.put((priority, self._seq, action, payload))

    def connect_devices(self) -> None:
        self._connect_attempts = 0
        self._next_connect_retry = 0.0
        self._submit(20, "connect")

    def reconnect_devices(self) -> None:
        self._submit(5, "reconnect")

    def apply(self, condition) -> None:
        self._current_condition = condition.display_name
        self._submit(10, "apply", condition)

    def shut(self) -> None:
        self._submit(0, "shut")

    def set_read_only(self, flag: bool) -> None:
        """Ask the serial thread to flip its write latch; no reconnect."""
        self.read_only = bool(flag)
        self._submit(25, "readonly", bool(flag))

    def manual_setpoint(self, device_id: str, value: float) -> None:
        self._submit(12, "manual", (device_id, value))

    def tare(self, device_id: str) -> None:
        self._submit(4, "tare", (device_id,))

    def change_gas(self, device_id: str, gas: str) -> None:
        self._submit(9, "gas", (device_id, gas))

    def change_units(self, device_id: str, unit: str) -> None:
        self._submit(14, "units", (device_id, unit))

    def scan(self) -> None:
        self._submit(30, "scan")

    def disconnect_devices(self) -> None:
        self._submit(40, "disconnect")

    def stop(self) -> None:
        self._stopping = True
        self._submit(100, "stop")

    def run(self) -> None:  # noqa: C901 - worker dispatch
        try:
            if self.demo:
                # Demo runs deliberately include the excursions a real rig
                # produces, so the alarm and 异常 visuals can actually be
                # seen.  Automated smokes set ALICAT_SIM_ANOMALY=0 to stay
                # deterministic.
                rate = 0.0 if os.environ.get("ALICAT_SIM_ANOMALY", "1") == "0" else 0.02
                bus = SimulatorBus(self.cfg.devices, read_only=self.read_only,
                                   anomaly_rate=rate)
            else:
                from .bus_select import make_bus

                bus = make_bus(self.cfg, read_only=self.read_only,
                               raw_logger=self.session.raw)
            if getattr(self.cfg, "io_daemon", False) and not self.demo:
                from .daemon_client import DaemonEngine

                self.engine = DaemonEngine(
                    host=getattr(self.cfg, "io_daemon_host", "127.0.0.1"),
                    port=getattr(self.cfg, "io_daemon_port", 8767),
                    read_only=self.read_only)
            else:
                self.engine = Engine(self.cfg, bus, log_cb=self._engine_log,
                                     read_only=self.read_only)
        except Exception as exc:
            self.log.emit("ERROR", f"初始化失败：{exc}")
            self.state_changed.emit("fault", "初始化失败")
            return

        interval = max(0.1, self.cfg.safety.poll_interval_ms / 1000.0)
        while not self._stopping:
            try:
                _, _, action, payload = self._queue.get(timeout=0.1)
            except queue.Empty:
                now = time.monotonic()
                if not self._connected and now >= self._next_connect_retry:
                    # No manual connect button: the supervisor retries the
                    # transport itself, not only individual device polls.
                    self._busy = True
                    try:
                        self._do_connect()
                    finally:
                        self._busy = False
                    continue
                if self._connected and (now - self._last_poll) >= interval:
                    try:
                        self._do_poll()
                        if getattr(self, "_poll_failures", 0):
                            count = self._poll_failures
                            self._poll_failures = 0
                            self._poll_error = ""
                            self.log.emit(
                                "INFO", f"轮询恢复（此前连续失败 {count} 次）。")
                    except Exception as exc:
                        text = str(exc)
                        self._poll_failures = getattr(self, "_poll_failures", 0) + 1
                        if text != getattr(self, "_poll_error", ""):
                            # A different failure is a new event; an identical
                            # one repeating every poll is the same outage and
                            # must not fill the log with a thousand copies.
                            self._poll_error = text
                            self.log.emit(
                                "WARN",
                                f"轮询异常：{text}（相同错误只记一次，恢复时汇总）")
                continue

            if action == "stop":
                break
            self._busy = True
            try:
                if action == "connect":
                    self._do_connect()
                elif action == "reconnect":
                    self._do_reconnect()
                elif action == "disconnect":
                    self._do_disconnect()
                elif action == "apply":
                    self._do_apply(payload)
                elif action == "shut":
                    self._do_shut()
                elif action == "readonly":
                    self._do_read_only(payload)
                elif action == "manual":
                    self._do_manual(payload)
                elif action == "gas":
                    self._do_gas(payload)
                elif action == "units":
                    self._do_units(payload)
                elif action == "tare":
                    self._do_tare(payload)
                elif action == "scan":
                    self._do_scan()
            except Exception as exc:
                self.log.emit("ERROR", f"工作线程异常：{exc}")
                self.state_changed.emit("fault", str(exc))
            finally:
                self._busy = False
            if self._connected:
                self._do_poll()

        try:
            if self.engine:
                self.engine.disconnect()
        except Exception:
            pass
        self._connected = False

    def _engine_log(self, level: str, message: str) -> None:
        # Only the signal: the window writes the line to events.csv when it
        # appends it to the log panel.  Writing it here as well put every
        # engine message in the file twice, nine milliseconds apart.
        self.log.emit(level, message)

    def _do_connect(self) -> None:
        # The supervisor retry branch and a queued "connect" can both fire
        # during start-up; a second connect re-opened every port and reset
        # the zero window, which is why each zero line appeared twice.
        if self.engine is not None and getattr(self.engine, "connected", False):
            return
        assert self.engine is not None
        was_attempt = self._connect_attempts
        self.state_changed.emit("connecting", "正在连接设备…")
        try:
            result = self.engine.connect()
        except Exception as exc:
            from .models import ConnectionResult
            result = ConnectionResult(False, f"连接异常：{exc}", [], [str(exc)])
        if not hasattr(result, "connected"):
            # A proxy that answered with a bare value must not kill the worker:
            # report what came back instead of raising AttributeError.
            from .models import ConnectionResult as _CR

            self.log.emit("ERROR",
                          f"连接返回类型异常：{type(result).__name__} {result!r}")
            result = _CR(False, f"连接返回类型异常：{type(result).__name__}",
                         [], [])
        self._connected = result.connected
        # No session.event here: the engine already logs this message and the
        # window persists engine log lines, so writing it again put every
        # connection line in events.csv twice (12 ms apart).
        for snap in result.snapshots:
            self.session.measurement("connect", snap)
        self.connected.emit(result)
        self.snapshots_changed.emit(result.snapshots)
        if result.connected:
            self._connect_attempts = 0
            self._next_connect_retry = 0.0
            if was_attempt:
                self.log.emit(
                    "INFO", f"自动连接恢复成功（此前失败 {was_attempt} 次）。"
                )
            state, online, total = link_health(result.snapshots)
            self.state_changed.emit(state, result.message)
            if total and online == 0:
                self.log.emit(
                    "WARN",
                    "串口已打开但没有设备响应；将继续按设备进行轮询重试。",
                )
        else:
            self._connect_attempts += 1
            delay = min(30.0, 2.0 ** min(self._connect_attempts, 5))
            self._next_connect_retry = time.monotonic() + delay
            self.log.emit(
                "WARN",
                f"自动连接失败（第 {self._connect_attempts} 次）：{result.message}；"
                f"{delay:.0f}s 后重试。",
            )
            self.state_changed.emit("fault", result.message)

    def _do_reconnect(self) -> None:
        assert self.engine is not None
        self.state_changed.emit("connecting", "正在重新连接…")
        result = self.engine.reconnect()
        self._connected = result.connected
        self.session.event(
            "INFO" if result.connected else "ERROR",
            "重新连接：" + result.message,
        )
        for snap in result.snapshots:
            self.session.measurement("reconnect", snap)
        self.connected.emit(result)
        self.snapshots_changed.emit(result.snapshots)
        if result.connected:
            state, online, total = link_health(result.snapshots)
            self.state_changed.emit(state, result.message)
        else:
            self.state_changed.emit("fault", result.message)

    def _do_disconnect(self) -> None:
        if self.engine:
            self.engine.disconnect()
        self._connected = False
        self.session.event("INFO", "已断开连接。")
        self.state_changed.emit("disconnected", "已断开")
        self.snapshots_changed.emit([])

    def _do_poll(self) -> None:
        assert self.engine is not None
        self._last_poll = time.monotonic()
        try:
            snaps = self.engine.poll_all()
        except Exception as exc:
            self.log.emit("WARN", f"轮询异常：{exc}")
            return
        # No event row per poll: it wrote 4.4 rows a second into the
        # file operators are asked to send us, burying the real events.
        self._poll_count = getattr(self, "_poll_count", 0) + 1
        for snap in snaps:
            self.session.measurement(self._current_condition, snap)
        # One line when a unit goes silent and one when it answers again: a
        # flaky unit otherwise leaves no trace beyond a grey card.
        for level, message in self._watchdog.observe(snaps):
            self.log.emit(level, message)
        self.snapshots_changed.emit(snaps)

    def _do_apply(self, condition) -> None:
        assert self.engine is not None
        self.state_changed.emit("applying", f"正在应用 {condition.display_name}…")
        result = self.engine.apply_condition(condition)
        self.last_result = result
        self.session.event(
            "INFO" if result.success else "ERROR",
            result.message,
            condition.display_name,
        )
        for entry in result.entries:
            self.session.event(
                "INFO" if result.success else "ERROR",
                f"target={entry.target} readback={entry.readback} "
                f"actual={entry.actual} status={entry.status} error={entry.error}",
                condition.display_name, entry.device_id,
            )
        self.apply_finished.emit(result)
        self.snapshots_changed.emit(self.engine.snapshot_list())
        if result.success:
            self.state_changed.emit("ready", result.message)
        else:
            self.state_changed.emit("fault", result.message)

    def _do_tare(self, payload) -> None:
        assert self.engine is not None
        device_id = payload[0]
        ok, message = self.engine.tare_device(device_id, confirm_zero_flow=True)
        self.tare_finished.emit(device_id, ok, message)
        self.snapshots_changed.emit(self.engine.snapshot_list())

    def _do_gas(self, payload) -> None:
        device_id, gas = payload
        assert self.engine is not None
        ok, message = self.engine.change_gas(device_id, gas)
        self.gas_finished.emit(device_id, ok, message)
        self.snapshots_changed.emit(self.engine.snapshot_list())

    def _do_units(self, payload) -> None:
        assert self.engine is not None
        device_id, unit = payload
        ok, message = self.engine.change_units(device_id, unit)
        self.units_finished.emit(device_id, ok, message)
        self.snapshots_changed.emit(self.engine.snapshot_list())

    def _do_read_only(self, flag: bool) -> None:
        if self.engine is not None:
            self.engine.set_read_only(bool(flag))
        self.log.emit(
            "INFO",
            "已切换到只读模式（链路保持不变）。" if flag else
            "已退出只读模式（链路保持不变）。",
        )

    def _do_manual(self, payload) -> None:
        assert self.engine is not None
        device_id, value = payload
        ok, message = self.engine.manual_setpoint(device_id, value)
        self.manual_finished.emit(ok, message)
        self.snapshots_changed.emit(self.engine.snapshot_list())

    def _do_shut(self) -> None:
        assert self.engine is not None
        self.state_changed.emit("shutting", "正在全部归零…")
        result = self.engine.shut_all()
        self.last_shut = result
        self.session.event(
            "INFO" if result.success else "ERROR", result.message, "SHUT"
        )
        self.shut_finished.emit(result)
        self.snapshots_changed.emit(self.engine.snapshot_list())
        self.state_changed.emit(
            "shut" if result.success else "fault", result.message
        )

    def _do_scan(self) -> None:
        assert self.engine is not None
        self.state_changed.emit("scanning", "正在扫描 A–Z…")
        try:
            found = self.engine.scan()
        finally:
            self.state_changed.emit("ready" if self._connected else "disconnected",
                                    "扫描完成")
        self.scan_finished.emit(found)
