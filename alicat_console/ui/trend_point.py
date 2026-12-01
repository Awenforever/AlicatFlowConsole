"""One trend sample retained by the main window."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TrendPoint:
    t: float
    actual: float | None
    setpoint: float | None
    temperature: float | None = None
    online: bool = True
