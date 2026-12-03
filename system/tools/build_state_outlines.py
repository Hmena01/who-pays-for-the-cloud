"""Rebuild system/data/state_outlines.json from the U.S. Census Bureau cartographic boundary file.

The file cb_2016_us_state_500k ships with the plotly-geo package. This script writes three sets:
  states   the 13 states and the District of Columbia where PJM operates, simplified to 0.01 degree
  context  the other 35 contiguous states, simplified to 0.03 degree, drawn as outlines around them
  locator  all 48 contiguous states and DC, simplified to 0.15 degree, for the small map of the country
Islands smaller than 0.02 square degrees are dropped.

    python -m pip install -r requirements-rebuild.txt
    python system/tools/build_state_outlines.py
"""

import importlib.util
import json
from pathlib import Path

import shapefile  # pyshp

STATES = ["IL", "IN", "MI", "OH", "KY", "TN", "WV", "VA", "NC", "PA", "MD", "DE", "NJ", "DC"]
SKIP = {"AK", "HI", "PR", "VI", "GU", "MP", "AS"}
MIN_AREA = 0.02


def simplify(points, tol):
    """Douglas-Peucker, iterative."""
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        norm = (dx * dx + dy * dy) ** 0.5 or 1e-12
        worst, at = 0.0, None
        for i in range(a + 1, b):
            d = abs(dy * (points[i][0] - x1) - dx * (points[i][1] - y1)) / norm
            if d > worst:
                worst, at = d, i
        if at is not None and worst > tol:
            keep[at] = True
            stack += [(a, at), (at, b)]
    return [p for p, k in zip(points, keep) if k]


def area(ring):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:]))) / 2


def slim(ring, tol):
    half = len(ring) // 2  # a closed ring is simplified in two halves so that its end points stay fixed
    out = simplify(ring[: half + 1], tol)[:-1] + simplify(ring[half:], tol)
    return [[round(x, 3), round(y, 3)] for x, y in out]


def main():
    root = Path(list(importlib.util.find_spec("_plotly_geo").submodule_search_locations)[0]) / "package_data"
    reader = shapefile.Reader(str(root / "cb_2016_us_state_500k"))
    fields = [f[0] for f in reader.fields[1:]]
    states, context, locator = {}, {}, {}
    for item in reader.iterShapeRecords():
        code = dict(zip(fields, item.record))["STUSPS"]
        if code in SKIP:
            continue
        parts = list(item.shape.parts) + [len(item.shape.points)]
        rings = [[(float(x), float(y)) for x, y in item.shape.points[a:b]] for a, b in zip(parts, parts[1:])]
        rings = sorted((r for r in rings if area(r) >= MIN_AREA or code == "DC"), key=area, reverse=True)
        (states if code in STATES else context)[code] = [slim(r, 0.01 if code in STATES else 0.03) for r in rings]
        locator[code] = [slim(r, 0.15) for r in rings if area(r) >= 0.5 or r is rings[0]]
    target = Path(__file__).resolve().parents[1] / "data" / "state_outlines.json"
    target.write_text(json.dumps({"source": "U.S. Census Bureau, cartographic boundary file cb_2016_us_state_500k, simplified",
                                  "states": {k: states[k] for k in STATES}, "context": dict(sorted(context.items())), "locator": dict(sorted(locator.items()))},
                                 separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(states), len(context), len(locator), sum(len(r) for v in context.values() for r in v), sum(len(r) for v in locator.values() for r in v), target.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
