"""A macOS-looking wrapper around Qt's non-native file dialog."""
from __future__ import annotations

from PySide6.QtCore import QFileInfo
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFileDialog, QFileIconProvider

from .icons import icon
from .mac_chrome import attach_mac_chrome


class MacIconProvider(QFileIconProvider):
    """Finder-like icons instead of the Windows shell ones."""

    def icon(self, argument):  # noqa: ANN001 - Qt overloads
        if isinstance(argument, QFileIconProvider.IconType):
            if argument == QFileIconProvider.Drive:
                return icon("drive_mac", "#8FA3BF", 18)
            if argument == QFileIconProvider.Folder:
                return icon("folder_mac", "#5AA7F0", 18)
            return icon("file_mac", "#98A2B3", 18)
        info = argument if isinstance(argument, QFileInfo) else QFileInfo(argument)
        if info.isDir():
            return icon("folder_mac", "#5AA7F0", 18)
        name = info.fileName().lower()
        if name.endswith((".xlsx", ".xlsm")):
            return icon("excel", "#12B76A", 18)
        return icon("file_mac", "#98A2B3", 18)


class MacFileDialog(QFileDialog):
    """Non-native file dialog with the app's chrome and icons."""

    def __init__(self, parent=None, caption: str = "选择文件", save: bool = False):
        super().__init__(parent, caption)
        self.setOption(QFileDialog.DontUseNativeDialog, True)
        self.setIconProvider(MacIconProvider())
        self.setAcceptMode(QFileDialog.AcceptSave if save
                           else QFileDialog.AcceptOpen)
        self.setViewMode(QFileDialog.Detail)
        attach_mac_chrome(self, caption)


def get_save_file_name(parent, caption: str, default_name: str,
                       name_filter: str) -> str:
    dialog = MacFileDialog(parent, caption, save=True)
    dialog.setNameFilters([name_filter])
    dialog.selectFile(default_name)
    if "." in default_name:
        dialog.setDefaultSuffix(default_name.rsplit(".", 1)[-1])
    if dialog.exec() == QFileDialog.Accepted and dialog.selectedFiles():
        return dialog.selectedFiles()[0]
    return ""
