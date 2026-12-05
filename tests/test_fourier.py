from pathlib import Path
import json

import numpy as np
import pytest
from scipy import fft
import yaml

from src.agn.clean import prepare_curve
from src.agn.fourier import analyze, validate

ROOT = Path(__file__).parents[1]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
PRODUCTS = json.loads((ROOT / "data/provenance.json").read_text(encoding="utf-8"))["products"]


@pytest.mark.parametrize("product", PRODUCTS, ids=[f"Q{item['quarter']}" for item in PRODUCTS])
@pytest.mark.parametrize("hann", [False, True], ids=["unwindowed", "hann"])
def test_real_spectrum_energy_and_reconstruction(product, hann):
    curve = prepare_curve(ROOT / "data/fits" / product["product"],
                          product["cadence_minutes"], CONFIG["kepler"])
    time = curve.time[curve.segment]
    values = curve.relative[curve.segment]
    count = len(values)
    step = float(np.median(np.diff(time)))
    result = analyze(values, step, hann)
    validate(result, CONFIG["fourier"])

    weights = (1 - np.cos(2 * np.pi * np.arange(count) / (count - 1))) / 2 if hann else np.ones(count)
    expected = values * weights
    coefficients = fft.fft(expected)
    real_bins = fft.rfftfreq(count, step)
    np.testing.assert_allclose(result.transformed_signal, expected, rtol=0, atol=1e-14)
    np.testing.assert_allclose(result.reconstruction, expected, rtol=0, atol=1e-12)
    np.testing.assert_allclose(result.frequencies, real_bins, rtol=0, atol=1e-14)
    assert result.power.sum() == pytest.approx((np.abs(coefficients) ** 2).sum() / count ** 2)
    assert result.amplitude[0] == pytest.approx(abs(coefficients[0]) / weights.sum())
    factor = 1 if count % 2 == 0 else 2
    assert result.amplitude[-1] == pytest.approx(factor * abs(coefficients[len(real_bins) - 1]) / weights.sum())
