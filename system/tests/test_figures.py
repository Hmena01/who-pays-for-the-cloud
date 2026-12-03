"""Each figure is checked against the CSV values and against the three instructor notes."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import figures as F
import theme as T
from records import load_data


def trace(fig, name):
    return next(t for t in fig.data if t.name == name)


class FigureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_data()
        cls.zones = cls.data["zones"]

    def test_every_figure_builds_for_every_selection(self):
        figs = [F.demand_and_price(self.data), F.regional_steps(self.data)]
        figs += [F.auction_gap(self.data, area, year) for area in F.AREAS for year in self.data["years"]]
        for zone in self.zones:
            figs += [F.zone_map(self.data, zone), F.bills_two_years(self.data, zone)]
            history = F.peak_history(self.data, zone)
            figs += [history] if history else []
        for fig in figs:
            self.assertGreater(len(fig.layout.meta["alt"]), 40)
        self.assertIn("$28.92", F.regional_steps(self.data).layout.meta["alt"])

    def test_one_geographic_unit(self):
        targets = trace(F.zone_map(self.data, "DOM"), "zones")
        self.assertEqual(sorted({c[0] for c in targets.customdata}), sorted(self.zones))

    def test_map_marks_sit_on_the_anchor_cities(self):
        fig = F.zone_map(self.data, "DOM")
        bubbles = trace(fig, "peak change")
        for x, y, zone in zip(bubbles.x, bubbles.y, bubbles.customdata):
            z = self.zones[zone[0]]
            self.assertEqual((x, y), F.project(z["lon"], z["lat"]))
        for z in self.zones.values():
            self.assertTrue(F.WEST < z["lon"] < F.EAST and F.SOUTH < z["lat"] < F.NORTH, z["id"])
        self.assertEqual(fig.layout.yaxis.scaleanchor, "x")  # one map unit is the same length in both directions

    def test_circle_area_is_proportional_to_megawatts(self):
        bubbles = trace(F.zone_map(self.data, "DOM"), "peak change")
        self.assertEqual(bubbles.marker.sizemode, "area")
        self.assertAlmostEqual(bubbles.marker.sizeref, F.bubble_sizeref(self.data))
        self.assertAlmostEqual(F.bubble_diameter_px(400, self.data) / F.bubble_diameter_px(100, self.data), 2.0, places=6)
        self.assertAlmostEqual(F.bubble_diameter_px(self.zones["DOM"]["growth"], self.data), F.MAX_BUBBLE_PX, places=6)
        floor = F.MIN_VISIBLE_PX**2 * F.bubble_sizeref(self.data) / 2
        for size, zone in zip(bubbles.marker.size, bubbles.customdata):
            self.assertAlmostEqual(size, max(abs(self.zones[zone[0]]["growth"]), floor))

    def test_simulated_prices_are_distinct_from_actual_prices(self):
        for area in F.AREAS:
            fig = F.auction_gap(self.data, area, "2028/29")
            actual, simulated = trace(fig, "actual"), trace(fig, "simulation")
            self.assertEqual(actual.marker.symbol, "circle")
            self.assertEqual(simulated.marker.symbol, "diamond-open")
            self.assertEqual(actual.mode, "lines+markers")  # actual prices form the line
            self.assertEqual(simulated.mode, "markers")  # simulated prices never join it
            self.assertNotEqual(actual.marker.color, simulated.marker.color)
            self.assertEqual(len(simulated.y), 3)
            self.assertIn("Not a real price", " ".join(a.text for a in fig.layout.annotations))
            self.assertIn("Not a real price", simulated.hovertemplate)

    def test_price_areas_cover_every_zone(self):
        regional = F.area_prices(self.data, "RTO")
        for zone_id, zone in self.zones.items():
            own = {y: {k: p["value"] for k, p in zone["prices"][y].items()} for y in self.data["years"]}
            if zone_id in F.AREAS:
                self.assertEqual(own, F.area_prices(self.data, zone_id))
                self.assertNotEqual(own, regional, zone_id)
            else:
                self.assertEqual(own, regional, zone_id)  # every other zone clears at the regional price
        self.assertEqual(F.area_prices(self.data, "COMED")["2028/29"], {"actual": 325.0, "scenario": 776.69})

    def test_color_follows_direction(self):
        fig = F.demand_and_price(self.data)
        price = trace(fig, "price")
        for value, color in zip(price.x, price.marker.color):
            self.assertEqual(color, T.INCREASE if value > 0 else T.DECREASE)
        self.assertEqual(round(min(price.x), 2), -115.09)
        self.assertEqual(sorted(round(v) for v in trace(fig, "demand").x), [-10, 126, 887, 1029])
        for bar in (s for s in F.bills_two_years(self.data, "PSEG").layout.shapes if s.type == "rect"):
            signed_end = bar.x1 if bar.x0 == 0 else bar.x0
            self.assertEqual(bar.fillcolor, T.INCREASE if signed_end > 0 else T.DECREASE)

    def test_bill_bars_match_the_regulator_tables(self):
        bars = [s for s in F.bills_two_years(self.data, "PSEG").layout.shapes if s.type == "rect"]
        drawn = sorted(round(b.x1 if b.x0 == 0 else b.x0, 2) for b in bars)
        expected = sorted([float(r["change_usd"]) for r in self.data["billHistory"]] + [float(r["change_usd"]) for r in self.data["bills"]])
        self.assertEqual(drawn, expected)

    def test_bars_start_at_zero(self):
        fig = F.regional_steps(self.data)
        self.assertEqual(fig.layout.yaxis.range[0], 0)
        self.assertEqual(F.auction_gap(self.data, "DOM", "2026/27").layout.yaxis.range[0], 0)
        self.assertEqual(F.demand_and_price(self.data).data[0].base, None)  # bars grow from zero


if __name__ == "__main__":
    unittest.main()
