from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
lines = a.read_text(encoding='utf-8').split(chr(10))

arg_idx = next(i for i, s in enumerate(lines) if '--tooltip-shots' in s) if any('--tooltip-shots' in s for s in lines) else next(i for i, s in enumerate(lines) if '--screenshot-delay' in s)
lines.insert(arg_idx, '    parser.add_argument("--see-tooltip", help="hover the actual-value label, grab the screen, exit")')

disp_idx = next(i for i, s in enumerate(lines) if 'return screenshot_mode(' in s)
lines.insert(disp_idx + 1, '    if args.see_tooltip:')
lines.insert(disp_idx + 2, '        return see_tooltip_mode(args.config, args.see_tooltip)')

func_idx = next(i for i, s in enumerate(lines) if s.startswith('def screenshot_mode('))
func = [
    'def see_tooltip_mode(config_file, path) -> int:',
    '    """Hover one reading for real, grab the whole screen, exit."""',
    '    import json',
    '    import os as _os',
    '',
    '    from PySide6.QtCore import QTimer',
    '    from PySide6.QtTest import QTest',
    '    from PySide6.QtWidgets import QApplication',
    '',
    '    from .config import load_config',
    '    from .ui.fonts import install_chinese_font',
    '    from .ui.main_window import MainWindow',
    '',
    '    app = QApplication.instance() or QApplication([])',
    '    app.setStyle("Fusion")',
    '    install_chinese_font()',
    '    cfg = load_config(config_file)',
    '    window = MainWindow(cfg, demo=False)',
    '    window.showMaximized()',
    '    report = {"hovered": None, "popup_visible": False, "native_tips": [],',
    '              "saved": False}',
    '',
    '    def hover():',
    '        target = None',
    '        for card in getattr(window, "cards", {}).values():',
    '            label = getattr(card, "actual", None)',
    '            if label is not None and label.isVisible():',
    '                target = label',
    '                break',
    '        if target is None:',
    '            report["hovered"] = "no reading label"',
    '            QTimer.singleShot(100, finish)',
    '            return',
    '        report["hovered"] = target.text()',
    '        QTest.mouseMove(target, target.rect().center())',
    '        QTimer.singleShot(1600, capture)',
    '',
    '    def capture():',
    '        controller = getattr(app, "_flat_tooltip_controller", None)',
    '        popup = getattr(controller, "popup", None)',
    '        report["popup_visible"] = bool(popup is not None and popup.isVisible())',
    '        tips = []',
    '        for widget in QApplication.topLevelWidgets():',
    '            name = type(widget).__name__',
    '            if "Tip" in name and widget.isVisible():',
    '                tips.append(name)',
    '        report["native_tips"] = tips',
    '        screen = app.primaryScreen()',
    '        if screen is not None:',
    '            pixmap = screen.grabWindow(0)',
    '            report["saved"] = bool(pixmap.save(path, "PNG"))',
    '        QTimer.singleShot(50, finish)',
    '',
    '    def finish():',
    '        print(json.dumps(report, ensure_ascii=False))',
    '        app.quit()',
    '',
    '    QTimer.singleShot(2500, hover)',
    '    QTimer.singleShot(15000, finish)',
    '    app.exec()',
    '    _os._exit(0)',
    '',
    '',
]
lines[func_idx:func_idx] = func
a.write_text(chr(10).join(lines), encoding='utf-8')
print('see-tooltip mode added (self-terminating)')