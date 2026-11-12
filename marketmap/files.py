"""Open the public files: a plain text file, or the data file inside the .zip it comes in.

Nothing here touches the network.
"""
import csv
import io
import os
import re
import zipfile


def find(folder, name, download_url=""):
    """Path of one data file in a folder, or None.

    Looks for the file by its own name first, then for the .zip it is published in (the last part of
    the download address), so a folder of untouched downloads works as it is.
    """
    p = os.path.join(folder, name)
    if os.path.exists(p):
        return p
    if download_url:
        z = os.path.join(folder, download_url.rstrip("/").rsplit("/", 1)[-1].split("?")[0])
        if z.lower().endswith(".zip") and os.path.exists(z):
            return z
    return None


def open_text(path, member=None, errors="strict"):
    """A text handle on the file, or on one member of a .zip.

    In a .zip the member is the one named `member` (any case), else the largest file, so a small
    metadata file next to the data is skipped.
    """
    if path.lower().endswith(".zip"):
        zf = zipfile.ZipFile(path)
        names = [n for n in zf.namelist() if not n.endswith("/")]
        pick = [n for n in names if member and n.rsplit("/", 1)[-1].lower() == member.lower()]
        name = pick[0] if pick else max(names, key=lambda n: zf.getinfo(n).file_size)
        return io.TextIOWrapper(zf.open(name), encoding="utf-8-sig", errors=errors, newline="")
    return open(path, encoding="utf-8-sig", errors=errors, newline="")


def rows(path, delimiter=",", member=None, errors="strict"):
    """Rows as dicts, with spaces trimmed from every key and value.

    The Census gazetteer files pad their last column with spaces, so the trim matters there.
    """
    with open_text(path, member, errors) as f:
        for r in csv.DictReader(f, delimiter=delimiter):
            yield {(k or "").strip(): (v or "").strip() for k, v in r.items() if k is not None}


def passes(row, filters):
    """True when the row passes every filter of a preset.

    A filter names a column and one test: "in" (the value is one of a list) or "regex" (the value
    matches a pattern from its start).
    """
    for f in filters:
        value = row.get(f["column"])
        if value is None:
            raise KeyError(f'column {f["column"]!r} is not in the file')
        if "in" in f and value not in f["in"]:
            return False
        if "regex" in f and not re.match(f["regex"], value):
            return False
    return True


def number(text):
    """A count from a file: '1,234' -> 1234; blank -> 0."""
    t = (text or "").replace(",", "").strip()
    return int(float(t)) if t else 0
