"""The installer window: a macOS-style minimal wizard."""
from __future__ import annotations

import sys
import threading
from pathlib import Path

import math

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QImage, QImageReader, QLinearGradient,
                         QPainter, QPen, QPixmap, QPolygonF)
from PySide6.QtWidgets import (QApplication, QCheckBox, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QSizePolicy, QStackedWidget, QVBoxLayout, QWidget)

from . import actions
from .chrome import BODY_QSS, MacFrame, Page
from .paths import DISPLAY_NAME, MACHINE_SCOPE


def _bundled(name: str) -> Path:
    here = Path(__file__).resolve().parent
    base = Path(getattr(sys, "_MEIPASS", here.parent))
    candidates = (base / "installer-assets" / name,
                  base / "assets" / name,
                  here.parent / "assets" / name)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return Path()


def _icon_path() -> Path:
    return _bundled("alicat.ico")


def _icon_pixmap(size: int) -> QPixmap:
    """Crisp logo from the largest frame in the .ico, sized for the screen DPR."""
    path = _icon_path()
    if not path.name:
        return QPixmap()
    reader = QImageReader(str(path))
    best = QImage()
    count = reader.imageCount()
    if count > 0:
        for index in range(count):
            reader.jumpToImage(index)
            frame = reader.read()
            if not frame.isNull() and frame.width() > best.width():
                best = frame.copy()
    else:
        best = QImage(str(path))
    if best.isNull():
        return QPixmap()
    app = QApplication.instance()
    screen = app.primaryScreen() if app else None
    dpr = screen.devicePixelRatio() if screen else 1.0
    target = max(1, round(size * dpr))
    scaled = best.scaled(target, target, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pixmap = QPixmap.fromImage(scaled)
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def _styled_qss() -> str:
    """BODY_QSS with the bundled check mark plugged in as a file URL."""
    check = _bundled("check.png")
    # QSS on Windows only loads a plain forward-slash path; file:/// URLs are ignored.
    url = ("\"" + check.as_posix() + "\"") if check.name else ""
    return BODY_QSS.replace("@CHECK@", url)


class _ElidedLabel(QLabel):
    """A path label that elides only when the layout gives it less room."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(120)

    def setFullText(self, text: str) -> None:
        self._full = text
        self.setToolTip(text)
        self._refresh()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        metrics = self.fontMetrics()
        width = max(10, self.width() - 2)
        self.setText(metrics.elidedText(self._full, Qt.ElideMiddle, width))


def _hero(version: str) -> QWidget:
    """Centred logo with the product name and a quiet inline version."""
    block = QWidget()
    box = QVBoxLayout(block)
    box.setContentsMargins(0, 2, 0, 0)
    box.setSpacing(0)

    icon = QLabel()
    icon.setAlignment(Qt.AlignHCenter)
    pixmap = _icon_pixmap(72)
    if not pixmap.isNull():
        icon.setPixmap(pixmap)
        icon.setFixedHeight(76)
        box.addWidget(icon, 0, Qt.AlignHCenter)
        box.addSpacing(10)

    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)
    name = QLabel(DISPLAY_NAME)
    name.setObjectName("hero")
    ver = QLabel("v" + version)
    ver.setObjectName("version")
    row.addStretch(1)
    row.addWidget(name, 0, Qt.AlignBottom)
    row.addWidget(ver, 0, Qt.AlignBottom)
    row.addStretch(1)
    box.addLayout(row)
    return block


def _rule() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background:#EEF2F6; border:none;")
    return line


class _SparkBadge(QWidget):
    """A blue-squircle sparkle for the all-ready page (crisp at any DPI)."""

    def __init__(self, size: int = 64):
        super().__init__()
        self.setFixedSize(size, size)

    @staticmethod
    def _star(cx: float, cy: float, outer: float, inner: float) -> QPolygonF:
        polygon = QPolygonF()
        for index in range(8):
            angle = math.radians(-90 + index * 45)
            radius = outer if index % 2 == 0 else inner
            polygon.append(QPointF(cx + radius * math.cos(angle),
                                   cy + radius * math.sin(angle)))
        return polygon

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        tile = QRectF(0, 0, w, w)
        gradient = QLinearGradient(0, 0, 0, w)
        gradient.setColorAt(0.0, QColor("#5B8CFF"))
        gradient.setColorAt(1.0, QColor("#316CF4"))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawRoundedRect(tile, w * 0.28, w * 0.28)
        painter.setPen(QPen(QColor("#FFFFFF"), max(1.5, w * 0.045),
                            Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawPolygon(self._star(w * 0.47, w * 0.54, w * 0.27, w * 0.095))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, 230))
        painter.drawPolygon(self._star(w * 0.76, w * 0.24, w * 0.095, w * 0.036))
        painter.end()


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
    """Welcome -> progress -> done.  Always installs for all users."""

    def __init__(self, version: str, preset_scope: str = "machine"):
        super().__init__("安装 %s" % DISPLAY_NAME, 580, 392)
        self.setStyleSheet(_styled_qss())
        self.version = version
        self.result: dict = {}
        self._custom_dir = ""
        self._target = Path()

        self.stack = QStackedWidget()
        self.body_layout.addWidget(self.stack, 1)
        self.stack.addWidget(self._build_welcome())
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

    def _build_welcome(self) -> QWidget:
        page = Page()
        box = page.layout_box
        box.addWidget(_hero(self.version))
        box.addSpacing(20)

        card = QFrame()
        card.setObjectName("card")
        card_box = QVBoxLayout(card)
        card_box.setContentsMargins(16, 12, 16, 12)
        card_box.setSpacing(10)

        where = QHBoxLayout()
        where.setSpacing(8)
        label = QLabel("安装位置")
        label.setObjectName("section")
        where.addWidget(label)
        self.location_label = _ElidedLabel()
        self.location_label.setObjectName("path")
        self.location_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.location_label.setSizePolicy(QSizePolicy.Expanding,
                                          QSizePolicy.Preferred)
        where.addWidget(self.location_label, 1)
        change = QPushButton("更改")
        change.setObjectName("link")
        change.clicked.connect(self._browse)
        where.addWidget(change)
        card_box.addLayout(where)
        card_box.addWidget(_rule())

        self.shortcut_check = QCheckBox("创建桌面与开始菜单快捷方式")
        self.shortcut_check.setChecked(True)
        card_box.addWidget(self.shortcut_check)
        box.addWidget(card)
        box.addStretch(1)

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
        box.addSpacing(12)
        self.progress_text = QLabel("准备中…")
        self.progress_text.setObjectName("sub")
        self.progress_text.setAlignment(Qt.AlignCenter)
        box.addWidget(self.progress_text)
        box.addSpacing(16)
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
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(_SparkBadge(64))
        row.addStretch(1)
        box.addLayout(row)
        box.addSpacing(16)
        title = QLabel("一切就绪")
        title.setObjectName("hero")
        title.setAlignment(Qt.AlignCenter)
        box.addWidget(title)
        self.done_text = QLabel("")
        self.done_text.setObjectName("sub")
        self.done_text.setAlignment(Qt.AlignCenter)
        self.done_text.setWordWrap(True)
        self.done_text.hide()
        box.addWidget(self.done_text)
        box.addSpacing(18)
        self.launch_check = QCheckBox("立即启动 Alicat Manifold Vision")
        self.launch_check.setChecked(True)
        launch_row = QHBoxLayout()
        launch_row.addStretch(1)
        launch_row.addWidget(self.launch_check)
        launch_row.addStretch(1)
        box.addLayout(launch_row)
        box.addStretch(2)
        return page

    def _sync_location(self) -> None:
        base = Path(self._custom_dir) if self._custom_dir else MACHINE_SCOPE.default_dir
        self._target = base
        self.location_label.setFullText(str(base))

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
            scope=MACHINE_SCOPE,
            target=self._target,
            desktop_shortcut=self.shortcut_check.isChecked(),
            start_menu_shortcut=self.shortcut_check.isChecked(),
            trust_certificate=False,
        )
        self.stack.setCurrentIndex(1)
        self.next_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.next_button.hide()
        self.cancel_button.hide()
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
        warnings = result.get("warnings") or []
        if warnings:
            self.done_text.setText("\n".join(warnings))
            self.done_text.show()
        else:
            self.done_text.hide()
        self.cancel_button.hide()
        self.next_button.setText("完成")
        self.next_button.setEnabled(True)
        self.next_button.show()

    def _on_failed(self, message: str) -> None:
        self.stack.setCurrentIndex(1)
        self.progress_title.setText("安装未完成")
        self.progress_text.setText(message)
        self.progress_bar.setValue(0)
        self.cancel_button.setEnabled(True)
        self.cancel_button.setText("关闭")
        self.cancel_button.show()
        self.next_button.hide()

    def _finish(self) -> None:
        launch = self.launch_check.isChecked()
        target = Path(self.result.get("target", ""))
        self.close()
        if launch and target.exists():
            import subprocess

            subprocess.Popen([str(target / actions.EXE_NAME)], cwd=str(target))


def launch_installer(version: str, preset_scope: str = "machine") -> int:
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