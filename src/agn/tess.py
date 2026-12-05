"""Read verified SPOC SAP and TESScut FFI photometry without filling any gaps."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy import units as u
from astropy.wcs import WCS


@dataclass(frozen=True)
class TessCurve:
    time: np.ndarray
    flux: np.ndarray
    relative: np.ndarray
    quality: np.ndarray
    kept: np.ndarray
    selected: np.ndarray
    step_days: float
    separation_arcsec: float
    processing: str
    release: int
    diagnostics: dict
    runs: tuple[np.ndarray, ...]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def position(settings: dict) -> SkyCoord:
    return SkyCoord(settings["ra_icrs"], settings["dec_icrs"], unit=(u.hourangle, u.deg))


def separation(settings: dict, ra: float, dec: float) -> float:
    return float(position(settings).separation(SkyCoord(ra * u.deg, dec * u.deg)).arcsec)


def input_hash(path: Path) -> str:
    """Hash calibrated FITS content, excluding CHECKSUM cards with retrieval timestamps."""
    digest = sha256()
    payload = path.read_bytes()
    with fits.open(path, memmap=True) as hdus:
        hdus.verify("exception")
        for hdu in hdus:
            # SPOC omits DATASUM in S46. Read the actual padded header and data blocks.
            locations = hdu.fileinfo()
            start = locations["hdrLoc"]
            stop = locations["datLoc"] + locations["datSpan"]
            words = np.frombuffer(payload, dtype=">u4", offset=start, count=(stop - start) // 4)
            total = int(words.sum(dtype=np.uint64))
            while total >> 32:
                total = (total & 0xFFFFFFFF) + (total >> 32)
            if "CHECKSUM" not in hdu.header or total != 0xFFFFFFFF:
                raise ValueError(f"{path.name}/{hdu.name}: neplatný súčet blokov FITS.")
            header = hdu.header.copy()
            header.remove("CHECKSUM", ignore_missing=True)
            if "DATASUM" in header:
                # The numerical DATASUM must match; its comment is a creation timestamp.
                header.comments["DATASUM"] = ""
            digest.update(header.tostring().encode("ascii"))
            if hdu.data is not None:
                digest.update(hdu.data.tobytes())
    return digest.hexdigest()


def inspect_catalog(data: Path, settings: dict) -> dict[int, dict]:
    """Bind the camera footprints, TIC cross-match and archived SPOC observation."""
    coverage = {int(row["sector"]): row for row in read_json(data / "coverage.json")["results"]}
    if coverage.keys() != settings["products"].keys():
        raise ValueError("Pokrytie TESScut sa líši od zvolených vstupov.")
    response = read_json(data / "tic.json")
    catalog = [row for row in response["data"] if row["ID"] == settings["tic"]]
    if (response["status"] != "COMPLETE" or len(catalog) != 1
            or str(catalog[0]["GAIA"]) != settings["gaia"]
            or separation(settings, catalog[0]["ra"], catalog[0]["dec"]) > settings["tolerance_arcsec"]):
        raise ValueError("Nezhodný katalóg TIC/Gaia pre 3C 273.")
    caom = read_json(data / "spoc-coverage.json")
    if caom["status"] != "COMPLETE":
        raise ValueError("Neúplný inventár MAST.")
    spoc = read_json(data / "spoc-selected.json")
    if spoc["dataURI"] != settings["products"][46]["product_uri"] or spoc["project"] != "SPOC":
        raise ValueError("Vybraný produkt S46 sa nezhoduje s oficiálnym SPOC.")
    for sector, product in settings["products"].items():
        target = [item for item in caom["data"] if item.get("sequence_number") == sector
                  and item.get("target_name") == str(settings["tic"])
                  and item.get("provenance_name") in {"SPOC", "TESS-SPOC"}]
        if bool(target) != (product["method"] == "SPOC SAP"):
            raise ValueError(f"S{sector}: voľba produktu nezodpovedá inventáru SPOC.")
        if target and spoc["obsID"] not in [int(item["obsid"]) for item in target]:
            raise ValueError(f"S{sector}: nezhoda archivovaného ID produktu SPOC.")
    return coverage


def extract_aperture(hdus, settings: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, int, int]:
    table = hdus["PIXELS"]
    if table.columns["FLUX"].unit != "e-/s" or not np.all(table.data["CADENCENO"] == 0):
        raise ValueError("Formát výrezu S91 sa líši od overeného produktu.")
    names = table.data["FFI_FILE"]
    head = hdus[0].header
    pattern = re.compile(rf"tess\d{{13}}-s{head['SECTOR']:04d}-{head['CAMERA']}-{head['CCD']}-\d{{4}}-s_ffi")
    if len(set(names)) != len(names) or any(not pattern.fullmatch(name) for name in names):
        raise ValueError("TESScut obsahuje nejednoznačné identifikátory snímok FFI.")
    cube = np.array(table.data["FLUX"], dtype=np.float64)
    distance = WCS(hdus["APERTURE"].header).celestial
    x, y = distance.world_to_pixel(position(settings))
    yy, xx = np.indices(cube.shape[1:])
    radius = np.hypot(xx - x, yy - y)
    aperture = radius <= settings["aperture_radius"]
    annulus = (radius >= settings["annulus"][0]) & (radius <= settings["annulus"][1])
    other = radius <= settings["check_aperture_radius"]
    alt_annulus = (radius >= settings["check_annulus"][0]) & (radius <= settings["check_annulus"][1])
    cube_center = np.median(cube[:, aperture], axis=0)
    sky = np.median(cube[:, annulus], axis=1)
    weights = np.maximum(cube_center - np.median(sky), 0)
    if weights.sum() <= 0:
        raise ValueError("Zdroj vo výreze nemá overiteľné centrum toku.")
    offset = np.hypot(np.average(xx[aperture], weights=weights) - x,
                      np.average(yy[aperture], weights=weights) - y)
    if offset > settings["max_aperture_offset_pixels"]:
        raise ValueError(f"Optický zdroj je mimo očakávanej apertúry: {offset:.3f} pixela.")
    flux = cube[:, aperture].sum(axis=1) - aperture.sum() * sky
    alt_sky = np.median(cube[:, alt_annulus], axis=1)
    alternate = np.array([cube[:, other].sum(axis=1) - other.sum() * sky,
                          cube[:, aperture].sum(axis=1) - aperture.sum() * alt_sky])
    return flux, sky, alternate, float(offset), int(aperture.sum()), int(annulus.sum())


def read_sector(data: Path, settings: dict, sector: int) -> TessCurve:
    product = settings["products"][sector]
    footprints = inspect_catalog(data, settings)
    method = product["method"]
    with fits.open(data / product["file"], memmap=True) as hdus:
        primary = hdus[0].header
        table = hdus["LIGHTCURVE" if method == "SPOC SAP" else "PIXELS"]
        header = table.header
        offset = separation(settings, primary["RA_OBJ"], primary["DEC_OBJ"])
        if (primary["TELESCOP"] != "TESS" or primary["SECTOR"] != sector
                or primary["CAMERA"] != int(footprints[sector]["camera"])
                or primary["CCD"] != int(footprints[sector]["ccd"])
                or offset > settings["tolerance_arcsec"] or header["TIMESYS"] != "TDB"
                or header["BJDREFI"] != settings["bjd_reference"]
                or header["TIMEUNIT"] != "d"):
            raise ValueError(f"S{sector}: nezhodná identita, geometria alebo čas FITS.")
        if method == "SPOC SAP":
            if (primary["TICID"] != settings["tic"] or table.columns["SAP_FLUX"].unit != "e-/s"
                    or (data / product["file"]).stat().st_size != read_json(data / "spoc-selected.json")["size"]):
                raise ValueError("SPOC SAP nesedí s TIC alebo inventárom MAST.")
            flux = np.array(table.data["SAP_FLUX"], dtype=float)
            sky = alternate = None
            diagnostics = {}
        else:
            flux, sky, alternate, centroid, count, background_count = extract_aperture(hdus, settings)
            diagnostics = {"aperture_center_error_px": centroid,
                           "aperture_pixels": count, "background_pixels": background_count}
        time = np.array(table.data["TIME"], dtype=float)
        cadence = np.array(table.data["CADENCENO"], dtype=int)
        quality = np.array(table.data["QUALITY"], dtype=int)
        processing, release = str(primary["PROCVER"]), int(primary["DATA_REL"])

    finite_time = np.isfinite(time)
    valid = time[finite_time]
    step_seconds = np.median(np.diff(valid)) * settings["seconds_per_day"]
    if (np.any(np.diff(valid) <= 0) or abs(step_seconds / product["cadence_seconds"] - 1) >
            settings["cadence_relative_tolerance"]):
        raise ValueError(f"S{sector}: neplatná nameraná kadencia alebo poradie časov.")
    blocks = np.split(valid, np.flatnonzero(np.diff(valid) > settings["block_gap_days"]) + 1)
    interior = np.zeros(len(time), dtype=bool)
    trim = settings["edge_trim_days"]
    for block in blocks:
        interior |= (time >= block[0] + trim) & (time <= block[-1] - trim)
    valid_photometry = finite_time & np.isfinite(flux)
    eligible = valid_photometry & (quality == settings["quality_good"])
    use = eligible & interior
    diagnostics.update({"total_rows": len(time), "nonfinite_rows": int(np.count_nonzero(~valid_photometry)),
                        "flagged_rows": int(np.count_nonzero(valid_photometry & ~eligible)),
                        "edge_rows": int(np.count_nonzero(eligible & ~interior)),
                        "block_gaps_days": np.diff(valid)[np.diff(valid) > settings["block_gap_days"]].tolist(),
                        "calendar_span_days": float(valid[-1] - valid[0]), "rejected_background": 0})
    if sky is not None:
        median = np.median(sky[use])
        mad = np.median(np.abs(sky[use] - median))
        cutoff = median + settings["background_sigma"] * settings["mad_to_sigma"] * mad
        high = ~np.isfinite(sky) | (sky > cutoff)
        diagnostics["rejected_background"] = int(np.count_nonzero(use & high))
        diagnostics["max_background_e_per_s_per_pixel"] = float(cutoff)
        use &= ~high
    kept = np.flatnonzero(use)
    adjacent = (np.diff(kept) == 1) & (np.abs(np.diff(time[kept]) /
                (step_seconds / settings["seconds_per_day"]) - 1) <= settings["cadence_relative_tolerance"])
    if method == "SPOC SAP":
        adjacent &= np.diff(cadence[kept]) == 1
    runs = np.split(kept, np.flatnonzero(~adjacent) + 1)
    selected = max(runs, key=len)
    if len(selected) < settings["minimum_fft_samples"] or np.any(flux[selected] <= 0):
        raise ValueError(f"S{sector}: chýba spoľahlivý súvislý úsek kladného toku.")
    if alternate is not None:
        agreement = [float(np.corrcoef(flux[selected], trial[selected])[0, 1]) for trial in alternate]
        if not np.all(np.isfinite(agreement)) or min(agreement) < settings["min_aperture_correlation"]:
            raise ValueError(f"S{sector}: fotometria závisí od apertúry alebo pozadia: {agreement}.")
        diagnostics.update(aperture_correlation=agreement[0], alternative_background_correlation=agreement[1])
    relative = np.full(len(time), np.nan)
    relative[kept] = flux[kept] / np.mean(flux[kept]) - 1
    return TessCurve(time, flux, relative, quality, kept, selected, float(np.median(np.diff(time[selected]))),
                     offset, processing, release, diagnostics, tuple(runs))


def match_duration(kepler_count: int, kepler_step: float,
                   tess_count: int, tess_step: float) -> tuple[int, int]:
    """Find the longest Kepler N with a matching integer TESS N within half of its cadence."""
    for kepler in range(kepler_count, 1, -1):
        tess_samples = round(kepler * kepler_step / tess_step)
        if 2 <= tess_samples <= tess_count:
            return kepler, tess_samples
    raise ValueError("Pre spoločnú dĺžku nie sú dostupné dostatočne dlhé úseky.")
