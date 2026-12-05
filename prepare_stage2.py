"""Regenerate all stage-two products from the verified original Kepler FITS files."""

import csv
import json
from pathlib import Path

import yaml

from src.agn.clean import PreparedCurve, prepare_curve
from src.agn.data import checksum
from src.agn.plots import prepared_curve_plot
from src.agn.verify import check_sha256
from src.agn.workspace import PRIMARY, Workspace

ROOT = Path(__file__).resolve().parent


def write_samples(path: Path, curve: PreparedCurve) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("time_bkjd", "cadence_number", "sap_e_per_s", "relative_flux", "selected"))
        for index, (time, cadence, flux, relative) in enumerate(
            zip(curve.time, curve.cadence, curve.flux, curve.relative)
        ):
            writer.writerow(
                (float(time), int(cadence), float(flux), float(relative),
                 int(curve.segment.start <= index < curve.segment.stop))
            )


def prepare(config: dict | None = None, workspace: Workspace = PRIMARY) -> None:
    config = config if config is not None else yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    data = workspace.data
    prepared = data / "prepared"
    settings = config["kepler"]
    provenance = json.loads((data / "provenance.json").read_text(encoding="utf-8"))
    report = workspace.report.read_text(encoding="utf-8")
    rows = {columns[1].strip(): [flag.strip() for flag in columns[2:6]]
            for line in report.splitlines() if line.startswith("| ")
            for columns in [line.split("|")]}
    curves = []
    summaries = []
    for item in sorted(provenance["products"], key=lambda product: product["quarter"]):
        product, digest, quarter = item["product"], item["sha256"], item["quarter"]
        flags = rows.get(product, [])
        if len(flags) != 4 or not all(flag.startswith("✅") for flag in flags) or digest[:8] not in flags[0]:
            raise ValueError(f"{product}: vyžadujú sa úspešné kontroly 1–4.")
        path = data / "fits" / product
        check_sha256(path, digest)
        curve = prepare_curve(path, item["cadence_minutes"], settings)
        if (len(curve.raw_time), len(curve.time), curve.nonfinite, curve.flagged) != (
            item["total"], item["eligible"], item["nonfinite"], item["flagged"]
        ):
            raise ValueError(f"{product}: počty vzoriek sa líšia od auditu.")
        selected = curve.time[curve.segment]
        summaries.append({
            "quarter": quarter,
            "fits_sha256": digest,
            "bjd_reference": settings["bjd_reference"],
            "cadence_minutes": item["cadence_minutes"],
            "tolerance_fraction": settings["cadence_relative_tolerance"],
            "total": len(curve.raw_time),
            "kept": len(curve.time),
            "nonfinite": curve.nonfinite,
            "flagged": curve.flagged,
            "mean_flux": curve.mean_flux,
            "segment_count": len(selected),
            "start_bkjd": float(selected[0]),
            "end_bkjd": float(selected[-1]),
            "span_days": float(selected[-1] - selected[0]),
        })
        curves.append((item, curve))

    if not curves:
        raise ValueError("Chýbajú overené štvrťroky.")
    prepared.mkdir(exist_ok=True)
    for (item, curve), summary in zip(curves, summaries, strict=True):
        stem = f"Q{item['quarter']:02d}"
        samples_path = prepared / f"{stem}_prepared.csv"
        graph_path = prepared / f"{stem}_prepared.png"
        write_samples(samples_path, curve)
        prepared_curve_plot(
            graph_path, curve, item, config["target"]["name"],
            settings["bjd_reference"], summary["span_days"],
        )
        summary["csv_sha256"] = checksum(samples_path)
        summary["png_sha256"] = checksum(graph_path)
    (prepared / "segments.json").write_text(
        json.dumps(summaries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"OK ({len(summaries)} FITS)")


if __name__ == "__main__":
    prepare()
