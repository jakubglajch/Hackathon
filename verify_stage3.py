"""Compute and independently verify spectra of the audited Kepler runs."""

from dataclasses import asdict
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

import numpy as np
import yaml

from src.agn.clean import prepare_curve
from src.agn.data import checksum
from src.agn.fourier import CoefficientMetrics, Spectrum, analyze, verify_coefficients
from src.agn.plots import fourier_plot
from src.agn.verify import check_sha256
from src.agn.workspace import PRIMARY, Workspace

ROOT = Path(__file__).resolve().parent


def result_record(path: Path, spectrum: Spectrum, metrics: CoefficientMetrics, hann: bool) -> dict:
    digest = sha256()
    arrays = (spectrum.frequencies, spectrum.amplitude, spectrum.power)
    if spectrum.reconstruction is not None:
        arrays += (spectrum.reconstruction,)
    for array in arrays:
        digest.update(array.astype("<f8", copy=False).tobytes())
    return {
        "hann": hann,
        "graph_name": path.name,
        "png_sha256": checksum(path),
        "result_sha256": digest.hexdigest(),
        "sample_count": len(spectrum.input_signal),
        "step_days": spectrum.step_days,
        "nyquist": spectrum.nyquist,
        "resolution": spectrum.resolution,
        **asdict(metrics),
    }


def matches_archived_result(stored: dict, actual: dict) -> bool:
    # SciPy's independent FFT can differ at roundoff across runtimes. The SHA-256
    # of the published spectral arrays and all other record fields remain exact.
    return all(isclose(stored[key], value, rel_tol=0.0, abs_tol=1e-14)
               if key == "max_scipy_error" else stored[key] == value
               for key, value in actual.items())


def compute_real(config: dict, workspace: Workspace = PRIMARY) -> None:
    data = workspace.data
    rules, kepler = config["fourier"], config["kepler"]
    provenance = json.loads((data / "provenance.json").read_text(encoding="utf-8"))
    segments = json.loads((data / "prepared/segments.json").read_text(encoding="utf-8"))
    products = {item["quarter"]: item for item in provenance["products"]}
    if not products or len(segments) != len(products) or {item["quarter"] for item in segments} != set(products):
        raise ValueError("Chýba pripravovaný úsek pre niektorý overený štvrťrok.")
    report = workspace.report.read_text(encoding="utf-8")
    rows = {parts[1].strip(): [flag.strip() for flag in parts[2:6]]
            for line in report.splitlines() if line.startswith("| ") for parts in [line.split("|")]}
    results = []
    for segment in segments:
        info = products[segment["quarter"]]
        product, digest, quarter = info["product"], info["sha256"], info["quarter"]
        checks = rows.get(product, [])
        if (len(checks) != 4 or not all(check.startswith("✅") for check in checks)
                or digest[:8] not in checks[0] or segment["fits_sha256"] != digest):
            raise ValueError(f"{product}: kontroly 1–4 alebo pôvod pripraveného úseku sa nezhodujú.")
        path = data / "fits" / product
        check_sha256(path, digest)
        prepared_file = data / "prepared" / f"Q{quarter:02d}_prepared.csv"
        check_sha256(prepared_file, segment["csv_sha256"])
        curve = prepare_curve(path, info["cadence_minutes"], kepler)
        selected_time = curve.time[curve.segment]
        values = curve.relative[curve.segment]
        if (len(values) != segment["segment_count"] or selected_time[0] != segment["start_bkjd"]
                or selected_time[-1] != segment["end_bkjd"]):
            raise ValueError(f"{product}: výber úseku sa líši od etapy 2.")
        step = float(np.median(np.diff(selected_time)))
        for hann in (False, True):
            try:
                result = analyze(values, step, hann, reconstruct=False)
                metrics = verify_coefficients(result, rules)
                repeat = analyze(values, step, hann, reconstruct=False)
                if (not np.array_equal(repeat.coefficients, result.coefficients)
                        or verify_coefficients(repeat, rules) != metrics):
                    raise ValueError("Opakovaný Fourierov výpočet sa nezhoduje.")
            except ValueError as error:
                raise ValueError(f"{product}, Hann={hann}: {error}") from error
            results.append((info, selected_time, result, metrics, hann))

    directory = data / "fourier"
    directory.mkdir(exist_ok=True)
    records = []
    target = provenance["target"]["name"]
    for info, selected_time, result, metrics, hann in results:
        quarter, digest = info["quarter"], info["sha256"]
        suffix = "hann" if hann else "rect"
        path = directory / f"Q{quarter:02d}_{suffix}.png"
        footer = f"MAST · Kepler · {target} ({info['object_header']}) · Q{quarter} · SHA-256 {digest[:8]}"
        fourier_plot(path, selected_time - selected_time[0], result, hann,
                     f"{target} · Kepler Q{quarter}", footer)
        records.append({
            **result_record(path, result, metrics, hann), "quarter": quarter,
            "product": info["product"], "fits_sha256": digest,
        })
    (directory / "fourier.json").write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n",
                                           encoding="utf-8", newline="\n")
    update_report(report, records, workspace.report)
    print(f"Kepler OK ({len(products)} FITS, {len(records)} FFT)")


def update_report(report: str, records: list[dict], destination: Path) -> None:
    by_file = {record["product"]: [] for record in records}
    for record in records:
        by_file[record["product"]].append(record)
    lines = []
    for line in report.splitlines():
        if line.startswith("| "):
            parts = line.split("|")
            items = by_file.get(parts[1].strip())
            if items:
                dft, scipy = (
                    max(item[key] for item in items) for key in
                    ("max_dft_error", "max_scipy_error")
                )
                parts[6] = f" ✅ bez okna aj s Hannom · Δ DFT {dft:.2e} · Δ SciPy {scipy:.2e} "
                line = "|".join(parts)
        lines.append(line)
    old = ("Etapa 1 overuje pôvod, identitu, obsah a opakovateľnosť. Surové obrázky v `data/audit/`"
           " sú určené na kontrolu meraní. Nezávislé overenie Fourierovho výpočtu patrí do etapy 3.")
    new = ("Pôvod, identita, obsah a opakovateľnosť meraní prešli auditom. Kontrola 5 uvádza"
           " najväčšie chyby z výpočtov priamo na reálnych meraniach bez okna a s Hannovým oknom.")
    destination.write_text(("\n".join(lines) + "\n").replace(old, new), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    settings = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    compute_real(settings)
