
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# 1. dialog sizes itself to its content and keeps a working size grip
sub('alicat_console/ui/mac_chrome.py',
    '''    grip = QSizeGrip(wrapper)
    grip.setStyleSheet("background: transparent;")
    grip.setFixedSize(14, 14)''',
    '''    grip = QSizeGrip(wrapper)
    grip.setStyleSheet("background: transparent;")
    grip.setFixedSize(14, 14)
    # In the layout, not absolutely positioned: an instance-level resizeEvent
    # assignment is never called by Qt's virtual dispatch, so the grip used to
    # sit at (0,0) and resizing looked impossible.
    inner.addWidget(grip, 0, Qt.AlignRight | Qt.AlignBottom)''')

sub('alicat_console/ui/mac_chrome.py',
    '''    dialog._mac_wrapper = wrapper
    dialog._mac_body = body
    dialog._mac_grip = grip

    def place_grip(_event=None) -> None:
        grip.move(wrapper.width() - 14, wrapper.height() - 14)
        grip.raise_()

    wrapper.resizeEvent = place_grip  # type: ignore[assignment]
    place_grip()''',
    '''    dialog._mac_wrapper = wrapper
    dialog._mac_body = body
    dialog._mac_grip = grip
    dialog._fitted = False
    QTimer.singleShot(0, lambda: _fit_dialog_to_content(dialog))


def _fit_dialog_to_content(dialog) -> None:
    """Grow the dialog so its content is complete on first open."""
    if getattr(dialog, "_fitted", False):
        return
    dialog._fitted = True
    screen = dialog.screen() or QGuiApplication.primaryScreen()
    available = screen.availableGeometry() if screen else None
    hint = dialog.sizeHint()
    width = max(hint.width(), dialog.width())
    height = max(hint.height(), dialog.height())
    if available is not None:
        width = min(width, int(available.width() * 0.94))
        height = min(height, int(available.height() * 0.94))
    dialog.resize(width, height)
    if available is not None:
        screen_rect = available
        dialog.move(
            screen_rect.left() + (screen_rect.width() - width) // 2,
            screen_rect.top() + (screen_rect.height() - height) // 2,
        )
    dialog.setMinimumSize(min(hint.width(), width),
                          min(hint.height(), height))''')

sub('alicat_console/ui/mac_chrome.py',
    '''from PySide6.QtCore import QPoint, Qt''',
    '''from PySide6.QtCore import QPoint, QTimer, Qt''')

sub('alicat_console/ui/mac_chrome.py',
    '''from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel,
                               QSizeGrip, QVBoxLayout, QWidget)''',
    '''from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel,
                               QSizeGrip, QVBoxLayout, QWidget)''')
print('dialog content-fit and grip')
