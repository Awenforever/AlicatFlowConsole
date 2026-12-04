"""Configuration and diagnostics dialogs."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import (QDir, QRectF, QSize, QStandardPaths,
    QStorageInfo, QTimer, QUrl, Qt, Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView, QDialogButtonBox, QFrame,
    QFileDialog,
    QFileSystemModel,
    QHBoxLayout, QHeaderView, QLabel, QProgressBar,
    QInputDialog,
    QMessageBox,
    QPushButton, QStackedWidget, QTableWidget,
    QSizePolicy,
    QTabBar, QToolButton, QVBoxLayout, QWidget, QLineEdit, QListWidget, QListWidgetItem,
    QTableWidgetItem,
    QTreeView,
)

from .components import readonly_table
from .mac_chrome import MacDialog

from .. import __version__
from ..config import APP_TITLE
from ..excel_cols import column_letter as _col_letter
from ..discovery import DiscoveredDevice, DiscoveryResult, DiscoveryWorker


from ..models import AppConfig, WorkbookData
from .components import ShiftWheelFilter, use_rounded_scrollbars
from .icons import icon
from .theme import draw_flat_check
from .compact_device_dialog import DeviceConfigDialog  # noqa: F401  re-export
from .device_dialog import FlatCombo  # noqa: E402


_NON_EDITABLE: list = []


def non_editable_flags():
    """Flags for a table cell the operator may not edit.

    Reading item.flags() to clear one bit costs 6.6 us per cell, which is
    25 ms on a 3,800-cell fill; the value never varies, so it is computed
    once, on first use, when a QApplication exists."""
    if not _NON_EDITABLE:
        from PySide6.QtCore import Qt as _Qt
        from PySide6.QtWidgets import QTableWidgetItem as _Item

        _NON_EDITABLE.append(_Item().flags() & ~_Qt.ItemIsEditable)
    return _NON_EDITABLE[0]


# The same three button skins were spelled out eight times across the dialogs.
_EXCEL_FILE_QSS = (Path(__file__).resolve().parents[2] / "assets" / "excel_file.qss").read_text(encoding="utf-8")

_BTN_GHOST = ("QPushButton { background:#FFFFFF; border:1px solid #D0D5DD;"
              " border-radius:6px; padding:6px 18px; color:#344054;"
              " font-weight:600; }")
_BTN_PRIMARY = ("QPushButton { background:#316CF4; border:none; border-radius:6px;"
                " padding:6px 18px; color:#FFFFFF; font-weight:600; }")
_BTN_DANGER = ("QPushButton { background:#D92D20; border:none;"
               " border-radius:6px; padding:6px 18px; color:#FFFFFF;"
               " font-weight:600; }")


def _progress_style(label, color: str, size: float = 13) -> None:
    """The scan progress line, in one of four tones."""
    label.setStyleSheet(
        f"font-size:{size:g}px; font-weight:600; color:{color};")

def _button(text: str, skin: str = "ghost") -> QPushButton:
    """One consistently-styled dialog button."""
    button = QPushButton(text)
    button.setStyleSheet({"ghost": _BTN_GHOST, "primary": _BTN_PRIMARY,
                          "danger": _BTN_DANGER}[skin])
    return button

def table_item(text: Any, editable: bool = True) -> QTableWidgetItem:
    """A table cell the whole UI builds the same way.

    Two copies of this existed (dialogs and the settings page); the flags
    helper below is the only interesting part, and it is shared."""
    item = QTableWidgetItem("" if text is None else str(text))
    if not editable:
        item.setFlags(non_editable_flags())
    return item


class ExitConfirmDialog(MacDialog):
    """Close confirmation with explicit 取消 / 确认退出 / 自动归零并退出 order."""

    def __init__(self, parent, zero_state: str, can_zero: bool,
                 can_zero_reason: str = ""):
        super().__init__(parent)
        self.setWindowTitle("退出确认")
        self.setModal(True)
        self.setMinimumWidth(430)
        self.choice = "cancel"
        self.zero_btn = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(10)
        title = QLabel("确认退出？")
        title.setStyleSheet("font-size:16px; font-weight:700; color:#101828;")
        layout.addWidget(title)
        if zero_state == "unzeroed":
            note_text = "检测到设备仍有未归零的设定值。"
            if not can_zero and can_zero_reason:
                note_text += can_zero_reason
        elif zero_state == "zero":
            note_text = "所有在线设备当前设定值为 0。"
        else:
            note_text = "设备状态未知（未连接或无在线设备），无法确认是否已归零。"
        note = QLabel(note_text)
        self.note_label = note
        note.setWordWrap(True)
        note.setStyleSheet("font-size:11px; color:#667085;")
        layout.addWidget(note)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        cancel = _button("取消")
        self.cancel_btn = cancel
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        confirm = _button("确认退出", "primary")
        self.confirm_btn = confirm
        confirm.clicked.connect(self._confirm)
        row.addWidget(confirm)
        if zero_state == "unzeroed" and can_zero:
            zero = _button("自动归零并退出", "danger")
            self.zero_btn = zero
            zero.clicked.connect(self._zero)
            row.addWidget(zero)
        layout.addLayout(row)

    def _confirm(self) -> None:
        self.choice = "exit"
        self.accept()

    def _zero(self) -> None:
        self.choice = "zero"
        self.accept()


class ExcelFileDialog(MacDialog):
    """Fully Chinese Excel picker with an Explorer-style quick access list."""

    QUICK_ICON = "#E8A33D"
    DRIVE_ICON = "#8FA3BF"

    def __init__(self, parent=None, start_dir: str | None = None):
        super().__init__(parent)
        self.setWindowTitle("打开实验工况 Excel")
        self.setModal(True)
        self.resize(880, 580)
        self.setStyleSheet(_EXCEL_FILE_QSS)
        self.selected_path = ""
        self._current_dir = Path.home() / "Desktop"
        if start_dir:
            candidate = Path(start_dir).expanduser()
            if candidate.is_dir():
                self._current_dir = candidate
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(QLabel("位置"))
        self.path_edit = QLineEdit(str(self._current_dir))
        self.path_edit.returnPressed.connect(self._go_typed)
        top.addWidget(self.path_edit, 1)
        up = QToolButton()
        up.setIcon(icon("chevron_up", "#475467", 16))
        up.setToolTip("上一级")
        up.setFixedSize(30, 30)
        up.clicked.connect(self._go_up)
        top.addWidget(up)
        layout.addLayout(top)
        body = QHBoxLayout()
        body.setSpacing(10)
        self.quick = QListWidget()
        self.quick.setFixedWidth(176)
        use_rounded_scrollbars(self.quick)
        self.quick.itemClicked.connect(self._quick_clicked)
        body.addWidget(self.quick)
        self.files = QListWidget()
        use_rounded_scrollbars(self.files)
        self.files.itemActivated.connect(self._activate)
        self.files.itemDoubleClicked.connect(self._activate)
        self.files.currentItemChanged.connect(self._sync_name)
        body.addWidget(self.files, 1)
        layout.addLayout(body, 1)
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.addWidget(QLabel("文件名"))
        self.name_edit = QLineEdit()
        self.name_edit.returnPressed.connect(self._accept_if_possible)
        bottom.addWidget(self.name_edit, 1)
        bottom.addWidget(QLabel("文件类型"))
        self.type_combo = FlatCombo()
        self.type_combo.addItems(["Excel 文件 (*.xlsx *.xlsm)", "所有文件 (*)"])
        self.type_combo.setFixedWidth(190)
        self.type_combo.currentIndexChanged.connect(lambda _: self._populate())
        bottom.addWidget(self.type_combo)
        layout.addLayout(bottom)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        self.open_btn = QPushButton("打开")
        self.open_btn.setDefault(True)
        self.open_btn.setStyleSheet(
            "QPushButton { background:#316CF4; border:none; border-radius:7px;"
            " padding:6px 20px; color:#FFFFFF; font-weight:600;"
            " font-size:12px; }"
        )
        self.open_btn.clicked.connect(self._accept_if_possible)
        buttons.addWidget(self.open_btn)
        layout.addLayout(buttons)
        self._fill_quick()
        self.navigate(self._current_dir)

    def _fill_quick(self) -> None:
        """Mirror Explorer: 常用位置 folders first, then 此电脑 volumes."""
        home = Path.home()
        places = [
            ("桌面", QStandardPaths.writableLocation(
                QStandardPaths.DesktopLocation)),
            ("下载", QStandardPaths.writableLocation(
                QStandardPaths.DownloadLocation)),
            ("文档", QStandardPaths.writableLocation(
                QStandardPaths.DocumentsLocation)),
            ("图片", QStandardPaths.writableLocation(
                QStandardPaths.PicturesLocation)),
            ("音乐", QStandardPaths.writableLocation(
                QStandardPaths.MusicLocation)),
            ("视频", QStandardPaths.writableLocation(
                QStandardPaths.MoviesLocation)),
            (home.name or "用户", str(home)),
        ]
        seen: set[str] = set()
        for label, raw in places:
            if not raw or raw in seen:
                continue
            path = Path(raw)
            if not path.is_dir():
                continue
            seen.add(raw)
            item = QListWidgetItem(icon("folder_mac", self.QUICK_ICON, 18), label)
            item.setData(Qt.UserRole, str(path))
            item.setToolTip(str(path))
            self.quick.addItem(item)
        header = QListWidgetItem("此电脑")
        header.setFlags(Qt.NoItemFlags)
        header.setForeground(QColor("#98A2B3"))
        self.quick.addItem(header)
        for volume in QStorageInfo.mountedVolumes():
            if not volume.isValid() or not volume.isReady():
                continue
            root = volume.rootPath()
            if not root:
                continue
            name = str(volume.displayName() or "").strip().rstrip("/\\")
            drive = root.rstrip("/\\")
            if not name or name.casefold() == drive.casefold():
                label = drive
            elif drive.endswith(":"):
                label = f"{name} ({drive})"
            else:
                label = name
            item = QListWidgetItem(icon("drive_mac", self.DRIVE_ICON, 18), label)
            item.setData(Qt.UserRole, root)
            item.setToolTip(f"{label} · {volume.bytesAvailable() // (1024 ** 3)} GB 可用")
            self.quick.addItem(item)

    def _quick_clicked(self, item: QListWidgetItem) -> None:
        target = item.data(Qt.UserRole)
        if target:
            self.navigate(target)

    def _go_typed(self) -> None:
        self.navigate(self.path_edit.text().strip())

    def _go_up(self) -> None:
        parent = self._current_dir.parent
        if parent != self._current_dir:
            self.navigate(parent)

    def navigate(self, path: str) -> None:
        target = Path(path).expanduser()
        if target.is_file():
            target = target.parent
        if not target.exists() or not target.is_dir():
            return
        self._current_dir = target
        self.path_edit.setText(str(target))
        self._populate()

    def _populate(self) -> None:
        self.files.clear()
        try:
            entries = sorted(
                self._current_dir.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.casefold()),
            )
        except OSError:
            return
        every = self.type_combo.currentIndex() == 1
        for entry in entries:
            try:
                is_dir = entry.is_dir()
            except OSError:
                continue
            suffix = entry.suffix.lower()
            if not is_dir:
                if not every and suffix not in (".xlsx", ".xlsm"):
                    continue
            if is_dir:
                glyph, color, size = "folder_mac", self.QUICK_ICON, 18
            elif suffix in (".xlsx", ".xlsm"):
                glyph, color, size = "excel", "#12B76A", 18
            else:
                glyph, color, size = "file_mac", "#98A2B3", 18
            item = QListWidgetItem(icon(glyph, color, size), entry.name)
            item.setData(Qt.UserRole, str(entry))
            item.setData(Qt.UserRole + 1, is_dir)
            self.files.addItem(item)

    def _sync_name(self, current: QListWidgetItem | None, _previous=None) -> None:
        if current is None or current.data(Qt.UserRole + 1):
            return
        self.name_edit.setText(str(current.data(Qt.UserRole)))

    def _activate(self, item: QListWidgetItem) -> None:
        path = Path(item.data(Qt.UserRole))
        if item.data(Qt.UserRole + 1):
            self.navigate(str(path))
        else:
            self.name_edit.setText(str(path))
            self._accept_if_possible()

    def _accept_if_possible(self) -> None:
        raw = self.name_edit.text().strip()
        if not raw:
            return
        path = Path(raw)
        if not path.is_absolute():
            path = self._current_dir / path
        if path.is_file():
            self.selected_path = str(path)
            self.accept()



def fit_table_height(table: QTableWidget, max_rows: int = 3) -> None:
    """Show exactly as many rows as the table holds, up to `max_rows`.

    A table that keeps a fixed tall height shows a big empty block under two
    rows; a table that grows with its content needs no scrollbar until the
    data does not fit, and then scrolls.
    """
    header = table.horizontalHeader()
    header_h = header.sizeHint().height() if header is not None else 0
    rows = table.rowCount()
    visible = max(1, min(rows, max_rows)) if rows else 1
    # Actual row height, not the text size hint: the view adds its own padding.
    body = sum(table.rowHeight(r) for r in range(visible))
    if body <= 0:
        body = table.verticalHeader().defaultSectionSize() * visible
    height = header_h + body + table.frameWidth() * 2 + 2
    table.setMinimumHeight(0)
    table.setMaximumHeight(height)
    table.setFixedHeight(height)


# Per-column widths so a 7-digit totalizer still fits in its cell.
DASH_COLUMN_WIDTHS = (52, 78, 74, 66, 84, 88, 96, 74, 50, 54, 58)






class FolderPicker(MacDialog):
    """Pick a directory in the app's own chrome, not the Windows dialog."""

    def __init__(self, parent=None, start: Path | None = None, title: str = "选择文件夹"):
        super().__init__(parent)

        self.setWindowTitle(title)
        self.setModal(True)
        self.resize(620, 460)
        self.chosen: str = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        self.model = QFileSystemModel(self)
        self.model.setRootPath("")
        self.model.setFilter(QDir.AllDirs | QDir.NoDotAndDotDot | QDir.Drives)
        self.tree = QTreeView()
        self.tree.setModel(self.model)
        self.tree.setHeaderHidden(True)
        for column in range(1, 4):
            self.tree.setColumnHidden(column, True)
        self.tree.setAnimated(True)
        self.tree.setIndentation(16)
        self.tree.setUniformRowHeights(True)
        self.tree.setStyleSheet(
            "QTreeView { background:#FFFFFF; border:1px solid #E4EAF2;"
            " border-radius:8px; padding:5px; outline:0; }"
            "QTreeView::item { height:24px; border-radius:6px; color:#1D2939; }"
            "QTreeView::item:hover { background:#F2F6FC; }"
            "QTreeView::item:selected { background:#EAF2FF; color:#1D4ED8; }")
        start_dir = str(start) if start and Path(start).is_dir() else str(Path.home())
        index = self.model.index(start_dir)
        if index.isValid():
            parent = index.parent()
            while parent.isValid():
                self.tree.expand(parent)
                parent = parent.parent()
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index, QAbstractItemView.PositionAtCenter)
        self.tree.doubleClicked.connect(lambda _i: self._accept())
        self.tree.selectionModel().selectionChanged.connect(self._selection_changed)
        layout.addWidget(self.tree, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel("已选文件夹"))
        self.path_label = QLabel(start_dir)
        self.path_label.setStyleSheet("font-size:11.5px; color:#475467;")
        self.path_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        row.addWidget(self.path_label, 1)

        self._current = start_dir
        new_btn = QPushButton("新建文件夹")
        new_btn.clicked.connect(self._new_folder)
        row.addWidget(new_btn)
        layout.addLayout(row)

        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        choose = QPushButton("选择")
        choose.setObjectName("primary")
        choose.setDefault(True)
        choose.clicked.connect(self._accept)
        footer.addWidget(choose)
        layout.addLayout(footer)

    def _selection_changed(self, *_args) -> None:
        indexes = self.tree.selectionModel().selectedIndexes()
        if indexes:
            self._current = self.model.filePath(indexes[0])
            self.path_label.setText(self._current)

    def _new_folder(self) -> None:
        name, ok = QInputDialog.getText(self, "新建文件夹", "文件夹名称：")
        if not ok or not name.strip():
            return
        target = Path(self._current) / name.strip()
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.warning(self, "无法创建文件夹", str(error))
            return
        index = self.model.index(str(target))
        if index.isValid():
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index)
        self._current = str(target)
        self.path_label.setText(self._current)

    def _accept(self) -> None:
        self.chosen = self._current
        self.accept()


