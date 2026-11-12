"""Every committed preset builds offline from its committed extracts. The expected figures were read
off the extracts in data/; the Toronto figure is also the sum of its two rows in the Statistics Canada
extract (671 + 15,493)."""
import os

from marketmap import collect, preset
from tests.base import ACCOUNTS, REPO, GuardedTestCase

EXPECTED = {
    # preset: {source id: (rows read, counted)}, then the top three of the US list and of the Canadian list
    "software-it": ({"cbp-metro": (300, 146267), "statcan-cma": (79, 40450)},
                    [("New York-Newark-Jersey City, NY-NJ Metro Area", 12227),
                     ("Washington-Arlington-Alexandria, DC-VA-MD-WV Metro Area", 11396),
                     ("Los Angeles-Long Beach-Anaheim, CA Metro Area", 8025)],
                    [("Toronto CMA, ON", 16164), ("Montréal CMA, QC", 6426), ("Vancouver CMA, BC", 3657)]),
    "banks": ({"cbp-metro": (200, 77092), "statcan-cma": (41, 5440)},
              [("New York-Newark-Jersey City, NY-NJ Metro Area", 5346),
               ("Los Angeles-Long Beach-Anaheim, CA Metro Area", 3099),
               ("Chicago-Naperville-Elgin, IL-IN Metro Area", 2791)],
              [("Toronto CMA, ON", 1291), ("Montréal CMA, QC", 796), ("Vancouver CMA, BC", 577)]),
    "fintech": ({"cbp-metro": (300, 112385), "statcan-cma": (123, 14740)},
                [("New York-Newark-Jersey City, NY-NJ Metro Area", 8820),
                 ("Los Angeles-Long Beach-Anaheim, CA Metro Area", 7538),
                 ("Dallas-Fort Worth-Arlington, TX Metro Area", 5003)],
                [("Toronto CMA, ON", 4520), ("Vancouver CMA, BC", 1976), ("Montréal CMA, QC", 1725)]),
    "hospitals": ({"cms-pos": (121, 121), "statcan-cma": (40, 381)},
                  [("Denver-Aurora-Centennial, CO Metro Area", 43), ("Colorado Springs, CO Metro Area", 13),
                   ("Fort Collins-Loveland, CO Metro Area", 6)],
                  [("Toronto CMA, ON", 75), ("Montréal CMA, QC", 56), ("Vancouver CMA, BC", 26)]),
    "colleges": ({"ipeds-hd": (138, 138), "statcan-cma": (72, 457)},
                 [("Charlotte-Concord-Gastonia, NC-SC Metro Area", 21), ("Raleigh-Cary, NC Metro Area", 14),
                  ("Greensboro-High Point, NC Metro Area", 11)],
                 [("Toronto CMA, ON", 74), ("Montréal CMA, QC", 70), ("Vancouver CMA, BC", 65)]),
}


class CommittedPresets(GuardedTestCase):
    def test_the_five_presets_are_there(self):
        self.assertEqual(preset.available(), sorted(EXPECTED))

    def test_each_builds_offline_from_its_extracts(self):
        for name, (sources, top_us, top_ca) in EXPECTED.items():
            with self.subTest(name):
                p = preset.load(name)
                paths = preset.resolve(p)
                for path in paths.values():
                    self.assertTrue(os.path.abspath(path).startswith(os.path.join(REPO, "data")), path)
                d = collect.collect(p, paths, ACCOUNTS)
                got = {s["id"]: (s["rows"], s["counted"]) for s in d["summary"]}
                self.assertEqual(got, sources)
                for s in d["summary"]:
                    self.assertEqual(s["counted"], s["in_areas"] + s["outside"] + s["unmatched"])
                self.assertEqual([(a["name"], a["count"]) for a in d["groups"][0]["areas"][:3]], top_us)
                self.assertEqual([(a["name"], a["count"]) for a in d["groups"][1]["areas"][:3]], top_ca)
                self.assertEqual(len(d["accounts"]), 26)
                self.assertEqual(d["unplaced"], [])

    def test_every_preset_has_a_canadian_count(self):
        for name in EXPECTED:
            with self.subTest(name):
                p = preset.load(name)
                self.assertIn("CA", {s["country"] for s in p["sources"]})
                d = collect.collect(p, preset.resolve(p))
                ca = [a for g in d["groups"] for a in g["areas"] if a["country"] == "CA"]
                self.assertGreaterEqual(len(ca), 39)

    def test_what_is_not_in_a_metro_area_is_said(self):
        notes = {n: collect.collect(preset.load(n), preset.resolve(preset.load(n)))["notes"] for n in EXPECTED}
        self.assertEqual(notes["software-it"], [])
        self.assertEqual(notes["banks"], [])
        self.assertEqual(notes["fintech"], [])
        self.assertEqual(len(notes["hospitals"]), 1)
        self.assertIn("42 hospitals outside any metro area", notes["hospitals"][0])
        self.assertEqual(len(notes["colleges"]), 1)
        self.assertIn("13 institutions outside any metro area", notes["colleges"][0])

    def test_never_one_ranking_for_two_countries(self):
        # the US and Canadian agencies do not count the same way, so a combined list must never come back
        for name in EXPECTED:
            with self.subTest(name):
                p = preset.load(name)
                d = collect.collect(p, preset.resolve(p))
                self.assertEqual([g["country"] for g in d["groups"]], ["US", "CA"])
                for g in d["groups"]:
                    self.assertEqual({a["country"] for a in g["areas"]}, {g["country"]}, g["name"])
                us, ca = d["groups"]
                self.assertTrue(us["name"].startswith("United States: "), us["name"])
                self.assertTrue(ca["name"].startswith("Canada: "), ca["name"])
                for g in d["groups"]:
                    self.assertRegex(g["name"], r"\((?:.*, )?(?:Q3 |June )?(?:HD)?20\d\d\)$")
                self.assertEqual({h["country"] for h in d["heat"]}, {"US", "CA"})

    def test_extract_files_are_named_with_source_and_date(self):
        for name in EXPECTED:
            p = preset.load(name)
            for s in p["sources"]:
                base = os.path.basename(s["extract"])
                self.assertTrue(base.endswith(f'_extract_{s["read"]}' + os.path.splitext(base)[1]), base)
                self.assertTrue(base.lower().startswith(os.path.splitext(s["file"])[0].lower()), base)

    def test_extracts_stay_small(self):
        for root, _, names in os.walk(os.path.join(REPO, "data")):
            for n in names:
                with open(os.path.join(root, n), encoding="utf-8") as f:
                    self.assertLessEqual(sum(1 for _ in f) - 1, 420, n)
