"""Download the full public files one preset reads.

Without --download it only lists the files and where they would go. With --download it fetches each
file once (a file already in the folder is skipped) and writes SOURCES.json in that folder, with the
address and the date each file was read.

    python fetch_public_data.py --preset hospitals                  # list only
    python fetch_public_data.py --preset hospitals --download       # fetch into data/full
    python build_map.py --preset hospitals --data data/full

Some files are large: the Statistics Canada business counts zip is about 18 MB and holds a 189 MB
CSV. The Census, Statistics Canada and NCES files are zips; the readers open them as they are.
"""
import argparse
import datetime
import json
import os
import sys
import urllib.request

from marketmap import preset

HERE = os.path.dirname(os.path.abspath(__file__))


def targets(p):
    """(id, download address, title, publisher) for every file the preset reads, each address once."""
    out, seen = [], set()
    entries = [(s["id"], s) for s in p["sources"]] + [(lid, p["layers"][lid]) for lid in preset.layers_used(p)]
    for eid, e in entries:
        if e["download"] in seen:
            continue
        seen.add(e["download"])
        out.append((eid, e["download"], e["dataset"], e["publisher"]))
    return out


def main(argv=None, opener=urllib.request.urlopen):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preset", required=True, help="preset name or path")
    ap.add_argument("--out", default=os.path.join(HERE, "data", "full"), help="folder for the downloads")
    ap.add_argument("--download", action="store_true", help="fetch the files (without it, list only)")
    ap.add_argument("--user-agent", default="target-market-heat-map", help="sent with each request")
    a = ap.parse_args(argv)
    p = preset.load(a.preset)

    manifest_path = os.path.join(a.out, "SOURCES.json")
    manifest = {"files": []}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            manifest = json.load(f)
    known = {m["url"]: m for m in manifest["files"]}

    for eid, url, title, publisher in targets(p):
        target = os.path.join(a.out, url.rstrip("/").rsplit("/", 1)[1])
        if not a.download:
            print(f"would fetch {url}\n   -> {target}")
            continue
        os.makedirs(a.out, exist_ok=True)
        if os.path.exists(target):
            print(f"have  {target}")
            continue
        print(f"fetch {url}", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": a.user_agent})
        with opener(req, timeout=600) as r, open(target + ".part", "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(target + ".part", target)
        known[url] = {"title": title, "publisher": publisher, "url": url, "read": datetime.date.today().isoformat()}
    if a.download:
        manifest["files"] = sorted(known.values(), key=lambda m: m["url"])
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=1)
        print(f"wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
