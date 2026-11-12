"""Points and names for places: Census gazetteer files for US metro areas, counties and towns, and the
Canadian Geographical Names Database for Canadian towns. Every point says where it came from.
Nothing here calls a geocoding service."""
import math
import re
import unicodedata

from . import files

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming", "PR": "Puerto Rico",
}
CA_PROVINCES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NT": "Northwest Territories", "NU": "Nunavut",
    "ON": "Ontario", "PE": "Prince Edward Island", "QC": "Quebec", "SK": "Saskatchewan", "YT": "Yukon",
}
# Statistics Canada CMA codes: the first digit of the three-digit code gives the province.
CMA_PROVINCE = {"0": "NL", "1": "PE", "2": "NS", "3": "NB", "4": "QC", "5": "ON", "6": "MB",
                "7": "SK", "8": "AB", "9": "BC"}
# The word the Census adds after a town name ("Austin city", "Nashville-Davidson metropolitan government (balance)").
_PLACE_KIND = re.compile(
    r"\s+(city and borough|consolidated government|metro government|metropolitan government|unified government|"
    r"urban county|city|town|village|borough|municipality|township|plantation|corporation|comunidad|"
    r"zona urbana|CDP)(\s+\(balance\))?$")
# Canadian Geographical Names Database codes for towns and cities.
CGNDB_TOWN_CODES = ("CITY", "TOWN", "VILG", "MUN1")
# Two names-database records of one town name closer than this are the same town, entered twice.
SAME_TOWN_KM = 25
EARTH_KM = 6371.0


def fold(text):
    """Lower case, accents removed, so 'Montréal' and 'Montreal' match."""
    t = unicodedata.normalize("NFKD", text)
    return "".join(c for c in t if not unicodedata.combining(c)).lower().strip()


def country_of(region):
    if region in US_STATES:
        return "US"
    if region in CA_PROVINCES:
        return "CA"
    return None


def km(lat1, lon1, lat2, lon2):
    """Straight-line distance in kilometres (haversine). The cosine of a latitude is written as
    1 - 2 sin^2(x/2), which is the same number."""
    r = math.radians
    c1 = 1 - 2 * math.sin(r(lat1) / 2) ** 2
    c2 = 1 - 2 * math.sin(r(lat2) / 2) ** 2
    h = math.sin(r(lat2 - lat1) / 2) ** 2 + c1 * c2 * math.sin(r(lon2 - lon1) / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(min(1.0, h)))


def town_key(name):
    """'Austin city' -> 'austin'."""
    return fold(_PLACE_KIND.sub("", name.strip()))


def gazetteer(path, delimiter, member=None):
    """A Census gazetteer file (metro areas, counties or towns) as {GEOID: {name, lat, lon, ...}}."""
    out = {}
    for r in files.rows(path, delimiter, member):
        out[r["GEOID"]] = {"name": r["NAME"], "lat": float(r["INTPTLAT"]), "lon": float(r["INTPTLONG"]),
                           "usps": r.get("USPS", ""), "funcstat": r.get("FUNCSTAT", "")}
    return out


class UsTowns:
    """US towns from the Census gazetteer place file."""

    def __init__(self, places, label):
        self.label = label
        self.by_key = {}
        for geoid, p in places.items():
            self.by_key.setdefault((p["usps"], town_key(p["name"])), []).append(p)

    def find(self, city, region):
        hits = self.by_key.get((region, town_key(city)), [])
        if len(hits) > 1:
            # a town and a census-designated place can share a name: keep the active government
            active = [h for h in hits if h["funcstat"] == "A"]
            hits = active if len(active) == 1 else hits
        if not hits:
            return None, "not in the Census place file"
        if len(hits) > 1:
            return None, "more than one Census place has this name: " + "; ".join(h["name"] for h in hits)
        h = hits[0]
        return {"lat": h["lat"], "lon": h["lon"], "placed_by": "Census internal point of " + h["name"],
                "source": self.label}, ""


class CanadianNames:
    """Canadian towns from the Canadian Geographical Names Database (CGNDB)."""

    def __init__(self, rows, label):
        self.label = label
        self.by_key = {}
        for r in rows:
            if r.get("Concise Code") in CGNDB_TOWN_CODES:
                self.by_key.setdefault((r["Province - Territory"], fold(r["Geographical Name"])), []).append(r)

    def find(self, city, region):
        province = CA_PROVINCES.get(region)
        hits = self.by_key.get((province, fold(city)), [])
        if not hits:
            return None, "not in the Canadian Geographical Names Database as a town or city"
        pts = [(float(h["Latitude"]), float(h["Longitude"])) for h in hits]
        if any(km(*pts[0], *p) > SAME_TOWN_KM for p in pts[1:]):
            # far apart: a single city record wins (a county of the same name sits elsewhere);
            # with no single city the name is too vague to place
            cities = [h for h in hits if h["Concise Code"] == "CITY"]
            if len(cities) != 1:
                return None, f"{len(hits)} towns of this name in {province}, more than {SAME_TOWN_KM} km apart"
            hits = cities
        h = sorted(hits, key=lambda x: (x["Concise Code"] != "CITY", x["CGNDB ID"]))[0]
        return {"lat": float(h["Latitude"]), "lon": float(h["Longitude"]),
                "placed_by": f'CGNDB point of {h["Geographical Name"]} ({h["Generic Term"]}, {h["CGNDB ID"]})',
                "source": self.label}, ""


def cma_point(names, cma_name, cma_code):
    """A point for a Canadian census metropolitan area: the names-database point of its first-named
    town ('Kitchener - Cambridge - Waterloo' -> Kitchener). Returns (hit, reason, region)."""
    region = CMA_PROVINCE.get(cma_code[-3:][:1], "")
    if names is None:
        return None, "no Canadian names file loaded", region
    first = cma_name.split(" - ")[0].strip()
    hit, reason = names.find(first, region)
    return hit, reason, region
