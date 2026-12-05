"""Run the same offline audit for the second AGN and plot verified common quarters."""

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from prepare_stage2 import prepare
from prepare_stage4 import prepare_filter, write_json
from src.agn.clean import PreparedCurve, prepare_curve
from src.agn.data import checksum
from src.agn.fourier import Spectrum, analyze, validate, verify_coefficients
from src.agn.plots import comparison_plot
from src.agn.verify import check_sha256
from src.agn.workspace import PRIMARY, Workspace
from verify_release import audit_release, read
from verify_stage1 import audit
from verify_stage3 import compute_real, matches_archived_result, result_record


@dataclass(frozen=True)
class Column:
    product: dict
    segment: dict
    curve: PreparedCurve
    spectra: dict[bool, Spectrum]


@dataclass(frozen=True)
class TargetCurves:
    target: dict
    curves: dict[int, Column]
    release: dict


def comparison_workspaces(config: dict, primary: Workspace) -> tuple[dict, Workspace]:
    choice = config["comparison"]
    target = choice["target"]
    if target["kic"] == config["target"]["kic"]:
        raise ValueError("Porovnanie vyžaduje dve odlišné hodnoty KIC.")
    location = primary.data / "comparison" / f"kic{target['kic']}"
    settings = {**config, "target": target,
                "archive": {**config["archive"], "prefix": choice["archive_prefix"]}}
    return settings, Workspace(location, location, location / "VERIFICATION.md")


def load_columns(config: dict, workspace: Workspace) -> TargetCurves:
    data = workspace.data
    source = read(data / "provenance.json")
    release = read(data / "release-audit.json")
    if (source["target"]["kic"] != config["target"]["kic"]
            or release["passes"] < config["release"]["audit_passes"]
            or release["files"] != len(source["products"])
            or release["fresh_archive_matches"] != release["files"]):
        raise ValueError("Porovnanie vyžaduje úplné overenie MAST pre oba ciele.")
    for asset in release["assets"]:
        path = (workspace.root / asset["path"]).resolve()
        if not path.is_relative_to(workspace.root.resolve()):
            raise ValueError("Cesta overeného podkladu je mimo adresára meraní.")
        check_sha256(path, asset["sha256"])

    segments = {row["quarter"]: row for row in read(data / "prepared/segments.json")}
    transforms = {(row["quarter"], row["hann"]): row for row in read(data / "fourier/fourier.json")}
    curves = {}
    for product in source["products"]:
        quarter = product["quarter"]
        segment = segments[quarter]
        digest = product["sha256"]
        path = data / "fits" / product["product"]
        check_sha256(path, digest)
        if segment["fits_sha256"] != digest:
            raise ValueError(f"{path.name}: pripravený úsek má nezhodný zdroj FITS.")
        curve = prepare_curve(path, product["cadence_minutes"], config["kepler"])
        time = curve.time[curve.segment]
        values = curve.relative[curve.segment]
        if (len(values), float(time[0]), float(time[-1])) != (
            segment["segment_count"], segment["start_bkjd"], segment["end_bkjd"],
        ):
            raise ValueError(f"{path.name}: úsek sa líši od overenej prípravy.")
        step = float(np.median(np.diff(time)))
        spectra = {}
        for hann in (False, True):
            expected = transforms[quarter, hann]
            legacy = "max_inverse_error" in expected
            spectrum = analyze(values, step, hann, reconstruct=legacy)
            verify = validate if legacy else verify_coefficients
            metrics = verify(spectrum, config["fourier"])
            actual = result_record(data / "fourier" / expected["graph_name"], spectrum, metrics, hann)
            if expected["fits_sha256"] != digest or not matches_archived_result(expected, actual):
                raise ValueError(f"{path.name}: spektrum sa líši od overeného výstupu.")
            spectra[hann] = spectrum
        curves[quarter] = Column(product, segment, curve, spectra)
    return TargetCurves(source["target"], curves, release)


def verified_pairs(left: TargetCurves, right: TargetCurves) -> dict[int, tuple[Column, Column]]:
    shared = sorted(left.curves.keys() & right.curves.keys())
    if not shared:
        raise ValueError("Oba ciele musia mať overené merania z rovnakého štvrťroka.")
    return {quarter: (left.curves[quarter], right.curves[quarter]) for quarter in shared}


def build_comparison(config: dict, primary: Workspace = PRIMARY) -> dict:
    peer_config, peer = comparison_workspaces(config, primary)
    left = load_columns(config, primary)
    right = load_columns(peer_config, peer)
    pairs = verified_pairs(left, right)
    directory = primary.data / "comparison"
    records = []
    for quarter, columns in pairs.items():
        for hann in (False, True):
            panels = tuple((target.target, column.product, column.curve, column.spectra[hann])
                           for target, column in zip((left, right), columns, strict=True))
            suffix = "hann" if hann else "rect"
            path = directory / f"Q{quarter:02d}_comparison_{suffix}.png"
            comparison_plot(path, panels, quarter, hann, config["kepler"]["bjd_reference"])
            records.append({
                "quarter": quarter, "hann": hann, "graph_name": path.name, "png_sha256": checksum(path),
                "columns": [{
                    "kic": target.target["kic"], "sha256": column.product["sha256"],
                    "n": column.segment["segment_count"], "span_days": column.segment["span_days"],
                    "resolution": column.spectra[hann].resolution, "nyquist": column.spectra[hann].nyquist,
                } for target, column in zip((left, right), columns, strict=True)],
            })
    default = max(pairs, key=lambda quarter: min(column.segment["span_days"] for column in pairs[quarter]))
    manifest = {
        "peer_directory": peer.root.name,
        "default_quarter": default,
        "targets": [{
            "name": target.target["name"], "kic": target.target["kic"],
            "files": target.release["files"], "passes": target.release["passes"],
            "release_sha256": checksum(workspace.data / "release-audit.json"),
        } for target, workspace in ((left, primary), (right, peer))],
        "records": records,
    }
    write_json(directory / "comparison.json", manifest)
    print(f"Comparison OK ({len(pairs)} quarters; default Q{default})")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-only", action="store_true", help="Reuse both complete Kepler audits.")
    args = parser.parse_args()
    settings = yaml.safe_load((PRIMARY.root / "config.yaml").read_text(encoding="utf-8"))
    if not args.render_only:
        second_settings, second_workspace = comparison_workspaces(settings, PRIMARY)
        audit(second_settings, second_workspace)
        prepare(second_settings, second_workspace)
        compute_real(second_settings, second_workspace)
        prepare_filter(second_settings, second_workspace)
        audit_release(second_settings, second_workspace)
    build_comparison(settings)
