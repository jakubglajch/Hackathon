import json
from pathlib import Path

import numpy as np
import pytest
import yaml
from scipy import fft

from src.agn.clean import prepare_curve
from src.agn.fourier import analyze, lowpass

ROOT = Path(__file__).parents[1]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
PRODUCTS = json.loads((ROOT / "data/provenance.json").read_text(encoding="utf-8"))["products"]


@pytest.mark.parametrize("item", PRODUCTS, ids=[f"Q{entry['quarter']}" for entry in PRODUCTS])
def test_every_filter_position_against_independent_fft(item):
    path = ROOT / "data/fits" / item["product"]
    curve = prepare_curve(path, item["cadence_minutes"], CONFIG["kepler"])
    time = curve.time[curve.segment]
    values = curve.relative[curve.segment]
    result = analyze(values, float(np.median(np.diff(time))), False)
    coefficients = fft.rfft(values)
    tolerance = CONFIG["fourier"]["inverse_atol"]

    for bin_index, cutoff in enumerate(result.frequencies):
        filtered = lowpass(result, float(cutoff))
        expected = coefficients.copy()
        expected[bin_index + 1:] = 0
        np.testing.assert_allclose(filtered, fft.irfft(expected, n=len(values)), rtol=0, atol=tolerance)
    np.testing.assert_allclose(lowpass(result, 0), values.mean(), rtol=0, atol=tolerance)
    np.testing.assert_allclose(lowpass(result, result.nyquist), values, rtol=0, atol=tolerance)
    with pytest.raises(ValueError, match="Nyquist"):
        lowpass(result, result.nyquist + 1)
