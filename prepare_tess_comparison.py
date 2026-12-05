"""Audit real TESS photometry and compare its power spectra with Kepler SAP."""

from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np
from scipy.stats import linregress
import yaml

from prepare_stage4 import write_json
from src.agn.clean import prepare_curve
from src.agn.data import checksum
from src.agn.fourier import Spectrum, analyze, fit_log_power, verify_coefficients
from src.agn.quasar_plots import light_plot, log_fit_plot, spectra_plot
from src.agn.tess import input_hash, match_duration, read_json, read_sector
from src.agn.verify import check_sha256
from src.agn.workspace import PRIMARY, PROJECT_TITLE


def describe(spectrum: Spectrum) -> dict:
    return {"n": len(spectrum.input_signal), "cadence_days": spectrum.step_days,
            "duration_days": 1 / spectrum.resolution, "resolution": spectrum.resolution,
            "nyquist": spectrum.nyquist}


def spectrum_of(values: np.ndarray, step: float) -> Spectrum:
    return analyze(values - np.mean(values), step, False, reconstruct=False)


def compare_log_power(kepler: Spectrum, tess: Spectrum) -> tuple:
    minimum = max(kepler.resolution, tess.resolution)
    maximum = min(kepler.nyquist, tess.nyquist)
    fits = tuple(fit_log_power(spectrum, minimum, maximum) for spectrum in (kepler, tess))
    summary = {"minimum_frequency": minimum, "maximum_frequency": maximum}
    for label, fit in zip(("kepler", "tess"), fits, strict=True):
        if fit.log_frequency.size < 3:
            raise ValueError(f"{label}: štandardná chyba sklonu vyžaduje aspoň tri body.")
        independent = linregress(fit.log_frequency, fit.log_power)
        if not np.allclose((fit.slope, fit.intercept), (independent.slope, independent.intercept),
                           rtol=0, atol=1e-12):
            raise ValueError(f"{label}: regresné koeficienty sa líšia od SciPy.")
        if not np.isfinite(independent.stderr):
            raise ValueError(f"{label}: neplatná štandardná chyba sklonu.")
        summary[label] = {"slope": fit.slope, "intercept": fit.intercept,
                          "slope_stderr": float(independent.stderr), "points": len(fit.log_frequency)}
    differences = np.diff(tess.input_signal)
    adjacent_psd = float(tess.step_days * np.var(differences, ddof=1))
    summary["tess_noise"] = {
        "adjacent_psd": adjacent_psd,
        "points_above_3x": int(np.count_nonzero(10 ** fits[1].log_power > 3 * adjacent_psd)),
    }
    return summary, fits


def audit_sector(data: Path, settings: dict, rules: dict, sector: int, kepler: tuple) -> tuple:
    product, curve, segment, kepler_full = kepler
    source = settings["products"][sector]
    first = data / source["file"]
    second = data / source["repeat"]
    full_digest = checksum(first)
    repeat_digest = checksum(second)
    data_digest = input_hash(first)
    if data_digest != input_hash(second) or (source["method"] == "SPOC SAP" and full_digest != repeat_digest):
        raise ValueError(f"S{sector}: opakované stiahnutie má rozdielny vedecký obsah.")
    if source["method"] == "SPOC SAP":
        cloud = read_json(data / "spoc-cloud-check.json")
        if checksum(first, "md5") != cloud["etag"]:
            raise ValueError(f"S{sector}: bajty nesedia s oficiálnym zrkadlom MAST.")
    tess = read_sector(data, settings, sector)
    use = tess.selected
    tess_full = spectrum_of(tess.relative[use], tess.step_days)
    k, t = match_duration(len(kepler_full.input_signal), kepler_full.step_days,
                          len(use), tess.step_days)
    kepler_values = curve.relative[curve.segment][:k]
    tess_values = tess.relative[use][:t]
    kepler_match = spectrum_of(kepler_values, kepler_full.step_days)
    tess_match = spectrum_of(tess_values, tess.step_days)
    difference = abs(1 / kepler_match.resolution - 1 / tess_match.resolution)
    if difference > tess.step_days / 2:
        raise ValueError(f"S{sector}: dĺžky FFT sa líšia o viac než polovicu kroku TESS.")
    results = (kepler_full, tess_full, kepler_match, tess_match)
    metrics = [asdict(verify_coefficients(result, rules, settings["dft_block_size"] if index % 2 else None))
               for index, result in enumerate(results)]
    full_fit, full_points = compare_log_power(kepler_full, tess_full)
    matched_fit, matched_points = compare_log_power(kepler_match, tess_match)
    numeric = sha256()
    for array in (tess.time[tess.kept], tess.flux[tess.kept], tess.selected):
        numeric.update(array.tobytes())
    for spectrum in results:
        for array in (spectrum.frequencies, spectrum.amplitude, spectrum.power):
            numeric.update(array.tobytes())
    record = {
        "sector": sector, "method": source["method"], "tess_file": source["file"],
        "repeat_file": source["repeat"], "tess_url": source["url"],
        "tess_sha256": full_digest, "repeat_sha256": repeat_digest, "science_sha256": data_digest,
        "downloaded_at_utc": datetime.fromtimestamp(first.stat().st_mtime, timezone.utc).isoformat(),
        "separation_arcsec": tess.separation_arcsec, "processing": tess.processing, "data_release": tess.release,
        "kepler_quarter": product["quarter"], "kepler_sha256": product["sha256"],
        "kepler_calendar_span_days": product["last_bjd"] - product["first_bjd"],
        "tess_diagnostics": tess.diagnostics, "tess_kept": len(tess.kept),
        "kepler_full": describe(kepler_full), "tess_full": describe(tess_full),
        "kepler_matched": describe(kepler_match), "tess_matched": describe(tess_match),
        "log_fits": {"full": full_fit, "matched": matched_fit},
        "match_seconds": difference * settings["seconds_per_day"],
        "fourier_checks": metrics, "numeric_sha256": numeric.hexdigest(),
    }
    return record, tess, results, full_points, matched_points


