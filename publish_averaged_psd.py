"""Publish a completed 10-pass Bartlett audit alongside the original comparison."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from prepare_averaged_psd import BOOTSTRAP_REPLICATES, BOOTSTRAP_SEED
from prepare_tess_comparison import write_report
from src.agn.data import checksum
from src.agn.quasar_plots import averaged_psd_plot
from src.agn.tess import read_json
from src.agn.workspace import PRIMARY


def publish(audit: Path) -> None:
    averaged = read_json(audit)
    if (averaged["passes"] != 10 or averaged["bootstrap_seed"] != BOOTSTRAP_SEED
            or averaged["bootstrap_replicates"] != BOOTSTRAP_REPLICATES or "hann" not in averaged):
        raise ValueError("Na zverejnenie treba úplný audit oboch okien s 1 000 bootstrapmi.")
    numeric = {key: value for key, value in averaged.items() if key not in ("passes", "numeric_sha256")}
    contents = json.dumps(numeric, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    if sha256(contents).hexdigest() != averaged["numeric_sha256"]:
        raise ValueError("Výsledky sa nezhodujú s SHA-256 numerického auditu.")
    data = PRIMARY.data / "tess-3c273"
    original = read_json(data / "comparison.json")
    for mode in ("rectangular", "hann"):
        plots = {}
        for sector in (46, 91):
            graph = data / f"S{sector}_bartlett_{mode}.png"
            averaged_psd_plot(graph, averaged[mode], sector, mode == "hann")
            plots[f"s{sector}"] = {"graph_name": graph.name, "png_sha256": checksum(graph)}
        averaged[mode]["images"] = plots
    original["averaged"] = averaged
    (data / "comparison.json").write_text(json.dumps(original, ensure_ascii=False, allow_nan=False,
                                                     separators=(",", ":")) + "\n",
                                          encoding="utf-8", newline="\n")
    write_report(data / "VERIFICATION.md", original)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    publish(parser.parse_args().audit)
