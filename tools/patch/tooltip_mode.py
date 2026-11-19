from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
lines = a.read_text(encoding='utf-8').split(chr(10))

arg_idx = next(i for i, s in enumerate(lines) if '--screenshot-delay' in s)
lines.insert(arg_idx, '    parser.add_argument("--tooltip-shots", help="hover every hint, capture, write PNGs")')

disp_idx = next(i for i, s in enumerate(lines) if 'return screenshot_mode(' in s)
lines.insert(disp_idx + 1, '    if args.tooltip_shots:')
lines.insert(disp_idx + 2, '        return tooltip_shots_mode(args.config, args.tooltip_shots)')

func_idx = next(i for i, s in enumerate(lines) if s.startswith('def screenshot_mode('))
func = [
    'def tooltip_shots_mode(config_file, out_dir, delay_ms=1300) -> int:',
    '    """Hover every widget that carries a hint and photograph the result."""',
    '    import json',
    '    import os as _os',
    '',
    '    _os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")',
    '    from PySide6.QtCore import QPoint, QRect, Qt',
    '    from PySide6.QtGui import QCursor',
    '    from PySide6.QtTest import QTest',
    '    from PySide6.QtWidgets import QApplication, QWidget',
    '',
    '    from .config import load_config',
    '    from .ui.dialogs import SettingsDialog',
    '    from .ui.diagnostics_dialog import DiagnosticsDialog',
    '    from .ui.fonts import install_chinese_font',
    '    from .ui.help_dialog import HelpDialog',
    '    from .ui.main_window import MainWindow',
    '',
    '    app = QApplication.instance() or QApplication([])',
    '    app.setStyle("Fusion")',
    '    install_chinese_font()',
    '    app.setStyleSheet(APP_STYLE)',
    '    cfg = load_config(config_file)',
    '    window = MainWindow(cfg, demo=False)',
    '    window.showMaximized()',
    '    QTest.qWait(1500)',
    '',
    '    target_dir = Path(out_dir)',
    '    target_dir.mkdir(parents=True, exist_ok=True)',
    '    report = []',
    '    windows = [("main", window)]',
    '    dialogs = [',
    '        ("settings", SettingsDialog(cfg)),',
    '        ("diagnostics", DiagnosticsDialog(cfg, None, [], read_only=True)),',
    '        ("help", HelpDialog()),',
    '    ]',
    '    for name, dialog in dialogs:',
    '        dialog.setModal(False)',
    '        dialog.show()',
    '        QTest.qWait(400)',
    '        windows.append((name, dialog))',
    '',
    '    seen = set()',
    '    index = 0',
    '    for win_name, owner in windows:',
    '        owner.raise_()',
    '        owner.activateWindow()',
    '        QTest.qWait(250)',
    '        for child in owner.findChildren(QWidget):',
    '            text = child.toolTip()',
    '            if not text or (win_name, text) in seen:',
    '                continue',
    '            if not child.isVisible() or child.width() < 4:',
    '                continue',
    '            seen.add((win_name, text))',
    '            centre = child.mapToGlobal(child.rect().center())',
    '            QCursor.setPos(centre)',
    '            QTest.qWait(delay_ms)',
    '            frame = owner.grab()',
    '            local = owner.mapFromGlobal(centre)',
    '            crop = QRect(max(0, local.x() - 30), max(0, local.y() - 20), 560, 190)',
    '            tile = frame.copy(crop.intersected(frame.rect()))',
    '            index += 1',
    '            path = target_dir / f"{index:02d}-{win_name}-{child.__class__.__name__}.png"',
    '            tile.save(str(path), "PNG")',
    '            report.append({"index": index, "window": win_name,',
    '                           "widget": child.__class__.__name__,',
    '                           "text": text, "file": str(path)})',
    '    (target_dir / "index.json").write_text(',
    '        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")',
    '    print(json.dumps({"captured": len(report), "dir": str(target_dir)},',
    '                     ensure_ascii=False))',
    '    return 0',
    '',
    '',
]
lines[func_idx:func_idx] = func
a.write_text(chr(10).join(lines), encoding='utf-8')
print('tooltip shot mode added')