from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')

# --- #7 keep the context a device already told us while it is offline ---
e = root / 'alicat_console' / 'engine.py'
t = e.read_text(encoding='utf-8')
old = chr(10).join([
    '            snap = DeviceSnapshot(',
    '                device_id=device.id, unit_id=device.unit_id, online=False,',
    '                error=str(exc), latency_ms=latency,',
    '                firmware=old.firmware, control_variable=old.control_variable,',
    '                unit_label=old.unit_label, decimals=old.decimals,',
    '                retry_count=old.retry_count, next_retry_s=old.next_retry_s,',
    '            )',
])
assert old in t, 'offline snapshot anchor'
new = chr(10).join([
    '            # Carry what the device already told us: the nameplate, the',
    '            # table, the totalizer and the zero survive a dropout, so the',
    '            # card keeps showing them instead of falling back to dashes.',
    '            snap = DeviceSnapshot(',
    '                device_id=device.id, unit_id=device.unit_id, online=False,',
    '                error=str(exc), latency_ms=latency,',
    '                firmware=old.firmware, control_variable=old.control_variable,',
    '                unit_label=old.unit_label, decimals=old.decimals,',
    '                retry_count=old.retry_count, next_retry_s=old.next_retry_s,',
    '                model=old.model, serial=old.serial,',
    '                data_table=old.data_table, table_rows=old.table_rows,',
    '                total=old.total, gauge_zero=old.gauge_zero,',
    '            )',
])
t = t.replace(old, new, 1)
e.write_text(t, encoding='utf-8')

# --- #6 registers may be read in read-only mode ---
tr = root / 'alicat_console' / 'transport.py'
tt = tr.read_text(encoding='utf-8')
old_re = '    r"^[A-Z](?:VE|LV|LS|\\?\\?D\\*|\\?\\?M\\*)?$", re.IGNORECASE'
assert old_re in tt, 'regex anchor'
new_re = '    r"^[A-Z](?:VE|LV|LS|\\?\\?D\\*|\\?\\?M\\*|\\$\\$R\\d{1,3})?$", re.IGNORECASE'
tt = tt.replace(old_re, new_re, 1)
tr.write_text(tt, encoding='utf-8')
print('items 7 and 6 applied')