def prepare() -> None:
    config = yaml.safe_load((PRIMARY.root / "config.yaml").read_text(encoding="utf-8"))
    settings, rules = config["tess_3c273"], config["fourier"]
    data = PRIMARY.data / "tess-3c273"
    provenance = read_json(PRIMARY.data / "provenance.json")
    evidence = read_json(PRIMARY.data / "release-audit.json")
    if evidence["passes"] < config["release"]["audit_passes"]:
        raise ValueError("Chýba desať úspešných auditov primárneho objektu.")
    for asset in evidence["assets"]:
        check_sha256(PRIMARY.root / asset["path"], asset["sha256"])
    segments = read_json(PRIMARY.data / "prepared/segments.json")
    segment = max(segments, key=lambda row: row["span_days"])
    product = next(item for item in provenance["products"] if item["quarter"] == segment["quarter"])
    path = PRIMARY.data / "fits" / product["product"]
    check_sha256(path, product["sha256"])
    check_sha256(PRIMARY.data / "prepared" / f"Q{product['quarter']:02d}_prepared.csv", segment["csv_sha256"])
    if segment["fits_sha256"] != product["sha256"]:
        raise ValueError("Zdroj úseku Keplera sa nezhoduje s overeným FITS.")
    curve = prepare_curve(path, product["cadence_minutes"], config["kepler"])
    time = curve.time[curve.segment]
    kepler_full = spectrum_of(curve.relative[curve.segment], float(np.median(np.diff(time))))
    if (len(time), time[0], time[-1]) != (segment["segment_count"], segment["start_bkjd"], segment["end_bkjd"]):
        raise ValueError("Opakovaný výber Keplerovho úseku sa líši od overených údajov.")
    kepler = (product, curve, segment, kepler_full)

    baseline = None
    for attempt in range(config["release"]["audit_passes"]):
        bundles = [audit_sector(data, settings, rules, sector, kepler) for sector in settings["products"]]
        records = [bundle[0] for bundle in bundles]
        if baseline is not None and records != baseline:
            raise ValueError(f"V overení {attempt + 1} sa výpočet alebo vstup zmenil.")
        baseline = records
        print(f"PASS {attempt + 1}/{config['release']['audit_passes']}: 2 TESS products, 8 spectra, 8 log fits",
              flush=True)

    for record, tess, spectra, full_points, matched_points in bundles:
        sector = record["sector"]
        footer = (f"MAST · Kepler Q{product['quarter']} KIC 6932990 SHA-256 {product['sha256'][:8]}"
                  f"  |  TESS S{sector} TIC {settings['tic']} {record['method']} SHA-256 {record['tess_sha256'][:8]}")
        images = {"full": f"S{sector}_spektrum.png", "matched": f"S{sector}_rovnake_T.png",
                  "curve": f"S{sector}_svetelne_krivky.png", "log_full": f"S{sector}_log_power.png",
                  "log_matched": f"S{sector}_log_power_rovnake_T.png"}
        spectra_plot(data / images["full"], spectra[:2], footer, sector, False)
        spectra_plot(data / images["matched"], spectra[2:], footer, sector, True)
        log_fit_plot(data / images["log_full"], full_points, record["log_fits"]["full"], footer, sector, False)
        log_fit_plot(data / images["log_matched"], matched_points, record["log_fits"]["matched"], footer, sector, True)
        light_plot(data / images["curve"], [
            (f"Zw 229-15 · Kepler Q{product['quarter']}", curve.time, curve.relative,
             time[0], time[-1], config["kepler"]["bjd_reference"]),
            (f"3C 273 · TESS S{sector} · {record['method']}", tess.time[tess.kept],
             tess.relative[tess.kept], tess.time[tess.selected[0]], tess.time[tess.selected[-1]],
             settings["bjd_reference"]),
        ], footer)
        record["images"] = {key: {"graph_name": name, "png_sha256": checksum(data / name)}
                            for key, name in images.items()}
    manifest = {"passes": config["release"]["audit_passes"], "tic": settings["tic"],
                "coverage_url": settings["coverage_url"], "records": records}
    output = data / "comparison.json"
    if output.exists():
        previous = read_json(output)
        previous_signature = [(row["sector"], row["numeric_sha256"]) for row in previous["records"]]
        signature = [(row["sector"], row["numeric_sha256"]) for row in records]
        if "averaged" in previous and previous_signature == signature:
            manifest["averaged"] = previous["averaged"]
    write_json(output, manifest)
    write_report(data / "VERIFICATION.md", manifest)


