"""Visitor-facing directory. Public map facts are never joined to a real queue."""

import travel
import requests
import json
from pathlib import Path
import re

import streamlit as st
import streamlit.components.v1 as components

from clinic_directory import (
    CATEGORIES,
    clinic_snapshot,
    find_towns,
    nearest_clinics,
    valid_position,
)

ROOT = Path(__file__).resolve().parent
get_gps = components.declare_component("qe_clinic_gps", path=str(ROOT / "clinic_gps"))


def sample_queue(t):
    with st.expander(
        t("Preview a connected clinic (fictional)", "منسلک کلینک کا فرضی نمونہ")
    ):
        st.caption(
            t(
                "Demo only. This clinic and its doctors are fictional and are not attached to any map listing.",
                "صرف نمونہ۔ یہ کلینک اور اس کے ڈاکٹر فرضی ہیں اور نقشے کی کسی لسٹنگ سے نہیں جڑے۔",
            )
        )
        data = json.loads(
            (ROOT / "tests/fixtures/fictional_clinic_day.json").read_text(
                encoding="utf-8"
            )
        )["queues"]
        timings = {1: 5, 2: 4, 3: 6, 4: 8}
        for doctor in data:
            qid, state = doctor["queue_id"], doctor["expected"]
            active = state["current_token"]
            token = (
                f"{'QE' if qid == 1 else f'QE{qid:02}'}-{active:03}" if active else "—"
            )
            wait = (state["waiting"] + bool(active)) * timings[qid]
            with st.container(border=True):
                st.text(doctor["doctor"])
                a, b, c = st.columns(3)
                a.metric(t("Sample current token", "فرضی موجودہ ٹوکن"), token)
                b.metric(
                    t("Sample waiting count", "فرضی انتظار کی گنتی"), state["waiting"]
                )
                c.metric(t("Sample wait", "نمونہ انتظار"), f"{wait} min")
        st.caption(
            t(
                "Sample wait uses fixed appointment lengths, not a promise or live estimate.",
                "نمونہ انتظار مقررہ اوقات پر مبنی ہے، حقیقی یا یقینی اندازہ نہیں۔",
            )
        )


def draw_map(t, origin, results, selected, route):
    import folium

    chart = folium.Map(
        location=origin, zoom_start=13, control_scale=True, tiles="OpenStreetMap"
    )
    folium.CircleMarker(
        origin,
        radius=9,
        color="white",
        weight=3,
        fill=True,
        fill_color="#2155c9",
        fill_opacity=1,
        tooltip=t("Search origin", "تلاش کا مقام"),
    ).add_to(chart)
    bounds = [origin]
    for i, row in enumerate(results, 1):
        point = row[3:5]
        bounds.append(point)
        color = "#b94723" if row[1] == selected else "#006c60"
        marker = folium.DivIcon(
            icon_size=(30, 30),
            icon_anchor=(15, 15),
            html=f'<div style="background:{color};color:white;border:2px solid white;border-radius:50%;font:bold 14px/26px sans-serif;text-align:center;box-shadow:0 1px 5px #3338">{i}</div>',
        )
        # Keep untrusted listing text out of executable map HTML.
        folium.Marker(
            point,
            icon=marker,
            tooltip=t("Listing", "فہرست") + " " + str(i),
            popup=folium.Popup(
                f'<a href="{travel.navigation(point)}" target="_blank" rel="noopener noreferrer">Google Maps ↗</a>'
            ),
        ).add_to(chart)
    if route:
        folium.PolyLine(route[2], color="#2155c9", weight=5).add_to(chart)
        bounds = route[2] + [origin, next(r[3:5] for r in results if r[1] == selected)]
    chart.fit_bounds(bounds, padding=(32, 32), max_zoom=16)
    embed = st.iframe if hasattr(st, "iframe") else components.html
    embed(chart.get_root().render(), height=365)


