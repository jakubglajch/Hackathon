"""Reproduce the audited Bartlett comparison from local MAST FITS files."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import yaml

from src.agn.averaged_psd import bootstrap_slopes, complete_pieces, fit_noise_model, linear_fit, piece_spectra
from src.agn.clean import contiguous_kepler_runs, prepare_curve
from src.agn.data import check_archive_bytes, checksum, inventory
from src.agn.tess import input_hash, read_json, read_sector
from src.agn.verify import check_sha256
from src.agn.workspace import PRIMARY


BOOTSTRAP_SEED = 6932990
BOOTSTRAP_REPLICATES = 1000
KEPLER_SAMPLES = 49


@dataclass(frozen=True)
class Pieces:
    step: float
    values: np.ndarray
    intervals: list[dict]

    @property
    def duration(self) -> float:
        return self.step * self.values.shape[1]


def kepler_pieces(data: Path, config: dict) -> Pieces:
    settings = config["kepler"]
    products = read_json(data / "provenance.json")["products"]
    products = sorted((p for p in products if 4 <= p["quarter"] <= 17), key=lambda p: p["quarter"])
    if [p["quarter"] for p in products] != list(range(4, 18)):
        raise ValueError("Chýba niektorý zo štvrťrokov Q4 až Q17.")
    listing = {p.filename: p for p in inventory(data / "mast-listing.xml", config["archive"]["prefix"])}
    checked = {p["product"]: p for p in read_json(data / "mast-recheck.json")["products"]}
    values, intervals, steps = [], [], []
    for product in products:
        name = product["product"]
        path = data / "fits" / name
        if (check_archive_bytes(path, listing[name]) != product["sha256"]
                or checked[name]["sha256"] != product["sha256"]):
            raise ValueError(f"{name}: lokálny FITS alebo jeho ETag nesedí s MAST.")
        cadence = product["cadence_minutes"]
        curve = prepare_curve(path, cadence, settings)
        runs = contiguous_kepler_runs(curve.time, curve.cadence, cadence, settings["cadence_relative_tolerance"])
        indices = [np.arange(run.start, run.stop) for run in runs]
        for piece in complete_pieces(indices, KEPLER_SAMPLES):
            time = curve.time[piece]
            steps.extend(np.diff(time))
            values.append(curve.relative[piece])
            intervals.append({"quarter": product["quarter"], "start_bkjd": float(time[0]), "end_bkjd": float(time[-1]),
                              "first_cadence": int(curve.cadence[piece[0]]),
                              "last_cadence": int(curve.cadence[piece[-1]])})
    if not values:
        raise ValueError("V dátach Keplera nie je úplný úsek s 49 bodmi.")
    return Pieces(float(np.median(steps)), np.stack(values), intervals)


def tess_pieces(data: Path, settings: dict, expected: dict, duration: float) -> Pieces:
    sector = expected["sector"]
    path = data / expected["tess_file"]
    repeat = data / expected["repeat_file"]
    check_sha256(path, expected["tess_sha256"])
    check_sha256(repeat, expected["repeat_sha256"])
    if input_hash(path) != expected["science_sha256"] or input_hash(repeat) != expected["science_sha256"]:
        raise ValueError(f"S{sector}: opakovaný stiahnutý FITS nemá rovnaký vedecký obsah.")
    if sector == 46 and checksum(path, "md5") != read_json(data / "spoc-cloud-check.json")["etag"]:
        raise ValueError("S46: ETag lokálneho FITS nesedí so zrkadlom MAST.")
    curve = read_sector(data, settings, sector)
    size = round(duration / curve.step_days)
    if abs(size * curve.step_days - duration) > curve.step_days / 2 + np.spacing(duration):
        raise ValueError(f"S{sector}: rozdiel efektívnej dĺžky je väčší než polovica kadencie.")
    pieces = complete_pieces(curve.runs, size)
    if not pieces:
        raise ValueError(f"S{sector}: žiadny úplný súvislý úsek.")
    intervals = [{"sector": sector, "start_btjd": float(curve.time[p[0]]), "end_btjd": float(curve.time[p[-1]]),
                  "first_row": int(p[0]), "last_row": int(p[-1])} for p in pieces]
    return Pieces(curve.step_days, curve.relative[np.stack(pieces)], intervals)


def dataset_result(pieces: Pieces, hann: bool, rules: dict, maximum: float, seed: int,
                   bootstrap_replicates: int) -> dict:
    frequency, power, audit = piece_spectra(pieces.values, pieces.step, hann, rules)
    count, size = pieces.values.shape
    mean = power.mean(axis=0)
    spread = power.std(axis=0, ddof=1) if count > 1 else None
    # All datasets have the same effective duration to within half a TESS cadence.
    # The first bin (k = 1) in each instrument measures this matched time scale.
    in_band = (frequency > 0) & (frequency <= maximum) & (mean > 0)
    f, p = frequency[in_band], mean[in_band]
    noise = pieces.step * float(np.var(np.diff(pieces.values, axis=1), ddof=1))
    window_power = float(np.mean(np.hanning(size) ** 2)) if hann else 1.0
    noise *= window_power
    fit = fit_noise_model(f, p, count)
    slopes, identified = bootstrap_slopes(f, power[:, in_band], bootstrap_replicates, seed, fit)
    low, middle, high = map(float, np.percentile(slopes, [16., 50., 84.]))
    c = 10 ** fit.log_c
    c_ratio = c / noise if noise > 0 else None
    high_signal = p > 3 * noise
    reliability = float(np.mean(identified))
    return {
        "m": count, "n": size, "step_days": pieces.step, "duration_days": pieces.duration,
        "delta_f": 1 / pieces.duration, "nyquist": 1 / (2 * pieces.step),
        "frequency": frequency.tolist(), "mean": mean.tolist(),
        "std": spread.tolist() if spread is not None else None,
        "sem": (spread / np.sqrt(count)).tolist() if spread is not None else None,
        "band": {"first_bin": float(f[0]), "last_bin": float(f[-1]), "points": int(f.size)},
        "adjacent_noise": noise, "noise_fit_to_adjacent": c_ratio,
        "noise_agreement_within_order": fit.c_identified and c_ratio is not None and .1 <= c_ratio <= 10,
        "points_above_3x": int(high_signal.sum()), "audit": audit, "intervals": pieces.intervals,
        "fit": {
            "a": fit.a, "a_identified": fit.a_identified and reliability >= .84,
            "log_n": fit.log_n, "log_c": fit.log_c, "c": c, "c_identified": fit.c_identified,
            "sigma_log": .434 / np.sqrt(count), "weighted_chi2": fit.weighted_chi2,
            "formal_a_stderr": fit.formal_a_stderr, "sigma_boot": float(np.std(slopes, ddof=1)),
            "bootstrap_identified": int(identified.sum()), "bootstrap_min": float(np.min(slopes)),
            "bootstrap_max": float(np.max(slopes)), "bootstrap_seed": seed,
            "p16": low, "median": middle, "p84": high,
        },
        "all_bin_line": linear_fit(f, p),
        "above_3x_line": linear_fit(f[high_signal], p[high_signal]),
    }


def calculate(config: dict, data: Path, comparison: dict, bootstrap_replicates: int, hann: bool = False) -> dict:
    kepler = kepler_pieces(data, config)
    raw = {"kepler": kepler}
    for sector in (46, 91):
        original = next(row for row in comparison["records"] if row["sector"] == sector)
        raw[f"s{sector}"] = tess_pieces(data / "tess-3c273", config["tess_3c273"], original, kepler.duration)
    minimum = max(1 / p.duration for p in raw.values())
    maximum = min(1 / (2 * p.step) for p in raw.values())
    datasets = {
        name: dataset_result(pieces, hann, config["fourier"], maximum,
                             int(np.random.SeedSequence([BOOTSTRAP_SEED, i, int(hann)]).generate_state(1)[0]),
                             bootstrap_replicates)
        for i, (name, pieces) in enumerate(raw.items())
    }
    contrasts = {}
    k = datasets["kepler"]["fit"]
    for name in ("s46", "s91"):
        t = datasets[name]["fit"]
        combined = float(np.hypot(k["sigma_boot"], t["sigma_boot"]))
        difference = t["median"] - k["median"]
        contrasts[name] = {
            "a_tess_minus_kepler": difference, "combined_sigma": combined,
            "separation_sigma": abs(difference) / combined if combined else None,
            "interpretable": k["a_identified"] and t["a_identified"],
        }
    return {"minimum_frequency": minimum, "maximum_frequency": maximum, "datasets": datasets, "contrasts": contrasts}


def run(output: Path, passes: int, bootstraps: int, include_hann: bool) -> None:
    data = PRIMARY.data
    config = yaml.safe_load((PRIMARY.root / "config.yaml").read_text(encoding="utf-8"))
    comparison = read_json(data / "tess-3c273/comparison.json")
    release = read_json(data / "release-audit.json")
    if min(release["passes"], comparison["passes"]) < config["release"]["audit_passes"]:
        raise ValueError("Zdrojovým dátam chýba pôvodný audit.")
    for asset in release["assets"]:
        check_sha256(PRIMARY.root / asset["path"], asset["sha256"])
    previous_digest = None
    for audit in range(passes):
        result = {"bootstrap_seed": BOOTSTRAP_SEED, "bootstrap_replicates": bootstraps,
                  "rectangular": calculate(config, data, comparison, bootstraps)}
        if include_hann:
            result["hann"] = calculate(config, data, comparison, bootstraps, hann=True)
        contents = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        digest = sha256(contents).hexdigest()
        if previous_digest is not None and digest != previous_digest:
            raise ValueError(f"Audit {audit + 1}: výsledky sa zmenili.")
        previous_digest = digest
        print(f"PASS {audit + 1}/{passes}: {digest}", flush=True)
    result.update(passes=passes, numeric_sha256=digest)
    output.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                      encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--passes", type=int, default=10)
    parser.add_argument("--bootstraps", type=int, default=BOOTSTRAP_REPLICATES)
    parser.add_argument("--hann", action="store_true", help="Overiť aj voliteľné Hannovo okno.")
    args = parser.parse_args()
    if args.passes < 1 or args.bootstraps < 2:
        parser.error("--passes vyžaduje najmenej 1 a --bootstraps najmenej 2")
    run(args.output, args.passes, args.bootstraps, args.hann)