class AboutDialog(MacDialog):
    """What this console is, where its data lives, and where the source is."""

    GITHUB_URL = "https://github.com/Awenforever/AlicatFlowConsole"

    _FLAT = ("QPushButton { border:none; background:transparent; padding:0px;"
             " border-radius:6px; }"
             "QPushButton:hover { background:#EEF2F7; }"
             "QPushButton:pressed { background:#E4EAF2; }")

    def __init__(self, parent=None, cfg=None, on_save=None):
        super().__init__(parent)
        from ..config import app_data_dir, logs_dir

        self.cfg = cfg
        self._on_save = on_save
        self.setWindowTitle("关于")
        self.setModal(True)
        self.setMinimumWidth(680)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 14)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(icon("about", "#316CF4", 32).pixmap(32, 32))
        head.addWidget(mark, 0, Qt.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        name = QLabel(APP_TITLE)
        name.setStyleSheet("font-size:17px; font-weight:700; color:#101828;")
        titles.addWidget(name)
        version = QLabel("版本 " + __version__)
        version.setStyleSheet("font-size:11.5px; color:#667085;")
        titles.addWidget(version)
        head.addLayout(titles, 1)

        github = QPushButton("GitHub")
        github.setIcon(icon("link", "#316CF4", 14))
        github.setIconSize(QSize(14, 14))
        github.setFlat(True)
        github.setCursor(Qt.PointingHandCursor)
        github.setToolTip(self.GITHUB_URL)
        github.setStyleSheet(self._FLAT + "QPushButton { color:#316CF4; font-size:12px;"
                            " padding:3px 7px 3px 5px; }")
        github.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.GITHUB_URL)))
        head.addWidget(github, 0, Qt.AlignVCenter)
        layout.addLayout(head)

        purpose = QLabel("按 Excel 工况表逐个下发设定值到多台质量流量控制器，"
                         "并在每次下发后回读确认。")
        purpose.setWordWrap(True)
        purpose.setStyleSheet("font-size:12.5px; color:#344054;")
        layout.addWidget(purpose)

        self.data_dir = app_data_dir()
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background:#F8FAFC; border:1px solid #EAECF0;"
            " border-radius:9px; }"
            "QLabel { border:none; background:transparent; }")
        card_box = QVBoxLayout(card)
        card_box.setContentsMargins(12, 9, 10, 9)
        card_box.setSpacing(4)
        self._rows = {}
        for text, path, key in (
                ("配置与日志", self.data_dir, "data"),
                ("Excel 备份", self._backup_dir(logs_dir), "backup")):
            card_box.addLayout(self._path_row(text, path, key))
        layout.addWidget(card)

        footer = QHBoxLayout()
        footer.addStretch(1)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.button(QDialogButtonBox.Ok).setText("关闭")
        buttons.accepted.connect(self.accept)
        footer.addWidget(buttons)
        layout.addLayout(footer)

    def _backup_dir(self, logs_dir) -> Path:
        custom = (getattr(self.cfg, "excel_backup_dir", "") or "").strip()
        return Path(custom) if custom else logs_dir().parent / "excel-backups"

    def _path_row(self, text: str, path: Path, key: str) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        tag = QLabel(text)
        tag.setStyleSheet("font-size:11.5px; color:#667085;")
        tag.setFixedWidth(74)
        row.addWidget(tag, 0, Qt.AlignVCenter)

        value = QLabel(str(path))
        value.setStyleSheet("font-size:11.5px; color:#1D2939;")
        value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        value.setToolTip(str(path))
        value.setWordWrap(True)
        value.setMinimumWidth(340)
        value.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        row.addWidget(value, 1)
        self._rows[key] = value

        for glyph, colour, tip, slot in (
                ("pencil", "#475467", "修改路径", lambda: self._change_path(key)),
                ("folder", "#475467", "打开文件夹", lambda: self._open_path(key))):
            button = QPushButton()
            button.setIcon(icon(glyph, colour, 16))
            button.setIconSize(QSize(16, 16))
            button.setFixedSize(24, 24)
            button.setFlat(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(tip)
            button.setStyleSheet(self._FLAT)
            button.clicked.connect(slot)
            row.addWidget(button, 0, Qt.AlignVCenter)
        return row

    def _current(self, key: str) -> Path:
        return Path(self._rows[key].toolTip())

    def _change_path(self, key: str) -> None:
        from ..config import set_data_dir

        current = self._current(key)
        picker = FolderPicker(self, current)
        if not picker.exec():
            return
        chosen = picker.chosen
        if not chosen:
            return
        target = Path(chosen)
        if key == "data":
            set_data_dir(target)
            QMessageBox.information(
                self, "已记录新的数据目录",
                "下次启动起，配置、日志与备份都会写到：" + chr(10) + chr(10) + str(target))
        else:
            if self.cfg is not None:
                self.cfg.excel_backup_dir = str(target)
            if self._on_save is not None:
                self._on_save()
        self._rows[key].setText(str(target))
        self._rows[key].setToolTip(str(target))

    def _open_path(self, key: str) -> None:
        target = self._current(key)
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))


