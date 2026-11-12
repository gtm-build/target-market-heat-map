"""Print the ranked metro areas for one target market, or write them to a CSV.

    python rank.py --preset banks
    python rank.py --preset software-it --accounts my-accounts.csv --top 25
    python rank.py --preset colleges --data data/full --csv out/colleges-ranked.csv

Each country gets its own list, ranked by its own public count: the US and Canadian agencies do not
count the same way, so their numbers are never ranked together. Next to each metro area: your accounts
within --reach-km of its point. A metro area with a high count and few of your accounts is a gap in
your list.
"""
import argparse
import csv
import os
import sys

from marketmap import collect, preset


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preset", required=True, help="preset name (a file in presets/) or the path of a preset file")
    ap.add_argument("--accounts", help="your account list (CSV)")
    ap.add_argument("--data", help="folder with the full public files (default: the committed extracts)")
    ap.add_argument("--reach-km", type=int, default=50)
    ap.add_argument("--top", type=int, default=20, help="rows to print per list (default 20)")
    ap.add_argument("--csv", help="also write every ranked row to this CSV")
    a = ap.parse_args(argv)
    p = preset.load(a.preset)
    d = collect.collect(p, preset.resolve(p, a.data), a.accounts, a.reach_km)
    for g in d["groups"]:
        print(f'\n{p["title"]}. {g["name"]}: {len(g["areas"])} metro areas, ranked within this list only')
        print(f'{"#":>4}  {"Metro area":<58}{"Count":>9}{"Accounts":>10}')
        for i, x in enumerate(g["areas"][:a.top], 1):
            print(f'{i:>4}  {x["name"][:57]:<58}{x["count"]:>9}{x["accounts_near"]:>10}')
    print(f'\nCount: the public count ({"; ".join(g["unit"][1] for g in d["groups"])}). '
          f'Accounts: your accounts within {a.reach_km} km of the metro point.')
    for line in d["unplaced"] + d["notes"]:
        print("  note:", line)
    if a.csv:
        os.makedirs(os.path.dirname(os.path.abspath(a.csv)), exist_ok=True)
        with open(a.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["group", "rank", "metro_area", "country", "public_count", "unit", "accounts_near", "lat", "lon"])
            for g in d["groups"]:
                for i, x in enumerate(g["areas"], 1):
                    w.writerow([g["name"], i, x["name"], x["country"], x["count"], g["unit"][1], x["accounts_near"], x["lat"], x["lon"]])
        print("wrote", a.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
