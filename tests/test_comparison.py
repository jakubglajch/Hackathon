import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from prepare_comparison import comparison_workspaces, load_columns, verified_pairs
from src.agn.workspace import PRIMARY

ROOT = Path(__file__).parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_comparison_uses_only_common_quarters_and_keeps_source_identity():
    config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    peer_config, peer = comparison_workspaces(config, PRIMARY)
    left = load_columns(config, PRIMARY)
    right = load_columns(peer_config, peer)
    manifest = read(PRIMARY.data / "comparison/comparison.json")
    pairs = verified_pairs(left, right)
    assert set(pairs) == set(left.curves) & set(right.curves)
    assert {record["quarter"] for record in manifest["records"]} == set(pairs)
    assert len(manifest["records"]) == 2 * len(pairs)
    for record in manifest["records"]:
        primary, secondary = pairs[record["quarter"]]
        for stored, actual in zip(record["columns"], (primary, secondary), strict=True):
            result = actual.spectra[record["hann"]]
            assert stored["sha256"] == actual.product["sha256"]
            assert stored["n"] == len(result.input_signal)
            assert stored["resolution"] == result.resolution
            assert np.sum(result.power / result.resolution) * result.resolution == pytest.approx(
                np.mean(result.transformed_signal ** 2)
            )
