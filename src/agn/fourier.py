"""DFT, one-sided FFT spectra, inverse transform and numerical checks."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy import fft as scipy_fft


@dataclass(frozen=True)
class Spectrum:
    step_days: float
    input_signal: NDArray[np.float64]
    transformed_signal: NDArray[np.float64]
    coefficients: NDArray[np.complex128]
    frequencies: NDArray[np.float64]
    amplitude: NDArray[np.float64]
    power: NDArray[np.float64]
    reconstruction: NDArray[np.float64] | None

    @property
    def nyquist(self) -> float:
        return 1 / (2 * self.step_days)

    @property
    def resolution(self) -> float:
        return 1 / (len(self.input_signal) * self.step_days)


@dataclass(frozen=True)
class CoefficientMetrics:
    max_dft_error: float
    max_scipy_error: float


@dataclass(frozen=True)
class LogPowerFit:
    log_frequency: NDArray[np.float64]
    log_power: NDArray[np.float64]
    slope: float
    intercept: float


def fit_log_power(spectrum: Spectrum, minimum: float, maximum: float) -> LogPowerFit:
    """Fit log10 power density against log10 frequency in a shared band."""
    frequency = spectrum.frequencies
    density = spectrum.power / spectrum.resolution
    # Matched segments can differ by less than one cadence, shifting the first bins slightly.
    lower_edge = minimum * (1 - 1e-3)
    use = (
        (frequency > 0) & (frequency >= lower_edge) & (frequency <= maximum)
        & (density > 0) & np.isfinite(density)
    )
    x = np.log10(frequency[use])
    y = np.log10(density[use])
    if x.size < 2:
        raise ValueError("Na priamku treba aspoň dva kladné frekvenčné koše v spoločnom pásme.")
    design = np.column_stack((x, np.ones_like(x)))
    slope, intercept = np.linalg.lstsq(design, y, rcond=None)[0]
    return LogPowerFit(x, y, float(slope), float(intercept))


@dataclass(frozen=True)
class Metrics(CoefficientMetrics):
    parseval_relative: float
    max_inverse_error: float


def naive_dft(signal: NDArray[np.float64], block_size: int | None = None) -> NDArray[np.complex128]:
    """Evaluate X[k] = sum(x[n] exp(-2πikn/N)) for real-input nonnegative bins."""
    n = np.arange(len(signal))
    k = np.arange(len(signal) // 2 + 1)
    if block_size is None:
        return np.exp((-2j * np.pi / len(signal)) * np.outer(k, n)) @ signal
    result = np.empty(len(k), dtype=np.complex128)
    for start in range(0, len(k), block_size):
        indexes = slice(start, start + block_size)
        result[indexes] = np.exp((-2j * np.pi / len(signal)) * np.outer(k[indexes], n)) @ signal
    return result


def analyze(signal: NDArray[np.float64], step_days: float, hann: bool,
            *, reconstruct: bool = True) -> Spectrum:
    """Return one-sided amplitude and power per bin, then invert with original N."""
    values = np.asarray(signal, dtype=np.float64)
    if (values.ndim != 1 or len(values) < 2 or not np.isfinite(values).all()
            or not np.isfinite(step_days) or step_days <= 0):
        raise ValueError("FFT vyžaduje konečnú 1D postupnosť a kladný krok vzorkovania.")
    count = len(values)
    window = np.hanning(count) if hann else np.ones(count)
    window_sum = window.sum()
    if window_sum == 0:
        raise ValueError("Hannovo okno potrebuje aspoň tri vzorky.")
    transformed = values * window
    coefficients = np.fft.rfft(transformed)
    weights = np.full(coefficients.shape, 2.0)
    weights[0] = 1
    if count % 2 == 0:
        weights[-1] = 1
    amplitude = weights * np.abs(coefficients) / window_sum
    power = weights * np.abs(coefficients) ** 2 / count ** 2
    return Spectrum(
        step_days, values, transformed, coefficients, np.fft.rfftfreq(count, d=step_days),
        amplitude, power, np.fft.irfft(coefficients, n=count) if reconstruct else None,
    )


def verify_coefficients(result: Spectrum, rules: dict,
                        dft_block_size: int | None = None) -> CoefficientMetrics:
    """Compare complex coefficients from NumPy, direct DFT and SciPy."""
    actual = result.transformed_signal
    coefficients = result.coefficients
    dft = naive_dft(actual, dft_block_size)
    scipy_coefficients = scipy_fft.rfft(actual)
    metrics = CoefficientMetrics(float(np.max(np.abs(coefficients - dft))),
                                 float(np.max(np.abs(coefficients - scipy_coefficients))))
    if metrics.max_dft_error > rules["coefficient_atol"]:
        raise ValueError(f"NumPy a naivná DFT: maximálna odchýlka {metrics.max_dft_error:.3e}.")
    if metrics.max_scipy_error > rules["coefficient_atol"]:
        raise ValueError(f"NumPy a SciPy FFT: maximálna odchýlka {metrics.max_scipy_error:.3e}.")
    return metrics


def validate(result: Spectrum, rules: dict, dft_block_size: int | None = None) -> Metrics:
    """Verify compatibility with the archived legacy audit."""
    coefficients = verify_coefficients(result, rules, dft_block_size)
    actual = result.transformed_signal
    time_power = float(np.mean(actual ** 2))
    frequency_power = float(np.sum(result.power))
    difference = abs(time_power - frequency_power)
    parseval = difference / time_power if time_power else difference
    metrics = Metrics(
        coefficients.max_dft_error,
        coefficients.max_scipy_error,
        parseval,
        float(np.max(np.abs(result.reconstruction - actual))),
    )
    if metrics.parseval_relative >= rules["parseval_rtol"]:
        raise ValueError(f"Parsevalova veta: relatívna chyba {metrics.parseval_relative:.3e}.")
    if metrics.max_inverse_error > rules["inverse_atol"]:
        raise ValueError(f"Inverzná FFT: maximálna odchýlka {metrics.max_inverse_error:.3e}.")
    return metrics


def lowpass(result: Spectrum, cutoff: float) -> NDArray[np.float64]:
    """Keep the one-sided FFT bins with f ≤ cutoff, then invert with original N."""
    last_bin = float(result.frequencies[-1])
    if not np.isfinite(cutoff) or not 0 <= cutoff <= max(result.nyquist, last_bin):
        raise ValueError("Hraničná frekvencia musí ležať medzi nulou a Nyquistovou hranicou.")
    # rfftfreq and the analytical Nyquist value can differ by one rounding step.
    boundary = max(cutoff, last_bin) if cutoff >= result.nyquist else cutoff
    kept = result.coefficients.copy()
    kept[result.frequencies > boundary] = 0
    return np.fft.irfft(kept, n=len(result.input_signal))
