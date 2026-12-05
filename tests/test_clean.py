import json
from itertools import groupby
from pathlib import Path

import numpy as np
import pytest
import yaml
from astropy.io import fits

from src.agn.clean import prepare_curve

ROOT = Path(__file__).parents[1]
SETTINGS = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["kepler"]
PRODUCTS = json.loads((ROOT / "data/provenance.json").read_text(encoding="utf-8"))["products"]


@pytest.mark.parametrize("product", PRODUCTS, ids=[f"Q{item['quarter']}" for item in PRODUCTS])
def test_preparation_preserves_real_samples_and_selects_first_maximal_run(product):
    file = ROOT / "data/fits" / product["product"]
    result = prepare_curve(file, product["cadence_minutes"], SETTINGS)
    with fits.open(file) as hdus:
        rows = hdus["LIGHTCURVE"].data
        original = [
            (float(row["TIME"]), int(row["CADENCENO"]), float(row["SAP_FLUX"]))
            for row in rows
            if np.isfinite(row["TIME"]) and np.isfinite(row["SAP_FLUX"])
            and row["SAP_QUALITY"] == SETTINGS["quality_good"]
        ]

    assert len(result.time) == product["eligible"] == len(original)
    np.testing.assert_array_equal(result.time, [point[0] for point in original])
    np.testing.assert_array_equal(result.cadence, [point[1] for point in original])
    np.testing.assert_array_equal(result.flux, [point[2] for point in original])
    assert abs(float(result.relative.mean())) < np.finfo(float).eps
    expected = result.flux / result.flux.mean() - 1
    np.testing.assert_array_equal(result.relative, expected - expected.mean())

    group_ids = [0]
    for previous, current in zip(original, original[1:]):
        step_minutes = (current[0] - previous[0]) * 1440
        adjacent = current[1] == previous[1] + 1 and abs(
            step_minutes / product["cadence_minutes"] - 1
        ) <= SETTINGS["cadence_relative_tolerance"]
        group_ids.append(group_ids[-1] + (not adjacent))
    groups = [list(group) for _, group in groupby(range(len(original)), group_ids.__getitem__)]
    longest = max(groups, key=len)
    assert list(range(result.segment.start, result.segment.stop)) == longest
