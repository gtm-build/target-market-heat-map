"""Write one HTML page: the template with the preset's counts and your accounts written in."""
import datetime
import json
import os

from . import collect, preset as presets

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "template.html")
PLACEHOLDER = "/*__DATA__*/null"
LT_ESCAPE = "\\" + "u003c"  # the JSON escape for "<"

# The map tiles. OpenStreetMap's tile servers are for light use; read their tile usage policy, and
# pass --tiles with your own provider for anything more.
DEFAULT_TILES = {
    "url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    "attribution": '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    "max_zoom": 15,
}
SOURCE_FIELDS = ("publisher", "dataset", "page", "download", "read", "as_of", "licence", "licence_url",
                 "counted", "extract_note", "country")


def source_list(p, paths):
    """The Sources box: every public file the page was built from, with its licence and date read."""
    out = []
    for s in p["sources"]:
        out.append({k: s.get(k, "") for k in SOURCE_FIELDS})
    for lid in presets.layers_used(p):
        if lid in paths:
            out.append({k: p["layers"][lid].get(k, "") for k in SOURCE_FIELDS})
    return out


def notices(p, paths, data):
    """Attribution lines the publishers ask for, for each file that put something on the page."""
    used = {s["id"] for s in data["summary"] if s["counted"]}
    out = []
    for s in p["sources"]:
        if s["id"] in used and s.get("notice") and s["notice"] not in out:
            out.append(s["notice"])
    for lid in presets.layers_used(p):
        n = p["layers"][lid].get("notice")
        if lid in paths and n and n not in out:
            out.append(n)
    return out


def render(data, template=TEMPLATE):
    """The template with the data written in. Every '<' in the data is written as a JSON escape, so
    no account name or note can end the script block."""
    with open(template, encoding="utf-8") as f:
        html = f.read()
    if html.count(PLACEHOLDER) != 1:
        raise ValueError("template must hold the data placeholder exactly once")
    blob = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).replace("<", LT_ESCAPE)
    return html.replace("__TITLE__", _esc(data["title"])).replace(PLACEHOLDER, blob)


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def page_data(p, paths, accounts_path=None, reach_km=50, cluster_km=15, built=None, tiles=None, title=None):
    data = collect.collect(p, paths, accounts_path, reach_km, cluster_km)
    # one glow per country, each scaled to its own counts, so neither country looks denser because of
    # how its agency counts
    layers = []
    for country in sorted({h["country"] for h in data["heat"]}, key=lambda c: collect.COUNTRY_ORDER.get(c, 9)):
        ns = sorted(h["n"] for h in data["heat"] if h["country"] == country)
        layers.append({"country": country, "name": collect.COUNTRY_NAMES.get(country, country),
                       "max": max(ns[int(0.9 * (len(ns) - 1))], 1)})
    data.update({
        "title": title or f'{p["title"]}: target market heat map',
        "industry": p["title"],
        "description": p.get("description", ""),
        "view": p.get("view", {"lat": 43.5, "lon": -96, "zoom": 4}),
        "built": built or datetime.date.today().isoformat(),
        "tiles": tiles or DEFAULT_TILES,
        "heat_layers": layers,
        "sources": source_list(p, paths),
        "notices": notices(p, paths, data),
    })
    return data


def build(p, out_path, data_dir=None, accounts_path=None, reach_km=50, cluster_km=15, built=None, tiles=None,
          title=None):
    """Read the files, write the page, read it back. Returns the page data."""
    paths = presets.resolve(p, data_dir)
    data = page_data(p, paths, accounts_path, reach_km, cluster_km, built, tiles, title)
    html = render(data)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    with open(out_path, encoding="utf-8") as f:
        if f.read() != html:
            raise IOError(f"{out_path}: the file read back is not what was written")
    return data
