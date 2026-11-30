
"""Round-22 behaviour: particle bursts, gas/unit adoption, log row visibility."""
from __future__ import annotations

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from alicat_console.models import DeviceConfig, MappingConfig  # noqa: E402


def _device(**kwargs) -> DeviceConfig:
    base = dict(
        id="dev", label="CH4 主流量", gas="CH4", port_id="bus1", unit_id="A",
        unit="SCCM", role="fuel", full_scale=500.0, max_setpoint=500.0,
        decimals=4,
    )
    base.update(kwargs)
    return DeviceConfig(**base)


class ParticleBurstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_grains_are_released_in_bursts_of_one_to_three(self):
        from alicat_console.ui.main_window import FlowGauge

        gauge = FlowGauge()
        gauge.actual = 100.0
        gauge.setpoint = 100.0
        gauge.full_scale = 500.0
        gauge.perfect = True
        gauge._timer.stop()          # drive the tick by hand
        bursts = []
        previous = 0
        for _ in range(240):         # 240 * 40 ms = 9.6 s of animation
            gauge._advance_particles()
            delta = len(gauge._particles) - previous
            if delta > 0:
                bursts.append(delta)
            previous = len(gauge._particles)
        self.assertGreaterEqual(len(bursts), 5,
                                "the stream should keep emitting")
        self.assertTrue(all(1 <= size <= 3 for size in bursts),
                        f"burst sizes out of range: {bursts}")
        self.assertTrue(any(size > 1 for size in bursts),
                        "particles must not arrive strictly one at a time")
        gauge.deleteLater()

    def test_no_particles_when_nothing_flows(self):
        from alicat_console.ui.main_window import FlowGauge

        gauge = FlowGauge()
        gauge.actual = 0.0
        gauge.perfect = True
        for _ in range(100):
            gauge._advance_particles()
        self.assertEqual(gauge._particles, [])
        gauge.deleteLater()


class DeclaredConversionOnceTests(unittest.TestCase):
    def test_declared_conversion_is_not_applied_twice(self):
        from alicat_console.excel_loader import _declared_to_device
        from alicat_console.models import DeviceConfig, MappingConfig
        from alicat_console.units import conversion_factor

        device = DeviceConfig(id="d", label="d", gas="CH4", port_id="p",
                              unit_id="B", unit="SCCM")
        mapping = MappingConfig(device_id="d", column="G",
                                unit="SLPM")
        factor = conversion_factor("SLPM", "SCCM")
        self.assertEqual(factor, 1000.0)
        mapping.scale = factor
        # The binding already put the factor into scale; the value passed in
        # here is already in the device unit, so it must come back unchanged.
        self.assertEqual(_declared_to_device(0.2 * factor, mapping, device), 200.0)

class DeclaredGasUnitTests(unittest.TestCase):
    def _host(self, mapping: MappingConfig | None, conditions=(),
              connected: bool = True, read_only: bool = False,
              readback: str = "SCCM"):
        host = types.SimpleNamespace()
        host._mappings = {mapping.device_id: mapping} if mapping else {}
        host.conditions = list(conditions)
        host._pending_units = {}
        host.read_only = read_only
        host.connected = connected
        requested: list[tuple[str, str]] = []
        host.requested = requested
        if connected:
            host.worker = types.SimpleNamespace(
                change_units=lambda d, u: requested.append((d, u))
            )
        else:
            host.worker = None
        host.toasts = []
        host.show_toast = lambda text, tone="ok", hold_ms=0: host.toasts.append(text)
        snap = types.SimpleNamespace(unit_label=readback)
        host._last_snapshots = {od if (od := 'dev') else 'dev': snap}
        return host

    def _confirm(self, answer: bool = True):
        """Answer the header-confirmation box without opening a real dialog."""
        from unittest import mock
        from PySide6.QtWidgets import QMessageBox
        button = (QMessageBox.StandardButton.Yes if answer
                  else QMessageBox.StandardButton.No)
        return mock.patch.object(QMessageBox, "question", return_value=button)

    def test_a_declared_unit_is_converted_not_written(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="CH4", unit="SCCM")
        mapping = MappingConfig(device_id="dev", column="E", header="old")
        host = self._host(mapping, readback="SCCM")
        notes = MainWindow._declared_from_header(
            host, device, "C2H4 (SLPM)", column="E")
        # The column declares SLPM; the instrument stays in SCCM and the
        # conversion happens in software, as the operator asked.
        self.assertEqual(device.unit, "SCCM")
        self.assertEqual(host.requested, [])
        self.assertEqual(host._pending_units, {})
        self.assertAlmostEqual(mapping.scale, 1000.0, places=6)
        self.assertTrue(any("自动换算" in text for text in host.toasts))
        # The gas rule is unchanged: the column wins, and it says so.
        self.assertEqual(device.gas, "C2H4")
        self.assertTrue(any("覆写为 C2H4" in text for text in host.toasts))

    def test_an_already_matching_unit_needs_no_write(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="CH4", unit="SLPM")
        mapping = MappingConfig(device_id="dev", column="E", header="old")
        host = self._host(mapping, readback="SLPM")
        if True:
            MainWindow._declared_from_header(
                host, device, "CH4 (SLPM)", column="E")
        self.assertEqual(host.requested, [])
        self.assertEqual(device.unit, "SLPM")

    def test_a_generic_header_falls_back_to_the_column_text(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="N2", unit="SCCM")
        mapping = MappingConfig(device_id="dev", column="F", header="气体")
        hosts = self._host(mapping)
        hosts.conditions = [
            types.SimpleNamespace(source_values={"F": "CH4"}),
            types.SimpleNamespace(source_values={"F": "CH4"}),
        ]
        if True:
            MainWindow._declared_from_header(hosts, device, "气体", column="F")
        self.assertEqual(device.gas, "CH4")

    def test_a_blank_column_leaves_the_device_definition_alone(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="N2", unit="SCCM")
        mapping = MappingConfig(device_id="dev", column="G", header="流量")
        host = self._host(mapping)
        host.conditions = [types.SimpleNamespace(source_values={"G": "12.5"})]
        if True:
            MainWindow._declared_from_header(host, device, "流量", column="G")
        self.assertEqual(device.gas, "N2")
        self.assertEqual(device.unit, "SCCM")
        self.assertEqual(host.requested, [])


class LogRowVisibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_a_row_logged_before_the_panel_is_shown_still_renders(self):
        from alicat_console.ui.log_panel import LogPanel

        panel = LogPanel()
        panel.append("INFO", "启动前写入的一行", "10:00:00")
        panel.show()
        self.app.processEvents()
        self.assertEqual(len(panel._row_widgets), 1)
        self.assertTrue(panel._row_widgets[0].isVisible())
        panel.close()
        panel.deleteLater()


class CardAlertVisibilityTests(unittest.TestCase):
    """A grid tile must show the same alarm the list card shows."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def _card(self, mode: str):
        from tests.legacy_device_card import DeviceCard

        device = _device()
        card = DeviceCard(device, 0, view_mode=mode)
        card.resize(220 if mode == "grid" else 700, 172 if mode == "grid" else 120)
        card.show()
        self.app.processEvents()
        return card

    def test_a_grid_tile_can_show_an_alert_strip(self):
        card = self._card("grid")
        card.alert.setText("气体不一致")
        card.alert.setVisible(True)
        card._set_alert_extent(1.0)
        self.app.processEvents()
        self.assertTrue(card.alert_band.isVisible())
        self.assertGreater(card.alert_band.height(), 0,
                           "a zero-height overlay is why the tile showed nothing")
        self.assertLessEqual(card.alert_band.geometry().bottom(), card.height())
        card.deleteLater()

    def test_a_list_card_can_show_an_alert_strip(self):
        card = self._card("list")
        card.alert.setText("气体不一致：期望 CH4 / 设备回读 N2")
        card.alert.setVisible(True)
        card._set_alert_extent(1.0)
        self.app.processEvents()
        self.assertTrue(card.alert_band.isVisible())
        card.deleteLater()


class DragSnapBackTests(unittest.TestCase):
    """Letting go of a card must put it back on its layout slot."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_release_restores_the_slot_geometry(self):
        from alicat_console.ui.main_window import CardBoard
        from tests.legacy_device_card import DeviceCard

        board = CardBoard("list")
        board.resize(700, 600)
        cards = []
        for i in range(3):
            device = _device(id=f"dev{i}", label=f"设备{i}")
            card = DeviceCard(device, i, view_mode="list")
            board.add_card(card)
            cards.append(card)
        board.show()
        self.app.processEvents()
        board._apply_order()
        self.app.processEvents()
        target = cards[0].geometry()
        # simulate an in-place drag: the card is moved by hand, then released
        board._dragging_id = "dev0"
        board._drag_original_order = list(board._order)
        cards[0].move(target.x(), target.y() + 7)
        board._finish_inplace_drag()
        self.app.processEvents()
        landed = cards[0].geometry()
        self.assertEqual((landed.x(), landed.y()), (target.x(), target.y()),
                         "a dropped card kept the pixels it was dragged to")
        board.close()
        board.deleteLater()


class UnitConsistencyTests(unittest.TestCase):
    """List and grid must report the same unit for the same device."""

    def test_the_readback_wins_over_the_configured_unit(self):
        from tests.legacy_device_card import DeviceCard

        device = _device(unit="SCCM")
        card = DeviceCard(device, 0, view_mode="grid")
        card._last_snap = types.SimpleNamespace(unit_label="SLPM")
        self.assertEqual(card.display_unit(), "slpm")
        card._last_snap = None
        self.assertEqual(card.display_unit(), "sccm",
                         "before the first poll the configured unit is used")
        card.deleteLater()


