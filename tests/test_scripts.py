import contextlib
import io
import json
import os
import shutil
import tempfile

import build_map
import fetch_public_data
import rank
from tests.base import ACCOUNTS, GuardedTestCase


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Scripts(GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)
        super().tearDown()

    def run_main(self, fn, args, **kw):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fn(args, **kw)
        return rc, buf.getvalue()

    def test_build_map_every_preset(self):
        for name in ("software-it", "hospitals", "colleges", "banks", "fintech"):
            with self.subTest(name):
                out = os.path.join(self.tmp, name + ".html")
                rc, text = self.run_main(build_map.main, ["--preset", name, "--accounts", ACCOUNTS, "--out", out,
                                                          "--built", "2026-11-11"])
                self.assertEqual(rc, 0)
                self.assertIn("accounts placed 26, not placed 0", text)
                self.assertTrue(os.path.exists(out))

    def test_build_without_accounts(self):
        out = os.path.join(self.tmp, "m.html")
        rc, text = self.run_main(build_map.main, ["--preset", "banks", "--out", out])
        self.assertEqual(rc, 0)
        self.assertNotIn("accounts placed", text)

    def test_list(self):
        rc, text = self.run_main(build_map.main, ["--list"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(text.strip().splitlines()), 5)

    def test_tiles_need_a_credit_line(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            build_map.main(["--preset", "banks", "--out", os.path.join(self.tmp, "m.html"),
                            "--tiles", "https://tiles.example.com/{z}/{x}/{y}.png"])

    def test_rank_writes_a_csv(self):
        out = os.path.join(self.tmp, "ranked.csv")
        rc, text = self.run_main(rank.main, ["--preset", "software-it", "--accounts", ACCOUNTS, "--top", "3", "--csv", out])
        self.assertEqual(rc, 0)
        self.assertIn("   1  Toronto CMA, ON", text)
        with open(out, encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 1 + 150 + 41)
        self.assertTrue(lines[1].startswith('"United States: establishments with paid employees (Census County Business '
                                            'Patterns, 2023)",1,"New York-Newark-Jersey City, NY-NJ Metro Area",US,12227'))
        self.assertTrue(lines[151].startswith('"Canada: business locations with employees (Statistics Canada, June 2026)",'
                                              '1,"Toronto CMA, ON",CA,16164'))

    def test_fetch_lists_without_downloading(self):
        rc, text = self.run_main(fetch_public_data.main, ["--preset", "hospitals", "--out", self.tmp])
        self.assertEqual(rc, 0)
        # CMS file, Statistics Canada zip, and four place files: metro areas, counties, towns, Canadian names
        self.assertEqual(text.count("would fetch"), 6)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_fetch_downloads_each_file_once(self):
        calls = []

        def opener(req, timeout):
            calls.append(req.full_url)
            return FakeResponse(b"invented bytes")
        rc, _ = self.run_main(fetch_public_data.main, ["--preset", "banks", "--out", self.tmp, "--download"], opener=opener)
        self.assertEqual(rc, 0)
        # CBP zip, Statistics Canada zip, metro areas, towns, Canadian names
        self.assertEqual(len(calls), 5)
        self.assertEqual(len(set(calls)), 5)
        with open(os.path.join(self.tmp, "SOURCES.json"), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["files"]), 5)
        rc, text = self.run_main(fetch_public_data.main, ["--preset", "banks", "--out", self.tmp, "--download"], opener=opener)
        self.assertEqual(len(calls), 5)
        self.assertEqual(text.count("have "), 5)
