from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tools\font_probe.py')
t = p.read_text(encoding='utf-8')
t = t.replace('''    for name, widget in (("gas", card.gas_button), ("identity", card.identity),
                         ("setpoint", card.setpoint_box.input),
                         ("temp", card.temp_label)):''',
    '''    for name, widget in (("gas", card.gas_button), ("setpoint", card.setpoint_box.input),
                         ("gauge", card.gauge), ("mini", card.mini),
                         ("right_slot", card._right_slot),
                         ("range", card.grid_range), ("temp", card.temp_label)):''')
t = t.replace('''        print(f"  {name:9} pixel={f.pixelSize()} metrics_h={widget.fontMetrics().height()}"
              f" widget_h={widget.height()}")''',
    '''        geo = widget.geometry()
        print(f"  {name:10} {geo.width():4}x{geo.height():3} at {geo.x():3},{geo.y():3}"
              f" pixel={f.pixelSize()}")''')
p.write_text(t, encoding='utf-8')
print('font probe now prints geometry')