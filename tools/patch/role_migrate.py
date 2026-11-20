
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        self.cfg = cfg
        self.setWindowIcon(alicat_mark_icon(64))'''
assert old in t, 'cfg anchor'
new = '''        self.cfg = cfg
        self._infer_missing_roles()
        self.setWindowIcon(alicat_mark_icon(64))'''
t = t.replace(old, new, 1)

old2 = '''    def _persist_config(self) -> None:'''
assert old2 in t, 'persist anchor'
new2 = '''    def _infer_missing_roles(self) -> None:
        """Give devices whose role was never chosen one from their gas.

        A device created before the gas table existed carries "unknown" and
        draws the fallback badge; the gas itself already says what it is.
        """
        changed = False
        for device in getattr(self.cfg, "devices", []) or []:
            if (device.role or "unknown").strip().lower() != "unknown":
                continue
            guessed = infer_role(device.gas or "")
            if guessed and guessed != "unknown":
                device.role = guessed
                changed = True
        if changed:
            self._persist_config()

    def _persist_config(self) -> None:'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('role migration wired')
