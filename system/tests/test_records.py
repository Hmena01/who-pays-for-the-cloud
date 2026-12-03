import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from records import TABLES, load_data


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_data()
        cls.zones = cls.data["zones"]

    def test_grains(self):
        self.assertEqual(len(TABLES), 8)
        self.assertEqual(len(self.zones), 21)
        self.assertEqual(sum(len(z["history"]) for z in self.zones.values()), 38)
        both = [k for k, z in self.zones.items() if z["growth"] is not None and z["bill"] is not None]
        self.assertEqual(both, ["PSEG"])
        self.assertIsNone(self.zones["JCPL"]["growth"])
        self.assertIsNone(self.zones["RECO"]["bill"])

    def test_context_tables(self):
        self.assertEqual([float(r["price_usd_per_ucap_mw_day"]) for r in self.data["regional"]], [28.92, 269.92, 329.17, 333.44, 325.0])
        self.assertEqual({r["utility_id"]: float(r["change_usd"]) for r in self.data["billHistory"]}, {"ACE": 28.02, "JCP&L": 22.67, "PSE&G": 26.87, "RECO": 25.48})
        self.assertEqual(len(self.data["bills"]), 4)

    def test_reported_price_exceptions(self):
        self.assertEqual(self.zones["COMED"]["prices"]["2028/29"]["scenario"]["value"], 776.69)
        self.assertEqual(self.zones["DOM"]["prices"]["2027/28"]["scenario"]["value"], 542.83)
        self.assertEqual(self.zones["BGE"]["prices"]["2025/26"]["actual"]["value"], 466.35)
        self.assertNotIn("scenario", self.zones["DOM"]["prices"]["2025/26"])

    def test_each_anchor_city_is_inside_its_state(self):
        def inside(lon, lat, ring):
            hit = False
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
                if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                    hit = not hit
            return hit

        self.assertEqual(len(self.data["outlines"]), 14)  # 13 states and the District of Columbia
        for z in self.zones.values():
            self.assertTrue(any(inside(z["lon"], z["lat"], ring) for ring in self.data["outlines"][z["cityState"]]), f"{z['id']}: {z['city']}")

    def test_every_value_names_a_source(self):
        for name in ("auction_prices", "regional_prices", "july_peaks", "bill_examples", "bill_history"):
            for row in self.data["tables"][name]:
                self.assertIn(row["source_id"], self.data["sources"], name)


if __name__ == "__main__":
    unittest.main()
