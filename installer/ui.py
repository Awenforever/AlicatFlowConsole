"""The installer and uninstaller windows: macOS Installer layout."""
from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QRadioButton, QSizePolicy, QStackedWidget,
                               QVBoxLayout, QWidget)

from . import actions, system
from .chrome import BODY_QSS, MacFrame, Page
from .paths import DISPLAY_NAME, MACHINE_SCOPE, USER_SCOPE


def _icon_path() -> Path:
    base = Path(getattr(__import__("sys"), "_MEIPASS", Path(__file__).parent))
    for candidate in (base / "installer-assets" / "alicat.ico",
                      base / "app.ico",
                      base / "assets" / "alicat.ico",
                      Path(__file__).resolve().parents[1] / "assets" / "alicat.ico"):
        if candidate.exists():
            return candidate
    return Path()


def _elide(text: str, width_px: int) -> str:
    """Shorten a long path from the middle so both ends stay readable."""
    font = QFont()
    font.setPixelSize(12)
    metrics = QFontMetrics(font)
    if metrics.horizontalAdvance(text) <= width_px:
        return text
    keep = len(text)
    while keep > 16:
        half = keep // 2
        candidate = text[:half] + "…" + text[-half:]
        if metrics.horizontalAdvance(candidate) <= width_px:
            return candidate
        keep -= 4
    return "…" + text[-16:]


def _hero() -> QWidget:
    """Centred icon, name and version: the top of every macOS installer."""
    block = QWidget()
    box = QVBoxLayout(block)
    box.setContentsMargins(0, 4, 0, 0)
    box.setSpacing(5)

    icon = QLabel()
    icon.setAlignment(Qt.AlignCenter)
    path = _icon_path()
    pixmap = QPixmap(str(path)) if path.name else QPixmap()
    if not pixmap.isNull():
        icon.setPixmap(pixmap.scaled(60, 60, Qt.KeepAspectRatio,
                                     Qt.SmoothTransformation))
        icon.setFixedHeight(62)
    box.addWidget(icon)

    name = QLabel(DISPLAY_NAME)
    name.setObjectName("hero")
    name.setAlignment(Qt.AlignCenter)
    box.addWidget(name)

    version = QLabel("版本 " + actions.app_version())
    version.setObjectName("sub")
    version.setAlignment(Qt.AlignCenter)
    box.addWidget(version)
    return block


def _rule() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background:#EEF2F6; border:none;")
    return line


class Worker(QObject):
    """Runs a blocking step off the UI thread and reports progress."""

    progress = Signal(int, str)
    finished = Signal(dict)
    failed = Signal(str)

    def __init__(self, func, *args):
        super().__init__()
        self._func = func
        self._args = args

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            result = self._func(*self._args, progress=self._emit)
        except Exception as error:  # noqa: BLE001 - surfaced in the UI
            self.failed.emit(str(error))
            return
        self.finished.emit(result)

    def _emit(self, value: int, text: str) -> None:
        self.progress.emit(value, text)


