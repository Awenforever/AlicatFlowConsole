from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
start = t.index('        if not reachable:\n            return "down", (')
end = t.index('        if not self.connected:', start)
fixed = (
    '        if not reachable:\n'
    '            return "down", ('
    '                "alicatd 未运行，设备当前无人控制。"'
    '                "解决：先启动 alicatd（AlicatFlowConsole.exe --daemon）再打开本窗口；"'
    '                "或在配置里把 io_daemon 设为 false，让本窗口直连串口。")'
    '\n')
t = t[:start] + fixed + t[end:]
p.write_text(t, encoding='utf-8')
print('tooltip block repaired')