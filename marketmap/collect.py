"""Read a preset's public files, count them by metro area, place your accounts, and rank.

Every row that is read either counts in a metro area, counts as outside any metro area, or is named
with the reason it could not be placed. Nothing is dropped without a line saying so.
"""
import collections
import csv
import re

from . import files, geo

ACCOUNT_COLUMNS = ("id", "company", "city", "region")
COUNTRY_ORDER = {"US": 0, "CA": 1}
COUNTRY_NAMES = {"US": "United States", "CA": "Canada"}


def load_layers(p, paths):
    """The place files a preset uses, read once each: {id: object}."""
    out = {}
    for lid, path in paths.items():
        l = p["layers"].get(lid)
        if not l:
            continue
        member = l["file"]
        if l["kind"] == "us_gazetteer":
            out[lid] = geo.gazetteer(path, l["delimiter"], member)
        elif l["kind"] == "us_places":
            out[lid] = geo.UsTowns(geo.gazetteer(path, l["delimiter"], member), l["dataset"])
        elif l["kind"] == "cgndb":
            out[lid] = geo.CanadianNames(list(files.rows(path, l["delimiter"], member)), l["dataset"])
    return out


def read_source(src, path):
    """The rows of one source that pass its filters."""
    for r in files.rows(path, src["delimiter"], src["file"], src.get("read_errors", "strict")):
        if files.passes(r, src.get("filters", [])):
            yield r


def _area(src, r, layers):
    """Where a row counts: ('area', key, info), ('outside', None, None) or ('unmatched', label, None)."""
    a = src["area"]
    code = r.get(a["code"], "").strip()
    if a["kind"] == "us_metro":
        if not code or (a.get("outside") and re.match(a["outside"], code)):
            return "outside", None, None
        m = layers[a["layer"]].get(code)
        if not m:
            return "unmatched", f"metro area code {code} is not in the metro area file", None
        return "area", ("US", code), {"name": m["name"], "lat": m["lat"], "lon": m["lon"], "country": "US"}
    # ca_cma
    name = r.get(a.get("name", "GEO"), code)
    hit, reason, region = geo.cma_point(layers.get(a["layer"]), name, code)
    if not hit:
        return "unmatched", f"{name} CMA, {region}: {reason}", None
    return "area", ("CA", code), {"name": f"{name} CMA, {region}", "lat": hit["lat"], "lon": hit["lon"], "country": "CA"}