class InstallerWindow(MacFrame):
    """Welcome -> progress -> done."""

    def __init__(self, version: str, preset_scope: str = "user"):
        super().__init__("安装 %s" % DISPLAY_NAME, 560, 428)
        self.setStyleSheet(BODY_QSS)
        self.version = version
        self.result: dict = {}
        self._custom_dir = ""
        self._target = Path()

        self.stack = QStackedWidget()
        self.body_layout.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_welcome(preset_scope))
        self.stack.addWidget(self._build_progress())
        self.stack.addWidget(self._build_done())

        footer = QHBoxLayout()
        footer.setSpacing(6)
        footer.addStretch(1)
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setObjectName("plain")
        self.cancel_button.clicked.connect(self.close)
        footer.addWidget(self.cancel_button)
        self.next_button = QPushButton("安装")
        self.next_button.setObjectName("primary")
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(self._advance)
        footer.addWidget(self.next_button)
        self.body_layout.addLayout(footer)

    def _build_welcome(self, preset_scope: str) -> QWidget:
        page = Page()
        box = page.layout_box
        box.addWidget(_hero())
        box.addSpacing(16)

        card = QFrame()
        card.setObjectName("card")
        card_box = QVBoxLayout(card)
        card_box.setContentsMargins(16, 12, 16, 12)
        card_box.setSpacing(8)

        where = QHBoxLayout()
        where.setSpacing(8)
        label = QLabel("安装位置")
        label.setObjectName("section")
        label.setFixedWidth(56)
        where.addWidget(label)
        self.location_label = QLabel()
        self.location_label.setObjectName("path")
        self.location_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.location_label.setSizePolicy(QSizePolicy.Expanding,
                                          QSizePolicy.Preferred)
        where.addWidget(self.location_label, 1)
        change = QPushButton("更改")
        change.setObjectName("plain")
        change.setFixedHeight(22)
        change.clicked.connect(self._browse)
        where.addWidget(change)
        card_box.addLayout(where)
        card_box.addWidget(_rule())

        self.scope_group = QButtonGroup(page)
        self.user_radio = QRadioButton("仅为我安装")
        self.machine_radio = QRadioButton("为所有用户安装")
        self.machine_radio.setEnabled(system.is_admin())
        if not system.is_admin():
            self.machine_radio.setToolTip("需要以管理员身份运行安装程序")
        chosen = (self.machine_radio if preset_scope == "machine"
                  and system.is_admin() else self.user_radio)
        chosen.setChecked(True)
        self.scope_group.addButton(self.user_radio)
        self.scope_group.addButton(self.machine_radio)
        card_box.addWidget(self.user_radio)
        card_box.addWidget(self.machine_radio)
        card_box.addWidget(_rule())

        self.shortcut_check = QCheckBox("创建桌面与开始菜单快捷方式")
        self.shortcut_check.setChecked(True)
        card_box.addWidget(self.shortcut_check)
        # Off by default: importing a root CA lets whoever holds its private key
        # sign anything this machine trusts, so the installer must not decide that
        # on the operator us behalf.  Tick it only on machines you control.
        self.cert_check = QCheckBox("登记发行者证书（仅限你控制的机器）")
        self.cert_check.setChecked(False)
        card_box.addWidget(self.cert_check)
        box.addWidget(card)
        box.addStretch(1)

        self.user_radio.toggled.connect(self._sync_location)
        self._sync_location()
        return page

    def _build_progress(self) -> QWidget:
        page = Page()
        box = page.layout_box
        box.addStretch(1)
        self.progress_title = QLabel("正在安装")
        self.progress_title.setObjectName("hero")
        self.progress_title.setAlignment(Qt.AlignCenter)
        box.addWidget(self.progress_title)
        box.addSpacing(10)
        self.progress_text = QLabel("准备中…")
        self.progress_text.setObjectName("sub")
        self.progress_text.setAlignment(Qt.AlignCenter)
        box.addWidget(self.progress_text)
        box.addSpacing(14)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFixedWidth(300)
        self.progress_bar.setFixedHeight(6)
        bar_row = QHBoxLayout()
        bar_row.addStretch(1)
        bar_row.addWidget(self.progress_bar)
        bar_row.addStretch(1)
        box.addLayout(bar_row)
        box.addStretch(2)
        return page

    def _build_done(self) -> QWidget:
        page = Page()
        box = page.layout_box
        box.addStretch(1)
        title = QLabel("安装完成")
        title.setObjectName("hero")
        title.setAlignment(Qt.AlignCenter)
        box.addWidget(title)
        box.addSpacing(10)
        self.done_text = QLabel("")
        self.done_text.setObjectName("sub")
        self.done_text.setAlignment(Qt.AlignCenter)
        self.done_text.setWordWrap(True)
        box.addWidget(self.done_text)
        box.addSpacing(16)
        self.launch_check = QCheckBox("立即启动 %s" % DISPLAY_NAME)
        self.launch_check.setChecked(True)
        launch_row = QHBoxLayout()
        launch_row.addStretch(1)
        launch_row.addWidget(self.launch_check)
        launch_row.addStretch(1)
        box.addLayout(launch_row)
        box.addStretch(2)
        return page

    def _current_scope(self):
        return MACHINE_SCOPE if self.machine_radio.isChecked() else USER_SCOPE

    def _sync_location(self) -> None:
        base = Path(self._custom_dir) if self._custom_dir else self._current_scope().default_dir
        self._target = base
        self.location_label.setText(_elide(str(base), 250))
        self.location_label.setToolTip(str(base))

    def _browse(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "选择安装位置",
                                                  str(self._target))
        if chosen:
            self._custom_dir = chosen
            self._sync_location()

    def _advance(self) -> None:
        if self.stack.currentIndex() == 0:
            self._start_install()
        elif self.stack.currentIndex() == 2:
            self._finish()

    def _start_install(self) -> None:
        plan = actions.InstallPlan(
            scope=self._current_scope(),
            target=self._target,
            desktop_shortcut=self.shortcut_check.isChecked(),
            start_menu_shortcut=self.shortcut_check.isChecked(),
            trust_certificate=self.cert_check.isChecked(),
        )
        self.stack.setCurrentIndex(1)
        self.next_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.set_title("正在安装")
        self._worker = Worker(actions.install, plan)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_progress(self, value: int, text: str) -> None:
        self.progress_bar.setValue(value)
        self.progress_text.setText(text)

    def _on_finished(self, result: dict) -> None:
        self.result = result
        self.progress_bar.setValue(100)
        self.stack.setCurrentIndex(2)
        self.set_title("安装完成")
        warnings = result.get("warnings") or []
        self.done_text.setText("\n".join(warnings) if warnings
                               else str(result.get("target", "")))
        self.cancel_button.hide()
        self.next_button.setText("完成")
        self.next_button.setEnabled(True)

    def _on_failed(self, message: str) -> None:
        self.stack.setCurrentIndex(1)
        self.progress_title.setText("安装未完成")
        self.progress_text.setText(message)
        self.progress_bar.setValue(0)
        self.cancel_button.setEnabled(True)
        self.cancel_button.setText("关闭")
        self.next_button.hide()

    def _finish(self) -> None:
        launch = self.launch_check.isChecked()
        target = Path(self.result.get("target", ""))
        self.close()
        if launch and target.exists():
            import subprocess

            subprocess.Popen([str(target / actions.EXE_NAME)], cwd=str(target))


def launch_installer(version: str, preset_scope: str = "user") -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    window = InstallerWindow(version, preset_scope)
    window.show()
    return app.exec()


def launch_uninstaller(install_dir: Path) -> int:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    return app.exec()