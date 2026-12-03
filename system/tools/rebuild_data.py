"""Rebuild the input tables from the cited PJM and NJBPU publications."""

import argparse
import csv
import hashlib
import re
import subprocess
import tempfile
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

from lxml import html
from openpyxl import load_workbook

PROJECT = Path(__file__).resolve().parents[1]
ARCHIVE = "https://www.pjm.com/-/media/DotCom/markets-ops/rpm/rpm-auction-info/"
FORECAST = "https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/"
# A locator names physical PDF pages, counting the cover as page one.
SOURCES = {
    "auction25": (
        "2025/26 Base Residual Auction Report",
        ARCHIVE + "2025-2026/2025-2026-base-residual-auction-report.pdf",
        ".pdf",
        "PDF pp. 7 and 9. Clearing prices in the final column.",
    ),
    "auction26": (
        "2026/27 Base Residual Auction Report",
        ARCHIVE + "2026-2027/2026-2027-bra-report.pdf",
        ".pdf",
        "PDF pp. 6, 9 and 20. Actual and simulated prices.",
    ),
    "auction27": (
        "2027/28 Base Residual Auction Report",
        ARCHIVE + "2027-2028/2027-2028-bra-report.pdf",
        ".pdf",
        "PDF pp. 9, 10, 19 and 20. Actual and simulated prices.",
    ),
    "auction28": (
        "2028/29 Base Residual Auction Report",
        ARCHIVE + "2028-2029/2028-2029-bra-results-report.pdf",
        ".pdf",
        "PDF pp. 6, 10 and 20. Appendix Table 2 gives the ComEd exception.",
    ),
    "peaks": (
        "PJM historical July peak data",
        FORECAST + "2026-accuracy-report.xlsx",
        ".xlsx",
        "Zone worksheets. Metric = Historical July Peak.",
    ),
    "accuracy": (
        "2026 PJM Load Forecast Accuracy Report",
        FORECAST + "2026-load-forecast-accuracy-report.pdf",
        ".pdf",
        "PDF pp. 3 to 6. Zone aliases, data definitions and map.",
    ),
    "zones": (
        "PJM regional map",
        "https://gis.pjm.com/esm/",
        ".html",
        "Zones filter. One row per zone in the selector.",
    ),
    "njbpu": (
        "NJBPU 2026 Basic Generation Service auction results",
        "https://www.nj.gov/bpu/newsroom/2026/approved/20260212.html",
        ".html",
        "Monthly Impact of BGS Auction on Average Residential Accounts.",
    ),
    "rockland": (
        "Rockland Electric notice to customers",
        "https://nj.gov/bpu/pdf/publicnotice/ER25040190%20RECO%202026%20BGS%209.11.25.pdf",
        ".pdf",
        "PDF p. 1. Blended BGS rate includes non-PJM divisions.",
    ),
}
# Display codes, utility names and approximate positions from the reviewed sketch.
# Rows and columns are layout coordinates, not geographic measurements.
ZONES = [
    ("COMED", "COMED", "Commonwealth Edison", 0, 0),
    ("ATSI", "ATSI", "American Transmission Systems", 2, 0),
    ("PENELEC", "PENELEC", "Pennsylvania Electric", 3, 0),
    ("PPL", "PPL", "Pennsylvania Power & Light", 4, 0),
    ("RECO", "RE", "Rockland Electric (East)", 6, 0),
    ("DAY", "DAYTON", "Dayton Power & Light", 0, 1),
    ("AEP", "AEP", "American Electric Power", 1, 1),
    ("DUQ", "DL", "Duquesne Light", 2, 1),
    ("METED", "ME", "Metropolitan Edison", 3, 1),
    ("PECO", "PECO", "PECO Energy", 4, 1),
    ("PSEG", "PSEG", "Public Service Electric & Gas", 5, 1),
    ("JCPL", "JCPL", "Jersey Central Power & Light", 6, 1),
    ("DEOK", "DEOK", "Duke Energy Ohio/Kentucky", 0, 2),
    ("OVEC", "OVEC HQ", "Ohio Valley Electric Corporation", 1, 2),
    ("APS", "APS", "Allegheny Power", 2, 2),
    ("BGE", "BGE", "Baltimore Gas & Electric", 4, 2),
    ("AECO", "AEC", "Atlantic City Electric", 6, 2),
    ("EKPC", "EKPC", "East Kentucky Power Cooperative", 0, 3),
    ("DOM", "DOMINION", "Dominion", 3, 3),
    ("PEPCO", "PEPCO", "Potomac Electric Power", 4, 3),
    ("DPL", "DPL", "Delmarva Power & Light", 5, 3),
]
ALIASES = {"PS": "PSEG", "PL": "PPL", "DQE": "DUQ", "DAYTON": "DAY"}
UTILITIES = {
    "ACE": ("Atlantic City Electric", "AECO"),
    "JCP&L": ("Jersey Central Power & Light", "JCPL"),
    "PSE&G": ("Public Service Electric & Gas", "PSEG"),
    "RECO": ("Rockland Electric", ""),
}
RELEASES = {25: "2024-07-30", 26: "2025-07-22", 27: "2025-12-17", 28: "2026-07-14"}
ACTUAL_PAGES = {25: (9,), 26: (9,), 27: (9, 10), 28: (10,)}


