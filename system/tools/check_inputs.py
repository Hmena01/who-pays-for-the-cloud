"""Check the four auctions, July peak histories and matched bill examples."""

import csv
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "data"


def read(name):
    with (folder / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def index(rows, *keys):
    output = {tuple(r[k] for k in keys): r for r in rows}
    require(len(rows) == len(output), "Duplicate key in " + ", ".join(keys))
    return output


zones = read("zone_map")
z = {r["zone_id"]: r for r in zones}
require(len(zones) == len(z) == 21, "Expected 21 unique PJM zones")
require(
    len(index(zones, "tile_row", "tile_col")) == 21,
    "Each tile must have a unique position",
)
prices = read("auction_prices")
pi = index(prices, "zone_id", "delivery_year", "scenario")
expected = {
    "2025/26": ("269.92", {"DOM": "444.26", "BGE": "466.35"}, None, {}),
    "2026/27": ("329.17", {}, "388.57", {}),
    "2027/28": ("333.44", {}, "529.80", {"DOM": "542.83"}),
    "2028/29": ("325.00", {}, "554.72", {"COMED": "776.69"}),
}
require(len(prices) == 147, "Expected 84 actual and 63 modeled zone benchmarks")
for zone in z:
    for year, (actual, ex, sim, sx) in expected.items():
        for scenario, val in [
            ("auction_result", ex.get(zone, actual)),
            ("simulation_no_cap_or_floor", sx.get(zone, sim)),
        ]:
            row = pi.get((zone, year, scenario))
            if val is None:
                require(row is None, "Unexpected 2025/26 simulation")
                continue
            require(
                row is not None
                and Decimal(row["price_usd_per_ucap_mw_day"]) == Decimal(val),
                f"Wrong price for {zone}, {year}, {scenario}",
            )

history = read("july_peaks")
hi = index(history, "zone_id", "year")
require(
    Counter(r["zone_id"] for r in history)
    == {"COMED": 12, "DOM": 12, "AEP": 7, "PSEG": 7},
    "Historical coverage changed",
)
require(
    all(r["source_locator"] and r["zone_id"] in z for r in history),
    "Missing history source or unknown zone",
)
changes = {"DOM": "1029.1535698", "AEP": "886.7", "COMED": "125.713", "PSEG": "-10.02"}
for code, row in z.items():
    if code in changes:
        old = Decimal(hi[code, "2024"]["peak_mw"])
        new = Decimal(hi[code, "2025"]["peak_mw"])
        require(
            old == Decimal(row["july_2024_mw"]) and new == Decimal(row["july_2025_mw"]),
            f"Peak join for {code}",
        )
        require(
            new - old == Decimal(row["change_mw"]) == Decimal(changes[code]),
            f"Incorrect peak change for {code}",
        )
    else:
        require(row["change_mw"] == "", f"Missing change encoded as a value for {code}")

bills = read("bill_examples")
index(bills, "utility_id", "effective_date", "usage_kwh")
expected_bills = {
    "ACE": ("AECO", "0.22"),
    "JCP&L": ("JCPL", "2.23"),
    "PSE&G": ("PSEG", "-3.23"),
    "RECO": ("", "-1.17"),
}
require(len(bills) == 4, "Expected four utility examples")
for r in bills:
    code, amount = expected_bills[r["utility_id"]]
    require(
        r["zone_id"] == code
        and r["usage_kwh"] == "650"
        and r["effective_date"] == "2026-06-01",
        "Bill join, date or usage mismatch",
    )
    require(
        Decimal(r["after_usd"]) - Decimal(r["before_usd"])
        == Decimal(r["change_usd"])
        == Decimal(amount),
        "Bill arithmetic mismatch",
    )
    if code:
        require(
            Decimal(z[code]["bill_change_usd_650kwh"]) == Decimal(amount),
            f"Bill mismatch for {code}",
        )
require(
    {k for k, row in z.items() if row["bill_change_usd_650kwh"]}
    == {"PSEG", "AECO", "JCPL"},
    "Wrong billed zones",
)
require(
    {k for k, row in z.items() if row["bill_change_usd_650kwh"] and row["change_mw"]}
    == {"PSEG"},
    "Joint coverage changed",
)
regional = read("regional_prices")
require(
    [(r["delivery_year"], r["price_usd_per_ucap_mw_day"]) for r in regional]
    == [
        ("2024/25", "28.92"),
        ("2025/26", "269.92"),
        ("2026/27", "329.17"),
        ("2027/28", "333.44"),
        ("2028/29", "325.00"),
    ],
    "Regional price series changed",
)
for r in regional[1:]:
    require(
        any(
            p["delivery_year"] == r["delivery_year"]
            and p["scenario"] == "auction_result"
            and p["source_price_area"] == "RTO"
            and Decimal(p["price_usd_per_ucap_mw_day"])
            == Decimal(r["price_usd_per_ucap_mw_day"])
            for p in prices
        ),
        f"Regional price for {r['delivery_year']} differs from the zone table",
    )
bill_history = read("bill_history")
expected_2025 = {"ACE": "28.02", "JCP&L": "22.67", "PSE&G": "26.87", "RECO": "25.48"}
require(len(bill_history) == 4, "Expected four June 2025 utility examples")
for r in bill_history:
    before, after, change = (Decimal(r[k]) for k in ("before_usd", "after_usd", "change_usd"))
    require(
        r["effective_date"] == "2025-06-01"
        and r["usage_kwh"] == "650"
        and after - before == change == Decimal(expected_2025[r["utility_id"]])
        and round(change / before * 100, 2) == Decimal(r["percent_change"]),
        f"June 2025 bill arithmetic mismatch for {r['utility_id']}",
    )
sources = {r["source_id"] for r in read("sources")}
for tab in [prices, history, bills, regional, bill_history]:
    require(
        all(r["source_id"] in sources and r["source_locator"] for r in tab),
        "Missing row citation",
    )
print(
    "Passed: 21 zones, 84 observed price lookups, 63 simulated price lookups, 38 historical July peaks, four June 2026 and four June 2025 bill examples, five regional prices and one complete demand/bill pair."
)
