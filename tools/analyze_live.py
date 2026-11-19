import csv, statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime')
rows = list(csv.DictReader((root / 'live-meas.csv').open(encoding='utf-8-sig')))
print('rows', len(rows))
if not rows:
    raise SystemExit
stamps = [datetime.fromisoformat(r['timestamp']) for r in rows]
print('span s', round((stamps[-1] - stamps[0]).total_seconds(), 1))
conditions = Counter(r['condition'] for r in rows)
print('conditions', dict(conditions))
per = defaultdict(list)
for r in rows:
    per[r['device_id']].append(r)
for device, items in per.items():
    times = [datetime.fromisoformat(r['timestamp']) for r in items]
    gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
    lats = [float(r['latency_ms']) for r in items if r['latency_ms']]
    online = sum(1 for r in items if r['online'] == 'True') / len(items)
    print(f'{device:10} n={len(items):5} online={online*100:5.1f}% '
          f'gap med={statistics.median(gaps):.3f}s max={max(gaps):.3f}s '
          f'lat med={statistics.median(lats):.1f} max={max(lats):.1f}')
errors = Counter(r['error'] for r in rows if r['error'])
print('errors', dict(errors))
status = Counter(r['status'] for r in rows if r['status'])
print('status', dict(status))
flows = [(r['device_id'], float(r['mass_flow'])) for r in rows if r['mass_flow']]
neg = [(d, v) for d, v in flows if v < 0]
print('negative readings', len(neg), 'of', len(flows))
if neg:
    by_dev = Counter(d for d, _ in neg)
    print('  by device', dict(by_dev))
    print('  min', min(v for _, v in neg), 'max', max(v for _, v in neg))