class PreviewHeader(QHeaderView):
    """Excel-like preview header: click a column header to import it."""

    selectionChanged = Signal(int, bool)

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self._selected: set[int] = set()
        self.setSectionsClickable(True)
        self.setHighlightSections(False)
        self.setFixedHeight(36)

    def set_selected(self, selected: set[int]) -> None:
        self._selected = set(selected)
        self.viewport().update()

    def selected(self) -> set[int]:
        return set(self._selected)

    def paintSection(self, painter: QPainter, rect, logical_index: int) -> None:
        selected = logical_index in self._selected
        painter.save()
        painter.fillRect(rect, QColor("#EAF2FF") if selected else QColor("#FFFFFF"))
        painter.setPen(QColor("#EEF2F6"))
        painter.drawLine(rect.left(), rect.bottom(), rect.right(), rect.bottom())
        size = 14
        box = QRectF(rect.left() + 8, rect.center().y() - size / 2,
                     size, size)
        draw_flat_check(painter, box, Qt.Checked if selected else Qt.Unchecked)
        text = self.model().headerData(
            logical_index, Qt.Horizontal, Qt.DisplayRole
        ) if self.model() else ""
        painter.setPen(QColor("#1D4ED8") if selected else QColor("#667085"))
        font = self.font()
        font.setBold(selected)
        painter.setFont(font)
        text_rect = rect.adjusted(30, 0, -6, 0)
        elided = painter.fontMetrics().elidedText(
            str(text or ""), Qt.ElideRight, max(10, text_rect.width())
        )
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)
        painter.restore()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            index = self.logicalIndexAt(event.position().toPoint())
            if index >= 0:
                checked = index not in self._selected
                if checked:
                    self._selected.add(index)
                else:
                    self._selected.discard(index)
                self.viewport().update()
                self.selectionChanged.emit(index, checked)
                event.accept()
                return
        super().mousePressEvent(event)


