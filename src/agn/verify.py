"""Audit Kepler FITS files without altering or transforming the photometry."""

from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

import numpy as np
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.time import Time

from .data import checksum

MINUTES_PER_DAY = 24 * 60


@dataclass(frozen=True)
class Inspection:
    mission: str
    object_header: str
    quarter: int
    processing_version: str
    data_release: int
    ra_deg: float
    dec_deg: float
    separation_arcsec: float
    first_bjd: float
    last_bjd: float
    cadence_minutes: float
    flux_unit: str
    total: int
    nonfinite: int
    flagged: int
    eligible: int
    samples_sha256: str


def check_sha256(path: Path, expected: str) -> None:
    if checksum(path) != expected:
        raise ValueError(f"{path.name}: SHA-256 sa nezhoduje s uloženou hodnotou.")


def check_identity(path: Path, kic: int, ra: str, dec: str, tolerance: float) -> float:
    return header_separation(fits.getheader(path), kic, ra, dec, tolerance)


def header_separation(header: fits.Header, kic: int, ra: str, dec: str,
                      tolerance: float) -> float:
    if header["KEPLERID"] != kic or " ".join(header["OBJECT"].split()) != f"KIC {kic}":
        raise ValueError("KIC v hlavičke FITS sa nezhoduje.")
    actual = SkyCoord(header["RA_OBJ"], header["DEC_OBJ"], unit="deg", frame="icrs")
    expected = SkyCoord(ra, dec, unit=("hourangle", "deg"), frame="icrs")
    separation = float(actual.separation(expected).arcsec)
    if not np.isfinite(separation) or separation > tolerance:
        raise ValueError(f"Poloha FITS sa líši od SIMBAD o {separation:.3f}″.")
    return separation


def inspect(path: Path, target: dict, settings: dict) -> tuple[Inspection, np.ndarray, np.ndarray]:
    """Read SAP samples and count eligibility without creating any cleaned series."""
    with fits.open(path, memmap=False) as hdus:
        hdus.verify("exception")
        primary = hdus[0].header
        table = hdus["LIGHTCURVE"]
        mission, quarter = primary["TELESCOP"], primary["QUARTER"]
        separation = header_separation(primary, target["kic"], target["ra_icrs"],
                                       target["dec_icrs"], target["tolerance_arcsec"])
        if (mission != "Kepler" or primary["OBSMODE"].lower() != "long cadence"
                or not settings["min_quarter"] <= quarter <= settings["max_quarter"]):
            raise ValueError(f"{path.name}: nesprávna misia, kadencia alebo štvrťrok.")
        flux_unit = table.columns["SAP_FLUX"].unit
        time_unit = table.columns["TIME"].unit
        bjd_reference = table.header["BJDREFI"] + table.header["BJDREFF"]
        if (flux_unit != settings["flux_unit"] or bjd_reference != settings["bjd_reference"]
                or time_unit != f"BJD - {settings['bjd_reference']}"
                or table.header["TIMESYS"] != "TDB"):
            raise ValueError(f"{path.name}: neplatné jednotky SAP alebo časová referencia.")
        time = np.array(table.data["TIME"], dtype="<f8")
        flux = np.array(table.data["SAP_FLUX"], dtype="<f8")
        quality = np.array(table.data["SAP_QUALITY"], dtype="<i8")
        cadenceno = np.array(table.data["CADENCENO"], dtype="<i8")
        finite_time = np.isfinite(time)
        times = time[finite_time]
        steps = np.diff(times)
        adjacent = np.diff(cadenceno[finite_time]) == 1
        if not np.any(adjacent) or np.any(steps <= 0):
            raise ValueError(f"{path.name}: časový rad nemá platný rastúci krok.")
        cadence = float(np.median(steps[adjacent]) * MINUTES_PER_DAY)
        expected = settings["cadence_minutes"]
        if abs(cadence / expected - 1) > settings["cadence_relative_tolerance"]:
            raise ValueError(f"{path.name}: neplatná kadencia {cadence:.5f} min.")
        first, last = (float(times[index] + bjd_reference) for index in (0, -1))
        if not Time(settings["start"], scale="tdb").jd <= first <= last < Time(
                settings["end_exclusive"], scale="tdb").jd:
            raise ValueError(f"{path.name}: čas mimo rozsahu primárnej misie Kepler.")
        finite = finite_time & np.isfinite(flux)
        good = quality == settings["quality_good"]
        eligible = int(np.count_nonzero(finite & good))
        if not eligible:
            raise ValueError(f"{path.name}: nenašli sa použiteľné merania SAP.")
        samples_hash = sha256()
        for column in (time, flux, quality, cadenceno):
            samples_hash.update(column.tobytes())
        result = Inspection(
            mission, primary["OBJECT"], quarter, primary["PROCVER"], primary["DATA_REL"],
            float(primary["RA_OBJ"]), float(primary["DEC_OBJ"]), separation,
            first, last, cadence, flux_unit, len(time), int(np.count_nonzero(~finite)),
            int(np.count_nonzero(finite & ~good)), eligible, samples_hash.hexdigest(),
        )
    return result, time, flux


def repeat_inspection(path: Path, expected_hash: str, result: Inspection,
                      target: dict, settings: dict) -> None:
    check_sha256(path, expected_hash)
    repeated, _, _ = inspect(path, target, settings)
    if asdict(result) != asdict(repeated):
        raise ValueError(f"{path.name}: opakované čítanie a výpočet sa nezhodujú.")
