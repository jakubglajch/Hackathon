"""Prepare one real SAP quarter and select its longest uninterrupted run."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from astropy.io import fits
from numpy.typing import NDArray

from .verify import MINUTES_PER_DAY


@dataclass(frozen=True)
class PreparedCurve:
    raw_time: NDArray[np.float64]
    raw_flux: NDArray[np.float64]
    time: NDArray[np.float64]
    cadence: NDArray[np.int64]
    flux: NDArray[np.float64]
    relative: NDArray[np.float64]
    segment: slice
    nonfinite: int
    flagged: int
    mean_flux: float


def prepare_curve(path: Path, cadence_minutes: float, settings: dict) -> PreparedCurve:
    """Keep finite, good-quality SAP rows and center x = F / mean(F) − 1."""
    with fits.open(path, memmap=False) as hdus:
        rows = hdus["LIGHTCURVE"].data
        raw_time = np.array(rows["TIME"], dtype=np.float64)
        raw_flux = np.array(rows["SAP_FLUX"], dtype=np.float64)
        cadences = np.array(rows["CADENCENO"], dtype=np.int64)
        quality = np.array(rows["SAP_QUALITY"])
    finite = np.isfinite(raw_time) & np.isfinite(raw_flux)
    good_quality = quality == settings["quality_good"]
    keep = finite & good_quality
    time, flux, valid_cadences = raw_time[keep], raw_flux[keep], cadences[keep]
    if len(time) < 2:
        raise ValueError(f"{path.name}: menej než dve merania spĺňajú podmienky.")
    mean_flux = float(flux.mean())
    if not np.isfinite(mean_flux) or mean_flux == 0:
        raise ValueError(f"{path.name}: priemer toku SAP sa nedá použiť pri normalizácii.")
    relative = flux / mean_flux - 1
    relative -= relative.mean()
    time_steps = np.diff(time) * MINUTES_PER_DAY
    allowed = settings["cadence_relative_tolerance"]
    adjacent = (np.diff(valid_cadences) == 1) & (np.abs(time_steps / cadence_minutes - 1) <= allowed)
    boundaries = np.r_[0, np.flatnonzero(~adjacent) + 1, len(time)]
    # argmax keeps the earliest run when several have the same maximum length.
    longest = int(np.diff(boundaries).argmax())
    segment = slice(int(boundaries[longest]), int(boundaries[longest + 1]))
    if segment.stop - segment.start < 2:
        raise ValueError(f"{path.name}: nenašiel sa súvislý úsek aspoň s dvoma bodmi.")
    return PreparedCurve(
        raw_time, raw_flux, time, valid_cadences, flux, relative, segment,
        int(np.count_nonzero(~finite)), int(np.count_nonzero(finite & ~good_quality)), mean_flux,
    )