def averaged_report_lines(averaged: dict) -> list[str]:
    lines = ["", "## Spriemerované periodogramy · Bartlettova metóda", "",
             f"Audit **{averaged['passes']}×** so zhodným SHA-256 `{averaged['numeric_sha256']}`.",
             f"Bootstrap **{averaged['bootstrap_replicates']}** prevzorkovaní úsekov, základný seed `{averaged['bootstrap_seed']}`.",
             "Kepler má 49 meraní na úsek. Prvý koš každého prístroja zodpovedá približne jednému dňu. "
             "Konce intervalov v tabuľke označujú čas posledného merania. Efektívna dĺžka FFT je NΔt.",
             "Fit A sa vzťahuje na zložku N·fᴬ modelu N·fᴬ + C. Interval 16–84 % a σ z bootstrapu "
             "sú opisné. Susedné úseky môžu byť korelované.", ""]
    for mode in ("rectangular", "hann"):
        group = averaged[mode]
        lines += [f"### {'Bez okna' if mode == 'rectangular' else 'Hannovo okno'}", "",
                  "| Dáta | M | N | Δf [d⁻¹] | A fitu | Medián A (16–84 %) | σ boot | Formálna chyba A | C | Šum z rozdielov | Priamka celé pásmo | Priamka nad 3× šumom |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        def slope(line):
            return (f"{line['a']:.4f} ± {line['formal_a_stderr']:.4f} ({line['points']} košov)"
                    if line["a"] is not None else f"príliš málo ({line['points']} košov)")
        for key, d in group["datasets"].items():
            fit = d["fit"]
            c = f"{fit['c']:.3e}" if fit["c_identified"] else "neurčené"
            formal = f"{fit['formal_a_stderr']:.4f}" if fit["formal_a_stderr"] is not None else "neurčená"
            lines.append(f"| {key} | {d['m']} | {d['n']} | {d['delta_f']:.6f} | {fit['a']:.4f} | "
                         f"{fit['median']:.4f} ({fit['p16']:.4f} až {fit['p84']:.4f}) | "
                         f"{fit['sigma_boot']:.4f} | {formal} | {c} | {d['adjacent_noise']:.3e} | "
                         f"{slope(d['all_bin_line'])} | {slope(d['above_3x_line'])} |")
        lines.append("")
        for key, contrast in group["contrasts"].items():
            certainty = ("orientačné porovnanie" if contrast["interpretable"] else "slabo určený sklon")
            lines.append(f"- {key.upper()}, rozdiel mediánov ÷ kombinované σ: {contrast['separation_sigma']:.3f} "
                         f"({certainty}).")
        lines.append("")
        for key, d in group["datasets"].items():
            audit = d["audit"]
            lines.append(f"- {key}, seed {d['fit']['bootstrap_seed']}, "
                         f"Δ DFT {audit['max_dft_error']:.3e}, Δ SciPy {audit['max_scipy_error']:.3e}, "
                         f"Parseval {audit['max_parseval_relative']:.3e}.")
        lines.append("")
    lines += ["### Použité súvislé úseky", "",
              "| Dáta | Štvrťrok alebo sektor | Začiatok BKJD/BTJD | Koniec BKJD/BTJD |",
              "|---|---|---:|---:|"]
    for key, d in averaged["rectangular"]["datasets"].items():
        for row in d["intervals"]:
            clock = "bkjd" if key == "kepler" else "btjd"
            origin = f"Q{row['quarter']}" if key == "kepler" else f"S{row['sector']}"
            lines.append(f"| {key} | {origin} | {row[f'start_{clock}']:.9f} | {row[f'end_{clock}']:.9f} |")
    return lines


def write_report(destination: Path, manifest: dict) -> None:
    rows = [f"# {PROJECT_TITLE}", "", "## Overenie meraní TESS a porovnania s Keplerom", "",
            f"Všetky kontroly sa zopakovali {manifest['passes']}× so zhodnými výsledkami.", "",
            "| Produkt | Pôvod | Identita | Obsah FITS | Opakovateľnosť | Fourier |",
            "|---|---|---|---|---|---|"]
    for row in manifest["records"]:
        method = row["method"]
        stats = row["tess_diagnostics"]
        cadence = row["tess_full"]["cadence_days"] * 86400
        dft = max(check["max_dft_error"] for check in row["fourier_checks"])
        scipy = max(check["max_scipy_error"] for check in row["fourier_checks"])
        rows.append(f"| S{row['sector']} {method} | ✅ MAST, SHA-256 {row['tess_sha256'][:8]} "
                    f"| ✅ TIC {manifest['tic']}, {row['separation_arcsec']:.4f}″ "
                    f"| ✅ DR{row['data_release']}, {cadence:.3f} s, {stats['total_rows']} → {row['tess_kept']} "
                    f"| ✅ vedecký obsah FITS a opakované výpočty "
                    f"| ✅ NumPy · Δ DFT {dft:.2e} · Δ SciPy {scipy:.2e} |")
    rows.extend(["", "V sektore 91 sa dva súbory TESScut líšia kartami CHECKSUM a časovými"
                 " komentármi kariet DATASUM. Hodnoty DATASUM, kalibrované pixely, časy,"
                 " príznaky a ostatné hlavičky sa zhodujú.",
                 " S46 má zhodný kontrolný súčet aj s oficiálnym zrkadlom MAST. Súčet blokov FITS"
                 " bol pre všetky rozšírenia prepočítaný priamo z bajtov.", ""])
    for row in manifest["records"]:
        stats = row["tess_diagnostics"]
        rows.extend([f"## S{row['sector']} · {row['method']}", "",
                     f"- Neplatné riadky {stats['nonfinite_rows']}, príznaky kvality {stats['flagged_rows']},"
                     f" okraje blokov {stats['edge_rows']}, zvýšené pozadie {stats['rejected_background']}.",
                     f"- Najdlhší úsek TESS má {row['tess_full']['n']} vzoriek a efektívnu dĺžku"
                     f" {row['tess_full']['duration_days']:.4f} d.",
                     f"- Rozdiel efektívnych dĺžok v páre s Keplerom je {row['match_seconds']:.2f} s.", ""])
        if "aperture_correlation" in stats:
            rows.extend([f"Kontrola apertúry má koreláciu {stats['aperture_correlation']:.4f}."
                         f" Kontrola alternatívnej oblasti pozadia má koreláciu"
                         f" {stats['alternative_background_correlation']:.4f}.", ""])
        for key, title in (("full", "Najdlhšie úseky"), ("matched", "Rovnaká dĺžka")):
            fit = row["log_fits"][key]
            kepler, tess = fit["kepler"], fit["tess"]
            noise = fit["tess_noise"]
            rows.append(
                f"- {title}, pásmo {fit['minimum_frequency']:.4f} až {fit['maximum_frequency']:.4f} d⁻¹. "
                f"Zw 229-15 má A = {kepler['slope']:.4f} ± {kepler['slope_stderr']:.4f}, "
                f"B = {kepler['intercept']:.4f} z {kepler['points']} bodov. "
                f"3C 273 má A = {tess['slope']:.4f} ± {tess['slope_stderr']:.4f}, "
                f"B = {tess['intercept']:.4f} z {tess['points']} bodov. "
                f"Odhad šumu TESS je {noise['adjacent_psd']:.3e} d. Nad 3× odhadom je "
                f"{noise['points_above_3x']}/{tess['points']} bodov TESS použitých vo fite."
            )
        rows.append("")
    rows.extend(["Priamky majú tvar log₁₀ P = A log₁₀ f + B. Dolná hranica pásma má toleranciu 0,1 %, "
                 "aby sa pri takmer rovnako dlhých úsekoch zachovali blízke prvé koše FFT. Horná hranica je pevná. "
                 "Obe metódy najmenších štvorcov sa zhodujú "
                 "s toleranciou 10⁻¹² pri každom koeficiente. ± je formálna štandardná chyba sklonu z regresie "
                 "(SciPy linregress).", "",
                 "Orientačný odhad bieleho šumu TESS je Δt krát výberový rozptyl rozdielov susedných "
                 "meraní relatívneho toku. Pri nezávislých chybách to zodpovedá 2σ²Δt. Do rozdielov môžu vstúpiť "
                 "aj rýchle zmeny jasnosti a prístrojové efekty.", ""])
    if "averaged" in manifest:
        rows.extend(averaged_report_lines(manifest["averaged"]))
    destination.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    prepare()
