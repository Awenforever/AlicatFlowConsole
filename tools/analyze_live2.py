import csv, statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime')
rows = [r for r in csv.DictReader((root / 'live-meas2.csv').open(encoding='utf-8-sig')) if r['condition'] != 'connect']
stamps = [datetime.fromisoformat(r['timestamp']) for r in rows]
span = (stamps[-1] - stamps[0]).total_seconds()
print('rows', len(rows), 'span_s', round(span, 1))
per = defaultdict(list)
for r in rows:
    per[r['device_id']].append(r)
for device, items in sorted(per.items()):
    press = [float(r['pressure']) for r in items if r['pressure']]
    temp = [float(r['temperature']) for r in items if r['temperature']]
    flow = [float(r['mass_flow']) for r in items if r['mass_flow']]
    neg = [v for v in flow if v < 0]
    first, last = press[0], press[-1]
    print(f'{device}: n={len(items)} P={statistics.mean(press):.3f}±{statistics.pstdev(press):.4f} '
          f'drift={last-first:+.3f} T={statistics.mean(temp):.2f} '
          f'neg={len(neg)}/{len(flow)} unique={sorted(set(round(v,3) for v in flow))[:6]}')
gaps = [(b - a).total_seconds() for a, b in zip(stamps, stamps[1:])]
print('gap p50/p95/p99/max', round(statistics.median(gaps),3),
      round(sorted(gaps)[int(len(gaps)*0.95)],3),
      round(sorted(gaps)[int(len(gaps)*0.99)],3), round(max(gaps),3))