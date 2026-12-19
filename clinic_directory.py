"""Offline clinic directory. No geocoding requests or storage of visitor locations."""
import gzip
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "clinic_data"
CATEGORIES = {"clinic", "doctor", "hospital"}


def simplify(value):
    normalized = unicodedata.normalize("NFKD", value.casefold()).translate(str.maketrans("يك", "یک"))
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in normalized if not unicodedata.combining(c))))


@lru_cache(maxsize=1)
def locations():
    with gzip.open(DATA / "pakistan_towns_geonames.json.gz", "rt", encoding="utf-8") as f:
        rows = json.load(f)
    return [(row, tuple(simplify(x) for x in [row[1], *row[2].split("|")] if x)) for row in rows]


TOWN_ALIASES = {simplify(key): simplify(value) for key, value in {
    "ایبٹ آباد": "Abbottabad", "سرگودھا": "Sargodha", "اسلام آباد": "Islamabad",
    "راولپنڈی": "Rawalpindi", "لاہور": "Lahore", "کراچی": "Karachi",
    "پشاور": "Peshawar", "کوئٹہ": "Quetta", "ملتان": "Multan",
    "حیدرآباد": "Hyderabad", "فیصل آباد": "Faisalabad", "مٹھی": "Mithi",
}.items()}


def find_towns(query):
    normalized = simplify(query[:90])
    normalized = TOWN_ALIASES.get(normalized, normalized)
    if len(normalized) < 2:
        return []
    hits = []
    for row, names in locations():
        if normalized in names:
            rank = 0
        elif len(normalized) >= 3 and any(name.startswith(normalized) for name in names):
            rank = 1
        else:
            continue
        hits.append((rank, -row[7], row[1], row[0], row))
    return [hit[-1] for hit in sorted(hits)[:8]]


@lru_cache(maxsize=1)
def clinic_snapshot():
    with gzip.open(DATA / "pakistan_health_osm.json.gz", "rt", encoding="utf-8") as f:
        snapshot = json.load(f)
    return snapshot["source_date"], tuple(snapshot["records"])


def valid_position(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError, OverflowError):
        return None
    return (round(lat, 2), round(lon, 2)) if 23 <= lat <= 38 and 60 <= lon <= 80 else None


def distance_km(lat, lon, other_lat, other_lon):
    rad = math.radians
    a = math.sin(rad(other_lat - lat) / 2)**2
    a += math.cos(rad(lat)) * math.cos(rad(other_lat)) * math.sin(rad(other_lon - lon) / 2)**2
    return 12742 * math.asin(math.sqrt(min(1, a)))


def nearest_clinics(origin, radius, categories, *, records=None, limit=12):
    if records is None:
        records = clinic_snapshot()[1]
    lat, lon = origin
    ranked = []
    for ident, name, y, x, kind, phone in records:
        if kind not in categories or abs(lat - y) > radius / 109 or abs(lon - x) > radius / 82:
            continue
        km = distance_km(lat, lon, y, x)
        if km <= radius:
            ranked.append((km, ident, name, y, x, kind, phone))
    ranked.sort(key=lambda row: (row[0], not bool(row[-1]), row[1]))
    distinct = []
    for row in ranked:
        if any(simplify(row[2]) == simplify(old[2]) and distance_km(row[3], row[4], old[3], old[4]) < .2
               for old in distinct):
            continue
        distinct.append(row)
        if len(distinct) >= limit:
            break
    return distinct
