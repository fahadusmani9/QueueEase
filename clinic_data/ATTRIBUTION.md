# Clinic directory data

- `pakistan_health_osm.json.gz`: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), from the [Geofabrik Pakistan extract](https://download.geofabrik.de/asia/pakistan.html). This derived dataset is available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Its snapshot date is in the JSON header. The fields are OSM element reference, facility name, mapped coordinates, type, and a publicly tagged telephone number when present. Phone numbers, current operations and schedules are not independently verified. Points for areas are approximate.
- `pakistan_towns_geonames.json.gz`: a modified subset of the [GeoNames Pakistan Gazetteer](https://download.geonames.org/export/dump/PK.zip), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The input as prepared for the town index was downloaded December 17, 2026. This file selects named populated places with a recorded population of at least 700 and includes alternate names, coordinates and region labels. It does not cover every village.
- The fictional QueueEase roster and wait example are separate. Do not associate them with any OSM place. The app never reports doctor availability, current token, or wait estimates for unconnected clinics.

To regenerate both indexes, prepare the GeoNames CSV input as documented in the source extract, download the complete Geofabrik PBF, install Python `osmium` in a build environment, and run:
`python scripts/build_clinic_snapshot.py pakistan-latest.osm.pbf path/to/pk-place-csv-files clinic_data`.
