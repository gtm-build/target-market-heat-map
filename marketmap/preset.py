"""Presets: one small JSON settings file per industry.

A preset names its industry, its public sources, how each source is read (which rows count, which
column holds the count) and how each row maps to a place (a US metro area code, a Canadian census
metropolitan area code, a pair of coordinates or a county code). Place files (the Census gazetteer
and the Canadian names database) are named once in presets/_geography.json and shared by every
preset; a preset can add its own place files under "geography".

Paths in a preset are relative to the folder the preset file is in. Adding an industry means adding
a file: no code changes.
"""
import json
import os

from . import files

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESETS = os.path.join(REPO, "presets")
GEOGRAPHY = os.path.join(PRESETS, "_geography.json")

SOURCE_KEYS = ("id", "country", "publisher", "dataset", "page", "download", "file", "read", "as_of",
               "licence", "licence_url", "counted", "rank_group", "unit", "delimiter", "area")
LAYER_KEYS = ("id", "kind", "publisher", "dataset", "page", "download", "file", "read", "licence",
              "licence_url", "delimiter")
LAYER_KINDS = ("us_gazetteer", "us_places", "cgndb")
AREA_KINDS = {"us_metro": "us_gazetteer", "ca_cma": "cgndb"}


def available(presets_dir=PRESETS):
    """Names of the presets in a folder (every .json file except the ones starting with '_')."""
    return sorted(n[:-5] for n in os.listdir(presets_dir) if n.endswith(".json") and not n.startswith("_"))


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _with_base(entries, base):
    out = []
    for e in entries:
        e = dict(e)
        if e.get("extract"):
            e["extract_path"] = os.path.normpath(os.path.join(base, e["extract"]))
        out.append(e)
    return out


def load(name_or_path, presets_dir=PRESETS, geography=GEOGRAPHY):
    """Read a preset by name ('software-it') or by path, check it, and attach its place files."""
    path = name_or_path
    if not os.path.exists(path):
        path = os.path.join(presets_dir, name_or_path + ".json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"no preset {name_or_path!r}; presets here: {', '.join(available(presets_dir))}")
    p = _read_json(path)
    base = os.path.dirname(os.path.abspath(path))
    p["path"] = os.path.abspath(path)
    p["sources"] = _with_base(p.get("sources", []), base)
    reg = _read_json(geography) if geography and os.path.exists(geography) else {"layers": [], "accounts": []}
    layers = {l["id"]: l for l in _with_base(reg.get("layers", []), os.path.dirname(os.path.abspath(geography)))}
    for l in _with_base(p.get("geography", []), base):  # a preset's own place files win
        layers[l["id"]] = l
    p["layers"] = layers
    p["account_layers"] = p.get("account_layers", reg.get("accounts", []))
    check(p)
    return p


def check(p):
    """Refuse a preset that is missing something, with a message that names the gap."""
    where = os.path.basename(p.get("path", "preset"))
    for k in ("name", "title", "sources"):
        if not p.get(k):
            raise ValueError(f"{where}: missing {k!r}")
    for l in p["layers"].values():
        miss = [k for k in LAYER_KEYS if k not in l]
        if miss:
            raise ValueError(f"{where}: place file {l.get('id')!r} is missing {', '.join(miss)}")
        if l["kind"] not in LAYER_KINDS:
            raise ValueError(f"{where}: place file {l['id']!r} has kind {l['kind']!r}; use one of {', '.join(LAYER_KINDS)}")
    units, countries = {}, {}
    ids = set()
    for s in p["sources"]:
        miss = [k for k in SOURCE_KEYS if k not in s]
        if miss:
            raise ValueError(f"{where}: source {s.get('id')!r} is missing {', '.join(miss)}")
        if s["id"] in ids:
            raise ValueError(f"{where}: source id {s['id']!r} is used twice")
        ids.add(s["id"])
        a = s["area"]
        if a.get("kind") not in AREA_KINDS:
            raise ValueError(f"{where}: source {s['id']!r} area kind must be one of {', '.join(AREA_KINDS)}")
        _need_layer(p, where, s["id"], a.get("layer"), AREA_KINDS[a["kind"]])
        pt = s.get("point")
        if pt:
            if "county" in pt:
                _need_layer(p, where, s["id"], pt.get("layer"), "us_gazetteer")
            elif not ("lat" in pt and "lon" in pt):
                raise ValueError(f"{where}: source {s['id']!r} point needs lat and lon columns, or county columns and a layer")
        if not (isinstance(s["unit"], list) and len(s["unit"]) == 2):
            raise ValueError(f"{where}: source {s['id']!r} unit must be [singular, plural]")
        if units.setdefault(s["rank_group"], s["unit"]) != s["unit"]:
            raise ValueError(f"{where}: sources in rank group {s['rank_group']!r} must share one unit")
        if countries.setdefault(s["rank_group"], s["country"]) != s["country"]:
            raise ValueError(f"{where}: rank group {s['rank_group']!r} mixes countries; the US and Canadian "
                             f"counts are not comparable, so give each country its own rank group")
    for lid in p["account_layers"]:
        if lid not in p["layers"]:
            raise ValueError(f"{where}: account place file {lid!r} is not defined")


def _need_layer(p, where, sid, lid, kind):
    if lid not in p["layers"]:
        raise ValueError(f"{where}: source {sid!r} names place file {lid!r}, which is not defined")
    if p["layers"][lid]["kind"] != kind:
        raise ValueError(f"{where}: source {sid!r} needs a place file of kind {kind!r}, {lid!r} is {p['layers'][lid]['kind']!r}")


def layers_used(p):
    """Ids of the place files this preset needs, in a fixed order."""
    out = []
    for s in p["sources"]:
        for lid in (s["area"]["layer"], (s.get("point") or {}).get("layer")):
            if lid and lid not in out:
                out.append(lid)
    for lid in p["account_layers"]:
        if lid not in out:
            out.append(lid)
    return out


def resolve(p, data_dir=None):
    """Path of every file the preset reads: the committed extract, or the full file in data_dir.

    Returns {source or place file id: path}. A missing file stops the build with a message.
    """
    out = {}
    entries = [(s["id"], s) for s in p["sources"]] + [(lid, p["layers"][lid]) for lid in layers_used(p)]
    for eid, e in entries:
        if data_dir:
            path = files.find(data_dir, e["file"], e.get("download", ""))
            hint = f"run: python fetch_public_data.py --preset {p['name']} --download --out {data_dir}"
        else:
            path = e.get("extract_path")
            path = path if path and os.path.exists(path) else None
            hint = "the preset names no extract that exists; pass --data with the full files"
        if not path:
            if eid in p["account_layers"] and eid not in [s["area"]["layer"] for s in p["sources"]]:
                continue  # towns for your accounts are optional: accounts with lat and lon still work
            raise FileNotFoundError(f"{e['file']} for {eid!r} not found ({hint})")
        out[eid] = path
    return out