def directory_results(t, origin, radius, rows, snapshot_date):
    filters = {
        "hospital": t("Hospitals", "ہسپتال"),
        "clinic": t("Clinics and doctors", "کلینک اور ڈاکٹر"),
        "all": t("All", "سب"),
    }
    kind = st.radio(
        t("Show", "دکھائیں"),
        list(filters),
        format_func=filters.get,
        horizontal=True,
        key="qe_kind",
    )
    accepted = (
        {"hospital"}
        if kind == "hospital"
        else CATEGORIES if kind == "all" else {"clinic", "doctor"}
    )
    scope = (origin, radius, kind)
    if st.session_state.get("map_scope") != scope:
        for key in ("map_extra", "map_times", "map_path", "map_choice"):
            st.session_state.pop(key, None)
        st.session_state.map_scope = scope
    st.caption(
        t(
            f"OpenStreetMap snapshot · {snapshot_date}. Online searches send the approximate origin to Overpass (Private.coffee). Driving requests send origin and destinations to OSRM, which logs requests. Map tiles load from OpenStreetMap.",
            f"نقشہ · {snapshot_date}۔ آن لائن تلاش پر اندازاً مقام اوور پاس اور راستے کی درخواست پر مقام اور منزل OSRM کو بھیجے جاتے ہیں۔ درخواست ریکارڈ ہو سکتی ہے۔",
        )
    )
    errors = (
        requests.RequestException,
        ValueError,
        TypeError,
        IndexError,
        KeyError,
        OverflowError,
    )
    if kind != "clinic":
        if st.button(
            t(
                f"Check online for hospitals within {min(radius,10)} km",
                f"{min(radius,10)} کلومیٹر میں آن لائن ہسپتال تلاش کریں",
            ),
            key="online_hospitals",
        ):
            try:
                st.session_state.map_extra = travel.hospitals(origin, radius)
                for key in ("map_times", "map_path", "map_choice"):
                    st.session_state.pop(key, None)
            except errors as exc:
                if isinstance(exc, requests.HTTPError):
                    status = f"HTTP {exc.response.status_code}"
                elif isinstance(exc, requests.Timeout):
                    status = "Timeout"
                elif isinstance(exc, requests.ConnectionError):
                    status = "Connection"
                elif isinstance(exc, ValueError) and str(exc) in (
                    "busy",
                    "incomplete",
                    "size",
                ):
                    status = str(exc)
                else:
                    status = "Invalid response"
                st.warning(
                    t(
                        "Online lookup unavailable or busy. Showing saved listings.",
                        "آن لائن تلاش دستیاب نہیں۔ محفوظ فہرست دکھائی گئی ہے۔",
                    )
                    + f" ({status})"
                )
        if "map_extra" in st.session_state:
            n = len(st.session_state.map_extra)
            st.caption(
                t(
                    f"Overpass returned {n} hospital listings. Matching records are combined with the snapshot.",
                    f"آن لائن تلاش میں {n} ہسپتال ملے۔ مشترکہ نتائج یکجا کر دیے گئے ہیں۔",
                )
            )
    extra = st.session_state.get("map_extra", [])
    originals = {r[0]: r for r in rows}
    for item in extra:
        originals[item[0]] = (*item[:5], originals.get(item[0], item)[5])
    found = nearest_clinics(origin, radius, accepted, records=originals.values())
    if not found:
        st.info(
            t(
                "No matches. Try a larger radius or a different filter.",
                "نتیجہ نہیں ملا۔ دائرہ بڑھائیں یا فلٹر بدلیں۔",
            )
        )
        return
    if st.button(
        t("Compare driving times", "سفر کا وقت موازنہ کریں"),
        key="map_compare",
        type="primary",
    ):
        try:
            st.session_state.map_times = travel.compare_times(origin, found)
            st.session_state.pop("map_choice", None)
            st.session_state.pop("map_path", None)
        except errors:
            st.warning(
                t(
                    "Road times unavailable. Try again later.",
                    "سڑک کے اوقات دستیاب نہیں۔ بعد میں کوشش کریں۔",
                )
            )
    times = st.session_state.get("map_times", {})
    if times:
        found.sort(key=lambda r: (times.get(r[1], float("inf")), r[0]))
    best = found[0]
    st.caption(
        t(
            (
                "Fastest available drive among these results"
                if times
                else "Nearest by straight-line distance"
            ),
            (
                "دستیاب راستوں میں کم ترین وقت"
                if times
                else "سیدھے فاصلے کے لحاظ سے قریب ترین"
            ),
        )
    )
    st.text(best[2])
    a, b = st.columns(2)
    a.metric(t("Direct distance", "سیدھا فاصلہ"), f"{best[0]:.1f} km")
    b.metric(
        t("Drive" if times else "Rough drive", "سفر" if times else "اندازاً سفر"),
        str(times.get(best[1], travel.rough_minutes(best[0]))) + " min",
    )
    st.caption(
        t(
            "Up to 12 nearby places. No live traffic. Rough times assume 25 km/h and 30% extra distance. These listings have no connected queue or verified wait time.",
            "زیادہ سے زیادہ ۱۲ مقامات۔ لائیو ٹریفک شامل نہیں۔ اندازہ ۲۵ کلومیٹر فی گھنٹہ اور ۳۰ فیصد اضافی فاصلے پر ہے۔ انتظار کی معلومات نہیں۔",
        )
    )
    by_id = {r[1]: r for r in found}
    labels = {r[1]: f"{i} · {r[2]}" for i, r in enumerate(found, 1)}
    selected = st.selectbox(
        t("Destination", "منزل"), list(by_id), format_func=labels.get, key="map_choice"
    )
    dest = by_id[selected][3:5]
    left, right = st.columns(2)
    right.link_button(
        t("Google Maps directions", "گوگل میپس میں راستہ"), travel.navigation(dest)
    )
    if left.button(t("Show driving route", "راستہ دکھائیں"), key="map_route"):
        try:
            st.session_state.map_path = (selected, travel.route(origin, dest))
        except errors:
            st.session_state.pop("map_path", None)
            st.warning(
                t(
                    "Route unavailable. Try Google Maps directions.",
                    "راستہ دستیاب نہیں۔ گوگل میپس آزمائیں۔",
                )
            )
    previous, route = st.session_state.get("map_path", (None, None))
    if previous != selected:
        route = None
    if route:
        st.success(
            t("Driving route", "گاڑی کا راستہ")
            + f" · {route[0]:.1f} km · {route[1]} min"
        )
    st.caption(
        t(
            "Blue dot · search origin   |   Orange pin · selected destination",
            "نیلا نقطہ · آغاز   |   نارنجی نشان · منزل",
        )
    )
    draw_map(t, origin, found, selected, route)
    st.caption(
        "[OSRM / FOSSGIS](https://routing.openstreetmap.de/about.html) · [Fix the map](https://www.openstreetmap.org/fixthemap) · [Overpass](https://overpass.private.coffee/)"
    )
    st.subheader(t("Nearby listings", "قریبی مقامات"))
    types = {
        "clinic": t("Clinic", "کلینک"),
        "doctor": t("Doctor", "ڈاکٹر"),
        "hospital": t("Hospital", "ہسپتال"),
    }
    for km, ident, name, y, x, category, phone in found:
        with st.container(border=True):
            st.text(labels[ident])
            duration = (
                str(times[ident]) + " min"
                if ident in times
                else t("Roughly ", "اندازاً ") + str(travel.rough_minutes(km)) + " min"
            )
            st.caption(
                f"{types[category]} · {km:.1f} km "
                + t("direct", "سیدھا فاصلہ")
                + " · "
                + duration
            )
            if phone:
                st.text(phone)
            a, b = st.columns(2)
            a.link_button(t("Directions", "راستہ"), travel.navigation((y, x)))
            if re.fullmatch(r"(node|way|relation)/\d+", ident):
                b.link_button(
                    t("Map listing", "نقشے پر دیکھیں"),
                    f"https://www.openstreetmap.org/{ident}",
                )


