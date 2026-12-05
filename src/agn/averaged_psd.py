"""Bartlett periodograms and fits to real, uninterrupted light-curve pieces."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import linregress

from .fourier import analyze, verify_coefficients


LOG_10 = np.log(10.0)
SLOPE_LIMIT = 12.0


def complete_pieces(runs, size: int) -> list:
    """Partition each valid run independently. Leave the incomplete tail unused."""
    if size < 2:
        raise ValueError("Úsek FFT potrebuje aspoň dve vzorky.")
    return [run[start:start + size] for run in runs
            for start in range(0, len(run) - size + 1, size)]


def piece_spectra(signal: np.ndarray, step: float, hann: bool, rules: dict) -> tuple:
    """Return one PSD row per piece and check DFT, SciPy and Parseval in every row."""
    if signal.ndim != 2 or not signal.shape[0]:
        raise ValueError("Spriemerovanie potrebuje aspoň jeden úplný úsek.")
    audit = {"max_dft_error": 0.0, "max_scipy_error": 0.0, "max_parseval_relative": 0.0}
    densities = []
    for row in signal:
        spectrum = analyze(row - row.mean(), step, hann, reconstruct=False)
        metrics = verify_coefficients(spectrum, rules, dft_block_size=64)
        time_power = float(np.mean(spectrum.transformed_signal ** 2))
        difference = abs(float(np.sum(spectrum.power)) - time_power)
        parseval = difference / time_power if time_power else difference
        if parseval >= rules["parseval_rtol"]:
            raise ValueError(f"Parsevalova chyba úseku {len(densities) + 1}: {parseval:.3e}.")
        for key, value in (("max_dft_error", metrics.max_dft_error),
                           ("max_scipy_error", metrics.max_scipy_error),
                           ("max_parseval_relative", parseval)):
            audit[key] = max(audit[key], value)
        densities.append(spectrum.power / spectrum.resolution)
    return spectrum.frequencies, np.stack(densities), audit


def _log_model(log_f: np.ndarray, parameters: np.ndarray) -> tuple:
    log_n, a, log_c = parameters
    log_signal = LOG_10 * (log_n + a * log_f)
    total = np.logaddexp(log_signal, LOG_10 * log_c)
    fraction = np.exp(log_signal - total)
    return total / LOG_10, fraction


@dataclass(frozen=True)
class NoiseFit:
    log_n: float
    a: float
    log_c: float
    formal_a_stderr: float | None
    c_identified: bool
    a_identified: bool
    weighted_chi2: float

    def density(self, frequency: np.ndarray) -> np.ndarray:
        return 10 ** _log_model(np.log10(frequency), self.parameters)[0]

    @property
    def parameters(self) -> np.ndarray:
        return np.array([self.log_n, self.a, self.log_c])


def fit_noise_model(frequency: np.ndarray, mean: np.ndarray, pieces: int,
                    start: NoiseFit | None = None) -> NoiseFit:
    """Fit log₁₀(N fᴬ + C) with Gaussian log-power errors as an approximation."""
    if len(frequency) < 4 or pieces < 1 or np.any(frequency <= 0) or np.any(mean <= 0):
        raise ValueError("Model so šumom potrebuje aspoň štyri kladné koše.")
    x, y = np.log10(frequency), np.log10(mean)
    sigma = 0.434 / np.sqrt(pieces)
    lower = [float(y.min()) - 8, -SLOPE_LIMIT, float(y.min()) - 8]
    upper = [float(y.max()) + 8, SLOPE_LIMIT, float(y.max()) + 2]

    def residual(parameters):
        return (_log_model(x, parameters)[0] - y) / sigma

    def jacobian(parameters):
        _, fraction = _log_model(x, parameters)
        return np.column_stack((fraction, x * fraction, 1 - fraction)) / sigma

    line = linregress(x, y)
    guesses = [[line.intercept, line.slope, y.min() - 3]]
    if start is None:
        guesses.append([y[0], -2.0, y.min() - .2])
    else:
        guesses.append(start.parameters)
    fits = [least_squares(residual, np.clip(guess, lower, upper), jac=jacobian,
                         bounds=(lower, upper), max_nfev=160, ftol=1e-8, xtol=1e-8, gtol=1e-8)
            for guess in guesses]
    converged = [fit for fit in fits if fit.success]
    if not converged:
        raise ValueError("Nelineárny fit sa nezbieha.")
    fit = min(converged, key=lambda result: result.cost)
    _, singular, vectors = np.linalg.svd(fit.jac, full_matrices=False)
    if singular[-1] > singular[0] * 1e-10:
        errors = np.sqrt(np.sum((vectors.T / singular) ** 2, axis=1))
        formal = float(errors[1])
        noise_known = errors[2] <= 1 and fit.x[2] > lower[2] + .1
    else:
        # A vanishing noise derivative still permits measuring a power-law slope.
        slope_columns = fit.jac[:, :2]
        formal = (float(np.sqrt(np.linalg.inv(slope_columns.T @ slope_columns)[1, 1]))
                  if np.linalg.matrix_rank(slope_columns) == 2 and fit.x[2] < y.min() - 3 else None)
        noise_known = False
    slope_known = formal is not None and formal < 2 and abs(fit.x[1]) < SLOPE_LIMIT - .05
    return NoiseFit(*map(float, fit.x), formal, bool(noise_known), bool(slope_known), float(2 * fit.cost))


def bootstrap_slopes(frequency: np.ndarray, powers: np.ndarray, samples: int, seed: int,
                     initial: NoiseFit | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Resample entire observed pieces. Flag bootstrap draws with ambiguous slopes."""
    count = powers.shape[0]
    rng = np.random.default_rng(seed)
    nominal = initial if initial is not None else fit_noise_model(frequency, powers.mean(axis=0), count)
    slopes = np.empty(samples)
    identified = np.empty(samples, dtype=bool)
    for i, rows in enumerate(rng.integers(count, size=(samples, count))):
        fit = fit_noise_model(frequency, powers[rows].mean(axis=0), count, start=nominal)
        slopes[i], identified[i] = fit.a, fit.a_identified
    return slopes, identified


def linear_fit(frequency: np.ndarray, density: np.ndarray, minimum_points: int = 3) -> dict:
    points = int(frequency.size)
    if points < minimum_points:
        return {"points": points, "a": None, "formal_a_stderr": None, "intercept": None}
    fit = linregress(np.log10(frequency), np.log10(density))
    return {"points": points, "a": float(fit.slope), "formal_a_stderr": float(fit.stderr),
            "intercept": float(fit.intercept)}
