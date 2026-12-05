"""Locations for one independently audited Kepler target."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Workspace:
    root: Path
    data: Path
    report: Path
    math: Path | None = None


PROJECT = Path(__file__).resolve().parents[2]
PROJECT_TITLE = "Fourierova analýza optickej variability Zw 229-15 (Kepler) a 3C 273 (TESS)"
PRIMARY = Workspace(PROJECT, PROJECT / "data", PROJECT / "VERIFICATION.md", PROJECT / "MATH.md")