class DeviceDialogTests(unittest.TestCase):
    """The new device dialog must stay operable, not just pretty."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def _dialog(self):
        from alicat_console.config import load_config
        from alicat_console.ui.dialogs import DeviceConfigDialog

        cfg = load_config(None)
        device = cfg.devices[0]
        mapping = next(
            (m for m in cfg.excel.mappings if m.device_id == device.id), None
        )
        dialog = DeviceConfigDialog(
            cfg, device, mapping,
            [("E", "CH4 (mol%)"), ("H", "CH4 MFC (sccm)")], None,
        )
        dialog.show()
        self.app.processEvents()
        return cfg, dialog

    def test_switching_device_reloads_the_fields(self):
        cfg, dialog = self._dialog()
        dialog._select_device(cfg.devices[1].id)
        self.assertEqual(dialog.unit_id_edit.currentText(), cfg.devices[1].unit_id)
        self.assertEqual(
            [chip.isChecked() for chip in dialog.device_buttons],
            [item.id == cfg.devices[1].id for item in dialog.devices],
        )
        dialog.deleteLater()

    def test_bad_input_is_reported_inline(self):
        _cfg, dialog = self._dialog()
        dialog.label_edit.setText("")
        dialog.accept()
        self.assertIn("显示名称", dialog.feedback.text())
        self.assertIsNone(dialog.result_device)
        dialog.deleteLater()

    def test_save_returns_an_unmapped_mapping(self):
        _cfg, dialog = self._dialog()
        dialog.label_edit.setText("测试设备")
        dialog.max_setpoint.setValue(dialog.full_scale.value() * 0.5)
        dialog.source_combo.setCurrentIndex(0)          # 未关联
        dialog.accept()
        self.assertIsNotNone(dialog.result_device)
        # An empty column is the whole meaning of "not bound".
        self.assertEqual(dialog.result_mapping.column, "")
        dialog.deleteLater()


class GrainSpreadTests(unittest.TestCase):
    """A burst must enter the dial as separate beads, not one blob."""

    def test_every_grain_gets_its_own_entry_point_and_lane(self):
        from alicat_console.ui.main_window import FlowGauge

        gauge = FlowGauge()
        gauge.perfect = True
        gauge.actual = 120.0
        gauge._timer.stop()
        heads, bands = [], []
        for _ in range(60):
            before = len(gauge._particles)
            gauge._advance_particles()
            for grain in gauge._particles[before:]:
                heads.append(round(grain["head"], 3))
                bands.append(grain["band"])
        self.assertGreater(len(set(heads)), 5,
                           "burst grains all start on the same spot")
        self.assertGreater(len(set(bands)), 1,
                           "burst grains all ride one lane")

class FlatCheckBoxTests(unittest.TestCase):
    """Gas check uses the same flat box as the Excel column picker."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_the_dialog_uses_the_flat_check_box(self):
        from alicat_console.config import load_config
        from alicat_console.ui.device_dialog import DeviceConfigDialog, FlatCheckBox

        cfg = load_config(None)
        device = cfg.devices[0]
        dialog = DeviceConfigDialog(cfg, device, None, [], None)
        self.assertIsInstance(dialog.gas_check, FlatCheckBox)
        dialog.deleteLater()

    def test_readback_is_a_grid_of_tiles(self):
        from alicat_console.config import load_config
        from alicat_console.models import DeviceSnapshot
        from alicat_console.ui.device_dialog import DeviceConfigDialog

        cfg = load_config(None)
        device = cfg.devices[0]
        snap = DeviceSnapshot(device_id=device.id, unit_id=device.unit_id)
        snap.online = True
        snap.gas, snap.unit_label = "CH4", "SCCM"
        snap.setpoint, snap.mass_flow = 157.36, 158.1
        dialog = DeviceConfigDialog(cfg, device, None, [], snap)
        self.assertEqual(len(dialog.readback_tiles), 8)
        self.assertEqual(dialog.readback_tiles["气体"].value.text(), "CH4")
        self.assertEqual(dialog.readback_tiles["设定"].value.text(), "157.4")
        dialog.deleteLater()


    def test_readback_follows_the_selected_device(self):
        from alicat_console.config import load_config
        from alicat_console.models import DeviceSnapshot
        from alicat_console.ui.device_dialog import DeviceConfigDialog

        cfg = load_config(None)

        def snap_for(device_id):
            dev = next(d for d in cfg.devices if d.id == device_id)
            snap = DeviceSnapshot(device_id=dev.id, unit_id=dev.unit_id)
            snap.online = True
            snap.gas = dev.gas or "?"
            snap.firmware = "FW-" + dev.unit_id
            return snap

        dialog = DeviceConfigDialog(cfg, cfg.devices[0], None, [],
                                    snap_for(cfg.devices[0].id), None,
                                    snapshot_for=snap_for)
        dialog.show()
        self.app.processEvents()
        self.assertEqual(dialog.readback_tiles["固件"].value.text(),
                         "FW-" + cfg.devices[0].unit_id)
        dialog._select_device(cfg.devices[1].id)
        self.app.processEvents()
        self.assertEqual(dialog.readback_tiles["固件"].value.text(),
                         "FW-" + cfg.devices[1].unit_id,
                         "readback stayed on the first device")
        dialog.deleteLater()

if __name__ == "__main__":
    unittest.main()