class ExcelImportDialog(MacDialog):
    """Flat Excel preview: inspect actual rows and click headers to import."""

    PREVIEW_ROWS = 80

    def __init__(self, data: WorkbookData, initial: dict[str, set[str]] | None = None,
                 parent=None):
        super().__init__(parent)
        self.data = data
        self.selected_columns: dict[str, set[str]] = {}
        self._headers: dict[str, PreviewHeader] = {}
        self._tables: dict[str, QTableWidget] = {}
        self._inherit = False
        self._overridden: set[str] = set()
        self.setWindowTitle("导入 Excel — 预览与选择列")
        self.resize(1120, 700)
        self.setStyleSheet(self._style())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(7)
        path_row = QHBoxLayout()
        path_label = QLabel(data.path)
        path_label.setObjectName("importPath")
        path_label.setWordWrap(True)
        path_row.addWidget(path_label, 1)
        note = QLabel(f"预览前 {self.PREVIEW_ROWS} 行")
        note.setObjectName("importNote")
        path_row.addWidget(note, 0, Qt.AlignBottom)
        layout.addLayout(path_row)

        self.stack = QStackedWidget()
        self.sheet_tabs = QTabBar()
        self.sheet_tabs.setExpanding(False)
        self.sheet_tabs.setUsesScrollButtons(True)
        self.sheet_tabs.setDrawBase(False)
        for sheet in data.sheets:
            page, header, table = self._build_sheet(sheet, initial)
            self._headers[sheet] = header
            self._tables[sheet] = table
            self.stack.addWidget(page)
            self.sheet_tabs.addTab(sheet)
        self.sheet_tabs.currentChanged.connect(self.stack.setCurrentIndex)
        tab_row = QHBoxLayout()
        tab_row.setContentsMargins(0, 0, 0, 0)
        tab_row.setSpacing(6)
        tab_row.addWidget(self.sheet_tabs)
        self.inherit_btn = QToolButton()
        self.inherit_btn.setText("")
        self.inherit_btn.setObjectName("inheritButton")
        self.inherit_btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.inherit_btn.setIcon(icon("inherit", "#667085", 16))
        self.inherit_btn.setIconSize(QSize(16, 16))
        self.inherit_btn.setFixedSize(26, 26)
        self.inherit_btn.setCheckable(True)
        self.inherit_btn.setToolTip(
            "自动继承列：勾选后，为设备选择来源列时自动读取该列表头声明的"
            "气体与单位"
        )
        self.inherit_btn.toggled.connect(self._on_inherit_toggled)
        tab_row.addWidget(self.inherit_btn)
        tab_row.addStretch(1)
        layout.addLayout(tab_row)
        layout.addWidget(self.stack, 1)
        layout.addSpacing(10)

        actions = QHBoxLayout()
        self.sheet_all = QPushButton("当前表全选")
        self.sheet_none = QPushButton("当前表清空")
        self.all_all = QPushButton("全部全选")
        self.all_none = QPushButton("全部清空")
        self.sheet_all.clicked.connect(lambda: self._set_current(True))
        self.sheet_none.clicked.connect(lambda: self._set_current(False))
        self.all_all.clicked.connect(lambda: self._set_all(True))
        self.all_none.clicked.connect(lambda: self._set_all(False))
        for button in (self.sheet_all, self.sheet_none, self.all_all, self.all_none):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)

        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.apply_btn = QPushButton("应用")
        self.apply_btn.setObjectName("primary")
        self.apply_btn.clicked.connect(self._apply)
        footer.addWidget(cancel)
        footer.addWidget(self.apply_btn)
        layout.addLayout(footer)
        self._update_apply_state()

    @staticmethod
    def _style() -> str:
        return """
            QDialog { background: #F6F8FB; }
            QLabel#importPath { font-size: 11px; color: #98A2B3; }
            QLabel#importNote { font-size: 10.5px; color: #B0B8C4; }
            QTableWidget#importPreview {
                background: #FFFFFF; border: none;
                gridline-color: #EEF2F6;
                selection-background-color: #EAF2FF; selection-color: #101828;
            }
            QTableWidget#importPreview QHeaderView::section {
                background: #FFFFFF; color: #475467; border: none;
                border-bottom: 1px solid #EEF2F6; padding: 4px 6px;
            }
            QTabBar { background: transparent; }
            QTabBar::tab {
                background: #F2F4F7; color: #667085; padding: 8px 16px;
                border: none; border-bottom: 2px solid transparent;
                border-radius: 0; font-size: 12px; margin-right: 2px;
            }
            QTabBar::tab:hover { background: #EAF0F7; color: #344054; }
            QTabBar::tab:selected {
                color: #101828; font-weight: 600;
                background: #FFFFFF;
                border-bottom: 2px solid #316CF4;
                margin-bottom: -1px;
            }
            QToolButton#inheritButton {
                border: none; background: transparent; padding: 0;
                margin: 0;
            }
            QToolButton#inheritButton:hover {
                background: #F2F4F7; border-radius: 4px;
            }
            QScrollArea#importColumnScroll {
                border: none; background: #FFFFFF;
            }
            QPushButton#primary {
                background: #316CF4; color: #FFFFFF; border: 1px solid #316CF4;
            }
            QPushButton#primary:hover { background: #245FD8; }
            QPushButton#primary:disabled { background: #D0D5DD; border-color: #D0D5DD; }
        """

    def _build_sheet(self, sheet: str, initial: dict[str, set[str]] | None):
        headers = list(self.data.headers.get(sheet, []) or [])
        if not headers:
            headers = [""]
        selected_letters = initial.get(sheet, set()) if initial is not None else set()
        selected_indexes = {
            index for index in range(len(headers))
            if _col_letter(index + 1).upper() in {
                str(letter).upper() for letter in selected_letters
            }
        }
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(0)
        table = QTableWidget()
        table.setObjectName("importPreview")
        use_rounded_scrollbars(table)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.setShowGrid(True)
        table.setAlternatingRowColors(False)
        table.setWordWrap(False)
        table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        table._shift_wheel = ShiftWheelFilter(table)
        table.viewport().installEventFilter(table._shift_wheel)
        table.setColumnCount(len(headers))
        header = PreviewHeader(table)
        table.setHorizontalHeader(header)
        table.setHorizontalHeaderLabels([
            f"{_col_letter(index + 1)}  {header.strip() or '（空表头）'}"
            for index, header in enumerate(headers)
        ])
        conditions = [c for c in self.data.conditions if c.sheet == sheet]
        preview_rows = conditions[:self.PREVIEW_ROWS]
        table.setRowCount(len(preview_rows))
        table.setVerticalHeaderLabels([
            str(c.source_row) for c in preview_rows
        ])
        for r, cond in enumerate(preview_rows):
            for c in range(len(headers)):
                letter = _col_letter(c + 1)
                value = cond.source_values.get(letter)
                text = "" if value is None else " ".join(str(value).split())
                table.setItem(r, c, QTableWidgetItem(text))
        table.verticalHeader().setDefaultSectionSize(24)
        table.horizontalHeader().setFixedHeight(36)
        table.setCurrentCell(-1, -1)
        table.clearSelection()
        table.setFocusPolicy(Qt.NoFocus)
        for c, source_header in enumerate(headers):
            width = max(92, min(190, 8 * max(4, len(source_header)) + 76))
            table.setColumnWidth(c, width)
        header.set_selected(selected_indexes)
        header.selectionChanged.connect(
            lambda index, checked, table=table, header=header, sheet=sheet:
            self._on_column_toggled(sheet, table, header, index, checked)
        )
        for c in range(len(headers)):
            self._tint_column(table, c, c in selected_indexes)
        pv.addWidget(table, 1)
        return page, header, table

    @staticmethod
    def _tint_column(table: QTableWidget, column: int, selected: bool) -> None:
        for row in range(table.rowCount()):
            item = table.item(row, column)
            if item is None:
                continue
            item.setForeground(QColor("#344054" if selected else "#98A2B3"))
            item.setBackground(QColor("#FFFFFF" if selected else "#F8FAFC"))

    def _on_column_toggled(self, sheet: str, table: QTableWidget,
                           header: PreviewHeader, index: int, checked: bool) -> None:
        self._tint_column(table, index, checked)
        self._update_apply_state()
        if self._inherit:
            first = self.data.sheets[0]
            if sheet != first:
                self._overridden.add(sheet)
            else:
                self._propagate_inherit()
            self._update_inherit_state()

    def _set_sheet_selection(self, sheet: str, selected: set[int]) -> None:
        table = self._tables[sheet]
        header = self._headers[sheet]
        header.set_selected(set(selected))
        for col in range(table.columnCount()):
            self._tint_column(table, col, col in selected)
        self._update_apply_state()

    def _propagate_inherit(self) -> None:
        if not self._inherit or not self.data.sheets:
            return
        first = self.data.sheets[0]
        base = set(self._headers[first].selected())
        for sheet in self.data.sheets[1:]:
            if sheet in self._overridden:
                continue
            self._set_sheet_selection(sheet, base)

    def _on_inherit_toggled(self, enabled: bool) -> None:
        self._inherit = bool(enabled)
        overridden = set(self._overridden)
        self._overridden.clear()
        if self._inherit:
            self._propagate_inherit()
        else:
            for sheet in self.data.sheets[1:]:
                if sheet in overridden:
                    continue
                self._set_sheet_selection(sheet, set())
        self._update_inherit_state()

    def _update_inherit_state(self) -> None:
        if not hasattr(self, "inherit_btn"):
            return
        button = self.inherit_btn
        button.blockSignals(True)
        if self._inherit and self._overridden:
            button.setChecked(True)
            button.setIcon(icon("inherit", "#B54708", 16))
            button.setToolTip("部分继承")
        elif self._inherit:
            button.setChecked(True)
            button.setIcon(icon("inherit", "#175CD3", 16))
            button.setToolTip("自动继承已开启")
        else:
            button.setChecked(False)
            button.setIcon(icon("inherit", "#667085", 16))
            button.setToolTip("自动继承已关闭")
        button.blockSignals(False)

    def _set_current(self, checked: bool) -> None:
        index = self.sheet_tabs.currentIndex()
        if index < 0 or index >= len(self.data.sheets):
            return
        sheet = self.data.sheets[index]
        table = self._tables[sheet]
        selected = set(range(table.columnCount())) if checked else set()
        self._set_sheet_selection(sheet, selected)
        if self._inherit:
            if sheet != self.data.sheets[0]:
                self._overridden.add(sheet)
            else:
                self._propagate_inherit()
            self._update_inherit_state()

    def _set_all(self, checked: bool) -> None:
        for sheet in self._headers:
            table = self._tables[sheet]
            selected = set(range(table.columnCount())) if checked else set()
            self._set_sheet_selection(sheet, selected)
        if self._inherit and self.data.sheets:
            self._overridden = set(self.data.sheets[1:])
            self._update_inherit_state()

    def _update_apply_state(self) -> None:
        has = any(header.selected() for header in self._headers.values())
        self.apply_btn.setEnabled(has)

    def _apply(self) -> None:
        self.selected_columns = {
            sheet: {
                _col_letter(index + 1)
                for index in header.selected()
            }
            for sheet, header in self._headers.items()
        }
        self.accept()






