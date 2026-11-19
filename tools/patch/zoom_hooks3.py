from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# recompute the gas button width after its font changed
old = '''        self._ui_scale = scale
        s = scale
        for hook in list(self._scale_hooks):
            hook(scale)'''
assert old in t, 'scale entry anchor'
new = '''        self._ui_scale = scale
        s = scale
        for hook in list(self._scale_hooks):
            hook(scale)
        # Widths that depend on the font must be recomputed after the font
        # moved, otherwise the bigger text overflows its own box.
        if getattr(self, "gas_button", None) is not None:
            self._sync_gas_width()'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('gas width recomputed on scale')