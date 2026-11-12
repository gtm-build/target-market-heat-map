"""Build the heat map page for one target market.

    python build_map.py --preset software-it
    python build_map.py --preset hospitals --accounts my-accounts.csv
    python build_map.py --preset fintech --data data/full --accounts my-accounts.csv --out out/fintech.html
    python build_map.py --list

Without --data it reads the small extracts in data/, which hold part of each public file (see the
README). With --data it reads the full public files that fetch_public_data.py downloads.
"""
import argparse
import os
import sys

from marketmap import page, preset

HERE = os.path.dirname(os.path.abspath(__file__))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preset", help="preset name (a file in presets/) or the path of a preset file")
    ap.add_argument("--list", action="store_true", help="list the presets and stop")
    ap.add_argument("--accounts", help="your account list (CSV: id, company, city, region; optional segment, domain, lat, lon, note)")
    ap.add_argument("--data", help="folder with the full public files (default: the committed extracts)")
    ap.add_argument("--out", help="page to write (default out/<preset>.html)")
    ap.add_argument("--reach-km", type=int, default=50, help="accounts this close to a metro point count for it (default 50)")
    ap.add_argument("--cluster-km", type=int, default=15, help="distance that makes a cluster of accounts (default 15)")
    ap.add_argument("--title", help="page title (default: the preset title)")
    ap.add_argument("--tiles", help="map tile address with {z}, {x} and {y} (default: OpenStreetMap)")
    ap.add_argument("--tiles-attribution", help="credit line your tile provider asks for (needed with --tiles)")
    ap.add_argument("--built", help="date printed on the page (default today)")
    a = ap.parse_args(argv)

    if a.list:
        for name in preset.available():
            p = preset.load(name)
            print(f'{name:<14} {p["title"]}: ' + "; ".join(f'{s["country"]} {s["publisher"]}' for s in p["sources"]))
        return 0
    if not a.preset:
        ap.error("pass --preset (or --list to see them)")
    tiles = None
    if a.tiles:
        if not a.tiles_attribution:
            ap.error("--tiles needs --tiles-attribution")
        tiles = {"url": a.tiles, "attribution": a.tiles_attribution, "max_zoom": 18}
    p = preset.load(a.preset)
    out = a.out or os.path.join(HERE, "out", p["name"] + ".html")
    d = page.build(p, out, a.data, a.accounts, a.reach_km, a.cluster_km, a.built, tiles, a.title)
    for s in d["summary"]:
        print(f'{s["id"]}: rows {s["rows"]}, counted {s["counted"]}, in metro areas {s["in_areas"]}, '
              f'outside {s["outside"]}, not matched {s["unmatched"]}')
    for g in d["groups"]:
        top = "; ".join(f'{x["name"]} {x["count"]}' for x in g["areas"][:3])
        print(f'{g["name"]}: {len(g["areas"])} metro areas. Top: {top}')
    if a.accounts:
        print(f'accounts placed {len(d["accounts"])}, not placed {len(d["unplaced"])}, clusters {len(d["clusters"])}')
    for line in d["unplaced"] + d["notes"]:
        print("  note:", line)
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