class HeaderCheckBox(QWidget):
    """Small flat checkbox used in the scan table header (no label)."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = Qt.Unchecked
        self.setFixedSize(16, 16)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("全选 / 全不选")

    def set_state(self, state: Qt.CheckState) -> None:
        if state != self._state:
            self._state = state
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        draw_flat_check(painter, QRectF(0.5, 0.5, 15, 15), self._state)
        painter.end()


class DeviceScanDialog(MacDialog):
    """Discover read-only Alicat devices before opening a control session."""

    HEADERS = ["连接", "串口", "描述", "Unit", "气体", "压力", "温度", "流量", "设定", "精度", "固件", "控制", "型号/序列", "状态"]

    def __init__(self, cfg: AppConfig, demo: bool = False, parent=None,
                 known_devices: list[DiscoveredDevice] | None = None,
                 connected_ports: set[str] | None = None,
                 embedded: bool = False,
                 tool: bool = False):
        super().__init__(parent, embedded=embedded, tool=tool)
        self.cfg = cfg
        self.demo = demo
        self.worker: DiscoveryWorker | None = None
        self.result = DiscoveryResult()
        self.selected_devices: list = []
        self._known_devices = list(known_devices or [])
        self._connected_ports = set(connected_ports or set())
        self._closing = False
        self._row_checks: list[HeaderCheckBox] = []
        self.setWindowTitle("扫描设备 — 串口 / Alicat 流量计")
        self.resize(1120, 620)
        self.setMinimumSize(1120, 620)
        self.setModal(True)
        # The platform briefly maps a default native frame before the final
        # one.  Keep this dialog fully transparent until exec() has shown the
        # final window, so that pre-frame cannot paint anything.
        # Keep the native window off-screen until exec() has applied the final
        # size and cleared this attribute; otherwise Windows maps a default
        # tiny titled frame for one frame on the scan click.

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.progress = QLabel("准备扫描…")
        _progress_style(self.progress, "#175CD3")
        top.addWidget(self.progress, 1)
        self.title = QLabel("可直接扫描，不需要先连接设备")
        # The macOS chrome already shows the window title; a second big
        # heading inside the body would repeat it.
        self.title.setVisible(False)
        self.title.setStyleSheet("font-size:14px; font-weight:600; color:#101828;")
        top.addWidget(self.title)
        top.addStretch(1)
        # Only demo needs a badge here; "只读扫描" described the protocol, not a
        # mode the operator can act on, and it read like a second button.
        self.demo_label = QLabel("演示模式", self)
        self.demo_label.setStyleSheet(
            "font-size:10.5px; color:#175CD3; background:#EFF8FF;"
            "border-radius:7px; padding:3px 8px;"
        )
        top.addWidget(self.demo_label)
        # Set visibility only after the label has a parent/layout owner: a
        # parentless QLabel made visible first would briefly map as its own
        # top-level 65x21 window on the scan click.
        self.demo_label.setVisible(bool(demo))
        self.scan_action_btn = QPushButton("重新扫描")
        self.scan_action_btn.setMinimumWidth(116)
        self.scan_action_btn.clicked.connect(self._toggle_scan)
        top.addWidget(self.scan_action_btn)
        layout.addLayout(top)

        help_label = QLabel(
            '<span style="color:#475467;">扫描所有串口的 Unit A–Z，读取气体、'
            'P/T、流量、固件与控制变量。<br></span>'
            '<span style="color:#475467;">勾选需要<b>连接</b>的设备，取消勾选需要'
            '<b>断开</b>的设备；</span>'
            '<span style="color:#1D4ED8; font-weight:600;">点击“应用连接”</span>'
            '<span style="color:#475467;">会自动连接已勾选的、断开未勾选的。</span>'
        )
        help_label.setTextFormat(Qt.RichText)
        help_label.setWordWrap(True)
        help_label.setStyleSheet("font-size:10.5px; color:#475467;")
        help_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.scan_bar = QProgressBar()
        self.scan_bar.setRange(0, 0)
        self.scan_bar.setTextVisible(False)
        self.scan_bar.setFixedHeight(6)
        self.scan_bar.setVisible(False)
        layout.addWidget(self.scan_bar)
        self._scan_progress = ""
        self._scan_pulse = 0
        self._scan_timer = QTimer(self)
        self._scan_timer.setInterval(420)
        self._scan_timer.timeout.connect(self._pulse_scan_status)

        # The operator's rule for this table: rows only, no vertical rules.
        self.table = readonly_table(QTableWidget(0, len(self.HEADERS)), self.HEADERS)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 54)
        self.header_check = HeaderCheckBox(header)
        self.header_check.clicked.connect(self._toggle_all_from_header)
        header.geometriesChanged.connect(self._position_header_check)
        header.sectionResized.connect(lambda *_: self._position_header_check())
        self._update_header_check()
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        for col in (5, 6, 7, 8, 9, 10, 11):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(12, QHeaderView.Interactive)
        self.table.setColumnWidth(12, 150)
        header.setSectionResizeMode(13, QHeaderView.Stretch)
        self.table.setMinimumHeight(300)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(help_label, 1)
        self.connect_btn = QPushButton("应用连接")
        self.connect_btn.setObjectName("primary")
        self.connect_btn.setEnabled(False)
        self.connect_btn.clicked.connect(self.accept)
        bottom.addWidget(self.connect_btn)
        layout.addLayout(bottom)

        QTimer.singleShot(0, self._position_header_check)
        # Same first-show path as Settings / Diagnostics: do not attach the
        # chrome in the constructor and do not recreate or resize the native
        # window in exec().  This dialog was the only one doing both, which is
        # why only this window could surface a 200x110 pre-frame.

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not getattr(self, '_scan_started', False):
            self._scan_started = True
            QTimer.singleShot(180, self, self.rescan)

    def _toggle_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.reject()
        else:
            self.rescan()

    def rescan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self._closing = False
        self._scan_progress = "正在扫描串口与 Unit A–Z"
        self._scan_pulse = 0
        self._scan_timer.start()
        self.title.setText("正在扫描设备…")
        _progress_style(self.progress, "#175CD3")
        self.scan_bar.setVisible(True)
        self.scan_bar.setRange(0, 0)
        self.scan_action_btn.setText("取消扫描")
        self.scan_action_btn.setEnabled(True)
        self.table.setRowCount(0)
        self._row_checks = []
        self.result = DiscoveryResult()
        self.selected_devices = []
        self.connect_btn.setEnabled(False)
        self.progress.setText("正在扫描串口与 Unit A–Z…")
        self.worker = DiscoveryWorker(
            self.cfg, demo=self.demo, parent=self,
            skip_ports=self._connected_ports,
        )
        self.worker.progress.connect(self._on_scan_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.failed.connect(self.worker.deleteLater)
        self.worker.start()

    def _on_scan_progress(self, message: str) -> None:
        self._scan_progress = message.rstrip("….")
        self._scan_pulse = 0
        self._pulse_scan_status()

    def _pulse_scan_status(self) -> None:
        if not self.scan_bar.isVisible():
            return
        dots = "." * ((self._scan_pulse % 3) + 1)
        self.progress.setText(f"{self._scan_progress}{dots}")
        self._scan_pulse += 1

    def _stop_scan_ui(self) -> None:
        self._scan_timer.stop()
        self.scan_bar.setVisible(False)
        self.title.setText("扫描设备 — 串口 / Alicat 流量计")
        self.scan_action_btn.setText("重新扫描")
        self.scan_action_btn.setEnabled(True)

    def _on_failed(self, message: str) -> None:
        if self._closing:
            return
        self.worker = None
        self._stop_scan_ui()
        self.progress.setText(f"扫描失败：{message}")
        _progress_style(self.progress, "#C0322F", 12)

    def _on_finished(self, result) -> None:
        if self._closing:
            return
        self.worker = None
        self._stop_scan_ui()
        self._merge_known(result)
        self.result = result
        self.table.setRowCount(0)
        self._row_checks = []
        for device in result.devices:
            row = self.table.rowCount()
            self.table.insertRow(row)
            check = QTableWidgetItem("")
            check.setFlags(check.flags() & ~Qt.ItemIsUserCheckable)
            self.table.setItem(row, 0, check)
            state = "已连接" if device.connected else "未连接"
            if device.status:
                state += " · " + ", ".join(device.status)
            values = [
                device.port, device.description, device.unit_id, device.gas,
                self._num(device.pressure), self._num(device.temperature),
                self._num(device.mass_flow), self._num(device.setpoint),
                f"{device.decimals} 位",
                device.firmware, device.control, device.manufacturer,
                state,
            ]
            for col, value in enumerate(values, start=1):
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignCenter)
                if col == 12:
                    item.setToolTip(device.manufacturer or device.raw or "")
                if col == 13:
                    item.setToolTip(device.raw or "")
                self.table.setItem(row, col, item)
            self._add_row_check(row, device.selected)
            self.table.setRowHeight(row, 28)
        self._update_header_check()
        self._position_header_check()
        self.table.setColumnWidth(0, 54)
        self.connect_btn.setEnabled(bool(result.devices))
        cancelled = any("取消" in issue for issue in result.issues)
        self.progress.setText(
            ("扫描已取消。" if cancelled else
             f"扫描完成：{len(result.ports)} 个串口，发现 {len(result.devices)} 台 Alicat")
            + (f"；{len(result.issues)} 个串口无法打开"
               if result.issues and not cancelled else "")
        )
        _progress_style(self.progress, "#475467", 12)
        if not result.devices:
            self.progress.setToolTip("\n".join(result.issues))

    @staticmethod
    def _num(value) -> str:
        return "—" if value is None else f"{value:.3g}"

    def _merge_known(self, result: DiscoveryResult) -> None:
        by_key = {
            (str(device.port).strip().upper(), str(device.unit_id).strip().upper()): device
            for device in result.devices
        }
        for known in self._known_devices:
            key = (known.port.strip().upper(), known.unit_id.strip().upper())
            current = by_key.get(key)
            if current is None:
                result.devices.append(known)
                by_key[key] = known
                continue
            current.connected = known.connected
            if known.connected:
                current.selected = True
            if known.gas:
                current.gas = known.gas
            for attr in ("pressure", "temperature", "mass_flow", "setpoint",
                         "firmware", "control", "manufacturer", "decimals"):
                value = getattr(known, attr)
                if value not in (None, "", 4):
                    setattr(current, attr, value)
            if known.raw and not current.raw:
                current.raw = known.raw

    def _position_header_check(self) -> None:
        if not hasattr(self, "header_check"):
            return
        header = self.table.horizontalHeader()
        x = header.sectionViewportPosition(0)
        if x < 0:
            self.header_check.hide()
            return
        width = 16
        height = 16
        left = x + max(0, (header.sectionSize(0) - width) // 2)
        # The row checkbox sits in a centred layout cell; the header must use
        # the same centre or it reads one or two pixels to the right.
        top = max(0, (header.height() - height) // 2)
        self.header_check.setGeometry(left, top, width, height)
        self.header_check.show()
        self.header_check.raise_()

    def _toggle_all_from_header(self) -> None:
        self._set_all(not self._all_checked())

    def _add_row_check(self, row: int, checked: bool) -> None:
        cell = QWidget(self.table)
        cell.setStyleSheet("background:transparent;")
        lay = QHBoxLayout(cell)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setAlignment(Qt.AlignCenter)
        box = HeaderCheckBox(cell)
        box.setToolTip("勾选此设备")
        box.set_state(Qt.Checked if checked else Qt.Unchecked)
        box.clicked.connect(lambda row=row: self._toggle_row(row))
        lay.addWidget(box)
        self.table.setCellWidget(row, 0, cell)
        self._row_checks.append(box)

    def _toggle_row(self, row: int) -> None:
        if not 0 <= row < len(self._row_checks):
            return
        box = self._row_checks[row]
        box.set_state(
            Qt.Unchecked if box._state == Qt.Checked else Qt.Checked
        )
        self._update_header_check()

    def _all_checked(self) -> bool:
        return bool(self._row_checks) and all(
            box._state == Qt.Checked for box in self._row_checks
        )

    def _update_header_check(self) -> None:
        rows = len(self._row_checks)
        checked = sum(1 for box in self._row_checks if box._state == Qt.Checked)
        if rows == 0 or checked == 0:
            state = Qt.Unchecked
        elif checked == rows:
            state = Qt.Checked
        else:
            state = Qt.PartiallyChecked
        item = self.table.horizontalHeaderItem(0)
        if item is not None:
            item.setText("")
            item.setToolTip("点击表头全选 / 全不选")
        if hasattr(self, "header_check"):
            self.header_check.set_state(state)

    def _set_all(self, checked: bool) -> None:
        for box in self._row_checks:
            box.set_state(Qt.Checked if checked else Qt.Unchecked)
        self._update_header_check()

    def choose_selected(self) -> None:
        self.selected_devices = []
        for row, device in enumerate(self.result.devices):
            if row < len(self._row_checks) and self._row_checks[row]._state == Qt.Checked:
                self.selected_devices.append(device)

    def accept(self) -> None:
        # Ticking means connect, leaving a device unticked means disconnect.
        # Ticking nothing is therefore a real request: disconnect everything
        # and give the serial ports back, which is what an operator needs when
        # another program has to take them.
        self.choose_selected()
        self.disconnect_all = not self.selected_devices
        super().accept()

    def _cancel_running_scan(self) -> bool:
        worker = self.worker
        if worker is None or not worker.isRunning():
            return True
        self._closing = True
        self.scan_action_btn.setEnabled(False)
        self.progress.setText("正在取消扫描…")
        _progress_style(self.progress, "#B54708")
        worker.cancel()
        # Never make closing depend on a serial driver returning.  If the
        # worker is still inside a bounded serial read, detach it from the
        # dialog and let it finish in the background; the dialog itself can
        # close immediately and deterministically.
        worker.wait(180)
        if worker.isRunning():
            try:
                worker.progress.disconnect()
                worker.finished.disconnect()
                worker.failed.disconnect()
            except (RuntimeError, TypeError):
                pass
            from ..thread_guard import keep_alive

            keep_alive(worker)
        self.worker = None
        self._scan_timer.stop()
        self.scan_bar.setVisible(False)
        return True

    def reject(self) -> None:
        if not self._cancel_running_scan():
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if not self._cancel_running_scan():
            event.ignore()
            return
        super().closeEvent(event)
