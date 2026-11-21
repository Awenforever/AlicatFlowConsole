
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


# C3: the tooltip must tell the operator what to do, not "check the service"
sub('alicat_console/ui/main_window.py',
    '''        if not reachable:
            return "down", "守护进程 alicatd 不可达：设备当前无人在控，请检查服务"''',
    '''        if not reachable:
            return "down", (
                "alicatd 未运行，设备当前无人控制。\n"
                "解决：先启动 alicatd（AlicatFlowConsole.exe --daemon）再打开本窗口；"
                "或在配置里把 io_daemon 设为 false，让本窗口直连串口。")''')

# 11: rotate the file log so a long run cannot grow it without bound
sub('alicat_console/app.py',
    '''    handlers: list[logging.Handler] = [logging.FileHandler(path, encoding="utf-8-sig")]''',
    '''    from logging.handlers import RotatingFileHandler

    handlers: list[logging.Handler] = [
        RotatingFileHandler(path, maxBytes=20 * 1024 * 1024, backupCount=5,
                            encoding="utf-8-sig")]''')
print('tooltip and log rotation updated')
