"""Read the cached MAST product inventory and verify downloaded bytes."""

from dataclasses import dataclass
from hashlib import file_digest
from pathlib import Path
from xml.etree import ElementTree


@dataclass(frozen=True)
class Product:
    key: str
    size: int
    etag: str

    @property
    def filename(self) -> str:
        return self.key.rsplit("/", 1)[-1]


def inventory(path: Path, prefix: str) -> list[Product]:
    root = ElementTree.parse(path).getroot()
    if root.findtext("{*}Prefix") != prefix or root.findtext("{*}IsTruncated") != "false":
        raise ValueError("Neúplný alebo nesprávny inventár MAST.")
    products = []
    for item in root.findall("{*}Contents"):
        key = item.findtext("{*}Key", "")
        if key.startswith(prefix) and key.endswith("_llc.fits"):
            products.append(Product(key, int(item.findtext("{*}Size", "0")),
                                    item.findtext("{*}ETag", "").strip('"')))
    if not products or len({product.filename for product in products}) != len(products):
        raise ValueError("Inventár MAST je prázdny alebo obsahuje duplicity.")
    return products


def checksum(path: Path, algorithm: str = "sha256") -> str:
    with path.open("rb") as stream:
        return file_digest(stream, algorithm).hexdigest()


def check_archive_bytes(path: Path, product: Product) -> str:
    """Compare single-part S3 object ETag (MD5) and size, then record SHA-256."""
    if path.stat().st_size != product.size or checksum(path, "md5") != product.etag:
        raise ValueError(f"{path.name}: veľkosť alebo ETag sa nezhoduje s MAST.")
    return checksum(path)
