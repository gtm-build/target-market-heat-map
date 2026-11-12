"""The ranking, on a tiny hand-made fixture whose right answer was worked out by hand."""
from marketmap import collect, preset
from tests.base import FIXTURE_PRESET, FIXTURES, GuardedTestCase

import os

ACCTS = os.path.join(FIXTURES, "fixture-accounts.csv")


class RankAreas(GuardedTestCase):
    def test_order_count_then_accounts_then_name(self):
        areas = [  # invented: four areas, two ties on count
            {"name": "Delta", "lat": 0.0, "lon": 0.0, "count": 7},
            {"name": "Bravo", "lat": 10.0, "lon": 10.0, "count": 9},
            {"name": "Alpha", "lat": 20.0, "lon": 20.0, "count": 7},
            {"name": "Charlie", "lat": 30.0, "lon": 30.0, "count": 7},
        ]
        accounts = [{"lat": 30.01, "lon": 30.01}, {"lat": 29.99, "lon": 29.99}, {"lat": 0.2, "lon": 0.2}]
        got = [(a["name"], a["count"], a["accounts_near"]) for a in collect.rank_areas(areas, accounts, 50)]
        # Bravo has the most; of the three on 7, Charlie has 2 accounts near, Delta 1, Alpha 0
        self.assertEqual(got, [("Bravo", 9, 0), ("Charlie", 7, 2), ("Delta", 7, 1), ("Alpha", 7, 0)])

    def test_reach_decides_which_accounts_count(self):
        areas = [{"name": "Only", "lat": 0.0, "lon": 0.0, "count": 1}]
        accounts = [{"lat": 0.0, "lon": 0.4}]  # about 44.5 km east on the equator
        self.assertEqual(collect.rank_areas(areas, accounts, 50)[0]["accounts_near"], 1)
        self.assertEqual(collect.rank_areas(areas, accounts, 40)[0]["accounts_near"], 0)


class FixtureRanking(GuardedTestCase):
    def setUp(self):
        super().setUp()
        p = preset.load(FIXTURE_PRESET)
        self.d = collect.collect(p, preset.resolve(p), ACCTS, reach_km=50)

    def test_expected_order(self):
        # worked out by hand from the fixture files:
        # Alpha 5 (counts); Bravo 3 + r-1 + r-5 = 5; Charlie 3 + r-2 = 4; Echo 4; Delta only a filtered row and a 0.
        # Alpha and Bravo tie and go by name; Echo beats Charlie on the tie because both accounts are near Echo.
        (g,) = self.d["groups"]
        got = [(a["name"], a["count"], a["accounts_near"]) for a in g["areas"]]
        self.assertEqual(got, [("Alpha, XX Metro Area", 5, 0), ("Bravo, XX Metro Area", 5, 0),
                               ("Echo, XX Metro Area", 4, 2), ("Charlie, XX Metro Area", 4, 0)])

    def test_every_row_is_accounted_for(self):
        by = {s["id"]: s for s in self.d["summary"]}
        self.assertEqual((by["fx-counts"]["counted"], by["fx-counts"]["in_areas"], by["fx-counts"]["outside"],
                          by["fx-counts"]["unmatched"]), (21, 15, 4, 2))
        self.assertEqual((by["fx-records"]["rows"], by["fx-records"]["in_areas"], by["fx-records"]["outside"],
                          by["fx-records"]["no_point"]), (4, 3, 1, 1))
        for s in self.d["summary"]:
            self.assertEqual(s["counted"], s["in_areas"] + s["outside"] + s["unmatched"])

    def test_notes_name_what_is_not_counted(self):
        notes = "\n".join(self.d["notes"])
        self.assertIn("Invented widget counts: 4 widgets outside any metro area", notes)
        self.assertIn("Invented widget counts: metro area code 99999 is not in the metro area file (2 widgets)", notes)
        self.assertIn("Invented widget records: 1 widget outside any metro area", notes)
        self.assertIn("Invented widget records: 1 widget with no point on the map", notes)

    def test_heat_points(self):
        self.assertEqual({h["country"] for h in self.d["heat"]}, {"US"})
        got = sorted((h["lat"], h["lon"], h["n"]) for h in self.d["heat"])
        self.assertEqual(got, [(40.0, -100.0, 5), (41.0, -101.0, 4), (42.0, -102.0, 4), (44.0, -104.0, 4), (45.5, -105.5, 1)])

    def test_accounts(self):
        self.assertEqual([a["id"] for a in self.d["accounts"]], ["fx-1", "fx-2"])
        self.assertEqual(len(self.d["unplaced"]), 1)
        self.assertIn("fx-3", self.d["unplaced"][0])
        self.assertIn("give lat and lon", self.d["unplaced"][0])
