import hashlib
from pathlib import Path

import pytest

from src.agn.verify import check_identity, check_sha256

PRODUCT = next(iter(sorted((Path(__file__).parents[1] / "data" / "fits").glob("*_llc.fits"))))


def test_wrong_simbad_position_is_rejected():
    with pytest.raises(ValueError, match="SIMBAD"):
        check_identity(PRODUCT, 6932990, "00 00 00", "+00 00 00", 10)


def test_wrong_kepler_id_is_rejected():
    with pytest.raises(ValueError, match="KIC"):
        check_identity(PRODUCT, 6932991, "19 05 25.9385931648", "+42 27 39.759455520", 10)


def test_changed_cached_file_is_rejected(tmp_path):
    original = PRODUCT.read_bytes()
    copy = tmp_path / PRODUCT.name
    copy.write_bytes(original + b"\x00")
    with pytest.raises(ValueError, match="SHA-256"):
        check_sha256(copy, hashlib.sha256(original).hexdigest())
