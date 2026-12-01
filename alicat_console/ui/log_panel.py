"""Compact, filterable run-log panel.

A presentation layer over the existing SessionLogger: file logs stay
unchanged, rows use small severity chips instead of raw level text.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass

from PySide6.QtCore import QEvent, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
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
    "COND": ("#E8F7EF", "#067647"),
    "WARN": ("#FEF3E2", "#B54708"),
    "ERROR": ("#FEECEC", "#C0322F"),
    "DEBUG": ("#F2F4F7", "#667085"),
}
SUCCESS_TOKENS = ("成功", "已连接", "已加载", "已归零", "完成", "恢复正常")
CONDITION_PREFIXES = ("应用成功：", "全部归零完成", "部分归零", "手动设定 ")
LEVEL_NAMES = {
    "ALL": "全部", "COND": "工况", "INFO": "信息",
    "WARN": "告警", "ERROR": "错误", "DEBUG": "调试",
}
TAB_KEYS = ("ALL", "COND", "INFO", "WARN", "ERROR")
TAB_DOTS = {"COND": "#12B76A", "INFO": "#2563EB", "WARN": "#B54708",
            "ERROR": "#C0322F"}
ICON_QSS = (
    "QToolButton#logIconButton { border:none; background:transparent;"
    " padding:0; border-radius:5px; }"
    "QToolButton#logIconButton:hover { background:#F2F4F7; }"
)
CONTENT_QSS = (
    "QWidget#logContent { background:#FFFFFF; }"
    "QFrame#logRow { background:transparent; border:none; }"
    "QFrame#logRow:hover { background:#F8FAFC; }"
)
TAB_QSS = (
    "background:#F6F8FB; color:#667085; font-weight:600;"
    " border:none; border-radius:10px; padding:2px 7px; font-size:10.8px;"
)
TAB_QSS_ACTIVE = (
    "background:#D6E6FF; color:#0B4FD8; font-weight:700;"
    " border:none; border-radius:10px; padding:2px 7px; font-size:10.8px;"
)


def classify_level(level: str, message: str) -> str:
    """Map a logger level + message to the badge shown in the log panel."""
    if level == "WARNING":
        level = "WARN"
    if level == "INFO" and message.startswith(CONDITION_PREFIXES):
        return "COND"
    return level


class LogPanel(QFrame):
    copied = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("logPanel")
        self.entries: list[LogEntry] = []
        self._counts = dict.fromkeys(TAB_KEYS, 0)
        self._tabs_state = None
        self._styled_filter = None
        self._row_widgets: list[QWidget] = []
        self._entry_widgets: dict[int, QWidget] = {}
        self.filter = "ALL"
        self.max_entries = 1000
        self.setMinimumHeight(150)

        root = QVBoxLayout(self)
        root.setContentsMargins(13, 10, 13, 10)
        root.setSpacing(8)
        root.addLayout(self._header())
        root.addWidget(self._scroll_view(), 1)

        self.auto_scroll = QCheckBox("自动滚动", self)
        self.auto_scroll.setChecked(True)
        self.auto_scroll.setVisible(False)
        self._follow = True
        self.view.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self._update_tabs()
        self._render()

    def _icon_button(self, name: str, tooltip: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName("logIconButton")
        button.setIcon(icon(name, "#667085", 16))
        button.setIconSize(QSize(15, 15))
        button.setFixedSize(24, 24)
        button.setAutoRaise(True)
        button.setToolTip(tooltip)
        button.setStyleSheet(ICON_QSS)
        return button

    def _header(self) -> QHBoxLayout:
        head = QHBoxLayout()
        head.setSpacing(6)
        title_icon = QLabel()
        title_icon.setPixmap(icon("log", "#316CF4", 20).pixmap(20, 20))
        title = QLabel("运行日志")
        title.setObjectName("sectionTitle")
        head.addWidget(title_icon)
        head.addWidget(title)
        head.addSpacing(9)

        self.tab_buttons: dict[str, QToolButton] = {}
        for key in TAB_KEYS:
            button = QToolButton()
            button.setObjectName("logTab")
            button.setCheckable(True)
            button.setAutoRaise(True)
            button.setText(LEVEL_NAMES[key])
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            button.setFixedHeight(24)
            button.setCursor(Qt.PointingHandCursor)
            dot = TAB_DOTS.get(key)
            if dot:
                button.setIcon(icon("dot", dot, 11))
                button.setIconSize(QSize(11, 11))
            button.clicked.connect(lambda _=False, k=key: self.set_filter(k))
            head.addWidget(button)
            self.tab_buttons[key] = button
        head.addStretch(1)

        self.search_btn = self._icon_button("search", "搜索日志")
        self.search_btn.clicked.connect(self._open_search)
        head.addWidget(self.search_btn)
        self.search = QLineEdit(self)
        self.search.setObjectName("logSearch")
        self.search.setPlaceholderText("搜索日志")
        self.search.setFixedSize(220, 26)
        self.search.setClearButtonEnabled(True)
        self.search.setVisible(False)
        self.search.installEventFilter(self)
        self.search.setStyleSheet(
            "QLineEdit#logSearch { background:#FFFFFF; border:1px solid #C7D2E0;"
            " border-radius:7px; padding:2px 8px; font-size:12px;"
            " color:#344054; }"
            "QLineEdit#logSearch:focus { border-color:#9DBBFF; }"
        )
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(140)
        self._search_timer.timeout.connect(self._render)
        self.search.textChanged.connect(self._on_search_text)

        self.copy_btn = self._icon_button("copy", "复制可见日志")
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

        clear_btn = self._icon_button("trash", "清空界面日志")
        clear_btn.clicked.connect(self.clear)
        head.addWidget(clear_btn)
        return head

    def _scroll_view(self) -> QScrollArea:
        self.view = QScrollArea()
        self.view.setObjectName("logScroll")
        self.view.setWidgetResizable(True)
        self.view.setFrameShape(QFrame.NoFrame)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._content = QWidget()
        self._content.setObjectName("logContent")
        self._content.setStyleSheet(CONTENT_QSS)
        # No layout manager: rows are positioned by hand so appending a line
        # never triggers a full relayout of every row above it.
        self._heights: dict[int, int] = {}
        self._live: dict[int, QWidget] = {}
        self._pool: list[QWidget] = []
        self._visible: list[LogEntry] = []
        self._width_measured = 0
        self._sync_pending = False
        self._visible_dirty = True
        self.view.setWidget(self._content)
        self.view.verticalScrollBar().valueChanged.connect(self._schedule_sync)
        return self.view

    @property
    def log_view(self):
        return self.view

    # -- entries -------------------------------------------------------
    def append(self, level: str, message: str, stamp: str) -> None:
        level = classify_level((level or "INFO").upper(), message)
        success = level in ("INFO", "COND") and any(
            t in message for t in SUCCESS_TOKENS
        )
        entry = LogEntry(stamp, level, message, success)
        self.entries.append(entry)
        self._counts["ALL"] += 1
        if level in self._counts:
            self._counts[level] += 1
        matches = self._matches(entry)
        if len(self.entries) > self.max_entries:
            dropped = self.entries[:-self.max_entries]
            dropped_ids = {id(old) for old in dropped}
            for old in dropped:
                for key in ("ALL", old.level):
                    if key in self._counts:
                        self._counts[key] -= 1
                self._heights.pop(id(old), None)
            self.entries = self.entries[-self.max_entries:]
            # Eviction only ever takes the oldest row, so trim the
            # visible list instead of rebuilding it.
            while self._visible and id(self._visible[0]) in dropped_ids:
                del self._visible[0]
        if matches:
            self._visible.append(entry)
        self._schedule_sync()
        empty = getattr(self, "_empty_label", None)
        if empty is not None:
            empty.setVisible(False)
        self._update_latest_button()
        self._update_tabs()

    def set_filter(self, key: str) -> None:
        new_key = key if key in TAB_KEYS else "ALL"
        if new_key == self.filter and self._visible:
            return
        self.filter = new_key
        for k, button in self.tab_buttons.items():
            button.setChecked(k == self.filter)
        self._visible_dirty = True
        self._visible = [e for e in self.entries if self._matches(e)]
        self._visible_dirty = False
        self._schedule_sync()
        self._update_tabs()

    def visible_entries(self) -> list[LogEntry]:
        return [entry for entry in self.entries if self._matches(entry)]

    def copy_visible(self) -> None:
        QApplication.clipboard().setText(self.toPlainText())
        self.copied.emit(len(self.visible_entries()))

    def toPlainText(self) -> str:
        return "\n".join(
            f"[{entry.stamp}] {entry.level} {entry.message}"
            for entry in self.visible_entries())

    def clear(self) -> None:
        self.entries.clear()
        self._counts = dict.fromkeys(TAB_KEYS, 0)
        self._tabs_state = None
        self._heights.clear()
        for widget in self._live.values():
            widget.hide()
            self._pool.append(widget)
        self._live.clear()
        self._visible = []
        self._schedule_sync()
        self._update_tabs()

    @staticmethod
    def _display_message(entry: LogEntry) -> str:
        text = entry.message.strip()
        if text.startswith("应用成功：") and "，耗时" in text:
            condition, timing = text[len("应用成功："):].split("，耗时", 1)
            return f"应用成功 · {condition}\n耗时 {timing}"
        return text

    # -- row widgets ---------------------------------------------------
    def _metrics(self):
        """Font metrics for a row, measured from one probe styled by the QSS.

        Deriving them from a probe keeps the theme the single source of truth
        for typography: the painted heights follow whatever the stylesheet
        says, instead of a second copy of the font sizes in Python.
        """
        cached = getattr(self, "_metric_cache", None)
        if cached is not None:
            return cached
        probe = self._build_row()
        stamp, badge, message = probe._log_parts   # noqa: SLF001
        badge.setStyleSheet(
            "background:#FFFFFF; color:#000000; border-radius:10px;"
            " padding:0px; font-size:11px; font-weight:600;")
        for widget in (stamp, badge, message):
            widget.ensurePolished()
        badge_fm = QFontMetrics(badge.font())
        stamp_fm = QFontMetrics(stamp.font())
        message_fm = QFontMetrics(message.font())
        widths = {name: max(42, badge_fm.horizontalAdvance(name) + 16)
                  for name in set(LEVEL_NAMES.values())}
        badge_h = max(21, badge_fm.height() + 6)
        text_h = message_fm.height()
        inset = max(0, (badge_h - text_h) // 2)
        self._metric_cache = (message_fm, widths, badge_h, text_h, inset,
                              stamp_fm.horizontalAdvance("00:00:00") + 2)
        probe.setParent(None)
        probe.deleteLater()
        return self._metric_cache

    def _build_row(self) -> QWidget:
        row = QFrame()
        row.setObjectName("logRow")
        line = QHBoxLayout(row)
        line.setContentsMargins(8, 3, 8, 3)
        line.setSpacing(8)
        stamp = QLabel("")
        stamp.setObjectName("logTime")
        stamp.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        badge = QLabel("")
        badge.setObjectName("logBadge")
        badge.setAlignment(Qt.AlignCenter)
        message = QLabel("")
        message.setObjectName("logMessage")
        message.setWordWrap(True)
        message.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        message.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        message.setTextInteractionFlags(Qt.TextSelectableByMouse)
        line.addWidget(stamp, 0, Qt.AlignTop)
        line.addWidget(badge, 0, Qt.AlignTop)
        line.addWidget(message, 1)
        row._log_parts = (stamp, badge, message)   # noqa: SLF001
        return row

    def _fill_row(self, row: QWidget, entry: LogEntry) -> None:
        stamp, badge, message = row._log_parts   # noqa: SLF001
        badge_widths, badge_h, text_h, inset, stamp_w = (
            self._metrics()[1], self._metrics()[2],
            self._metrics()[3], self._metrics()[4],
            self._metrics()[5])
        bg, fg = LEVEL_STYLE.get(entry.level, LEVEL_STYLE["INFO"])
        badge_text = LEVEL_NAMES.get(entry.level, entry.level)
        badge.setText(badge_text)
        badge.setFixedSize(badge_widths.get(badge_text, 42), badge_h)
        badge.setStyleSheet(
            f"background:{bg}; color:{fg}; border-radius:10px;"
            " padding:0px; font-size:11px; font-weight:600;")
        stamp.setText(entry.stamp)
        stamp.setFixedWidth(stamp_w)
        stamp.setFixedHeight(max(text_h + inset, badge_h))
        raw = self._display_message(entry)
        highlighted = self._highlighted(raw)
        if highlighted is not None:
            message.setTextFormat(Qt.RichText)
            message.setText(highlighted)
        else:
            message.setTextFormat(Qt.PlainText)
            message.setText(raw)
        if inset:
            message.setContentsMargins(0, inset, 0, 0)

    def _take_row(self) -> QWidget:
        if self._pool:
            return self._pool.pop()
        return self._build_row()

    def _row_height(self, entry: LogEntry, width: int) -> int:
        cached = self._heights.get(id(entry))
        if cached is not None and self._width_measured == width:
            return cached
        (message_fm, badge_widths, badge_h, text_h, inset,
         stamp_w) = self._metrics()
        badge_text = LEVEL_NAMES.get(entry.level, entry.level)
        message_width = max(40, width - 16 - stamp_w - 8
                            - badge_widths.get(badge_text, 42) - 8)
        text = self._display_message(entry)
        rect = message_fm.boundingRect(QRect(0, 0, message_width, 10000),
                                       Qt.TextWordWrap, text)
        height = max(text_h + inset, badge_h) + 6
        if rect.height() > text_h:
            height = max(rect.height() + inset, badge_h) + 6
        self._heights[id(entry)] = height
        return height

    def _schedule_sync(self) -> None:
        if self._sync_pending:
            return
        self._sync_pending = True
        QTimer.singleShot(0, self._sync_rows)

    def _sync_rows(self) -> None:
        self._sync_pending = False
        try:
            content = self._content
            width = max(80, content.width())
        except RuntimeError:
            return
        if width != self._width_measured:
            self._width_measured = width
            self._heights.clear()
        entries = self._visible
        heights = [self._row_height(entry, width) for entry in entries]
        total = sum(heights)
        content.setFixedHeight(max(total, 1))
        bar = self.view.verticalScrollBar()
        top = bar.value()
        viewport_h = self.view.viewport().height()
        overscan = 220
        y = 0
        live_ids = set()
        for entry, height in zip(entries, heights):
            visible_band = y + height >= top - overscan and y <= top + viewport_h + overscan
            if visible_band and self._matches(entry):
                widget = self._live.get(id(entry))
                if widget is None:
                    widget = self._take_row()
                    self._fill_row(widget, entry)
                    widget.setParent(content)
                    self._live[id(entry)] = widget
                widget.setGeometry(0, y, width, height)
                widget.show()
                live_ids.add(id(entry))
            y += height
        for entry_id, widget in list(self._live.items()):
            if entry_id not in live_ids:
                widget.hide()
                self._pool.append(widget)
                self._live.pop(entry_id)
        if not self._visible:
            empty = getattr(self, "_empty_label", None)
            if empty is None:
                empty = self._empty_label = QLabel(
                    "暂无匹配日志" if self.entries else "暂无日志",
                    content)
                empty.setAlignment(Qt.AlignCenter)
                empty.setStyleSheet(
                    "color:#98A2B3; font-size:11px; padding:22px 0;")
            empty.setGeometry(0, 0, width, 60)
            empty.show()
        elif getattr(self, "_empty_label", None) is not None:
            self._empty_label.hide()
        if self._follow:
            self._scroll_to_bottom()
        self._update_latest_button()

    def _matches(self, entry: LogEntry) -> bool:
        if self.filter != "ALL" and entry.level != self.filter:
            return False
        query = self.search.text().strip().casefold()
        return not (query and query not in entry.message.casefold())

    def _render(self) -> None:
        self._width_measured = 0
        self._heights.clear()
        self._visible_dirty = True
        self._visible = [e for e in self.entries if self._matches(e)]
        self._visible_dirty = False
        self._sync_rows()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._schedule_sync()

    max_rendered = 160

    def _scroll_to_bottom(self) -> None:
        # The panel can be closed (and its C++ widgets destroyed) between the
        # scheduling of this tick and its delivery; a bare lambda then raises
        # "Internal C++ object already deleted" inside the event loop and takes
        # the whole window down.  Re-resolve the bar and guard the call.
        def _pin() -> None:
            try:
                bar = self.view.verticalScrollBar()
                bar.setValue(bar.maximum())
            except RuntimeError:
                return

        _pin()
        # Wrapped rows resize after the layout pass; a second tick shows the
        # newest line instead of stopping just short of the tail.
        QTimer.singleShot(0, _pin)

    def _on_scroll(self, value: int) -> None:
        self._follow = value >= self.view.verticalScrollBar().maximum() - 4
        self._update_latest_button()

    def _update_latest_button(self) -> None:
        self.latest_btn.setVisible(not self._follow and bool(self.entries))

    def _resume_follow(self) -> None:
        self._follow = True
        self._scroll_to_bottom()
        self._update_latest_button()

    def _update_tabs(self) -> None:
        counts = self._counts
        state = (self.filter, tuple(counts[key] for key in TAB_KEYS))
        if state == self._tabs_state:
            return
        self._tabs_state = state
        restyle = self._styled_filter != self.filter
        self._styled_filter = self.filter
        for key, button in self.tab_buttons.items():
            text = f"{LEVEL_NAMES[key]} {counts[key]}"
            if button.text() != text:
                button.setText(text)
            button.setChecked(key == self.filter)
            if restyle:
                button.setStyleSheet(
                    TAB_QSS_ACTIVE if key == self.filter else TAB_QSS)

    def _open_search(self) -> None:
        self.search_btn.setVisible(False)
        self._place_search()
        self.search.setVisible(True)
        self.search.raise_()
        self.search.setFocus()
        self.search.selectAll()
        # Focus-less widgets (rows, labels, background) never produced
        # FocusOut, so watch presses while the field is open.
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def _place_search(self) -> None:
        """Float the field under the icon, always inside the panel."""
        anchor = self.search_btn.mapTo(self, self.search_btn.rect().bottomRight())
        width = min(220, max(120, self.width() - 16))
        height = self.search.height()
        x, y = anchor.x() - width + 4, anchor.y() + 4
        if y + height > self.height() - 6:
            y = max(6, anchor.y() - height - self.search_btn.height() - 4)
        x = max(8, min(x, max(8, self.width() - width - 8)))
        self.search.setGeometry(x, y, width, height)

    def _maybe_close_search(self) -> None:
        if self.search.hasFocus() or self.search.text().strip():
            return
        self.search.setVisible(False)
        self.search_btn.setVisible(True)
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)

    def _on_search_text(self, text: str) -> None:
        self._search_timer.start()
        if not text.strip() and not self.search.hasFocus():
            self._maybe_close_search()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.search.isVisible():
            self._place_search()

    def eventFilter(self, obj, event) -> bool:
        if obj is not self.search:
            if self.search.isVisible() and event.type() == QEvent.MouseButtonPress:
                inside = self.search.geometry().contains(
                    self.search.mapFromGlobal(event.globalPosition().toPoint()))
                if not inside:
                    self.search.clearFocus()
                    QTimer.singleShot(0, self._maybe_close_search)
            return False
        kind = event.type()
        if kind == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self.search.clear()
            self.search.clearFocus()
            self._maybe_close_search()
            return True
        if kind == QEvent.FocusOut:
            QTimer.singleShot(0, self._maybe_close_search)
        return super().eventFilter(obj, event)

    def _highlighted(self, text: str) -> str | None:
        query = self.search.text().strip()
        if not query:
            return None
        parts: list[str] = []
        cursor = 0
        for match in re.finditer(re.escape(query), text, re.IGNORECASE):
            parts.append(
                html.escape(text[cursor:match.start()]).replace("\n", "<br>"))
            parts.append(
                '<span style="background:#FFF1B8; color:#7A4F01;">'
                + html.escape(match.group(0)) + "</span>"
            )
            cursor = match.end()
        parts.append(html.escape(text[cursor:]).replace("\n", "<br>"))
        return "".join(parts)
