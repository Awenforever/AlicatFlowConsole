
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


# resolve and apply the window scale before QApplication exists
sub('alicat_console/app.py',
    '''    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")''',
    '''    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    _apply_configured_scale(args.config)''')

sub('alicat_console/app.py',
    '''CRASH_LOG_NAME = "crash.log"''',
    '''CRASH_LOG_NAME = "crash.log"


def _logical_desktop_width() -> float:
    try:
        import ctypes

        user32 = ctypes.windll.user32
        width = float(user32.GetSystemMetrics(0))
        dpi = 96.0
        try:
            dpi = float(user32.GetDpiForSystem())
        except Exception:
            pass
        return width * 96.0 / max(96.0, dpi)
    except Exception:
        return 1920.0


def resolve_ui_scale(cfg) -> float:
    mode = str(getattr(cfg, "ui_scale_mode", "auto") or "auto")
    if mode == "manual":
        value = float(getattr(cfg, "ui_scale", 1.0) or 1.0)
    else:
        value = _logical_desktop_width() / 1920.0
    return max(0.9, min(1.6, value))


def _apply_configured_scale(config_path) -> None:
    """Set QT_SCALE_FACTOR before the QApplication is built.

    The whole UI is laid out in logical pixels, so a 3840 px desktop at 100 %
    scaling shows 12 px text on a huge canvas.  Auto follows the logical
    desktop width; manual is the operator's own multiplier.
    """
    try:
        cfg = load_config(config_path)
    except Exception:
        return
    scale = resolve_ui_scale(cfg)
    if abs(scale - 1.0) >= 0.01:
        os.environ["QT_SCALE_FACTOR"] = f"{scale:.2f}"''')

# the note under the display grid tells the operator it needs a restart
sub('alicat_console/ui/dialogs.py',
    '''        box.addWidget(QLabel("超''',
    '''        box.addWidget(QLabel("界面缩放改完需要重启软件生效；自动值按桌面逻辑宽度计算。"))
        box.addWidget(QLabel("超''')
print('startup scale applied')
