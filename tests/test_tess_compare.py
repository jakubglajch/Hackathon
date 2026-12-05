from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from src.agn.tess import read_sector, match_duration

ROOT = Path(__file__).parents[1]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["tess_3c273"]


@pytest.mark.parametrize("sector", [46, 91])
def test_real_sectors_use_only_unflagged_contiguous_measurements(sector):
    curve = read_sector(ROOT / "data/tess-3c273", CONFIG, sector)
    use = curve.selected
    assert np.all(curve.quality[curve.kept] == 0)
    assert np.all(np.diff(use) == 1)
    assert np.max(np.abs(np.diff(curve.time[use]) / curve.step_days - 1)) < .01
    assert curve.separation_arcsec < CONFIG["tolerance_arcsec"]
    assert np.isfinite(curve.relative[use]).all()
    if sector == 91:
        assert curve.diagnostics["aperture_correlation"] >= CONFIG["min_aperture_correlation"]
        assert curve.diagnostics["rejected_background"] > 0


def test_matched_effective_duration_is_within_one_tess_sample():
    tess = read_sector(ROOT / "data/tess-3c273", CONFIG, 46)
    segment = ROOT / "data/prepared/segments.json"
    import json
    longest = max(json.loads(segment.read_text()), key=lambda item: item["span_days"])
    kepler_count = longest["segment_count"]
    kepler_step = longest["cadence_minutes"] / (24 * 60)
    k, t = match_duration(kepler_count, kepler_step, len(tess.selected), tess.step_days)
    assert 2 <= k <= kepler_count and 2 <= t <= len(tess.selected)
    assert abs(k * kepler_step - t * tess.step_days) <= tess.step_days / 2


def test_log_fit_recovers_line_from_only_positive_bins_in_bounds():
    from src.agn.fourier import fit_log_power

    spectrum = SimpleNamespace(
        frequencies=np.array([0., .5, 1., 2., 4., 8., 16., 32.]),
        power=np.array([0., 99., 10., 2.5, 0., .15625, .0390625, 99.]),
        resolution=1.,
    )
    fit = fit_log_power(spectrum, 1., 16.)
    np.testing.assert_array_equal(fit.log_frequency, np.log10([1., 2., 8., 16.]))
    assert fit.slope == pytest.approx(-2.)
    assert fit.intercept == pytest.approx(1.)


def test_log_fit_keeps_nearby_first_bin_on_lower_band_edge():
    from src.agn.fourier import fit_log_power

    spectrum = SimpleNamespace(
        frequencies=np.array([0., .5889, .589601, 1.179202, 1.768803, 2.358404]),
        power=np.array([9., 9., 9., 3., 2., 1.]),
        resolution=.589601,
    )
    match = fit_log_power(spectrum, .589621, 1.768803)
    np.testing.assert_array_equal(match.log_frequency, np.log10([.589601, 1.179202, 1.768803]))


def test_comparison_reports_formal_slope_error_and_adjacent_noise():
    from prepare_tess_comparison import compare_log_power

    sample = SimpleNamespace(
        frequencies=np.array([0., 1., 2., 4., 8.]),
        power=np.array([0., 1., .63, .10, .02]),
        input_signal=np.array([0., 1., -1., 2., 2.]),
        resolution=1.,
        nyquist=8.,
        step_days=.01,
    )
    summary, (_, tess) = compare_log_power(sample, sample)
    x, y = tess.log_frequency, tess.log_power
    residuals = y - (tess.slope * x + tess.intercept)
    expected_error = np.sqrt(np.sum(residuals**2) / ((len(x) - 2) * np.sum((x - x.mean())**2)))
    assert summary["tess"]["slope_stderr"] == pytest.approx(expected_error)
    assert summary["tess_noise"]["adjacent_psd"] == pytest.approx(13 / 300)
    assert summary["tess_noise"]["points_above_3x"] == 2
