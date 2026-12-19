"""Build two independent, attributed datasets. Build dependency: osmium."""
import csv
import gzip
import json
import math
import re
import sys
from pathlib import Path

import osmium


def clean(value, length):
    return " ".join((value or "").split())[:length]


def listed_phone(value):
    for part in re.split(r"[;,/]", value or ""):
        if re.fullmatch(r"\+?[0-9(). -]{7,25}", part.strip()):
            digits = re.sub(r"[() .-]", "", part.strip())
            if 7 <= len(digits.lstrip("+")) <= 15 and digits.lstrip("+").strip("0"):
                return digits
    return ""


class Clinics:
    def __init__(self):
        self.records = {}

    def capture(self, key, tags, lat, lon):
        name = clean(tags.get("name") or tags.get("name:en") or tags.get("name:ur"), 130)
        if not name or not (23 <= lat <= 38 and 60 <= lon <= 80):
            return
        if any(tags.get(k) for k in ("disused", "abandoned", "construction")):
            return
        if tags.get("amenity") == "clinic" or tags.get("healthcare") == "clinic":
            category = "clinic"
        elif tags.get("amenity") == "doctors" or tags.get("healthcare") in {"doctor", "doctors"}:
            category = "doctor"
        elif tags.get("amenity") == "hospital" or tags.get("healthcare") == "hospital":
            category = "hospital"
        else:
            return
        phone = listed_phone(tags.get("contact:phone")) or listed_phone(tags.get("phone"))
        self.records[key] = [key, name, round(lat, 5), round(lon, 5), category, phone]

    def scan(self, source):
        tags = (("amenity", "clinic"), ("amenity", "doctors"), ("amenity", "hospital"),
                ("healthcare", "clinic"), ("healthcare", "doctor"), ("healthcare", "doctors"),
                ("healthcare", "hospital"))

        def tagged(kind):
            return osmium.FileProcessor(source, kind).with_filter(osmium.filter.TagFilter(*tags))

        relations = {r.id: (dict(r.tags), [m.ref for m in r.members if m.type == "w" and m.role in ("", "outer")])
                     for r in tagged(osmium.osm.RELATION) if r.tags.get("type") == "multipolygon"}
        ways = {w.id: (dict(w.tags), [n.ref for n in w.nodes]) for w in tagged(osmium.osm.WAY)}
        outer_ids = {ref for _, refs in relations.values() for ref in refs}
        outer_nodes = {}
        if outer_ids:
            for w in osmium.FileProcessor(source, osmium.osm.WAY).with_filter(osmium.filter.IdFilter(outer_ids)):
                outer_nodes[w.id] = [n.ref for n in w.nodes]
        nodes_needed = {n for _, refs in ways.values() for n in refs}
        nodes_needed.update(n for refs in outer_nodes.values() for n in refs)
        locs = {}
        for n in osmium.FileProcessor(source, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(nodes_needed)):
            if n.location.valid():
                locs[n.id] = n.location.lat, n.location.lon
        for n in tagged(osmium.osm.NODE):
            if n.location.valid():
                self.capture(f"node/{n.id}", dict(n.tags), n.location.lat, n.location.lon)

        def center(key, tags, refs):
            points = [locs[r] for r in set(refs) if r in locs]
            if points:
                self.capture(key, tags, *[sum(x) / len(points) for x in zip(*points)])

        for ident, (tags, refs) in ways.items():
            center(f"way/{ident}", tags, refs)
        for ident, (tags, refs) in relations.items():
            center(f"relation/{ident}", tags, [n for ref in refs for n in outer_nodes.get(ref, [])])


def write_gz(path, data):
    path.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0))


def places(source_dir):
    records = []
    for path in sorted(Path(source_dir).glob("pk-places-*.csv.gz")):
        with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
            for ident, name, aliases, lat, lon, region, district, category, population in csv.reader(f):
                if category != "P" or int(population) < 700:
                    continue
                if not all(map(math.isfinite, (float(lat), float(lon)))):
                    continue
                records.append([ident, name, aliases[:300], round(float(lat), 4), round(float(lon), 4),
                                clean(region, 60), clean(district, 70), int(population)])
    if len(records) < 300:
        raise ValueError("Unexpectedly small places file")
    return records


if __name__ == "__main__":
    source, place_dir, target = sys.argv[1:]
    target = Path(target)
    with osmium.io.Reader(source) as reader:
        date = reader.header().get("osmosis_replication_timestamp")
    if not date:
        raise ValueError("Snapshot timestamp missing")
    scanner = Clinics()
    scanner.scan(source)
    if len(scanner.records) < 500:
        raise ValueError("Unexpectedly small clinic extract")
    data = list(scanner.records.values())
    write_gz(target / "pakistan_health_osm.json.gz", {"source_date": date[:10], "records": data})
    locations = places(place_dir)
    write_gz(target / "pakistan_towns_geonames.json.gz", locations)
    print(len(data), "health listings;", len(locations), "towns;", date)
