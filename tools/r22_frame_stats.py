
import hashlib, sys
from pathlib import Path

root = Path(sys.argv[1])
files = sorted(root.glob("f*.jpg"))
prev = None
unique = 0
runs = []
run_start = 0
for i, path in enumerate(files):
    digest = hashlib.md5(path.read_bytes()).hexdigest()
    if digest != prev:
        unique += 1
        if i and i - run_start > 1:
            runs.append((run_start + 1, i, i - run_start))
        run_start = i
        prev = digest
runs.sort(key=lambda r: r[2], reverse=True)
print("frames", len(files), "unique", unique)
print("longest frozen runs (from,to,length):")
for start, end, length in runs[:10]:
    print(f"  {start:04d}-{end:04d} len={length}")
