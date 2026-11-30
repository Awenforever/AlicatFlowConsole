"""Alarm semantics: ramp vs run-away, alert band, and log mirroring."""
import os
import sys
import types
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

from alicat_console.models import DeviceConfig, DeviceSnapshot  # noqa: E402
from alicat_console.ui.view_state import (  # noqa: E402
    SettleTracker, build_device_view_state,
)

APP = QApplication.instance() or QApplication([])

DEVICE = DeviceConfig(
    id="d1", label="CH4 主路", gas="CH4", unit="SCCM", full_scale=500.0,
    decimals=3, unit_id="A", port_id="COM9", role="fuel",
    # A bore is part of a real channel; without it the card (correctly)
    # reports that velocity and Reynolds cannot be computed.
    pipe_diameter_mm=3.18,
)


def snapshot(actual, setpoint=475.0, gas="CH4", status=()):
    return DeviceSnapshot(device_id="d1", unit_id="A", online=True,
                          setpoint=setpoint, mass_flow=actual, gas=gas,
                          status=list(status))


class SettleTrackerTests(unittest.TestCase):
    def test_a_normal_ramp_is_never_reported_as_a_fault(self):
        tracker = SettleTracker(settle_s=3.0)
        actual, now, alarms = 0.0, 0.0, 0
        for _ in range(40):                      # 10 s at 4 Hz
            deviation = abs(actual - 475.0) / 475.0 * 100.0
            phase = tracker.update(now, 475.0, deviation, 2.0)
            state = build_device_view_state(
                DEVICE, snapshot(actual), None, None, 2.0, settle=phase
            )
            self.assertEqual(state.alarms, ())
            # A large overshoot during the ramp is still not a fault, but the
            # operator asked for a visible note instead of a silent red dial;
            # the tone is warn (not error) so it never counts as a failure.
            self.assertIn(state.status_tone, ("ok", "warn"))
            alarms += len(state.alarms)
            actual += (475.0 - actual) * 0.28
            now += 0.25
        self.assertEqual(alarms, 0)
        self.assertEqual(phase, "converged")

    def test_a_runaway_reading_is_reported_while_still_in_the_window(self):
        tracker = SettleTracker(settle_s=3.0)
        now, first = 0.0, None
        for step in range(30):
            actual = 475.0 + step * 4.0          # climbing away from target
            deviation = abs(actual - 475.0) / 475.0 * 100.0
            phase = tracker.update(now, 475.0, deviation, 2.0)
            state = build_device_view_state(
                DEVICE, snapshot(actual), None, None, 2.0, settle=phase
            )
            if state.alarms and first is None:
                first = (now, phase, state.flow_state)
            now += 0.25
        self.assertIsNotNone(first)
        self.assertEqual(first[1], "diverging")
        self.assertIn(first[2], ("drift", "alarm"))
        self.assertLess(first[0], 3.0)           # before the settle window ends

    def test_settling_state_has_no_deviation_alarm(self):
        state = build_device_view_state(
            DEVICE, snapshot(300.0), None, None, 2.0, settle="settling"
        )
        self.assertEqual(state.alarms, ())
        self.assertEqual(state.flow_state, "settling")
        # A large settling deviation is no longer silent: it stays out of the
        # red alarm list but the badge says what is happening.
        self.assertTrue(state.status_text.startswith("调整中"))
        self.assertEqual(state.status_tone, "warn")

    def test_stale_settle_phase_still_reports_the_deviation(self):
        state = build_device_view_state(
            DEVICE, snapshot(300.0), None, None, 2.0, settle="failed"
        )
        self.assertEqual(state.flow_state, "alarm")
        self.assertTrue(any("流量偏差" in item for item in state.alarms))


class AlertBandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alicat_console.app import APP_STYLE
        from tests.legacy.legacy_device_card import DeviceCard

        APP.setStyle("Fusion")
        APP.setStyleSheet(APP_STYLE)
        cls.DeviceCard = DeviceCard
        os.environ.setdefault(
            "ALICAT_FLOW_CONSOLE_HOME",
            os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "runtime-cardtest"),
        )

    @staticmethod
    def _finish_animation(card):
        """Jump the alert animation to its end (processEvents never advances
        animations in a headless test loop)."""
        anim = card._alert_anim
        if anim is not None and anim.state() == anim.State.Running:
            anim.setCurrentTime(anim.duration())
        APP.processEvents()

    def _card(self, mode, size):
        card = self.DeviceCard(DEVICE, 0, view_mode=mode)
        if mode == "grid":
            card.resize(*size)
            card.set_grid_height(size[1])
        else:
            card.resize(*size)
        for value in (300.0, 380.0, 440.0, 470.0, 475.0):
            card.update_snapshot(snapshot(value), 475.0)
            APP.processEvents()
        card.show()
        APP.processEvents()
        return card

    def test_alert_expands_the_card_only_while_it_is_shown(self):
        for mode, size in (("list", (520, 0)), ("grid", (340, 260))):
            with self.subTest(mode=mode):
                card = self._card(mode, size)
                quiet = card.height()
                # The slot exists from the start in BOTH views: no alert means
                # no coloured alert, not a missing band.  A list row fills the
                # reserved strip with the derived physics of the running point.
                if mode == "grid":
                    self.assertFalse(card.alert.isVisible())
                if mode == "list":
                    # The reserved row is permanent; only its text changes.
                    self.assertFalse(card.alert_band.isHidden())
                    self.assertEqual(card.alert_band.height(),
                                     card.ALERT_RESERVE)
                else:
                    # A tile has no layout row to reserve: its strip is an
                    # overlay that only exists while there is something to say.
                    self.assertTrue(card.alert_band.isHidden())
                card.update_snapshot(snapshot(475.0, status=("ADC",)), 475.0)
                self.assertIsNotNone(card._alert_anim)
                self.assertEqual(card._alert_anim.state(),
                                 card._alert_anim.State.Running)
                self._finish_animation(card)
                self.assertEqual(card._alert_extent, 1.0)
                self.assertTrue(card.alert.fullText())
                grown = card.height() - quiet
                # Neither view may change its height for an alert: a tile uses
                # the gap under the setpoint, a list row uses the blank band
                # it already reserves above the bottom padding.
                self.assertEqual(grown, 0)
                self.assertTrue(card.alert.isVisible())
                band = card.alert_band.geometry()
                self.assertLessEqual(band.bottom() + 1, card.height())
                card.update_snapshot(snapshot(475.0), 475.0)
                self._finish_animation(card)
                if mode == "grid":
                    # Nothing left to say: the overlay collapses.
                    self.assertEqual(card._alert_extent, 0.0)
                    self.assertFalse(card.alert.isVisible())
                else:
                    # The alarm is gone; the strip may now carry the running
                    # point, or go quiet when the meter reports no P/T.  What
                    # must not change is the reserved row and the card height.
                    self.assertFalse(card.alert_band.isHidden())
                    self.assertEqual(card.alert_band.height(),
                                     card.ALERT_RESERVE)
                self.assertEqual(card.height(), quiet)
                card.deleteLater()

    def _pressurised(self, actual=475.0, setpoint=475.0):
        """A flowing meter that also reports pressure and temperature."""
        return DeviceSnapshot(device_id="d1", unit_id="A", online=True,
                              setpoint=setpoint, mass_flow=actual,
                              volumetric_flow=actual * 0.944,
                              pressure=14.81, temperature=21.0,
                              gas="CH4")

    def test_list_band_shows_the_running_point_when_there_is_no_alarm(self):
        card = self._card("list", (520, 0))
        card.update_snapshot(self._pressurised(), 475.0)
        self._finish_animation(card)
        text = card.alert.fullText()
        self.assertIn("标况", text)
        # Information, not a fault: the neutral blue, never the amber alarm.
        self.assertIn("#EEF4FF", card.alert.styleSheet())
        self.assertNotIn("#FEF3E2", card.alert.styleSheet())
        card.deleteLater()

    def test_list_band_stays_empty_when_not_flowing(self):
        card = self.DeviceCard(DEVICE, 0, view_mode="list")
        card.resize(520, 0)
        card.show()
        card.update_snapshot(snapshot(0.0, setpoint=0.0), 0.0)
        self._finish_animation(card)
        self.assertEqual(card.alert.fullText(), "")
        self.assertFalse(card.alert.isVisible())
        card.deleteLater()

    def test_an_alarm_outranks_the_running_point(self):
        card = self._card("list", (520, 0))
        card.update_snapshot(self._pressurised(), 475.0)
        self._finish_animation(card)
        self.assertIn("标况", card.alert.fullText())
        card.update_snapshot(snapshot(475.0, status=("ADC",)), 475.0)
        self._finish_animation(card)
        self.assertNotIn("标况一致", card.alert.fullText())
        # A critical device fault is the red banner; the neutral hint blue is
        # not acceptable for it.
        sheet = card.alert.styleSheet()
        self.assertTrue("#FEECEC" in sheet or "#FEF3E2" in sheet)
        self.assertNotIn("#EEF4FF", sheet)
        card.deleteLater()

    def test_alert_sits_in_the_reserved_bottom_band(self):
        card = self._card("list", (520, 0))
        card.update_snapshot(snapshot(475.0, status=("ADC",)), 475.0)
        APP.processEvents()
        self._finish_animation(card)
        band = card.alert_band.geometry()
        # The band is the last row of the card, inside the reserved strip.
        margin = card.layout().contentsMargins().bottom()
        self.assertGreaterEqual(
            band.top(), card.height() - card.ALERT_RESERVE - margin - 2)
        self.assertLessEqual(band.bottom(), card.height() - margin + 1)
        self.assertEqual(card.alert.parent(), card.alert_band)
        card.deleteLater()


    def test_grid_tile_shows_the_deviation_not_the_supply_sentence(self):
        card = self._card("grid", (340, 260))
        card._settle = types.SimpleNamespace(update=lambda *a, **k: "ok")
        card.update_snapshot(snapshot(420.0), 475.0,
                             supply_warning=types.SimpleNamespace(
                                 text="CH4 供气压力低于 50 kPa"))
        APP.processEvents()
        text = card.alert.fullText()
        self.assertIn("流量偏差", text)
        self.assertNotIn("疑似供气异常", text)
        card.deleteLater()


    def test_grid_tile_stays_quiet_when_only_the_supply_sentence_exists(self):
        card = self._card("grid", (340, 260))
        card._settle = types.SimpleNamespace(update=lambda *a, **k: "ok")
        card.update_snapshot(snapshot(475.0), 475.0,
                             supply_warning=types.SimpleNamespace(
                                 text="实际仅 67% 设定值；检查气源压力"))
        APP.processEvents()
        # The supply sentence never fits, but its flow-deviation number does:
        # the tile shows the number, the tooltip keeps the full reason.
        text = card.alert.fullText()
        self.assertIn("流量偏差", text)
        self.assertNotIn("疑似供气异常", text)
        self.assertIn("疑似供气异常", card.alert.toolTip())
        card.deleteLater()

    def test_a_gas_difference_is_a_note_not_an_alarm(self):
        # The expectation is a setpoint, the frame reports what the meter is
        # configured with; before a gas write they differ by definition, so
        # this must never raise an alarm (preflight refuses to apply instead).
        state = build_device_view_state(
            DEVICE, snapshot(475.0, gas="N2"), None, None, 2.0)
        self.assertEqual(state.alarms, ())
        self.assertEqual(state.status_tone, "ok")
        self.assertIn("设备气体 N2", state.gas_note)

    def test_grid_view_also_shows_the_alert(self):
        card = self._card("grid", (340, 260))
        card.update_snapshot(snapshot(475.0, status=("ADC",)), 475.0)
        self._finish_animation(card)
        self.assertTrue(card.alert_band.isVisible())
        self.assertIn("设备故障", card.alert.fullText())
        card.deleteLater()


class AlarmLogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from alicat_console.ui.main_window import MainWindow

        cls.log_alarms = staticmethod(MainWindow._log_device_alarms)

    def _host(self):
        from alicat_console.ui.main_window import MainWindow

        host = types.SimpleNamespace()
        host._alarm_kind = MainWindow._alarm_kind
        host.lines = []
        host._append_log = lambda level, message: host.lines.append((level, message))
        host._alarm_seen = {}
        host._alarm_clear_at = {}
        return host

    def _state(self, **kwargs):
        return build_device_view_state(
            DEVICE, snapshot(kwargs.pop("actual", 475.0), **kwargs), None, None, 2.0
        )

    def test_a_new_alarm_is_written_once(self):
        host = self._host()
        state = self._state(status=("ADC",))
        for _ in range(5):                       # repeat polls must not spam
            self.log_alarms(host, DEVICE, state)
        self.assertEqual(len(host.lines), 1)
        self.assertEqual(host.lines[0][0], "ERROR")
        self.assertIn("设备故障", host.lines[0][1])

    def test_a_shifting_percentage_does_not_repeat_the_line(self):
        host = self._host()
        for actual in (300.0, 299.0, 301.0, 298.0):
            self.log_alarms(host, DEVICE, self._state(actual=actual))
        self.assertEqual(len(host.lines), 1)

    def test_clearing_an_alarm_is_logged_after_the_debounce(self):
        import time

        host = self._host()
        host._alarm_clear_at = {}
        self.log_alarms(host, DEVICE, self._state(status=("ADC",)))
        self.log_alarms(host, DEVICE, self._state(gas="CH4"))
        # The clear is held back: a reading on the tolerance edge flips the
        # alarm off and on within one poll, and that must not print twice.
        self.assertEqual([line[0] for line in host.lines], ["ERROR"])
        host._alarm_clear_at[DEVICE.id] = time.monotonic() - 10.0
        self.log_alarms(host, DEVICE, self._state(gas="CH4"))
        self.assertEqual([line[0] for line in host.lines], ["ERROR", "INFO"])
        self.assertIn("告警解除", host.lines[1][1])

    def test_supply_collapse_is_logged_once(self):
        host = self._host()
        host._alarm_clear_at = {}
        state = self._state(actual=300.0)
        supply = types.SimpleNamespace(severity="warning", text="实际仅 68% 设定值")
        object.__setattr__(state, "supply_warning", supply)
        object.__setattr__(
            state, "alarms",
            ("流量偏差 40.0%（超出 ±2%）", "疑似供气异常：实际仅 68% 设定值"),
        )
        for _ in range(4):
            self.log_alarms(host, DEVICE, state)
        # The supply monitor writes the cause; mirroring the same event as a
        # second level would double every collapsed-cylinder alarm.
        self.assertEqual(host.lines, [])

    def test_a_flapping_alarm_keeps_one_line(self):
        host = self._host()
        host._alarm_clear_at = {}
        # A real fault that flaps in and out must still produce one line.
        for status in (("ADC",), (), ("ADC",), (), ("ADC",)):
            self.log_alarms(host, DEVICE, self._state(status=status))
        self.assertEqual([line[0] for line in host.lines], ["ERROR"])

    def test_drift_is_logged_as_a_warning(self):
        host = self._host()
        self.log_alarms(host, DEVICE, self._state(actual=300.0))  # ~37 % off
        self.assertEqual(host.lines[0][0], "ERROR")
        host = self._host()
        state = self._state(actual=452.0)        # ~5 % off: drift, not fault
        self.log_alarms(host, DEVICE, state)
        self.assertEqual(host.lines[0][0], "WARN")


if __name__ == "__main__":
    unittest.main()
