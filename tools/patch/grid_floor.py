from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\main_window.py')
t = p.read_text(encoding='utf-8')
old = '''        self.view_btn = ViewToggleButton(self.cfg.ui_view_mode)'''
assert old in t, 'view button anchor'
new = '''        # The grid has a floor: below it a tile could not show its content, so
        # the splitter must not be able to squeeze the panel that far.
        self.card_board_min = int(CardBoard.grid_min_width())
        self.view_btn = ViewToggleButton(self.cfg.ui_view_mode)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('grid floor recorded')