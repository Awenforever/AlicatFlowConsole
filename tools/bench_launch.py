"""Cold-start to first visible frame, measured in separate processes."""
from __future__ import annotations
import json, os, statistics, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable

def sample(extra_env=None) -> float | None:
    env = dict(os.environ)
    env.update({"ALICAT_LAUNCH_MARK": "1", "ALICAT_LAUNCH_EXIT": "1"})
    env.update(extra_env or {})
    out = subprocess.run([PY, str(ROOT / "run_app.py"), "--demo"],
                         capture_output=True, text=True, cwd=ROOT, env=env, timeout=180)
    for line in out.stdout.splitlines():
        if line.startswith("LAUNCH_MS "):
            return float(line.split()[1])
    print("no mark:", (out.stderr or "")[-300:], file=sys.stderr)
    return None

def main(n: int = 5) -> int:
    vals = [v for v in (sample() for _ in range(n)) if v is not None]
    if not vals:
        return 1
    print(json.dumps({"samples": len(vals),
                      "launch_ms": {"median": round(statistics.median(vals), 1),
                                    "min": round(min(vals), 1),
                                    "max": round(max(vals), 1),
                                    "values": [round(v, 1) for v in vals]}},
                     indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
