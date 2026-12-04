"""The installer and uninstaller windows."""
from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPushButton, QRadioButton, QStackedWidget,
                               QVBoxLayout, QWidget)

from . import actions, system
from .chrome import BODY_QSS, MacFrame, Page
from .paths import DISPLAY_NAME, MACHINE_SCOPE, USER_SCOPE, scope_for


def _icon_path() -> Path:
    base = Path(getattr(__import__("sys"), "_MEIPASS", Path(__file__).parent))
    for candidate in (base / "installer-assets" / "app.ico",
                      base / "app.ico"):
        if candidate.exists():
            return candidate
    return Path()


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
        thread = threading.Thread(target=self._run, daemon=True)
        thread.start()

    def _run(self) -> None:
        try:
            result = self._func(*self._args[1:], progress=self._emit)
        except Exception as error:  # noqa: BLE001 - reported to the UI
            self.failed.emit(str(error))
            return
        self.finished.emit(result)

    def _emit(self, value: int, text: str) -> None:
        self.progress.emit(value, text)


class InstallerWindow(MacFrame):
    """Welcome -> progress -> done, with a cancel-friendly cancel."""

    def __init__(self, version: str, preset_scope: str = "user",
                 silent_options: dict | None = None):
        super().__init__("安装 %s" % DISPLAY_NAME, 620, 470)
        self.setStyleSheet(BODY_QSS)
        self.version = version
        self.preset_scope = preset_scope
        self.silent_options = silent_options or {}
        self.result: dict = {}
        self._worker: Worker | None = None

        self.stack = QStackedWidget()
        self.body_layout.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_welcome())
        self.stack.addWidget(self._build_progress())
        self.stack.addWidget(self._build_done())
        self.stack.setCurrentIndex(0)

        self.footer = QHBoxLayout()
        self.footer.setSpacing(9)
        self.footer.addStretch(1)
        self.cancel_button = QPushButton("取消")
        self.cancel_button.clicked.connect(self._cancel)
        self.footer.addWidget(self.cancel_button)
        self.next_button = QPushButton("安装")
        self.next_button.setObjectName("primary")
        self.next_button.setDefault(True)
        self.next_button.clicked.connect(self._advance)
        self.footer.addWidget(self.next_button)
        self.body_layout.addLayout(self.footer)

    # -- pages ---------------------------------------------------------
    def _build_welcome(self) -> QWidget:
        page = Page()
        box = page.layout_box

        header = QHBoxLayout()
        header.setSpacing(16)
        icon = QLabel()
        icon.setFixedSize(52, 52)
        pixmap = QPixmap(str(_icon_path())) if _icon_path().name else QPixmap()
        if not pixmap.isNull():
            icon.setPixmap(pixmap.scaled(52, 52, Qt.KeepAspectRatio,
                                         Qt.SmoothTransformation))
        header.addWidget(icon, 0, Qt.AlignTop)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        name = QLabel(DISPLAY_NAME)
        name.setObjectName("h1")
        titles.addWidget(name)
        subtitle = QLabel("版本 %s · 多台质量流量控制器实验台控制台" % self.version)
        subtitle.setObjectName("sub")
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)
        box.addLayout(header)

        intro = QLabel("选择安装位置与附加选项，然后点「安装」。")
        intro.setWordWrap(True)
        box.addWidget(intro)

        self.scope_group = QButtonGroup(page)
        self.user_radio = QRadioButton("仅为我安装（无需管理员）")
        self.machine_radio = QRadioButton("为所有用户安装（需要管理员权限）")
        self.machine_radio.setEnabled(system.is_admin())
        if not system.is_admin():
            self.machine_radio.setToolTip("请以管理员身份运行安装程序")
        (self.machine_radio if self.preset_scope == "machine" and system.is_admin()
         else self.user_radio).setChecked(True)
        self.scope_group.addButton(self.user_radio)
        self.scope_group.addButton(self.machine_radio)
        box.addWidget(self.user_radio)
        box.addWidget(self.machine_radio)

        location_row = QHBoxLayout()
        location_row.setSpacing(8)
        self.location_field = QLineEdit()
        self.location_field.setReadOnly(True)
        self.location_field.setObjectName("field")
        location_row.addWidget(self.location_field, 1)
        browse = QPushButton("更改…")
        browse.clicked.connect(self._browse)
        location_row.addWidget(browse)
        box.addLayout(location_row)

        self.desktop_check = QCheckBox("创建桌面快捷方式")
        self.desktop_check.setChecked(True)
        self.menu_check = QCheckBox("创建开始菜单快捷方式")
        self.menu_check.setChecked(True)
        self.cert_check = QCheckBox("登记发行者证书（安装后不再提示「未知发布者」）")
        self.cert_check.setChecked(True)
        box.addWidget(self.desktop_check)
        box.addWidget(self.menu_check)
        box.addWidget(self.cert_check)

        hint = QLabel("证书只会写入当前用户或本机的证书存储，可随卸载一并移除。")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        box.addWidget(hint)
        box.addStretch(1)

        self.user_radio.toggled.connect(self._sync_location)
        self._sync_location()
        return page

    def _build_progress(self) -> QWidget:
        page = Page()
        box = page.layout_box
        box.addStretch(1)
        self.progress_title = QLabel("正在安装")
        self.progress_title.setObjectName("h1")
        box.addWidget(self.progress_title)
        self.progress_text = QLabel("准备中…")
        self.progress_text.setObjectName("sub")
        box.addWidget(self.progress_text)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        box.addWidget(self.progress_bar)
        box.addStretch(2)
        return page

    def _build_done(self) -> QWidget:
        page = Page()
        box = page.layout_box
        box.addStretch(1)
        self.done_title = QLabel("安装完成")
        self.done_title.setObjectName("h1")
        box.addWidget(self.done_title)
        self.done_text = QLabel("")
        self.done_text.setObjectName("sub")
        self.done_text.setWordWrap(True)
        box.addWidget(self.done_text)
        self.launch_check = QCheckBox("立即启动 %s" % DISPLAY_NAME)
        self.launch_check.setChecked(True)
        box.addWidget(self.launch_check)
        box.addStretch(2)
        return page

    # -- behaviour -----------------------------------------------------
    def _current_scope(self):
        return MACHINE_SCOPE if self.machine_radio.isChecked() else USER_SCOPE

    def _sync_location(self) -> None:
        self.location_field.setText(str(self._current_scope().default_dir))

    def _browse(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "选择安装位置",
                                                  self.location_field.text())
        if chosen:
            self.location_field.setText(chosen)

    def _advance(self) -> None:
        index = self.stack.currentIndex()
        if index == 0:
            self._start_install()
        elif index == 2:
            self._finish()

    def _start_install(self) -> None:
        plan = actions.InstallPlan(
            scope=self._current_scope(),
            target=Path(self.location_field.text()),
            desktop_shortcut=self.desktop_check.isChecked(),
            start_menu_shortcut=self.menu_check.isChecked(),
            trust_certificate=self.cert_check.isChecked(),
        )
        self.stack.setCurrentIndex(1)
        self.next_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.set_title("正在安装")

        worker = Worker(actions.install, plan)
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_finished)
        worker.failed.connect(self._on_failed)
        self._worker = worker
        worker.start()

    def _on_progress(self, value: int, text: str) -> None:
        self.progress_bar.setValue(value)
        self.progress_text.setText(text)

    def _on_finished(self, result: dict) -> None:
        self.result = result
        self.progress_bar.setValue(100)
        self.stack.setCurrentIndex(2)
        self.set_title("安装完成")
        self.done_text.setText("安装位置：%s\n数据目录：%s"
                               % (result.get("target", ""), result.get("data_dir", "")))
        self.cancel_button.hide()
        self.next_button.setText("完成")
        self.next_button.setEnabled(True)

    def _on_failed(self, message: str) -> None:
        self.stack.setCurrentIndex(1)
        self.progress_title.setText("安装失败")
        self.progress_text.setText(message)
        self.progress_bar.setValue(0)
        self.cancel_button.setEnabled(True)
        self.cancel_button.setText("关闭")
        self.next_button.hide()

    def _cancel(self) -> None:
        if self.stack.currentIndex() == 0:
            self.close()
        else:
            self.close()

    def _finish(self) -> None:
        launch = self.launch_check.isChecked()
        target = Path(self.result.get("target", ""))
        self.close()
        if launch and target.exists():
            import subprocess

            subprocess.Popen([str(target / actions.EXE_NAME)], cwd=str(target))


