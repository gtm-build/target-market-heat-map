import os
import shutil
import tempfile
import zipfile

from marketmap import files, geo, preset
from tests.base import FIXTURES, GuardedTestCase


class Filters(GuardedTestCase):
    def test_in_and_regex(self):
        row = {"naics": "5415//", "DGUID": "2021S0503535", "label": "Computer systems design [5415]"}
        self.assertTrue(files.passes(row, [{"column": "naics", "in": ["5112//", "5415//"]}]))
        self.assertFalse(files.passes(row, [{"column": "naics", "in": ["5112//"]}]))
        self.assertTrue(files.passes(row, [{"column": "DGUID", "regex": "2021S0503[0-9]{3}$"}]))
        self.assertFalse(files.passes({"DGUID": "2021A00053520005"}, [{"column": "DGUID", "regex": "2021S0503[0-9]{3}$"}]))
        self.assertTrue(files.passes(row, [{"column": "label", "regex": r".*\[(5132|5415)\]$"}]))
        self.assertFalse(files.passes({"label": "Something [54151]"}, [{"column": "label", "regex": r".*\[(5132|5415)\]$"}]))

    def test_a_missing_column_is_an_error_not_a_quiet_zero(self):
        with self.assertRaises(KeyError):
            files.passes({"naics": "5415//"}, [{"column": "NAICS", "in": ["5415//"]}])

    def test_number(self):
        self.assertEqual([files.number(x) for x in ("1,234", "", " 7 ", "12.0")], [1234, 0, 7, 12])


class FindAndZip(GuardedTestCase):
    def test_a_folder_of_untouched_downloads_works(self):
        tmp = tempfile.mkdtemp()
        try:
            z = os.path.join(tmp, "counts.zip")
            with zipfile.ZipFile(z, "w") as zf:
                zf.write(os.path.join(FIXTURES, "fixture-data", "counts.csv"), "counts.csv")
                zf.writestr("counts_MetaData.csv", "a much smaller file")
            self.assertEqual(files.find(tmp, "counts.csv", "https://example.com/data/counts.zip"), z)
            plain = list(files.rows(os.path.join(FIXTURES, "fixture-data", "counts.csv")))
            self.assertEqual(list(files.rows(z, member="counts.csv")), plain)
            self.assertEqual(list(files.rows(z)), plain)  # no name given: the largest member
            self.assertIsNone(files.find(tmp, "other.csv", "https://example.com/other.csv"))
        finally:
            shutil.rmtree(tmp)


class Distance(GuardedTestCase):
    def test_one_degree_on_the_equator(self):
        # 2 * pi * 6371 / 360 = 111.19 km
        self.assertAlmostEqual(geo.km(0, 0, 0, 1), 111.19, places=2)

    def test_one_degree_of_longitude_at_60_north_is_half(self):
        self.assertAlmostEqual(geo.km(60, 0, 60, 1), 55.6, places=1)

    def test_same_point(self):
        self.assertEqual(geo.km(42.0, -85.0, 42.0, -85.0), 0.0)


class Names(GuardedTestCase):
    def test_town_keys(self):
        self.assertEqual(geo.town_key("Austin city"), "austin")
        self.assertEqual(geo.town_key("Cary town"), "cary")
        self.assertEqual(geo.town_key("Nashville-Davidson metropolitan government (balance)"), "nashville-davidson")
        self.assertEqual(geo.fold("Montréal"), "montreal")

    def test_us_towns_from_the_extract(self):
        p = preset.load("software-it")
        path = preset.resolve(p)["us-places"]
        towns = geo.UsTowns(geo.gazetteer(path, "|", p["layers"]["us-places"]["file"]), "test")
        hit, why = towns.find("Cary", "NC")
        self.assertEqual(why, "")
        self.assertIn("Cary town", hit["placed_by"])
        self.assertIsNone(towns.find("Cary", "IL")[0])

    def test_active_government_wins_a_name_tie(self):
        places = {  # invented test rows: a town and a census-designated place with one name
            "9900001": {"usps": "NC", "name": "Testville town", "funcstat": "A", "lat": 1.0, "lon": 2.0},
            "9900002": {"usps": "NC", "name": "Testville CDP", "funcstat": "S", "lat": 3.0, "lon": 4.0},
        }
        hit, _ = geo.UsTowns(places, "test").find("Testville", "NC")
        self.assertEqual((hit["lat"], hit["lon"]), (1.0, 2.0))
        places["9900002"]["funcstat"] = "A"
        hit, why = geo.UsTowns(places, "test").find("Testville", "NC")
        self.assertIsNone(hit)
        self.assertIn("more than one Census place", why)


def cg(cid, name, code, lat, lon, prov="Ontario"):
    return {"CGNDB ID": cid, "Geographical Name": name, "Generic Term": code.title(), "Concise Code": code,
            "Latitude": str(lat), "Longitude": str(lon), "Province - Territory": prov}


class CanadianNames(GuardedTestCase):
    def test_close_records_are_one_town(self):
        rows = [cg("T1", "Sameplace", "MUN1", 45.0, -75.0), cg("T2", "Sameplace", "CITY", 45.05, -75.0)]  # invented
        hit, _ = geo.CanadianNames(rows, "test").find("Sameplace", "ON")
        self.assertIn("T2", hit["placed_by"])  # the city record is preferred

    def test_far_apart_with_one_city_uses_the_city(self):
        rows = [cg("T1", "Sameplace", "CITY", 44.3, -78.3), cg("T2", "Sameplace", "MUN1", 44.6, -78.3)]  # about 33 km
        hit, _ = geo.CanadianNames(rows, "test").find("Sameplace", "ON")
        self.assertEqual(hit["lat"], 44.3)

    def test_far_apart_with_no_single_city_is_refused(self):
        rows = [cg("T1", "Sameplace", "TOWN", 45.0, -75.0), cg("T2", "Sameplace", "TOWN", 47.7, -75.0)]  # 300 km
        hit, why = geo.CanadianNames(rows, "test").find("Sameplace", "ON")
        self.assertIsNone(hit)
        self.assertIn("more than 25 km apart", why)

    def test_cma_point_uses_the_first_named_town_and_the_code_province(self):
        rows = [cg("T1", "Kitchener", "CITY", 43.4, -80.5)]
        hit, reason, region = geo.cma_point(geo.CanadianNames(rows, "test"), "Kitchener - Cambridge - Waterloo", "2021S0503541")
        self.assertEqual((region, hit["lat"]), ("ON", 43.4))
        hit, reason, region = geo.cma_point(geo.CanadianNames(rows, "test"), "Saint John", "2021S0503310")
        self.assertEqual(region, "NB")
        self.assertIsNone(hit)
