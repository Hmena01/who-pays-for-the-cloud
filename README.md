# Who pays for the cloud?

Harsh Menaria | Information Visualization | NYU Tandon

An interactive dashboard of PJM capacity prices, data-center demand and New Jersey household bills. It is written in Python with Plotly and Dash.

## What the records show

Who pays? Households across the whole PJM region pay, and the zone where the data centers were built is not charged more.

- The 2025/26 auction set the regional capacity price at $269.92 per MW-day, 9.3 times the 2024/25 price of $28.92.
- Eighteen of the 21 zones clear at that one regional price. PSEG's data-center peak fell 10 MW and its price still rose $59.25, the same as AEP, which added 887 MW.
- Dominion added the most load, 1,029 MW, and its price fell $115.09, because it started with a local premium.
- New Jersey's regulator estimated that monthly bills at 650 kWh rose $22.67 to $28.02 on June 1, 2025, the first month priced by that auction. One year later the estimates moved by less than $4.
- The public records stop there. No record splits a household bill into a data-center share, and the dashboard says so.

## Run the dashboard

Use Python 3.10 or later. Open a terminal in this folder and run:

```sh
python -m pip install -r requirements.txt
python system/dashboard.py
```

Open <http://127.0.0.1:8050>. To use another port, add `--port 8060`. Press Ctrl+C in the terminal to stop. The dashboard reads the CSV files in `system/data/` and needs no internet connection. The source links need one.

## Try three questions

| Reader question | Where to look | What to check |
| --- | --- | --- |
| Do prices follow data-center growth? | **Overview**, right chart. | Dominion added the most load, 1,029 MW, and its price fell $115.09. The other three zones rose $59.25. |
| What did the price cap hide? | **Auctions**. Select **Commonwealth Edison** and **2028/29**. | The simulated price is $451.69 above the auction price, and $221.97 above the simulated regional price. |
| What changed for a household? | **Household bills**. Select the **Public Service Electric & Gas** row. | The June 2025 estimate rose $26.87 and the June 2026 estimate fell $3.23, both at 650 kWh per month. |

Each view fits one screen with no scrolling, tested at 1366 by 650, 1456 by 715, 1536 by 864 and 1920 by 950. On a 1920 by 1080 screen, a browser zoom of 125% gives the largest readable charts.

Selection happens in the charts. On **Auctions**, buttons choose one of four price areas and a delivery year. Only Dominion, BGE and ComEd ever clear apart from the region, so the other 18 zones share the PJM region series. On **Zone map**, select a mark. On **Household bills**, select a row. The page address stores the view and each selection, so browser Back and a copied link both work. Each data table downloads as the full source CSV.

Every mark has a tooltip with its exact value. On the map, a ring follows the pointer and the pointer changes over a selectable mark. The selection ring and the auction marks move in 0.3 seconds when the selection changes, and each view eases in. The page turns these animations off when the operating system asks for reduced motion.

## How the design answers the three review notes

| Note | What the dashboard does | Test |
| --- | --- | --- |
| Use one geographic unit. | Every view uses the PJM load zone. The map has one mark for each of the 21 zones, placed on a named city inside the zone. | `test_one_geographic_unit` |
| Keep simulated prices distinct from actual prices. | Actual prices are filled circles joined by a line. Simulated prices are open diamonds in a second color that never join the line. A dotted gap links each one to its auction price, and its label and tooltip say that it is not a real price. | `test_simulated_prices_are_distinct_from_actual_prices`, and a browser check of the drawn shapes |
| Scale circle area, not radius. | Plotly draws the circles in area mode. A 400 MW circle has twice the diameter of a 100 MW circle. | `test_circle_area_is_proportional_to_megawatts`, and a browser check that measures the drawn circles |

## Why the map shows states and not zone borders

PJM publishes its zone map as a PDF and does not distribute zone boundary files. The map therefore fills the 13 states and DC where PJM operates, draws the neighboring states as outlines, and places one mark per zone on a named city inside that zone. A small map of the country in the corner shows where the PJM states sit. A test checks that each city falls inside its named state. One mark understates a zone that spans several states, such as AEP. The four New Jersey zones sit within 200 km of each other, so their labels and bill tags move to a column over the ocean with leader lines.

To rebuild the state outlines, run `python system/tools/build_state_outlines.py` after installing `requirements-rebuild.txt`.

## Color and accessibility

Color has one meaning in every chart. Orange marks a value that rose or sits above its reference. Blue marks a value that fell. Data-center demand is neutral ink, because circle size carries its value.

Color never carries a distinction alone. A plus or minus sign, a bar direction, a line slope, a mark shape or a text label repeats it. `system/theme.py` lists each pair of colors that a reader must tell apart and the second channel for that pair.

`system/tests/test_color.py` checks the palette as numbers.

