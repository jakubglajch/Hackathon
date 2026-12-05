"""Figures of observed flux and comparable one-sided power density."""

from pathlib import Path

from matplotlib import pyplot as plt

from .plots import MUTED, ORANGE, TEAL, chart_axis, finish, reciprocal
from .workspace import PROJECT_TITLE

VIOLET = "#bdadff"
SERIES = ("Zw 229-15 · Kepler", "3C 273 · TESS")


def spectra_plot(path: Path, pairs: list, footer: str, sector: int, matched: bool) -> None:
    with plt.style.context("dark_background"):
        fig, ax = plt.subplots(figsize=(12.5, 5), layout="constrained")
        chart_axis(ax)
        for label, spectrum, color in zip(SERIES, pairs,
                                          (TEAL, VIOLET), strict=True):
            freq = spectrum.frequencies[1:]
            density = spectrum.power[1:] / spectrum.resolution
            keep = density > 0
            duration = 1 / spectrum.resolution
            ax.loglog(freq[keep], density[keep], marker="o", markersize=2.7,
                      linewidth=1.1, color=color,
                      label=f"{label}  ·  T {duration:.3f} d  ·  Δf {spectrum.resolution:.3f} d⁻¹")
        left, right = ax.get_xlim()
        kepler_nyquist = pairs[0].nyquist
        if left < kepler_nyquist < right:
            ax.axvspan(kepler_nyquist, right, color=VIOLET, alpha=0.11, linewidth=0)
            ax.axvline(kepler_nyquist, color=MUTED, linewidth=0.8, linestyle="--")
            ax.text(0.98, 0.96, "Za hranicou Keplera", transform=ax.transAxes,
                    ha="right", va="top", fontsize=9, color=MUTED)
        ax.set_xlim(left, right)
        upper = ax.secondary_xaxis("top", functions=(reciprocal, reciprocal))
        periods = [p for p in (0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10) if 1 / right < p < 1 / left]
        upper.set_xticks(periods, labels=[f"{p:g}" for p in periods])
        upper.minorticks_off()
        upper.set_xlabel("Časová škála 1/f [d]")
        ax.set_xlabel("Frekvencia [d⁻¹]")
        ax.set_ylabel("Výkonová hustota [1² / d⁻¹]")
        ax.legend(loc="lower left", fontsize=9, framealpha=0.9)
        mode = "Rovnaká efektívna dĺžka" if matched else "Najdlhšie súvislé úseky"
        ax.set_title(f"TESS S{sector}  ·  {mode}", loc="left", fontsize=11, color=MUTED, pad=32)
        finish(fig, path, PROJECT_TITLE, footer)


def log_fit_plot(path: Path, fits: tuple, summary: dict, footer: str, sector: int, matched: bool) -> None:
    with plt.style.context("dark_background"):
        fig, ax = plt.subplots(figsize=(12.5, 5), layout="constrained")
        chart_axis(ax)
        for label, fit, key, color, marker in zip(
            SERIES, fits, ("kepler", "tess"), (TEAL, VIOLET), ("o", "^"), strict=True
        ):
            x = fit.log_frequency
            ax.scatter(x, fit.log_power, color=color, marker=marker, s=22, alpha=0.76, linewidths=0)
            endpoints = x[[0, -1]]
            slope = f"{fit.slope:.2f} ± {summary[key]['slope_stderr']:.2f}".replace(".", ",").replace("-", "−")
            intercept = f"{fit.intercept:.2f}".replace(".", ",").replace("-", "−")
            ax.plot(endpoints, fit.slope * endpoints + fit.intercept, color=color, linewidth=2.2,
                    label=f"{label}  ·  A = {slope}  ·  B = {intercept}  ·  n = {x.size}")
        mode = "Rovnaká efektívna dĺžka" if matched else "Najdlhšie súvislé úseky"
        ax.set_title(f"TESS S{sector}  ·  {mode}  ·  Spoločné frekvenčné pásmo",
                     loc="left", fontsize=11, color=MUTED)
        ax.set_xlabel(r"$\log_{10}(f)$  ·  $f$ v d$^{-1}$")
        ax.set_ylabel(r"$\log_{10}(P)$  ·  $P$ v 1² / d$^{-1}$")
        ax.legend(loc="upper right", fontsize=9, framealpha=0.92,
                  title=r"$\log_{10} P = A\,\log_{10} f + B$", title_fontsize=12)
        finish(fig, path, PROJECT_TITLE, footer)


def light_plot(path: Path, traces: list, footer: str) -> None:
    with plt.style.context("dark_background"):
        fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.7), layout="constrained")
        for ax, trace, color in zip(axes, traces, (TEAL, VIOLET), strict=True):
            label, times, values, start, end, reference = trace
            chart_axis(ax)
            ax.scatter(times, 100 * values, s=6, color=color, alpha=0.78, linewidths=0)
            ax.axvspan(start, end, color=ORANGE, alpha=0.28, linewidth=0)
            ax.set_title(label, loc="left")
            ax.set_xlabel(f"Čas [BJD_TDB − {reference}]")
            ax.set_ylabel("Relatívna jasnosť [%]")
        finish(fig, path, PROJECT_TITLE, footer)
