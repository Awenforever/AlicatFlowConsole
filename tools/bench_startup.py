"""Measure startup in isolated processes: median of N single-shot runs."""
from __future__ import annotations
import json, statistics, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PY = str(Path(sys.executable))
def main(n: int = 5) -> int:
    rows = []
    for _ in range(n):
        out = subprocess.run([PY, str(ROOT / "tools" / "bench_once.py")],
                             capture_output=True, text=True, cwd=ROOT)
        line = [l for l in out.stdout.splitlines() if l.startswith("{")]
        if not line:
            print("sample failed:", out.stderr[-400:], file=sys.stderr)
            continue
        rows.append(json.loads(line[-1]))
    if not rows:
        return 1
    def stat(key):
        vals = [r[key] for r in rows]
        return {"median_ms": round(statistics.median(vals), 2),
                "min_ms": round(min(vals), 2), "max_ms": round(max(vals), 2),
                "samples": [round(v, 1) for v in vals]}
    print(json.dumps({"samples": len(rows),
                      "main_window_ctor": stat("ctor_ms"),
                      "main_window_show": stat("show_ms")}, indent=2))
    return 0
if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
