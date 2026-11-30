"""Read-only code-size metrics for the refactor goal."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    from radon.raw import analyze

    files = sorted((ROOT / "alicat_console").rglob("*.py"))
    loc = sloc = lloc = comments = blank = 0
    for p in files:
        raw = analyze(p.read_text(encoding="utf-8"))
        loc += raw.loc
        sloc += raw.sloc
        lloc += raw.lloc
        comments += raw.comments + raw.single_comments
        blank += raw.blank
    tests = list((ROOT / "tests").glob("test_*.py"))
    data = {
        "python_files": len(files),
        "physical_lines": loc,
        "source_lines": sloc,
        "logical_lines": lloc,
        "comment_lines": comments,
        "blank_lines": blank,
        "test_files": len(tests),
        "goal": "halve logical code without losing behavior; 100x perceived performance",
    }
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
