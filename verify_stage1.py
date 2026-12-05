"""Generate the stage-one offline audit from cached MAST products."""

import csv
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path

import yaml

from src.agn.data import check_archive_bytes, inventory
from src.agn.plots import raw_curve
from src.agn.verify import check_identity, check_sha256, inspect, repeat_inspection
from src.agn.workspace import PRIMARY, PROJECT_TITLE, Workspace

ROOT = Path(__file__).resolve().parent


def audit(config: dict | None = None, workspace: Workspace = PRIMARY) -> None:
    config = config if config is not None else yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    data = workspace.data
    provenance_file = data / "provenance.json"
    target, settings, archive = (config[key] for key in ("target", "kepler", "archive"))
    products = inventory(data / "mast-listing.xml", archive["prefix"])
    previous = {}
    if provenance_file.exists():
        previous = {item["product"]: item for item in
                    json.loads(provenance_file.read_text(encoding="utf-8"))["products"]}
    entries = []
    curves = []
    rows = []
    quarters = set()
    for product in products:
        path = data / "fits" / product.filename
        checks = ["⏳"] * 4
        try:
            checks[0] = "❌"
            digest = check_archive_bytes(path, product)
            if product.filename in previous:
                check_sha256(path, previous[product.filename]["sha256"])
            checks[0] = f"✅ SHA-256 `{digest[:8]}`"
            checks[1] = "❌"
            separation = check_identity(path, target["kic"], target["ra_icrs"],
                                        target["dec_icrs"], target["tolerance_arcsec"])
            checks[1] = f"✅ KIC {target['kic']} · {separation:.3f}″"
            checks[2] = "❌"
            info, time, flux = inspect(path, target, settings)
            if info.quarter in quarters:
                raise ValueError(f"{path.name}: duplicitný štvrťrok Q{info.quarter}.")
            quarters.add(info.quarter)
            removed = (info.total - info.eligible) / info.total
            reason = f"{info.nonfinite} neplatný čas alebo tok, {info.flagged} príznak SAP_QUALITY"
            note = f" · nad limitom: {reason}" if removed > settings["loss_warning_fraction"] else ""
            checks[2] = (f"✅ Q{info.quarter} · DR{info.data_release} · {info.cadence_minutes:.3f} min"
                         f" · {info.flux_unit} · BJD {info.first_bjd:.3f} až {info.last_bjd:.3f}"
                         f" · {info.total} → {info.eligible} ({removed:.2%} vyradených{note})")
            checks[3] = "❌"
            repeat_inspection(path, digest, info, target, settings)
            checks[3] = "✅ SHA-256, všetky vzorky a výsledky zhodné"
            downloaded = previous.get(product.filename, {}).get("downloaded_at_utc")
            if downloaded is None:
                downloaded = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
            entries.append({
                "archive": archive["name"], "product": product.filename,
                "url": f"{archive['base_url']}/{product.key}", "bytes": product.size,
                "etag": product.etag, "sha256": digest, "downloaded_at_utc": downloaded,
                **asdict(info),
            })
            curves.append((time, flux, info, digest))
            rows.append([product.filename, *checks, "⏳ etapa 3"])
        except (OSError, ValueError, KeyError) as error:
            rows.append([product.filename, *checks, "⏳ nezahájená"])
            write_report(rows, workspace, f"`{type(error).__name__}: {error}`")
            raise

    audit_dir = data / "audit"
    audit_dir.mkdir(exist_ok=True)
    for time, flux, info, digest in curves:
        raw_curve(audit_dir / f"Q{info.quarter:02d}_SAP.png", time, flux, info,
                  target["name"], digest, settings["bjd_reference"])
    write_report(rows, workspace)
    provenance = {
        "source_registry": archive["registry_url"],
        "inventory_url": f"{archive['base_url']}/?list-type=2&prefix={archive['prefix']}",
        "target": target, "products": entries,
    }
    provenance_file.write_text(json.dumps(provenance, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")
    catalogue = config.get("project_catalog") if workspace == PRIMARY else None
    fields = tuple(catalogue[0]) if catalogue else ("name", "kic", "ra_icrs", "dec_icrs", "catalog_url", "coordinates_url")
    with (data / "targets.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(catalogue or [target])
    print(f"Kontroly 1–4 úspešné pre {len(entries)} súborov. Grafy: {audit_dir}")


def write_report(rows: list[list[str]], workspace: Workspace, error: str | None = None) -> None:
    provenance = (workspace.data / "provenance.json").relative_to(workspace.report.parent).as_posix()
    lines = [f"# {PROJECT_TITLE}", "", "## Overenie meraní Keplera", ""] if workspace == PRIMARY else [
        "# Overenie meraní Keplera", "",
    ]
    lines.extend([
        "Etapa 1 overuje pôvod, identitu, obsah a opakovateľnosť. Surové obrázky v `data/audit/`"
        " sú určené na kontrolu meraní. Nezávislé overenie Fourierovho výpočtu patrí do etapy 3.", "",
        "| Súbor | 1 Pôvod | 2 Identita | 3 Obsah | 4 Opakovateľnosť | 5 Fourier |",
        "|---|---|---|---|---|---|",
    ])
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    lines.extend([
        "", "Počty v kontrole 3 vyjadrujú vstupné riadky a riadky s konečným časom aj tokom"
        " a nulovým príznakom SAP_QUALITY. Ide o audit podmienok pred výberom súvislého úseku."
        f" Podrobné počty podľa dôvodu sú v `{provenance}`.",
        "", "Každý lokálny súbor bol porovnaný s veľkosťou a ETag v inventári MAST."
        " Kontrola 4 znovu načítala FITS, zopakovala výpočty a porovnala SHA-256 súboru aj vzoriek.",
    ])
    if error:
        lines.extend(["", f"**Audit zastavený:** {error}"])
    workspace.report.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    audit()