class UninstallerWindow(MacFrame):
    """Confirm, then remove; offers to keep the data directory."""

    def __init__(self, install_dir: Path):
        super().__init__("卸载 %s" % DISPLAY_NAME, 580, 360)
        self.setStyleSheet(BODY_QSS)
        self.install_dir = Path(install_dir)
        self.scope = actions.installed_scope(self.install_dir)
        self.result: dict = {}
        self._worker: Worker | None = None

        self.stack = QStackedWidget()
        self.body_layout.addWidget(self.stack, 1)

        confirm = Page()
        box = confirm.layout_box
        title = QLabel("确定要卸载 %s 吗？" % DISPLAY_NAME)
        title.setObjectName("h1")
        box.addWidget(title)
        where = QLabel("安装位置：%s" % self.install_dir)
        where.setObjectName("sub")
        where.setWordWrap(True)
        box.addWidget(where)
        bullet = QLabel("将删除程序文件、桌面与开始菜单快捷方式、发行者证书和卸载登记项。")
        bullet.setWordWrap(True)
        box.addWidget(bullet)
        self.remove_data = QCheckBox("同时删除配置、日志与 Excel 备份")
        self.remove_data.setChecked(False)
        box.addWidget(self.remove_data)
        box.addStretch(1)

        busy = Page()
        busy_box = busy.layout_box
        busy_box.addStretch(1)
        self.progress_title = QLabel("正在卸载")
        self.progress_title.setObjectName("h1")
        busy_box.addWidget(self.progress_title)
        self.progress_text = QLabel("准备中…")
        self.progress_text.setObjectName("sub")
        busy_box.addWidget(self.progress_text)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        busy_box.addWidget(self.progress_bar)
        busy_box.addStretch(2)

        self.stack.addWidget(confirm)
        self.stack.addWidget(busy)
        self.stack.setCurrentIndex(0)

        footer = QHBoxLayout()
        footer.addStretch(1)
        self.cancel_button = QPushButton("取消")
        self.cancel_button.clicked.connect(self.close)
        footer.addWidget(self.cancel_button)
        self.remove_button = QPushButton("卸载")
        self.remove_button.setObjectName("primary")
        self.remove_button.clicked.connect(self._start)
        footer.addWidget(self.remove_button)
        self.body_layout.addLayout(footer)

    def _start(self) -> None:
        plan = actions.UninstallPlan(
            install_dir=self.install_dir,
            scope=self.scope,
            remove_data=self.remove_data.isChecked(),
        )
        self.stack.setCurrentIndex(1)
        self.remove_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        worker = Worker(actions.uninstall, plan)
        worker.progress.connect(lambda value, text: (self.progress_bar.setValue(value),
                                                      self.progress_text.setText(text)))
        worker.finished.connect(self._done)
        worker.failed.connect(self._failed)
        self._worker = worker
        worker.start()

    def _done(self, result: dict) -> None:
        self.result = result
        self.progress_bar.setValue(100)
        self.progress_title.setText("卸载完成")
        notes = result.get("notes") or []
        self.progress_text.setText(chr(10).join(notes) if notes else "所有组件已移除。")
        actions.schedule_self_delete(self.install_dir)
        QTimer.singleShot(1200, self.close)

    def _failed(self, message: str) -> None:
        self.progress_title.setText("卸载未完成")
        self.progress_text.setText(message)
        self.cancel_button.setEnabled(True)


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
    window = UninstallerWindow(install_dir)
    window.show()
    return app.exec()