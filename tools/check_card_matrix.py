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

from PySide6.QtGui import QImage

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests" / "card_reference"


def render_into(folder: str) -> bool:
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "card_matrix.py"),
         "--out", folder, "--style", str(REFERENCE / "style.qss")],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace")
    if result.returncode != 0:
        print(result.stdout[-800:])
        print(result.stderr[-800:])
    return result.returncode == 0


def compare(folder: Path, manifest: list) -> list:
    broken = []
    for entry in manifest:
        name = entry["image"]
        expected = QImage(str(REFERENCE / name)).convertToFormat(QImage.Format_RGB32)
        actual_path = folder / name
        if not actual_path.exists():
            broken.append(name + ": not rendered")
            continue
        actual = QImage(str(actual_path)).convertToFormat(QImage.Format_RGB32)
        if expected.size() != actual.size():
            broken.append("%s: size %s != %s"
                          % (name, actual.size().toTuple(), expected.size().toTuple()))
            continue
        diff = 0
        for y in range(expected.height()):
            for x in range(expected.width()):
                if expected.pixel(x, y) != actual.pixel(x, y):
                    diff += 1
        if diff:
            broken.append("%s: %d px differ" % (name, diff))
    return broken


def main() -> int:
    manifest = json.loads((REFERENCE / "manifest.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="card-matrix-") as folder:
        if not render_into(folder):
            return 2
        failures = compare(Path(folder), manifest)
        if failures:
            # A frame can lose a race with a timer while the machine is busy.
            # Render once more into a clean folder and only report what
            # survives the second pass, so a genuine regression still fails.
            with tempfile.TemporaryDirectory(prefix="card-matrix-retry-") as retry:
                if render_into(retry):
                    second = compare(Path(retry), manifest)
                    if not second:
                        print("%d cards compared (a frame needed re-rendering)"
                              % len(manifest))
                        return 0
                    failures = second
        print("%d cards compared" % len(manifest))
        print("\n".join(failures[:12]))
        return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
