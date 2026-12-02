"""Compare the card rendering against the pre-refactor reference images.

The reference PNGs in tests/card_reference were rendered from the original
DeviceCard (commit 7ec9a9a^) across list/grid, four states, several sizes and
the hover state.  This script re-renders the same matrix from the current tree
and fails on any pixel difference, so a later refactor cannot quietly drop a
particle, a needle or a border again.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests" / "card_reference"


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="card-matrix-") as folder:
        render = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "card_matrix.py"),
             "--out", folder, "--style", str(REFERENCE / "style.qss")],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            errors="replace")
        if render.returncode != 0:
            print(render.stdout[-800:])
            print(render.stderr[-800:])
            return 2
        rendered = Path(folder)
        manifest = json.loads((REFERENCE / "manifest.json").read_text(encoding="utf-8"))
        from PySide6.QtGui import QImage

        failures = []
        for entry in manifest:
            name = entry["image"]
            expected = QImage(str(REFERENCE / name)).convertToFormat(QImage.Format_RGB32)
            actual_path = rendered / name
            if not actual_path.exists():
                failures.append("%s: not rendered" % name)
                continue
            actual = QImage(str(actual_path)).convertToFormat(QImage.Format_RGB32)
            if expected.size() != actual.size():
                failures.append("%s: size %s != %s"
                                % (name, actual.size().toTuple(), expected.size().toTuple()))
                continue
            diff = 0
            for y in range(expected.height()):
                for x in range(expected.width()):
                    if expected.pixel(x, y) != actual.pixel(x, y):
                        diff += 1
            if diff:
                failures.append("%s: %d px differ" % (name, diff))
        print("%d cards compared" % len(manifest))
        print("\n".join(failures[:12]))
        return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())