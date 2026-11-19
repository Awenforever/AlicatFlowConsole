from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
c = root / 'alicat_console' / 'ui' / 'components.py'
t = c.read_text(encoding='utf-8')
old = chr(10).join([
    '        logger.info("提示通道自检：自定义控制器=%s，原生提示拦截器=已安装",',
    '                    "有" if self._controller is not None else "无")',
])
assert old in t, 'log anchor'
new = '        logger.info("提示通道自检：原生提示拦截器已安装")'
t = t.replace(old, new, 1)
old2 = chr(10).join([
    '                logger.info("已拦截第一个原生提示事件（%s）",',
    '                            type(obj).__name__)',
])
assert old2 in t, 'first anchor'
new2 = chr(10).join([
    '                app = QApplication.instance()',
    '                live = getattr(app, "_flat_tooltip_controller", None)',
    '                logger.info("已拦截第一个原生提示事件（%s）；自定义控制器=%s",',
    '                            type(obj).__name__,',
    '                            "有" if live is not None else "无")',
])
t = t.replace(old2, new2, 1)
c.write_text(t, encoding='utf-8')
print('self-check log refined')