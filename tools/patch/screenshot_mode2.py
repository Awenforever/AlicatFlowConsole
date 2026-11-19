from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'app.py'
lines = p.read_text(encoding='utf-8').split(chr(10))

arg_idx = next(i for i, s in enumerate(lines) if '--gas-catalogue' in s and 'add_argument' in s)
lines.insert(arg_idx, '    parser.add_argument("--screenshot-delay", type=int, default=6000)')
lines.insert(arg_idx, '    parser.add_argument("--screenshot", help="grab the real window to this PNG and exit")')

disp_idx = next(i for i, s in enumerate(lines) if 'return gas_catalogue_mode' in s)
lines.insert(disp_idx + 1, '    if args.screenshot:')
lines.insert(disp_idx + 2, '        return screenshot_mode(args.config, args.screenshot, args.screenshot_delay)')

func_idx = next(i for i, s in enumerate(lines) if s.startswith('def gas_catalogue_mode('))
func = [
    'def screenshot_mode(config_file, path, delay_ms):',
    '    """Render the real window in-process and save it."""',
    '    import os as _os',
    '',
    '    _os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")',
    '    from PySide6.QtCore import QTimer',
    '    from PySide6.QtWidgets import QApplication',
    '',
    '    from .config import load_config',
    '    from .ui.fonts import install_chinese_font',
    '    from .ui.main_window import MainWindow',
    '',
    '    app = QApplication.instance() or QApplication([])',
    '    app.setStyle("Fusion")',
    '    install_chinese_font()',
    '    app.setStyleSheet(APP_STYLE)',
    '    cfg = load_config(config_file)',
    '    window = MainWindow(cfg, demo=False)',
    '    window.showMaximized()',
    '    state = {"code": 1}',
    '',
    '    def grab():',
    '        pixmap = window.grab()',
    '        state["code"] = 0 if pixmap.save(path, "PNG") else 1',
    '        app.quit()',
    '',
    '    QTimer.singleShot(max(500, delay_ms), grab)',
    '    app.exec()',
    '    return int(state["code"])',
    '',
    '',
]
lines[func_idx:func_idx] = func
p.write_text(chr(10).join(lines), encoding='utf-8')
print('screenshot mode added')