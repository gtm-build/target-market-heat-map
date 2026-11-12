import json
import os
import re
import shutil
import tempfile

from marketmap import page, preset
from tests.base import ACCOUNTS, EXAMPLE, REPO, GuardedTestCase


def page_data(html):
    m = re.search(r"const D = (\{.*?\});\n", html, re.S)
    return json.loads(m.group(1))


class Page(GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)
        super().tearDown()

    def test_example_page_is_what_the_builder_makes(self):
        out = os.path.join(self.tmp, "map.html")
        page.build(preset.load("software-it"), out, accounts_path=ACCOUNTS, built="2026-11-11")
        with open(out, encoding="utf-8") as a, open(EXAMPLE, encoding="utf-8") as b:
            self.assertEqual(a.read(), b.read())

    def test_example_shows_two_lists_and_two_glows(self):
        with open(EXAMPLE, encoding="utf-8") as f:
            d = page_data(f.read())
        self.assertEqual([g["country"] for g in d["groups"]], ["US", "CA"])
        for g in d["groups"]:
            self.assertEqual({a["country"] for a in g["areas"]}, {g["country"]})
        self.assertEqual(d["groups"][0]["areas"][0]["name"], "New York-Newark-Jersey City, NY-NJ Metro Area")
        self.assertEqual(d["groups"][1]["areas"][0]["name"], "Toronto CMA, ON")
        # each glow is scaled to its own country's counts
        self.assertEqual([(h["country"], h["max"]) for h in d["heat_layers"]], [("US", 2687), ("CA", 2532)])
        self.assertEqual({h["country"] for h in d["heat"]}, {"US", "CA"})
        self.assertEqual(len(d["accounts"]), 26)
        self.assertEqual(len(d["sources"]), 5)  # two count files and three place files
        self.assertEqual(len(d["notices"]), 3)  # Census, Statistics Canada, the Canadian names licence
        self.assertTrue(any(n.startswith("Adapted from Statistics Canada") for n in d["notices"]))
        self.assertTrue(d["tiles"]["url"].startswith("https://tile.openstreetmap.org/"))

    def test_example_accounts_use_reserved_example_domains(self):
        with open(EXAMPLE, encoding="utf-8") as f:
            d = page_data(f.read())
        for a in d["accounts"]:
            self.assertTrue(a["domain"].endswith(".example"), a["domain"])
            self.assertEqual(a["note"], "Invented sample account")

    def test_an_account_name_cannot_end_the_script(self):
        p = os.path.join(self.tmp, "accounts.csv")
        with open(p, "w", encoding="utf-8") as w:
            w.write('id,company,city,region,lat,lon\nx-1,"</script><img src=x onerror=alert(1)>",Testtown,XX,40.5,-90.5\n')
        out = os.path.join(self.tmp, "map.html")
        page.build(preset.load("software-it"), out, accounts_path=p, built="2026-11-11")
        with open(out, encoding="utf-8") as f:
            html = f.read()
        with open(page.TEMPLATE, encoding="utf-8") as f:
            template = f.read()
        self.assertEqual(html.count("</script>"), template.count("</script>"))
        self.assertNotIn("<img src=x", html)
        self.assertEqual(page_data(html)["accounts"][0]["company"], "</script><img src=x onerror=alert(1)>")

    def test_only_the_map_library_and_tiles_come_from_outside(self):
        with open(page.TEMPLATE, encoding="utf-8") as f:
            t = f.read()
        loaded = re.findall(r'<(?:script|link)[^>]+(?:src|href)="(https?://[^"]+)"', t)
        self.assertEqual(sorted(loaded), [
            "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css",
            "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js",
            "https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js",
        ])
        self.assertNotIn("url(http", t)
        self.assertNotIn("fetch(", t)
        self.assertNotIn("XMLHttpRequest", t)

    def test_no_em_dash_anywhere(self):
        dash = chr(0x2014)
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [x for x in dirs if x not in (".git", "__pycache__", "out")]
            for n in files:
                if n.endswith((".py", ".md", ".html", ".csv", ".txt", ".json")):
                    with open(os.path.join(root, n), encoding="utf-8") as f:
                        self.assertNotIn(dash, f.read(), n)

    def test_readme_table_has_every_preset(self):
        with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for name in preset.available():
            p = preset.load(name)
            self.assertIn(f'| {p["title"]} |', readme, name)
            for s in p["sources"]:
                self.assertIn(s["page"], readme, s["id"])
