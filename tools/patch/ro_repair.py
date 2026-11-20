
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\worker.py')
t = p.read_text(encoding='utf-8')

old = '''    def _do_read_only(self, flag: bool) -> None:
        if self._engine is not None:
            self._engine.set_read_only(bool(flag))
        self._log_local(
            "INFO",
            "已切换到只读模式（链路保持不变）。" if flag else
            "已退出只读模式（链路保持不变）。",
        )

    def _engine_log, payload) -> None:'''
assert old in t, 'repair anchor'
new = '''    def _do_read_only(self, flag: bool) -> None:
        if self.engine is not None:
            self.engine.set_read_only(bool(flag))
        self.log.emit(
            "INFO",
            "已切换到只读模式（链路保持不变）。" if flag else
            "已退出只读模式（链路保持不变）。",
        )

    def _do_manual(self, payload) -> None:'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('worker repaired')
