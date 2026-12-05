"""Repeat the release audit on real FITS and verify every packaged data product."""

import csv
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import yaml

from src.agn.clean import prepare_curve
from src.agn.data import check_archive_bytes, checksum, inventory
from src.agn.fourier import analyze, verify_coefficients
from src.agn.verify import check_sha256, inspect
from src.agn.workspace import PRIMARY, Workspace
from verify_stage3 import matches_archived_result, result_record

ROOT = Path(__file__).resolve().parent


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check_csv(path: Path, curve, expected_sha: str) -> None:
    check_sha256(path, expected_sha)
    with path.open(encoding="utf-8", newline="") as stream:
        samples = list(csv.DictReader(stream))
    if len(samples) != len(curve.time):
        raise ValueError(f"{path.name}: počet riadkov nesedí.")
    fields = {
        "time_bkjd": curve.time,
        "cadence_number": curve.cadence,
        "sap_e_per_s": curve.flux,
        "relative_flux": curve.relative,
    }
    for field, expected in fields.items():
        cast = int if field == "cadence_number" else float
        if not np.array_equal([cast(row[field]) for row in samples], expected):
            raise ValueError(f"{path.name}: nepresné vzorky v stĺpci {field}.")
    selected = np.flatnonzero([int(row["selected"]) for row in samples])
    if not np.array_equal(selected, np.arange(curve.segment.start, curve.segment.stop)):
        raise ValueError(f"{path.name}: nesprávne označený úsek.")


def audit_once(settings: dict, products: list[dict], archive_state: dict,
               workspace: Workspace = PRIMARY) -> dict:
    data = workspace.data
    target, kepler, rules = (settings[name] for name in ("target", "kepler", "fourier"))
    archive = inventory(data / "mast-listing.xml", settings["archive"]["prefix"])
    listed = {product.filename: product for product in archive}
    fresh = {row["product"]: row for row in archive_state["products"]}
    names = {product["product"] for product in products}
    if set(listed) != names or set(fresh) != names:
        raise ValueError("Počty a názvy produktov nesedia s opätovnou kontrolou MAST.")
    prepared = {row["quarter"]: row for row in read(data / "prepared/segments.json")}
    transforms = {(row["quarter"], row["hann"]): row for row in read(data / "fourier/fourier.json")}
    by_quarter = {item["quarter"] for item in products}
    if set(prepared) != by_quarter or set(transforms) != {
        (quarter, hann) for quarter in by_quarter for hann in (False, True)
    }:
        raise ValueError("V niektorej etape chýba overený štvrťrok alebo druh okna.")

    report = workspace.report.read_text(encoding="utf-8")
    rows = {parts[1].strip(): parts[2:7] for line in report.splitlines()
            if line.startswith("| ") for parts in [line.split("|")]}
    maximum = {"dft": 0.0, "scipy_fft": 0.0}

    for item in products:
        product, quarter, digest = item["product"], item["quarter"], item["sha256"]
        path = data / "fits" / product
        if (check_archive_bytes(path, listed[product]) != digest
                or fresh[product]["sha256"] != digest or fresh[product]["url"] != item["url"]
                or fresh[product]["bytes"] != item["bytes"] or fresh[product]["quarter"] != quarter):
            raise ValueError(f"{product}: nezhoda MAST, pôvodu alebo SHA-256.")
        checks = rows.get(product, [])
        if len(checks) != 5 or not all(check.strip().startswith("✅") for check in checks):
            raise ValueError(f"{product}: chýbajú úspešné kontroly v správe.")
        info, _, _ = inspect(path, target, kepler)
        if any(item.get(key) != value for key, value in asdict(info).items()):
            raise ValueError(f"{product}: opakovaný audit FITS sa nezhoduje.")
        segment = prepared[quarter]
        curve = prepare_curve(path, item["cadence_minutes"], kepler)
        if segment["fits_sha256"] != digest:
            raise ValueError(f"{product}: pripravená krivka má odlišný zdroj FITS.")
        check_csv(data / "prepared" / f"Q{quarter:02d}_prepared.csv", curve, segment["csv_sha256"])
        check_sha256(data / "prepared" / f"Q{quarter:02d}_prepared.png", segment["png_sha256"])
        time = curve.time[curve.segment]
        original = curve.relative[curve.segment]
        if (len(original), float(time[0]), float(time[-1])) != (
            segment["segment_count"], segment["start_bkjd"], segment["end_bkjd"],
        ):
            raise ValueError(f"{product}: odlišný súvislý úsek.")
        step = float(np.median(np.diff(time)))
        unwindowed = analyze(original, step, False, reconstruct=False)

        for hann in (False, True):
            spectrum = analyze(original, step, True, reconstruct=False) if hann else unwindowed
            metrics = verify_coefficients(spectrum, rules)
            stored = transforms[(quarter, hann)]
            graph = data / "fourier" / stored["graph_name"]
            actual = result_record(graph, spectrum, metrics, hann)
            if stored["fits_sha256"] != digest or not matches_archived_result(stored, actual):
                raise ValueError(f"{product}: spektrum či graf sa nezhoduje s opakovaným výpočtom.")
            maximum["dft"] = max(maximum["dft"], metrics.max_dft_error)
            maximum["scipy_fft"] = max(maximum["scipy_fft"], metrics.max_scipy_error)
    return {"files": len(products), "fresh_archive_matches": len(fresh),
            "spectra": len(transforms), "max_errors": maximum}


def output_assets(workspace: Workspace = PRIMARY) -> list[dict]:
    data = workspace.data
    paths = [workspace.report, data / "provenance.json", data / "targets.csv",
             data / "mast-listing.xml", data / "mast-recheck.json"]
    folders = ["audit", "prepared", "fourier"]
    if workspace.math is not None:
        paths.append(workspace.math)
        folders.append("mathematics")
    for folder in folders:
        paths.extend(path for path in (data / folder).iterdir() if path.is_file())
    return [{"path": path.relative_to(workspace.root).as_posix(), "sha256": checksum(path)}
            for path in sorted(paths)]


def audit_release(settings: dict | None = None, workspace: Workspace = PRIMARY) -> None:
    settings = settings if settings is not None else yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    data = workspace.data
    products = read(data / "provenance.json")["products"]
    archive = read(data / "mast-recheck.json")
    passes = settings["release"]["audit_passes"]
    baseline = None
    for index in range(1, passes + 1):
        verified = audit_once(settings, products, archive, workspace)
        assets = output_assets(workspace)
        digest = sha256()
        for asset in assets:
            digest.update(asset["path"].encode("utf-8"))
            digest.update(bytes.fromhex(asset["sha256"]))
        audit = {**verified, "output_sha256": digest.hexdigest()}
        if baseline is not None and audit != baseline:
            raise ValueError(f"V overení {index} sa zmenili výsledky alebo súbory.")
        baseline = audit
        print(f"PASS {index}/{passes}: {audit['files']} FITS, {audit['spectra']} FFT", flush=True)
    evidence = {"passes": passes, "archive_checked_at_utc": archive["checked_at_utc"],
                **baseline, "assets": assets}
    (data / "release-audit.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    audit_release()