def write_csv(path, headers, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def load_sources(cache):
    cache.mkdir(parents=True, exist_ok=True)
    paths = {}
    for key, (_, url, ext, _) in SOURCES.items():
        path = cache / (key + ext)
        if not path.exists():
            request = Request(
                url, headers={"User-Agent": "PJM information visualization project"}
            )
            with urlopen(request, timeout=40) as response:
                data = response.read()
            if (ext == ".pdf" and not data.startswith(b"%PDF")) or (
                ext == ".xlsx" and not data.startswith(b"PK")
            ):
                raise ValueError(f"Unexpected response for {key}")
            path.write_bytes(data)
        paths[key] = path
    return paths


def read_price_rows(pages, selected):
    values = {}
    for page in selected:
        for line in pages[page - 1].splitlines():
            row = re.match(r"^\s*([A-Z][A-Z0-9-]+)\s+[\d,.]+\s+[\d,.]+\s+\$", line)
            prices = re.findall(r"\$([\d,]+\.\d\d)", line)
            if row and len(prices) >= 3:
                values[row.group(1)] = Decimal(prices[-1].replace(",", ""))
    if "RTO" not in values:
        raise ValueError(f"Missing RTO clearing price on PDF pages {selected}")
    return values


def auction_rows(paths):
    output = []
    for year, release in RELEASES.items():
        source = f"auction{year}"
        pages = (
            subprocess.check_output(["pdftotext", "-layout", str(paths[source]), "-"])
            .decode()
            .split("\f")
        )
        if f"20{year}/20{year+1}" not in pages[0] or "Auction Report" not in pages[0]:
            raise ValueError(
                f"The file for {year} is not the expected auction results report"
            )
        actual_pages = ACTUAL_PAGES[year]
        page_label = "PDF p. " if len(actual_pages) == 1 else "PDF pp. "
        scenarios = [
            (
                "auction_result",
                read_price_rows(pages, actual_pages),
                page_label + ", ".join(map(str, actual_pages)),
            )
        ]
        if year in (26, 27):
            scenarios.append(
                (
                    "simulation_no_cap_or_floor",
                    read_price_rows(pages, (20,)),
                    "PDF p. 20, final column",
                )
            )
        if year == 28:
            match = re.search(
                r"^\s*2028/29\s+\$([\d.]+)\s+-\s+\$([\d.]+)\s*$", pages[19], re.M
            )
            if not match:
                raise ValueError(
                    "Missing 2028/29 simulated RTO and ComEd prices in Appendix Table 2"
                )
            scenarios.append(
                (
                    "simulation_no_cap_or_floor",
                    dict(zip(("RTO", "COMED"), map(Decimal, match.groups()))),
                    "PDF p. 20, Appendix Table 2",
                )
            )
        for scenario, area_prices, where in scenarios:
            base = area_prices["RTO"]
            # Every priced child LDA inside these zones has the same price as its parent
            # in these four published auctions. A future exception requires a new mapping.
            for child, parent in [
                ("DPL-SOUTH", "DPL"),
                ("PS-NORTH", "PSEG"),
                ("ATSI-CLEVELAND", "ATSI"),
            ]:
                if child in area_prices and area_prices[child] != area_prices.get(
                    parent, base
                ):
                    raise ValueError(
                        f"{child} has a distinct clearing price in {year} ({scenario})"
                    )
            for zone, _, _, _, _ in ZONES:
                area = zone if zone in area_prices else "RTO"
                price = area_prices[area]
                basis = (
                    "named price area"
                    if area != "RTO"
                    else "published regional benchmark"
                )
                output.append(
                    [
                        zone,
                        f"20{year}/{year+1}",
                        f"20{year}-06-01",
                        f"20{year+1}-06-01",
                        release,
                        scenario,
                        f"{price:.2f}",
                        area,
                        basis,
                        source,
                        where,
                    ]
                )
    return output


def peak_rows(paths):
    book = load_workbook(paths["peaks"], read_only=True, data_only=True)
    rows = []
    peaks = {}
    for sheet in book:
        if sheet.title == "RTO" or " - " in sheet.title:
            continue
        zone = ALIASES.get(sheet.title, sheet.title)
        for rn, (source_zone, year, metric, value) in enumerate(sheet.values, 1):
            if metric != "Historical July Peak" or value is None:
                continue
            if zone not in {r[0] for r in ZONES}:
                raise ValueError(f"Unknown zone {sheet.title}")
            key = (zone, int(year))
            if key in peaks:
                raise ValueError(f"Duplicate July observation {key}")
            peaks[key] = Decimal(str(value))
            rows.append(
                [
                    zone,
                    year,
                    peaks[key],
                    sheet.title,
                    source_zone,
                    "peaks",
                    f"{sheet.title}!D{rn}",
                ]
            )
    book.close()
    return sorted(rows), peaks


def retail_rows(paths):
    doc = html.parse(str(paths["njbpu"]))
    rows = []
    mapped = {}
    for tr in doc.xpath("//tr"):
        cells = [" ".join(cell.text_content().split()) for cell in tr.xpath("./td")]
        if len(cells) != 6 or cells[1] != "650":
            continue
        abbr = cells[0]
        utility, zone = UTILITIES[abbr]
        before, delta, after = [Decimal(s.replace("$", "")) for s in cells[2:5]]
        if after - before != delta:
            raise ValueError(f"Bill mismatch for {abbr}")
        status = (
            "matched utility example" if zone else "excluded from map: blended markets"
        )
        rows.append(
            [
                abbr,
                utility,
                zone,
                "2026-06-01",
                650,
                before,
                after,
                delta,
                status,
                "njbpu",
                "Monthly Impact table, " + abbr,
                "accuracy" if zone else "rockland",
            ]
        )
        if zone:
            mapped[zone] = rows[-1]
    if len(rows) != len(UTILITIES):
        raise ValueError("Four 650 kWh bill examples expected")
    return rows, mapped


def build(paths, out):
    selector = html.parse(str(paths["zones"])).xpath(
        "//*[@id='qf_zones_list']//input/@value"
    )
    if set(selector) != {z[1] for z in ZONES}:
        raise ValueError("PJM zone roster has changed")
    prices = auction_rows(paths)
    history, peaks = peak_rows(paths)
    bills, mapped = retail_rows(paths)
    map_rows = []
    for zone, gis, name, col, row in ZONES:
        prev, cur = peaks.get((zone, 2024)), peaks.get((zone, 2025))
        diff = cur - prev if prev is not None and cur is not None else None
        bill = mapped.get(zone)
        status = (
            "matched utility example"
            if bill
            else (
                "blended markets"
                if zone == "RECO"
                else "no matched bill in supplied sources"
            )
        )
        map_rows.append(
            [
                zone,
                name,
                gis,
                col,
                row,
                prev,
                cur,
                diff,
                "both July readings" if diff is not None else "no paired July readings",
                bill[0] if bill else None,
                bill[7] if bill else None,
                status,
            ]
        )
    write_csv(
        out / "zone_map.csv",
        [
            "zone_id",
            "zone_name",
            "pjm_gis_code",
            "tile_col",
            "tile_row",
            "july_2024_mw",
            "july_2025_mw",
            "change_mw",
            "growth_coverage",
            "utility_id",
            "bill_change_usd_650kwh",
            "bill_coverage",
        ],
        map_rows,
    )
    write_csv(
        out / "auction_prices.csv",
        [
            "zone_id",
            "delivery_year",
            "delivery_start",
            "delivery_end_exclusive",
            "report_date",
            "scenario",
            "price_usd_per_ucap_mw_day",
            "source_price_area",
            "mapping_basis",
            "source_id",
            "source_locator",
        ],
        prices,
    )
    write_csv(
        out / "july_peaks.csv",
        [
            "zone_id",
            "year",
            "peak_mw",
            "source_worksheet",
            "source_zone_code",
            "source_id",
            "source_locator",
        ],
        history,
    )
    write_csv(
        out / "bill_examples.csv",
        [
            "utility_id",
            "utility_name",
            "zone_id",
            "effective_date",
            "usage_kwh",
            "before_usd",
            "after_usd",
            "change_usd",
            "geography_status",
            "source_id",
            "source_locator",
            "territory_source_id",
        ],
        bills,
    )
    write_csv(
        out / "sources.csv",
        ["source_id", "title", "url", "locator", "sha256"],
        [
            [k, title, url, loc, hashlib.sha256(paths[k].read_bytes()).hexdigest()]
            for k, (title, url, ext, loc) in SOURCES.items()
        ],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=PROJECT / "work/raw")
    parser.add_argument("--out", type=Path, default=PROJECT / "work/rebuilt")
    args = parser.parse_args()
    paths = load_sources(args.cache)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as stage:
        snapshot = Path(stage) / "verified"
        snapshot.mkdir()
        build(paths, snapshot)
        subprocess.run(
            ["python3", str(PROJECT / "tools/check_inputs.py"), str(snapshot)],
            check=True,
        )
        target = args.out
        tables = {p.name: p.read_bytes() for p in sorted(snapshot.glob("*.csv"))}

        def matches(folder):
            return all(
                (folder / name).is_file() and (folder / name).read_bytes() == content
                for name, content in tables.items()
            )

        if target.exists() and not matches(target):
            digest = hashlib.sha256(b"".join(tables.values())).hexdigest()[:12]
            target = target.with_name(f"{target.name}-{digest}")
        if not target.exists():
            try:
                snapshot.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
        if not matches(target):
            raise ValueError(
                f"Contents differ from the validated source tables in {target}"
            )
        print(f"Verified tables in {target}")


if __name__ == "__main__":
    main()
