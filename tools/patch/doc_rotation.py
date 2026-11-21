from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
old = '| 11 | 日志轮转 | 待确认 | 检查会话日志/界面日志是否自动轮转、上限多少 |'
new = '| 11 | 日志轮转 | **已确认**：界面日志面板有硬上限 1000 条（log_panel.py: max_entries=1000）；文件日志 app.log 用 logging.FileHandler，没有轮转，长时间运行会一直增长 | 换成 RotatingFileHandler（20 MB x 5），界面面板上限保持 |'
assert old in t
p.write_text(t.replace(old, new, 1), encoding='utf-8')
print('rotation finding recorded')