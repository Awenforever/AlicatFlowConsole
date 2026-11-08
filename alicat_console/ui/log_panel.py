"""Compact, filterable run-log panel.

The panel is a presentation layer over the existing SessionLogger: file logs
remain unchanged.  Rows use small severity chips instead of raw level text.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from .icons import icon


@dataclass
class LogEntry:
    stamp: str
    level: str
    message: str
    success: bool = False


LEVEL_STYLE = {
    "INFO": ("#EFF4FF", "#2563EB"),
    "WARN": ("#FFFAEB", "#B54708"),
    "ERROR": ("#FEF3F2", "#B42318"),
    "DEBUG": ("#F2F4F7", "#667085"),
}
SUCCESS_TOKENS = ("成功", "已连接", "已加载", "已归零", "完成", "恢复正常")


class ElidedLabel(QLabel):
    """A single-line label that ellipsizes instead of wrapping."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full = text
        self.setWordWrap(False)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt API
        self._full = text
        self._elide()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        shown = self.fontMetrics().elidedText(
            self._full, Qt.ElideRight, max(0, self.width())
        )
        super().setText(shown)


class LogPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("logPanel")
        self.entries: list[LogEntry] = []
        self.filter = "ALL"
        self.max_entries = 1000
        self.setMinimumHeight(150)

        root = QVBoxLayout(self)
        root.setContentsMargins(13, 10, 13, 10)
        root.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(7)
        title_icon = QLabel()
        title_icon.setPixmap(icon("log", "#316CF4", 20).pixmap(20, 20))
        title = QLabel("运行日志")
        title.setObjectName("sectionTitle")
        head.addWidget(title_icon)
        head.addWidget(title)
        head.addSpacing(12)

        self.tab_buttons: dict[str, QToolButton] = {}
        for key, text, dot in (
            ("ALL", "全部", ""),
            ("INFO", "信息", "#2563EB"),
            ("WARN", "告警", "#D97706"),
            ("ERROR", "错误", "#DC2626"),
        ):
            button = QToolButton()
            button.setObjectName("logTab")
            button.setCheckable(True)
            button.setAutoRaise(True)
            button.setText(text)
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            button.setFixedHeight(26)
            button.setCursor(Qt.PointingHandCursor)
            if dot:
                button.setIcon(icon("dot", dot, 13))
                button.setIconSize(QSize(13, 13))
            button.clicked.connect(lambda _=False, k=key: self.set_filter(k))
            head.addWidget(button)
            self.tab_buttons[key] = button
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("logSearch")
        self.search.setPlaceholderText("搜索日志")
        self.search.setFixedSize(170, 26)
        self.search.setClearButtonEnabled(True)
        self.search.setStyleSheet(
            "QLineEdit#logSearch { background:#FFFFFF; border:1px solid #E4E7EC;"
            " border-radius:6px; padding:2px 8px; font-size:11px;"
            " color:#344054; }"
            "QLineEdit#logSearch:focus { border-color:#9DBBFF; }"
        )
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(140)
        self._search_timer.timeout.connect(self._render)
        self.search.textChanged.connect(lambda _text: self._search_timer.start())
        head.addWidget(self.search)
        self.copy_btn = QToolButton()
        self.copy_btn.setObjectName("logIconButton")
        self.copy_btn.setIcon(icon("copy", "#667085", 14))
        self.copy_btn.setIconSize(QSize(14, 14))
        self.copy_btn.setFixedSize(26, 26)
        self.copy_btn.setAutoRaise(True)
        self.copy_btn.setToolTip("复制可见日志")
        self.copy_btn.setStyleSheet(
            "QToolButton#logIconButton { border:none; background:transparent;"
            " border-radius:5px; }"
            "QToolButton#logIconButton:hover { background:#F2F4F7; }"
        )
        self.copy_btn.clicked.connect(self.copy_visible)
        head.addWidget(self.copy_btn)
        self.latest_btn = QToolButton()
        self.latest_btn.setObjectName("logLatestButton")
        self.latest_btn.setText("最新")
        self.latest_btn.setIcon(icon("chevron", "#175CD3", 12))
        self.latest_btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.latest_btn.setFixedHeight(24)
        self.latest_btn.setCursor(Qt.PointingHandCursor)
        self.latest_btn.setToolTip("回到最新")
        self.latest_btn.setStyleSheet(
            "QToolButton#logLatestButton { border:none; background:#EAF2FF;"
            " color:#175CD3; border-radius:12px; padding:2px 9px;"
            " font-size:10.5px; font-weight:600; }"
            "QToolButton#logLatestButton:hover { background:#DDEBFF; }"
        )
        self.latest_btn.clicked.connect(self._resume_follow)
        self.latest_btn.hide()
        head.addWidget(self.latest_btn)
        clear_btn = QPushButton(" 清空")
        clear_btn.setObjectName("quietButton")
        clear_btn.setIcon(icon("trash", "#667085", 13))
        clear_btn.setToolTip("清空界面日志")
        clear_btn.setFixedHeight(26)
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self.clear)
        head.addWidget(clear_btn)
        root.addLayout(head)

        self.view = QScrollArea()
        self.view.setObjectName("logScroll")
        self.view.setWidgetResizable(True)
        self.view.setFrameShape(QFrame.NoFrame)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._content = QWidget()
        self._content.setObjectName("logContent")
        self._content.setStyleSheet("QWidget#logContent { background:#FFFFFF; }")
        self._rows = QVBoxLayout(self._content)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.setSpacing(2)
        self._rows.addStretch(1)
        self.view.setWidget(self._content)
        root.addWidget(self.view, 1)

        # Kept as a hidden compatibility attribute; the target UI always
        # follows the tail unless the user scrolls back through history.
        self.auto_scroll = QCheckBox("自动滚动", self)
        self.auto_scroll.setChecked(True)
        self.auto_scroll.setVisible(False)
        self._follow = True
        self.view.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self._update_tabs()
        self._render()

    @property
    def log_view(self):
        return self.view

    def append(self, level: str, message: str, stamp: str) -> None:
        level = (level or "INFO").upper()
        if level == "WARNING":
            level = "WARN"
        success = level == "INFO" and any(t in message for t in SUCCESS_TOKENS)
        self.entries.append(LogEntry(stamp, level, message, success))
        if len(self.entries) > self.max_entries:
            self.entries = self.entries[-self.max_entries:]
        self._render()
        self._update_tabs()

    def _matches(self, entry: LogEntry) -> bool:
        if self.filter != "ALL" and entry.level != self.filter:
            return False
        query = self.search.text().strip().casefold() if hasattr(self, "search") else ""
        if query and query not in entry.message.casefold():
            return False
        return True

    def _render(self) -> None:
        while self._rows.count():
            item = self._rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        follow = self._follow
        visible = [e for e in self.entries if self._matches(e)]
        if not visible:
            empty = QLabel("暂无匹配日志" if self.entries else "暂无日志")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(
                "color:#98A2B3; font-size:11px; padding:22px 0;"
            )
            self._rows.addWidget(empty)
        for entry in visible:
            self._rows.addWidget(self._entry_widget(entry))
        self._rows.addStretch(1)
        if follow:
            self._follow = True
            QTimer.singleShot(0, self._scroll_to_bottom)
            QTimer.singleShot(30, self._scroll_to_bottom)
        self._update_latest_button()

    def _entry_widget(self, entry: LogEntry) -> QWidget:
        bg, fg = LEVEL_STYLE.get(entry.level, LEVEL_STYLE["INFO"])
        row = QFrame()
        row.setObjectName("logRow")
        row.setFrameShape(QFrame.NoFrame)
        row.setLineWidth(0)
        row.setStyleSheet(
            "QFrame#logRow { background:transparent; border:none; }"
            "QFrame#logRow:hover { background:#F8FAFC; }"
        )
        row.setMinimumHeight(32)
        line = QHBoxLayout(row)
        line.setContentsMargins(8, 4, 8, 4)
        line.setSpacing(8)
        stamp = QLabel(entry.stamp)
        stamp.setObjectName("logTime")
        stamp.ensurePolished()
        stamp.setFixedWidth(
            stamp.fontMetrics().horizontalAdvance("00:00:00") + 2
        )
        stamp.setFixedHeight(18)
        stamp.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        line.addWidget(stamp, 0, Qt.AlignTop)
        badge = QLabel({"INFO": "信息", "WARN": "告警",
                        "ERROR": "错误", "DEBUG": "调试"}.get(entry.level, entry.level))
        badge.setObjectName("logBadge")
        badge.setFixedSize(40, 18)
        badge.setAlignment(Qt.AlignCenter)
        badge.setStyleSheet(
            f"background:{bg}; color:{fg}; border-radius:7px;"
            " padding:0; font-size:9px; font-weight:600;"
        )
        line.addWidget(badge, 0, Qt.AlignTop)
        message = QLabel(self._display_message(entry))
        message.setObjectName("logMessage")
        message.setWordWrap(True)
        message.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        message.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        message.setToolTip(entry.message)
        line.addWidget(message, 1)
        return row

    @staticmethod
    def _display_message(entry: LogEntry) -> str:
        text = entry.message.strip()
        # The apply result is the log line operators read most often.  Split
        # the condition from the timing so it scans in two lines instead of a
        # single unreadable sentence.
        if text.startswith("应用成功：") and "，耗时" in text:
            condition, timing = text[len("应用成功："):].split("，耗时", 1)
            return f"应用成功 · {condition}\n耗时 {timing}"
        return text

    def _on_scroll(self, value: int) -> None:
        bar = self.view.verticalScrollBar()
        self._follow = value >= bar.maximum() - 4
        self._update_latest_button()

    def _update_latest_button(self) -> None:
        if hasattr(self, "latest_btn"):
            self.latest_btn.setVisible(
                not self._follow and bool(self.entries)
            )

    def _resume_follow(self) -> None:
        self._follow = True
        self._scroll_to_bottom()
        self._update_latest_button()

    def _scroll_to_bottom(self) -> None:
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum())
        # Wrapped rows change their height only after the layout pass; a
        # second tick makes the newest line visible instead of stopping just
        # short of the tail.
        QTimer.singleShot(0, lambda: bar.setValue(bar.maximum()))

    def set_filter(self, key: str) -> None:
        self.filter = key if key in ("ALL", "INFO", "WARN", "ERROR") else "ALL"
        for k, button in self.tab_buttons.items():
            button.setChecked(k == self.filter)
        self._render()
        self._update_tabs()

    def _update_tabs(self) -> None:
        counts = {"ALL": len(self.entries), "INFO": 0, "WARN": 0, "ERROR": 0}
        for entry in self.entries:
            if entry.level in counts:
                counts[entry.level] += 1
        labels = {"ALL": "全部", "INFO": "信息", "WARN": "告警", "ERROR": "错误"}
        for key, button in self.tab_buttons.items():
            button.setText(f"{labels[key]} {counts[key]}")
            button.setToolTip("")
            button.setChecked(key == self.filter)
            button.setStyleSheet(
                "background:#D6E6FF; color:#0B4FD8; font-weight:700;"
                " border:none; border-radius:13px; padding:4px 12px;"
                if key == self.filter else
                "background:#F6F8FB; color:#667085; font-weight:600;"
                " border:none; border-radius:13px; padding:4px 12px;"
            )

    def clear(self) -> None:
        self.entries.clear()
        self._render()
        self._update_tabs()

    def visible_entries(self) -> list[LogEntry]:
        return [entry for entry in self.entries if self._matches(entry)]

    def copy_visible(self) -> None:
        QApplication.clipboard().setText(self.toPlainText())

    def toPlainText(self) -> str:
        return "\n".join(
            f"[{entry.stamp}] {entry.level} {entry.message}"
            for entry in self.visible_entries()
        )

    def count_text(self) -> str:
        info = sum(1 for e in self.entries if e.level == "INFO")
        warn = sum(1 for e in self.entries if e.level == "WARN")
        error = sum(1 for e in self.entries if e.level == "ERROR")
        return f"{info} 信息 · {warn} 告警 · {error} 错误"
