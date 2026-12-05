"""Render verified Kepler photometry, its Fourier results, and displayed equations."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from matplotlib import pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np

from .clean import PreparedCurve
from .fourier import Spectrum
from .verify import Inspection

NIGHT = "#0b111c"
PANEL = "#112032"
INK = "#edf5ff"
MUTED = "#9fb6cf"
TEAL = "#6edee4"
ORANGE = "#ffb36b"
GRID = "#63809e"


def chart_axis(axis) -> None:
    axis.set_facecolor(PANEL)
    axis.grid(axis="y", color=GRID, alpha=0.25, linewidth=0.7)
    for position in ("top", "right"):
        axis.spines[position].set_visible(False)
    for position in ("left", "bottom"):
        axis.spines[position].set_color(GRID)
    axis.tick_params(colors=MUTED, labelsize=10, length=3)
    axis.xaxis.label.set_color(INK)
    axis.yaxis.label.set_color(INK)
    axis.title.set_color(INK)


def finish(fig, path: Path, title: str, source: str) -> None:
    fig.patch.set_facecolor(NIGHT)
    fig.suptitle(title, x=0.065, ha="left", fontsize=18, fontweight="bold", color=INK)
    fig.supxlabel(source, x=0.065, ha="left", fontsize=10, color=MUTED)
    fig.savefig(path, facecolor=fig.get_facecolor(), dpi=155)
    plt.close(fig)


def raw_curve(path: Path, time: np.ndarray, flux: np.ndarray, info: Inspection,
              target: str, digest: str, bjd_reference: int) -> None:
    with plt.style.context("dark_background"):
        fig, ax = plt.subplots(figsize=(12, 4.6), layout="constrained")
        chart_axis(ax)
        ax.scatter(time, flux, s=6, color=TEAL, linewidths=0, alpha=0.82)
        ax.set(xlabel=f"Čas [BJD_TDB − {bjd_reference}]", ylabel="Tok SAP [e⁻/s]")
        ax.yaxis.set_major_locator(MaxNLocator(6))
        finish(fig, path, f"{target}  /  Kepler Q{info.quarter}  /  Surový tok SAP",
               f"MAST · Kepler · {target} ({info.object_header}) · Q{info.quarter} · SHA-256 {digest[:8]}")


def prepared_curve_plot(path: Path, curve: PreparedCurve, source: dict, target: str,
                        bjd_reference: int, span_days: float) -> None:
    selected = curve.time[curve.segment]
    with plt.style.context("dark_background"):
        fig = plt.figure(figsize=(12, 5.7), layout="constrained")
        grid = fig.add_gridspec(2, 2, width_ratios=(1.8, 1))
        raw = fig.add_subplot(grid[0, 0])
        cleaned = fig.add_subplot(grid[1, 0], sharex=raw)
        zoom = fig.add_subplot(grid[:, 1])
        for ax in (raw, cleaned, zoom):
            chart_axis(ax)
            ax.yaxis.set_major_locator(MaxNLocator(5))
        for ax in (raw, cleaned):
            ax.axvspan(selected[0], selected[-1], color=ORANGE, alpha=0.26, linewidth=0)
        raw.tick_params(labelbottom=False)
        raw.scatter(curve.raw_time, curve.raw_flux, s=6, color=MUTED, linewidths=0, alpha=0.70)
        raw.set(ylabel="Tok SAP [e⁻/s]", title="Surové merania")
        cleaned.scatter(curve.time, curve.relative * 100, s=6, color=TEAL, linewidths=0, alpha=0.8)
        cleaned.scatter(selected, curve.relative[curve.segment] * 100, s=11, color=ORANGE, linewidths=0)
        cleaned.set(title="Pripravené merania", xlabel=f"Čas [BJD_TDB − {bjd_reference}]",
                    ylabel="Relatívna jasnosť [%]")
        zoom.scatter(selected - selected[0], curve.relative[curve.segment] * 100, s=20,
                     color=ORANGE, linewidths=0)
        span = f"{span_days:.2f}".replace(".", ",")
        zoom.set(title=f"Výrez pre FFT · {len(selected)} bodov · {span} d",
                 xlabel="Čas od začiatku úseku [d]", ylabel="Relatívna jasnosť [%]")
        finish(fig, path, f"{target}  /  Kepler Q{source['quarter']}  /  Výber súvislého úseku",
               f"MAST · Kepler · {target} ({source['object_header']})"
               f" · Q{source['quarter']} · SHA-256 {source['sha256'][:8]}")


def reciprocal(values):
    values = np.asarray(values, dtype=float)
    return np.divide(1, values, out=np.full(values.shape, np.inf), where=values != 0)


def fourier_plot(path: Path, time: np.ndarray, spectrum: Spectrum, hann: bool,
                 title: str, footer: str) -> None:
    """Display positive frequency bins, with DC reported separately."""
    with plt.style.context("dark_background"):
        fig, (amplitude, power) = plt.subplots(1, 2, figsize=(12, 4.65), layout="constrained")
        for ax in (amplitude, power):
            chart_axis(ax)

        frequency = spectrum.frequencies[1:]
        values = spectrum.amplitude[1:] * 100
        amplitude.vlines(frequency, 0, values, color=TEAL, alpha=0.65, linewidth=1.5)
        amplitude.scatter(frequency, values, s=20, color=TEAL, zorder=3)
        peak = int(np.argmax(values))
        amplitude.scatter(frequency[peak], values[peak], s=40, color=ORANGE, zorder=4)
        amplitude.annotate(f"{frequency[peak]:.2f} d⁻¹".replace(".", ","),
                           (frequency[peak], values[peak]), xytext=(
                               -7 if peak >= len(values) / 2 else 7, 3),
                           ha="right" if peak >= len(values) / 2 else "left",
                           textcoords="offset points", color=ORANGE, fontsize=9)
        amplitude.margins(y=0.18)
        first = float(frequency[0]) * 0.6
        last = float(frequency[-1]) * 1.08
        amplitude.set_xlim(first, last)
        amplitude.set(xlabel="Frekvencia [d⁻¹]", ylabel="Amplitúda [%]")
        period = amplitude.secondary_xaxis("top", functions=(reciprocal, reciprocal))
        period_candidates = (1, 0.5, 0.2, 0.1, 0.05)
        ticks = []
        previous = -np.inf
        for value in period_candidates:
            position = 1 / value
            if first < position < last and position - previous >= 0.085 * (last - first):
                ticks.append(value)
                previous = position
        period.set_xticks(ticks, [f"{value:g}" for value in ticks])
        period.set_xlabel("Časová škála 1/f [d]", color=MUTED, fontsize=9)
        period.tick_params(colors=MUTED, labelsize=8, length=2)

        positive_power = spectrum.power[1:] > 0
        power.loglog(frequency[positive_power], spectrum.power[1:][positive_power],
                     color=TEAL, marker="o", markersize=4, linewidth=1.1)
        power.set(xlabel="Frekvencia [d⁻¹]",
                  ylabel="Výkon na bin [1²]")
        power.text(0.98, 0.96, "Výkon · log–log", transform=power.transAxes,
                   color=MUTED, ha="right", va="top")
        window = "Hannovo okno" if hann else "bez okna"
        dc = f"{spectrum.amplitude[0] * 100:.3f}".replace(".", ",")
        finish(fig, path, f"{title}  /  {window}", f"{footer}  ·  amplitúda pri 0 d⁻¹: {dc} %")


def filter_preview(path: Path, record: dict, target: str, kic: int) -> None:
    cutoff = record["default_bin"]
    frequency = record["frequencies"][cutoff]
    time = np.asarray(record["time_days"])
    source = np.asarray(record["original"]) * 100
    filtered = np.asarray(record["filtered"][cutoff]) * 100
    with plt.style.context("dark_background"):
        fig, (signal, residual) = plt.subplots(2, 1, figsize=(11.5, 6), sharex=True, layout="constrained",
                                              gridspec_kw={"height_ratios": [1.65, 1]})
        for ax in (signal, residual):
            chart_axis(ax)
            ax.yaxis.set_major_locator(MaxNLocator(5))
        signal.plot(time, source, color=MUTED, marker="o", markersize=2.7, linewidth=1,
                    label="Pripravený úsek")
        signal.plot(time, filtered, color=ORANGE, linewidth=2.15, label="Po dolnopriepustnom filtri")
        signal.set(ylabel="Relatívna jasnosť [%]")
        signal.legend(loc="best", facecolor=PANEL, framealpha=0.95, edgecolor=GRID, labelcolor=INK)
        residual.axhline(0, color=MUTED, linewidth=0.85, linestyle="--")
        residual.plot(time, source - filtered, color=TEAL, marker="o", markersize=2.7, linewidth=1.2)
        residual.set(title="Odstránená zložka · pripravený mínus filtrovaný úsek",
                     xlabel="Čas od začiatku úseku [d]", ylabel="Rozdiel [p. b.]")
        boundary = f"{frequency:.3f}".replace(".", ",")
        finish(fig, path, f"{target}  /  Kepler Q{record['quarter']}  /  Hranica {boundary} d⁻¹",
               f"MAST · Kepler · {target} (KIC {kic}) · Q{record['quarter']}"
               f" · SHA-256 {record['fits_sha256'][:8]}")


def render_equations(path: Path, equations: list[str]) -> None:
    fig = plt.figure(figsize=(10, 0.95 * len(equations)), facecolor=NIGHT)
    for index, equation in enumerate(equations):
        fig.text(0.06, 1 - (index + 0.5) / len(equations), f"${equation}$",
                 fontsize=21, va="center", color=INK)
    fig.savefig(path, dpi=145, bbox_inches="tight", pad_inches=0.25, facecolor=fig.get_facecolor())
    plt.close(fig)


def comparison_plot(path: Path, panels: tuple, quarter: int, hann: bool, bjd_reference: int) -> None:
    """Compare two targets on shared axes using their own verified FFT grids."""
    with plt.style.context("dark_background"):
        fig = plt.figure(figsize=(13, 6.7), layout="constrained")
        grid = fig.add_gridspec(2, 2, height_ratios=(1.03, 1))
        left_light = fig.add_subplot(grid[0, 0])
        right_light = fig.add_subplot(grid[0, 1], sharex=left_light, sharey=left_light)
        left_power = fig.add_subplot(grid[1, 0])
        right_power = fig.add_subplot(grid[1, 1], sharex=left_power, sharey=left_power)
        source = []
        for (target, product, curve, spectrum), light, power, color in zip(
            panels, (left_light, right_light), (left_power, right_power), (TEAL, "#b8b2ff"), strict=True,
        ):
            for ax in (light, power):
                chart_axis(ax)
            selected = curve.time[curve.segment]
            light.axvspan(selected[0], selected[-1], color=ORANGE, alpha=0.25, linewidth=0)
            light.scatter(curve.time, curve.relative * 100, s=6, color=color, alpha=0.75, linewidths=0)
            light.scatter(selected, curve.relative[curve.segment] * 100, s=11, color=ORANGE, linewidths=0)
            span = f"{selected[-1] - selected[0]:.2f}".replace(".", ",")
            light.set_title(f"{target['name']}  ·  Úsek FFT: {len(selected)} bodov, {span} d",
                            loc="left", fontsize=12, fontweight="bold")
            light.set_xlabel(f"Čas [BJD_TDB − {bjd_reference}]")
            light.yaxis.set_major_locator(MaxNLocator(5))
            density = spectrum.power / spectrum.resolution
            positive = (spectrum.frequencies > 0) & (density > 0)
            power.loglog(spectrum.frequencies[positive], density[positive], marker="o",
                         markersize=4, color=color, linewidth=1.1)
            resolution = f"{spectrum.resolution:.3f}".replace(".", ",")
            power.set_title(f"Výkonová hustota  ·  Δf {resolution} d⁻¹", loc="left", fontsize=12)
            power.set_xlabel("Frekvencia [d⁻¹]")
            identifier = target.get("alias", target["name"])
            source.append(f"{identifier} · KIC {target['kic']} · SHA-256 {product['sha256'][:8]}")
        right_light.tick_params(labelleft=False)
        right_power.tick_params(labelleft=False)
        left_light.set_ylabel("Relatívna jasnosť [%]")
        left_power.set_ylabel("Výkonová hustota [1² / d⁻¹]")
        window = "Hannovo okno" if hann else "bez okna"
        footer = "MAST · Kepler Q" + str(quarter) + "  |  " + "  |  ".join(source)
        finish(fig, path, f"Porovnanie AGN  /  Kepler Q{quarter}  /  {window}", footer)
