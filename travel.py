"""Small, user-initiated public map lookups for the QueueEase demo."""

import math
import threading
import time
import requests
from clinic_directory import valid_position, distance_km

OSRM = "https://routing.openstreetmap.de/routed-car"
OVERPASS = "https://overpass.private.coffee/api/interpreter"
_lock = threading.Lock()
_last = {}


def lookup(url, **kwargs):
    service = "overpass" if url == OVERPASS else "osrm"
    with _lock:
        now = time.monotonic()
        if now - _last.get(service, -100) < (10 if service == "overpass" else 1.1):
            raise ValueError("busy")
        _last[service] = now
    with requests.request(
        "GET",
        url,
        headers={
            "User-Agent": "QueueEase/1.0 (+https://github.com/fahadusmani9/QueueEase)"
        },
        timeout=(3, 10),
        stream=True,
        **kwargs,
    ) as response:
        response.raise_for_status()
        data = bytearray()
        for block in response.iter_content(16384):
            data.extend(block)
            if len(data) > 2000000:
                raise ValueError("size")
        import json

        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise ValueError("response")
        return payload


def hospitals(origin, radius):
    lat, lon = origin
    # Use an indexed bounding box, then enforce the exact radius locally.
    radius = min(radius, 10)
    dy = radius / 110
    dx = radius / (110 * math.cos(math.radians(lat + dy)))
    box = f"{lat-dy:.6f},{lon-dx:.6f},{lat+dy:.6f},{lon+dx:.6f}"
    query = (
        "[out:json][timeout:9];"
        f'nwr["amenity"="hospital"]["name"]({box});out center 500;'
    )
    payload = lookup(OVERPASS, params={"data": query})
    if "remark" in payload or not isinstance(payload.get("elements"), list):
        raise ValueError("incomplete")
    rows = []
    for el in payload["elements"]:
        try:
            point = el.get("center", el)
            y, x = float(point["lat"]), float(point["lon"])
            name = el["tags"]["name"]
            if (
                not isinstance(name, str)
                or not name.strip()
                or not valid_position(y, x)
                or distance_km(lat, lon, y, x) > radius
            ):
                continue
            if el["type"] not in ("node", "way", "relation"):
                continue
            rows.append(
                (
                    f"{el['type']}/{int(el['id'])}",
                    name.strip()[:120],
                    y,
                    x,
                    "hospital",
                    "",
                )
            )
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            continue
    return rows


def coords(points):
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)


def minutes(seconds):
    if type(seconds) not in (int, float) or not 0 <= seconds <= 86400:
        raise ValueError("duration")
    return max(1, math.ceil(seconds / 60))


def compare_times(origin, rows):
    points = [origin] + [row[3:5] for row in rows]
    data = lookup(
        f"{OSRM}/table/v1/driving/{coords(points)}",
        params={
            "sources": "0",
            "destinations": ";".join(map(str, range(1, len(points)))),
        },
    )
    if data.get("code") != "Ok":
        raise ValueError("matrix")
    times = data["durations"][0]
    if len(times) != len(rows):
        raise ValueError("length")
    result = {r[1]: minutes(d) for r, d in zip(rows, times) if d is not None}
    if not result:
        raise ValueError("no route")
    return result


def route(origin, destination):
    data = lookup(
        f"{OSRM}/route/v1/driving/{coords([origin,destination])}",
        params={"overview": "simplified", "geometries": "geojson", "steps": "false"},
    )
    if data.get("code") != "Ok":
        raise ValueError("route")
    first = data["routes"][0]
    line = [(float(y), float(x)) for x, y in first["geometry"]["coordinates"]]
    km = float(first["distance"]) / 1000
    if (
        not 0 <= km <= 2000
        or len(line) < 2
        or not all(valid_position(*pt) for pt in line)
    ):
        raise ValueError("geometry")
    if distance_km(*origin, *line[0]) > 2 or distance_km(*destination, *line[-1]) > 2:
        raise ValueError("road too far")
    return km, minutes(first["duration"]), line


def rough_minutes(km):
    return max(1, math.ceil(km * 1.3 / 25 * 60))


def navigation(point):
    return f"https://www.google.com/maps/dir/?api=1&destination={point[0]:.6f},{point[1]:.6f}&travelmode=driving"
