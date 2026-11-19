from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
a = root / 'alicat_console' / 'app.py'
t = a.read_text(encoding='utf-8')
old = '    code = app.exec()'
assert old in t, 'exec anchor'
new = chr(10).join([
    '    # A support bundle without the config and the version cannot be',
    '    # reasoned about; session.json is what makes the folder self-describing.',
    '    _write_session_meta(window, cfg)',
    '    code = app.exec()',
])
t = t.replace(old, new, 1)

func_anchor = 'def _run_ui_smoke('
assert func_anchor in t
func = chr(10).join([
    'def _write_session_meta(window, cfg) -> None:',
    '    """Record what a later reader needs to interpret this session."""',
    '    import platform',
    '',
    '    session = getattr(window, "session", None)',
    '    if session is None:',
    '        return',
    '    from . import __version__',
    '',
    '    meta = {',
    '        "app": "AlicatFlowConsole",',
    '        "version": __version__,',
    '        "started": datetime.now().isoformat(timespec="seconds"),',
    '        "python": platform.python_version(),',
    '        "windows": platform.platform(),',
    '        "config_path": str(config_path()),',
    '        "read_only": bool(getattr(window, "read_only", False)),',
    '        "demo": bool(getattr(window, "demo", False)),',
    '        "ports": [',
    '            {"id": p.id, "port": p.port, "baud": p.baud,',
    '             "vid": p.vid, "pid": p.pid, "serial": p.serial_number}',
    '            for p in cfg.ports',
    '        ],',
    '        "devices": [',
    '            {"id": d.id, "label": d.label, "unit_id": d.unit_id,',
    '             "port_id": d.port_id, "gas": d.gas, "unit": d.unit,',
    '             "full_scale": d.full_scale,',
    '             "pipe_diameter_mm": d.pipe_diameter_mm}',
    '            for d in cfg.devices',
    '        ],',
    '        "poll_interval_ms": cfg.safety.poll_interval_ms,',
    '    }',
    '    try:',
    '        session.write_session_meta(meta)',
    '    except Exception:',
    '        pass',
    '',
    '',
])
t = t.replace(func_anchor, func + func_anchor, 1)
a.write_text(t, encoding='utf-8')
print('session.json written at start')