def _point(src, r, layers):
    """A point for one row when the source carries its own (coordinates or a county code)."""
    pt = src["point"]
    if "county" in pt:
        state_col, county_col = pt["county"]
        fips = r.get(state_col, "").strip().zfill(2) + r.get(county_col, "").strip().zfill(3)
        c = layers[pt["layer"]].get(fips)
        return (c["lat"], c["lon"]) if c else None
    try:
        lat, lon = float(r[pt["lat"]]), float(r[pt["lon"]])
    except (ValueError, KeyError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None
    return lat, lon


def count_sources(p, paths, layers):
    """Public counts for the preset: heat points, areas by rank group, notes, and a summary per source."""
    heat = {}
    areas = {}
    notes, summary = [], []
    for src in p["sources"]:
        one, many = src["unit"]
        s = {"id": src["id"], "rows": 0, "counted": 0, "in_areas": 0, "outside": 0, "unmatched": 0, "no_point": 0}
        unmatched = collections.Counter()
        for r in read_source(src, paths[src["id"]]):
            s["rows"] += 1
            n = files.number(r[src["count"]]) if src.get("count") else 1
            if n <= 0:
                continue
            s["counted"] += n
            kind, key, info = _area(src, r, layers)
            if kind == "area":
                a = areas.setdefault((src["rank_group"], key), dict(info, count=0, group=src["rank_group"]))
                a["count"] += n
                s["in_areas"] += n
            elif kind == "outside":
                s["outside"] += n
            else:
                unmatched[key] += n
                s["unmatched"] += n
            pt = _point(src, r, layers) if src.get("point") else ((info["lat"], info["lon"]) if info else None)
            if pt is None:
                s["no_point"] += n
                continue
            k = (src["country"], round(pt[0], 4), round(pt[1], 4))
            h = heat.setdefault(k, {"country": k[0], "lat": k[1], "lon": k[2], "n": 0})
            h["n"] += n
        label = src["dataset"]
        if s["outside"]:
            notes.append(f"{label}: {s['outside']} {many if s['outside'] != 1 else one} outside any metro area "
                         f"(no metro code, or a code the preset marks as outside)")
        for why, n in sorted(unmatched.items()):
            notes.append(f"{label}: {why} ({n} {many if n != 1 else one})")
        if s["no_point"]:
            notes.append(f"{label}: {s['no_point']} {many if s['no_point'] != 1 else one} with no point on the map")
        summary.append(s)
    return list(heat.values()), list(areas.values()), notes, summary


def read_accounts(path):
    """Your account list. Required columns: id, company, city, region (two-letter US state or Canadian
    province code). Optional: segment, domain, lat, lon (used as given), note."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in ACCOUNT_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing column(s) {', '.join(missing)}")
        out = []
        for r in reader:
            r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
            if not r["id"]:
                continue
            r["region"] = r["region"].upper()
            r["segment"] = r.get("segment") or "account"
            out.append(r)
    ids = [r["id"] for r in out]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise ValueError(f"{path}: id used more than once: {', '.join(dupes)}")
    return out


def place_accounts(accounts, us_towns=None, ca_names=None):
    """Give every account a point. Returns (placed, unplaced); unplaced rows carry the reason."""
    placed, unplaced = [], []
    for a in accounts:
        if a.get("lat") and a.get("lon"):
            try:
                hit = {"lat": float(a["lat"]), "lon": float(a["lon"]), "placed_by": "lat and lon in your list",
                       "source": "your list"}
            except ValueError:
                unplaced.append({**a, "reason": "lat or lon is not a number"})
                continue
        else:
            country = geo.country_of(a["region"])
            finder = us_towns if country == "US" else ca_names if country == "CA" else None
            if country is None:
                hit, reason = None, f"region {a['region']!r} is not a US state or Canadian province code; give lat and lon"
            elif finder is None:
                hit, reason = None, "no town file loaded for this country; give lat and lon"
            else:
                hit, reason = finder.find(a["city"], a["region"])
            if not hit:
                unplaced.append({**a, "reason": reason})
                continue
        placed.append({**a, **hit})
    return placed, unplaced


def rank_areas(areas, accounts, reach_km):
    """Areas ranked by public count, highest first. Each gets the number of your accounts within
    reach_km of its point. Ties go to more accounts nearby, then to the name."""
    out = []
    for a in areas:
        near = sum(1 for x in accounts if geo.km(a["lat"], a["lon"], x["lat"], x["lon"]) <= reach_km)
        out.append({**a, "accounts_near": near})
    return sorted(out, key=lambda a: (-a["count"], -a["accounts_near"], a["name"]))


def clusters(accounts, radius_km, min_accounts=3, limit=8):
    """The densest groups in your list: an account with at least min_accounts accounts within
    radius_km (itself included). Cluster centres stay at least two radii apart."""
    def near(a):
        return sum(1 for b in accounts if geo.km(a["lat"], a["lon"], b["lat"], b["lon"]) <= radius_km)
    out = []
    for a in sorted(accounts, key=lambda a: (-near(a), a["id"])):
        n = near(a)
        if n < min_accounts:
            break
        if any(geo.km(a["lat"], a["lon"], c["lat"], c["lon"]) < 2 * radius_km for c in out):
            continue
        out.append({"name": f'{a["city"]}, {a["region"]}', "lat": a["lat"], "lon": a["lon"], "accounts": n})
        if len(out) == limit:
            break
    return out


def collect(p, paths, accounts_path=None, reach_km=50, cluster_km=15):
    """Everything the page and the ranked list show, as one dict."""
    layers = load_layers(p, paths)
    heat, areas, notes, summary = count_sources(p, paths, layers)
    placed, unplaced = [], []
    if accounts_path:
        lay = p["account_layers"]
        us = next((layers[l] for l in lay if isinstance(layers.get(l), geo.UsTowns)), None)
        ca = next((layers[l] for l in lay if isinstance(layers.get(l), geo.CanadianNames)), None)
        placed, unplaced = place_accounts(read_accounts(accounts_path), us, ca)
    # one ranked list per rank group, and a rank group never mixes countries (preset.check refuses it),
    # because the US and Canadian agencies do not count the same way
    groups = []
    for src in p["sources"]:
        g = src["rank_group"]
        if g in [x["name"] for x in groups]:
            continue
        groups.append({"name": g, "unit": src["unit"], "country": src["country"],
                       "areas": rank_areas([a for a in areas if a["group"] == g], placed, reach_km)})
    groups.sort(key=lambda x: COUNTRY_ORDER.get(x["country"], 9))
    segs = collections.Counter(a["segment"] for a in placed)
    return {
        "preset": p["name"],
        "reach_km": reach_km,
        "cluster_km": cluster_km,
        "heat": sorted(heat, key=lambda h: (COUNTRY_ORDER.get(h["country"], 9), h["lat"], h["lon"])),
        "groups": groups,
        "accounts": sorted(placed, key=lambda a: a["id"]),
        "unplaced": [f'{a["id"]} {a["company"]}, {a["city"]} {a["region"]}: {a["reason"]}' for a in unplaced],
        "segments": sorted(segs, key=lambda s: (-segs[s], s)),
        "clusters": clusters(placed, cluster_km),
        "notes": notes,
        "summary": summary,
    }