| Check | Threshold | Result for the palette |
| --- | --- | --- |
| Text contrast on the page, the map land color and a white panel | 4.5 to 1 (WCAG 2.2 AA) | Orange 5.25, 4.67, 5.81. Blue 9.79, 8.71, 10.85. |
| Mark and leader line contrast | 3 to 1 (WCAG 2.2 AA) | Lowest value 3.48, a leader line on the map land color. |
| Grayscale separation of orange and blue | 15 L* units | 17.1 L* units. |
| Separation under protanopia, deuteranopia and tritanopia simulation | 20 CIE76 units | 76 or more for orange against blue. |

The browser checks then confirm that the drawn colors equal the tested palette, and that the orange and blue marks differ by 40 of 255 gray levels in a grayscale capture. They also write each chart as rendered, in grayscale, and under the three simulations to an `evidence/` folder.

Each chart has a text alternative that states its values. The keyboard reaches the view names and every button: Tab moves between them and Enter selects. A map mark is a pointer target, and the zone coverage table in **Data table** selects the same zones from the keyboard. The fonts are IBM Plex Sans and IBM Plex Mono, bundled under the SIL Open Font License.

## What is in this folder

| Path | Purpose |
| --- | --- |
| `system/dashboard.py` | The Dash application: layout, views and the three callbacks. |
| `system/figures.py` | One function per chart. Each takes the data and returns a Plotly figure. |
| `system/theme.py` | The palette, the Plotly template and the color math used by the tests. |
| `system/records.py` | Loads the eight CSV files and the state outlines, and indexes them by load zone. |
| `system/data/` | The source tables. Each row names its source and a page or cell locator. |
| `system/tests/` | 21 unit tests and 29 browser checks. |
| `system/tools/` | Input validation and the script that rebuilds the CSVs from the publications. |

## Data

The Python loader reads eight CSVs and builds one index per load zone. Auction entries retain the named price area or the applicable regional benchmark. An annual benchmark can apply to many zones. An auction price is in dollars per MW-day of unforced capacity. July peak readings measure power in MW. The retail examples use dollars per month at a fixed 650 kWh. Compare prices and bills at their original scale.

| File under `system/data/` | Row meaning and coverage |
| --- | --- |
| `auction_prices.csv` | One price by zone, delivery year and case. There are 84 actual and 63 simulated values across four delivery years. The 2025/26 report has no comparable cap-and-floor simulation. |
| `july_peaks.csv` | One historical July value per reporting parent zone and year. All 38 readings in the four parent-zone histories are included. Each row gives its source worksheet and cell. |
| `regional_prices.csv` | One regional clearing price per delivery year, 2024/25 to 2028/29. The 2024/25 row is the only price for that year. PJM recalculated the 2024/25 zone prices after a court order, and the regional price is the same in both versions. |
| `bill_history.csv` | Four official utility estimates effective June 1, 2025, with the published percent change. |
| `bill_examples.csv` | Four official utility estimates effective June 1, 2026. Three match load zones. The mixed-market example has an empty zone ID and an explanation. |
| `zone_map.csv` | All 21 mapped zones, paired July values if reported and matched bills. An empty measurement differs from a measured zero. The tile columns are from the earlier grid layout and are unused. |
| `zone_anchors.csv` | One named city inside each zone, with its latitude and longitude to 0.01 degree. The map places the zone’s mark on this city. The cities are my choice, not a PJM record. |
| `state_outlines.json` | Outlines of the 48 contiguous states and the District of Columbia, from the U.S. Census Bureau cartographic boundary file `cb_2016_us_state_500k`. The 13 PJM states and DC are simplified to 0.01 degree, and the other states to 0.03 degree. |
| `sources.csv` | Primary-source URLs, physical PDF page or worksheet locators and SHA-256 hashes of the source copies used for the release. |

## Reproduce the checks

```sh
python system/tools/check_inputs.py
python -m unittest discover -s system/tests -p "test_*.py"
```

The first command checks source-backed values, record counts and geographic matches. The second runs the record, figure and color tests.

The browser checks need Playwright and a Chromium browser. They start the dashboard, measure the drawn marks, exercise the interactions and write the evidence images.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python system/tests/browser_checks.py --evidence evidence
```

To use an installed Chrome, add `--executable` and its path. The run writes `evidence/browser-results.json`, which records the browser, the operating system and each check. The evaluation includes no participant study.

## Rebuild the data from the publications

The bundled data are ready to use. To reconstruct the CSVs, install Poppler so `pdftotext` is on your PATH, then run:

```sh
python -m pip install -r requirements-rebuild.txt
python system/tools/rebuild_data.py --cache work/raw --out work/rebuilt
python system/tools/check_inputs.py work/rebuilt
```

The rebuild downloads the publications when its cache lacks a file. `regional_prices.csv` and `bill_history.csv` were added on December 2, 2026 from the sources named `auction24` and `njbpu25` in `sources.csv`. The rebuild script does not regenerate these two tables, and their source rows have no file hash.
