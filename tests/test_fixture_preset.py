"""Adding an industry is adding a settings file. These tests use a preset that lives outside presets/,
brings its own place file, and was never seen by the code, and check that every script runs it."""
import contextlib
import io
import json
import os
import shutil
import tempfile

import build_map
import rank
from marketmap import preset
from tests.base import FIXTURE_PRESET, FIXTURES, GuardedTestCase

ACCTS = os.path.join(FIXTURES, "fixture-accounts.csv")


class NewPresetNeedsNoCode(GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)
        super().tearDown()

    def run_main(self, fn, args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fn(args)
        return rc, buf.getvalue()

    def test_build_page_from_a_preset_path(self):
        out = os.path.join(self.tmp, "fixture.html")
        rc, text = self.run_main(build_map.main, ["--preset", FIXTURE_PRESET, "--accounts", ACCTS, "--out", out,
                                                  "--built", "2026-11-11"])
        self.assertEqual(rc, 0)
        self.assertIn("Widgets: 4 metro areas. Top: Alpha, XX Metro Area 5", text)
        with open(out, encoding="utf-8") as f:
            self.assertIn("Fixture widgets: target market heat map", f.read())

    def test_rank_script(self):
        rc, text = self.run_main(rank.main, ["--preset", FIXTURE_PRESET, "--accounts", ACCTS])
        self.assertEqual(rc, 0)
        lines = [l for l in text.splitlines() if "XX Metro Area" in l]
        self.assertEqual([l.split()[1] for l in lines], ["Alpha,", "Bravo,", "Echo,", "Charlie,"])

    def test_a_preset_dropped_into_a_presets_folder_is_listed_and_loads(self):
        presets_dir = os.path.join(self.tmp, "presets")
        # copy file by file: copytree would also copy folder attributes, such as read-only
        for root, _, names in os.walk(FIXTURES):
            dest = os.path.join(presets_dir, os.path.relpath(root, FIXTURES))
            os.makedirs(dest, exist_ok=True)
            for n in names:
                shutil.copyfile(os.path.join(root, n), os.path.join(dest, n))
        os.rename(os.path.join(presets_dir, "fixture-preset.json"), os.path.join(presets_dir, "widgets.json"))
        self.assertIn("widgets", preset.available(presets_dir))
        p = preset.load("widgets", presets_dir=presets_dir)
        self.assertEqual(p["name"], "fixture-widgets")
        self.assertTrue(os.path.exists(preset.resolve(p)["fx-counts"]))


class BadPresetsAreRefused(GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()
        with open(FIXTURE_PRESET, encoding="utf-8") as f:
            self.good = json.load(f)

    def tearDown(self):
        shutil.rmtree(self.tmp)
        super().tearDown()

    def load(self, p):
        path = os.path.join(self.tmp, "p.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(p, f)
        return preset.load(path)

    def test_missing_key(self):
        p = json.loads(json.dumps(self.good))
        del p["sources"][0]["licence"]
        with self.assertRaises(ValueError) as cm:
            self.load(p)
        self.assertIn("missing licence", str(cm.exception))

    def test_unknown_place_file(self):
        p = json.loads(json.dumps(self.good))
        p["sources"][0]["area"]["layer"] = "no-such-layer"
        with self.assertRaises(ValueError) as cm:
            self.load(p)
        self.assertIn("'no-such-layer', which is not defined", str(cm.exception))

    def test_one_rank_group_one_unit(self):
        p = json.loads(json.dumps(self.good))
        p["sources"][1]["unit"] = ["shop", "shops"]
        with self.assertRaises(ValueError) as cm:
            self.load(p)
        self.assertIn("must share one unit", str(cm.exception))

    def test_one_rank_group_one_country(self):
        # a combined US and Canadian ranking is refused before anything is read
        p = json.loads(json.dumps(self.good))
        p["sources"][1]["country"] = "CA"
        with self.assertRaises(ValueError) as cm:
            self.load(p)
        self.assertIn("mixes countries", str(cm.exception))

    def test_missing_extract_names_the_file(self):
        p = json.loads(json.dumps(self.good))
        p["sources"][0]["extract"] = "fixture-data/not-here.csv"
        loaded = self.load(p)
        with self.assertRaises(FileNotFoundError) as cm:
            preset.resolve(loaded)
        self.assertIn("counts.csv", str(cm.exception))