def show_clinic_directory(t, *, urdu, heading):
    heading(
        t("Clinic directory", "کلینک ڈائریکٹری"),
        t("Find hospitals and clinics", "ہسپتال اور کلینک تلاش کریں"),
        t(
            "Search Pakistan by town or approximate location. Compare drives and get directions.",
            "شہر یا اپنی اندازاً لوکیشن کے قریب نقشے پر درج کلینک تلاش کریں۔",
        ),
    )
    modes = {
        "town": t("Search by city or town", "شہر یا قصبہ تلاش کریں"),
        "gps": t("Use device location", "اپنی لوکیشن استعمال کریں"),
    }
    mode = st.radio(
        t("Search from", "تلاش کا مقام"),
        tuple(modes),
        format_func=modes.get,
        horizontal=True,
        key="qe_clinic_origin_mode",
    )
    origin = None
    try:
        snapshot_date, rows = clinic_snapshot()
        if mode == "town":
            with st.form("qe_clinic_city_search"):
                query = st.text_input(
                    t("City or town in Pakistan", "پاکستان میں شہر یا قصبہ"),
                    placeholder=t("For example: Abbottabad", "مثلاً: ایبٹ آباد"),
                    max_chars=90,
                )
                submitted = st.form_submit_button(
                    t("Find matching towns", "ملتے جلتے شہر تلاش کریں"), type="primary"
                )
            if submitted:
                st.session_state.qe_clinic_town_hits = find_towns(query)
                st.session_state.pop("qe_clinic_town", None)
            matches = st.session_state.get("qe_clinic_town_hits")
            if matches:
                options = {r[0]: r for r in matches}
                place = st.selectbox(
                    t("Choose a matching town", "ملنے والا شہر منتخب کریں"),
                    tuple(options),
                    format_func=lambda key: " · ".join(
                        dict.fromkeys(
                            v
                            for v in (options[key][1], options[key][6], options[key][5])
                            if v
                        )
                    ),
                    key="qe_clinic_town",
                )
                origin = (options[place][3], options[place][4])
            elif submitted:
                st.info(
                    t(
                        "No matching town in this index. Try a nearby town or device location.",
                        "اس فہرست میں شہر نہیں ملا۔ قریبی شہر یا لوکیشن آزمائیں۔",
                    )
                )
        else:
            st.caption(
                t(
                    "Your browser asks permission. We use an approximate location for this search and do not save it to the clinic database.",
                    "براؤزر اجازت مانگے گا۔ تلاش کے لیے اندازاً لوکیشن استعمال ہوتی ہے اور کلینک ڈیٹابیس میں محفوظ نہیں ہوتی۔",
                )
            )
            point = get_gps(
                lang="ur" if urdu else "en", key="qe_device_clinic_gps", default=None
            )
            if isinstance(point, dict):
                origin = valid_position(point.get("lat"), point.get("lon"))
                if origin is None:
                    st.info(
                        t(
                            "This search covers the Pakistan map extract. You can search by town instead.",
                            "یہ تلاش پاکستان کے نقشے تک محدود ہے۔ شہر سے بھی تلاش کر سکتے ہیں۔",
                        )
                    )
        if origin is not None:
            radius = st.select_slider(
                t("Search radius (km)", "تلاش کا دائرہ (کلومیٹر)"),
                options=[5, 10, 15, 25, 40],
                value=10,
                key="qe_clinic_radius",
            )
            directory_results(t, origin, radius, rows, snapshot_date)
    except (OSError, ValueError, KeyError):
        st.warning(
            t(
                "The clinic directory could not load right now.",
                "کلینک ڈائریکٹری فی الحال نہیں کھل سکی۔",
            )
        )
    st.caption(
        "[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · "
        "[ODbL](https://opendatacommons.org/licenses/odbl/1-0/) · "
        "[GeoNames](https://www.geonames.org/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))"
    )
    sample_queue(t)
