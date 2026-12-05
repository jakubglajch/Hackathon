"""Package verified Kepler filter curves and the Mathematics pages."""

import json
from pathlib import Path
import re

import numpy as np
from scipy import fft


from src.agn.clean import prepare_curve
from src.agn.data import checksum
from src.agn.fourier import analyze, lowpass, validate
from src.agn.plots import filter_preview, render_equations
from src.agn.verify import check_sha256
from src.agn.workspace import PRIMARY, Workspace

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def write_json(path: Path, payload: dict | list) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                    + "\n", encoding="utf-8")


def prepare_filter(config: dict, workspace: Workspace = PRIMARY) -> None:
    data = workspace.data
    provenance = json.loads((data / "provenance.json").read_text(encoding="utf-8"))
    segments = json.loads((data / "prepared/segments.json").read_text(encoding="utf-8"))
    audit = {product["quarter"]: product for product in provenance["products"]}
    if len(segments) != len(audit) or {item["quarter"] for item in segments} != set(audit):
        raise ValueError("Chýbajú overené úseky pre filter.")
    report = workspace.report.read_text(encoding="utf-8")
    reports = {parts[1].strip(): parts[2:7] for line in report.splitlines()
               if line.startswith("| ") for parts in [line.split("|")]}
    filters = []
    rules = config["fourier"]
    for segment in segments:
        info = audit[segment["quarter"]]
        quarter, product, digest = info["quarter"], info["product"], info["sha256"]
        checks = reports.get(product, [])
        if (len(checks) != 5 or not all(check.strip().startswith("✅") for check in checks)
                or digest[:8] not in checks[0] or segment["fits_sha256"] != digest):
            raise ValueError(f"{product}: filter vyžaduje všetkých päť kontrol a zhodný zdroj FITS.")
        path = data / "fits" / product
        check_sha256(path, digest)
        check_sha256(data / "prepared" / f"Q{quarter:02d}_prepared.csv", segment["csv_sha256"])
        curve = prepare_curve(path, info["cadence_minutes"], config["kepler"])
        selected_time = curve.time[curve.segment]
        original = curve.relative[curve.segment]
        if (len(original) != segment["segment_count"] or selected_time[0] != segment["start_bkjd"]
                or selected_time[-1] != segment["end_bkjd"]):
            raise ValueError(f"{product}: vybraný úsek sa nezhoduje s etapou 2.")
        spectrum = analyze(original, float(np.median(np.diff(selected_time))), False)
        validate(spectrum, rules)
        scipy_coefficients = fft.rfft(original)
        filtered = []
        maximum_error = 0.0
        for index, frequency in enumerate(spectrum.frequencies):
            values = lowpass(spectrum, float(frequency))
            independent = np.zeros_like(scipy_coefficients)
            independent[:index + 1] = scipy_coefficients[:index + 1]
            error = float(np.max(np.abs(values - fft.irfft(independent, n=len(original)))))
            if error > rules["inverse_atol"]:
                raise ValueError(f"Q{quarter}, k={index}: rozdiel od SciPy {error:.3e}.")
            maximum_error = max(maximum_error, error)
            filtered.append(values.tolist())
        relative_time = selected_time - selected_time[0]
        record = {
            "quarter": quarter, "fits_sha256": digest, "time_days": relative_time.tolist(),
            "original": original.tolist(), "filtered": filtered,
            "frequencies": spectrum.frequencies.tolist(), "nyquist": spectrum.nyquist,
            "default_bin": max(1, int((len(filtered) - 1) * rules["filter_initial_fraction"])),
            "max_scipy_error": maximum_error,
        }
        filters.append(record)
    directory = data / "filter"
    directory.mkdir(exist_ok=True)
    packaged = []
    for record in filters:
        filename = directory / f"Q{record['quarter']:02d}_filter.json"
        write_json(filename, record)
        packaged.append({"quarter": record["quarter"], "sha256": checksum(filename)})
    example = max(filters, key=lambda record: len(record["original"]))
    figure = directory / f"Q{example['quarter']:02d}_filter.png"
    filter_preview(figure, example, provenance["target"]["name"], provenance["target"]["kic"])
    write_json(directory / "filter.json", {
        "preview": figure.name, "preview_sha256": checksum(figure),
        "quarters": len(filters), "cutoffs": sum(len(record["filtered"]) for record in filters),
        "products": packaged,
    })
    print(f"Filter OK ({len(filters)} FITS, {sum(len(record['filtered']) for record in filters)} cutoffs)")


def prepare_math() -> None:
    directory = DATA / "mathematics"
    directory.mkdir(exist_ok=True)
    document = (ROOT / "MATH.md").read_text(encoding="utf-8")
    headings = list(re.finditer(r"^## (.+)$", document, flags=re.MULTILINE))
    topics = []
    block = re.compile(r"^\$\$\n(.*?)\n\$\$", re.MULTILINE | re.DOTALL)
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(document)
        section = document[heading.end():end]
        equations = [" ".join(formula.split()) for formula in block.findall(section)]
        if not equations:
            raise ValueError(f"Chýba vzorec pre tému {heading[1]}.")
        image = directory / f"equations_{index + 1:02d}.png"
        render_equations(image, equations)
        prose = block.sub("", section).strip().replace("**", "").replace("`", "").replace("$", "")
        for old, new in {
            r"\langle": "⟨", r"\rangle": "⟩", r"\varphi": "φ", r"\Delta": "Δ",
            r"\tau": "τ", r"\geq": "≥", r"\leq": "≤", r"\pi": "π",
            r"\mathrm{Ny}": "Ny", r"\mathrm{LP}": "LP", "{": "", "}": "",
        }.items():
            prose = prose.replace(old, new)
        topics.append({
            "title": heading[1], "text": prose, "image": image.name, "sha256": checksum(image),
        })
    if not topics:
        raise ValueError("Dokument MATH.md neobsahuje témy.")
    write_json(directory / "mathematics.json", {"source_sha256": checksum(ROOT / "MATH.md"), "topics": topics})
    print(f"Matematika OK ({len(topics)} topics)")


if __name__ == "__main__":
    prepare_math()
