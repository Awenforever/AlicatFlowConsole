
class AboutDialog(QDialog):
    """What this console is, where its data lives, and what it is not."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from ..config import app_data_dir

        self.setWindowTitle("关于")
        self.setModal(True)
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 16)
        layout.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(14)
        mark = QLabel()
        mark.setPixmap(icon("about", "#316CF4", 34).pixmap(34, 34))
        head.addWidget(mark, 0, Qt.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        name = QLabel("Alicat 多气体工况控制台")
        name.setStyleSheet(
            "font-size:17px; font-weight:700; color:#101828;")
        titles.addWidget(name)
        version = QLabel("版本 " + __version__)
        version.setStyleSheet("font-size:12px; color:#667085;")
        titles.addWidget(version)
        head.addLayout(titles, 1)
        layout.addLayout(head)

        purpose = QLabel(
            "按 Excel 工况表逐个下发设定值到多台质量流量控制器，"
            "并在每次下发后回读确认。")
        purpose.setWordWrap(True)
        purpose.setStyleSheet("font-size:12.5px; color:#344054;")
        layout.addWidget(purpose)

        data_dir = app_data_dir()
        info = QFrame()
        info.setStyleSheet(
            "QFrame { background:#F8FAFC; border:1px solid #EAECF0;"
            " border-radius:9px; }")
        info_box = QVBoxLayout(info)
        info_box.setContentsMargins(14, 11, 14, 11)
        info_box.setSpacing(5)
        for label, value in (
            ("配置与日志", str(data_dir)),
            ("Excel 备份", str(data_dir / "excel-backups")),
        ):
            line = QHBoxLayout()
            line.setSpacing(8)
            tag = QLabel(label)
            tag.setStyleSheet("font-size:11.5px; color:#667085; border:none;")
            tag.setFixedWidth(76)
            line.addWidget(tag)
            path = QLabel(value)
            path.setStyleSheet(
                "font-size:11.5px; color:#1D2939; border:none;")
            path.setTextInteractionFlags(Qt.TextSelectableByMouse)
            line.addWidget(path, 1)
            info_box.addLayout(line)
        open_btn = QPushButton("打开文件夹")
        open_btn.setFixedHeight(28)
        open_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir))))
        row = QHBoxLayout()
        row.addWidget(open_btn)
        row.addStretch(1)
        info_box.addLayout(row)
        layout.addWidget(info)

        safety = QLabel(
            "本程序不是安全仪表，不能替代物理急停和硬件联锁。")
        safety.setWordWrap(True)
        safety.setStyleSheet(
            "background:#FFF6ED; color:#B54708; border-radius:8px;"
            " padding:8px 10px; font-size:12px;")
        layout.addWidget(safety)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.button(QDialogButtonBox.Ok).setText("关闭")
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

