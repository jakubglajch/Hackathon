import numpy as np
import pytest


def test_complete_pieces_use_only_whole_uninterrupted_runs():
    from src.agn.averaged_psd import complete_pieces

    runs = [np.arange(5), np.arange(8, 14), np.arange(20, 21)]
    pieces = complete_pieces(runs, 3)
    assert [piece.tolist() for piece in pieces] == [[0, 1, 2], [8, 9, 10], [11, 12, 13]]


def test_single_piece_preserves_original_normalization_and_parseval():
    from src.agn.averaged_psd import piece_spectra
    from src.agn.fourier import analyze

    signal = np.array([[.4, .2, -.3, -.1, .2, -.2]])
    step = .02
    expected = analyze(signal[0] - signal[0].mean(), step, False, reconstruct=False)
    frequency, power, audit = piece_spectra(signal, step, False, {
        "coefficient_atol": 1e-8, "parseval_rtol": 1e-10,
    })
    np.testing.assert_array_equal(frequency, expected.frequencies)
    np.testing.assert_array_equal(power.mean(axis=0), expected.power / expected.resolution)
    assert audit["max_parseval_relative"] < 1e-10
    assert np.sum(power.mean(axis=0)) * expected.resolution == pytest.approx(np.var(signal[0]))


def test_model_recovers_known_slope_and_noise():
    from src.agn.averaged_psd import fit_noise_model

    f = np.arange(1., 25.)
    mean = 4e-5 * f ** -2.4 + 8e-8
    fit = fit_noise_model(f, mean, 20)
    assert fit.a == pytest.approx(-2.4, abs=1e-6)
    assert 10 ** fit.log_c == pytest.approx(8e-8, rel=1e-6)
    assert 10 ** fit.log_n == pytest.approx(4e-5, rel=1e-6)
    assert fit.c_identified


def test_bootstrap_is_deterministic_for_same_seed():
    from src.agn.averaged_psd import bootstrap_slopes

    f = np.arange(1., 25.)
    powers = np.stack([scale * 2e-5 * f ** slope + 7e-8
                       for scale, slope in [(.8, -2.), (1.1, -2.3), (1.2, -2.6), (1., -2.4)]])
    first, identified = bootstrap_slopes(f, powers, samples=20, seed=142)
    again, again_identified = bootstrap_slopes(f, powers, samples=20, seed=142)
    np.testing.assert_array_equal(first, again)
    np.testing.assert_array_equal(identified, again_identified)
    assert np.std(first) > 0
