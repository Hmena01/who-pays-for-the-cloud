"""Load the source tables and index them by PJM load zone.

Each CSV row keeps its source ID and locator, so a value on screen traces back to a page or a worksheet cell.
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TABLES = (
    "zone_map",
    "auction_prices",
    "regional_prices",
    "july_peaks",
    "bill_examples",
    "bill_history",
    "sources",
    "zone_anchors",
)


def read_csv(name, data_dir):
    with (data_dir / f"{name}.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def number(value):
    return None if value == "" else float(value)


def load_data(data_dir=ROOT / "data"):
    tables = {name: read_csv(name, data_dir) for name in TABLES}
    zones = {}
    for row in tables["zone_map"]:
        zone = row["zone_id"]
        if zone in zones:
            raise ValueError(f"Duplicate zone {zone}")
        zones[zone] = {
            "id": zone,
            "name": row["zone_name"],
            "row": int(row["tile_row"]),
            "col": int(row["tile_col"]),
            "before": number(row["july_2024_mw"]),
            "after": number(row["july_2025_mw"]),
            "growth": number(row["change_mw"]),
            "bill": number(row["bill_change_usd_650kwh"]),
            "billStatus": row["bill_coverage"],
            "utility": row["utility_id"],
            "history": [],
            "prices": {},
        }
    for row in tables["auction_prices"]:
        annual = zones[row["zone_id"]]["prices"].setdefault(row["delivery_year"], {})
        kind = {"auction_result": "actual", "simulation_no_cap_or_floor": "scenario"}[
            row["scenario"]
        ]
        if kind in annual:
            raise ValueError(
                f"Duplicate price for {row['zone_id']}, {row['delivery_year']}, {kind}"
            )
        annual[kind] = {
            "value": number(row["price_usd_per_ucap_mw_day"]),
            "area": row["source_price_area"],
            "basis": row["mapping_basis"],
            "source": row["source_id"],
            "where": row["source_locator"],
            "published": row["report_date"],
        }
    for row in tables["july_peaks"]:
        zones[row["zone_id"]]["history"].append(
            {
                "year": int(row["year"]),
                "mw": number(row["peak_mw"]),
                "where": row["source_locator"],
            }
        )
    for zone in zones.values():
        zone["history"].sort(key=lambda item: item["year"])
    for row in tables["zone_anchors"]:  # a named city inside the zone, used to place its mark on the map
        zones[row["zone_id"]].update(city=row["anchor_city"], cityState=row["anchor_state"], lat=float(row["anchor_lat"]), lon=float(row["anchor_lon"]))
    outlines = json.loads((data_dir / "state_outlines.json").read_text(encoding="utf-8")) if (data_dir / "state_outlines.json").exists() else {}
    return {
        "zones": zones,
        "bills": tables["bill_examples"],
        "billHistory": tables["bill_history"],
        "regional": tables["regional_prices"],
        "sources": {r["source_id"]: r for r in tables["sources"]},
        "years": sorted({r["delivery_year"] for r in tables["auction_prices"]}),
        "tables": tables,
        "outlines": outlines.get("states", {}),
        "context": outlines.get("context", {}),
        "locator": outlines.get("locator", {}),
    }
