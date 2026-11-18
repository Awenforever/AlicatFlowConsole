import csv, statistics
from collections import defaultdict
from pathlib import Path

path = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\measurements.csv")
rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
print("rows:", len(rows))

per = defaultdict(list)
for row in rows:
    if row["condition"] == "connect":
        continue
    per[row["device_id"]].append(row)

def fnum(value):
    try:
        return float(value)
    except Exception:
        return None

print(f'{"device":<12}{"n":>6}{"online%":>9}{"P mean":>9}{"P sd":>8}{"T mean":>9}{"T sd":>7}{"lat mean":>10}')
for device, items in per.items():
    pressures = [fnum(r["pressure"]) for r in items]
    temps = [fnum(r["temperature"]) for r in items]
    lats = [fnum(r["latency_ms"]) for r in items]
    pressures = [v for v in pressures if v is not None]
    temps = [v for v in temps if v is not None]
    lats = [v for v in lats if v is not None]
    online = sum(1 for r in items if r["online"] == "True") / len(items) * 100
    print(f'{device:<12}{len(items):>6}{online:>8.1f}%{statistics.mean(pressures):>9.3f}'
          f'{statistics.pstdev(pressures):>8.4f}{statistics.mean(temps):>9.2f}'
          f'{statistics.pstdev(temps):>7.3f}{statistics.mean(lats):>10.1f}')

print()
print("gauge (kPa) — relative to each device's captured zero")
zeros = {"ch4_fuel": 14.87, "he_diluent": 14.92, "air_coflow": 15.08}
for device, items in per.items():
    pressures = [fnum(r["pressure"]) for r in items]
    pressures = [v for v in pressures if v is not None]
    zero = zeros.get(device)
    if zero is None:
        continue
    deltas = [(v - zero) * 6.894757 for v in pressures]
    print(f'{device:<12} zero={zero:.2f} PSIA  gauge mean={statistics.mean(deltas):+.2f} kPa'
          f'  gauge sd={statistics.pstdev(deltas):.2f} kPa  range=[{min(deltas):+.2f},{max(deltas):+.2f}]')

stamps = [r["timestamp"] for r in rows if r["condition"] != "connect"]
print()
print("first sample:", stamps[0], " last:", stamps[-1])