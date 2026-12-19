"""Visitor-facing directory. Public map facts are never joined to a real queue."""
from html import escape
import json
from pathlib import Path
import re

import streamlit as st
import streamlit.components.v1 as components

from clinic_directory import CATEGORIES, clinic_snapshot, find_towns, nearest_clinics, valid_position

ROOT = Path(__file__).resolve().parent
get_gps = components.declare_component("qe_clinic_gps", path=str(ROOT / "clinic_gps"))


def sample_queue(t):
    with st.expander(t("Preview a connected clinic (fictional)", "منسلک کلینک کا فرضی نمونہ")):
        st.caption(t("Demo only. This clinic and its doctors are fictional and are not attached to any map listing.",
                     "صرف نمونہ۔ یہ کلینک اور اس کے ڈاکٹر فرضی ہیں اور نقشے کی کسی لسٹنگ سے نہیں جڑے۔"))
        data = json.loads((ROOT / "tests/fixtures/fictional_clinic_day.json").read_text(encoding="utf-8"))["queues"]
        timings = {1: 5, 2: 4, 3: 6, 4: 8}
        for doctor in data:
            qid, state = doctor["queue_id"], doctor["expected"]
            active = state["current_token"]
            token = f"{'QE' if qid == 1 else f'QE{qid:02}'}-{active:03}" if active else "—"
            wait = (state["waiting"] + bool(active)) * timings[qid]
            with st.container(border=True):
                st.text(doctor["doctor"])
                a, b, c = st.columns(3)
                a.metric(t("Sample current token", "فرضی موجودہ ٹوکن"), token)
                b.metric(t("Sample waiting count", "فرضی انتظار کی گنتی"), state["waiting"])
                c.metric(t("Sample wait", "نمونہ انتظار"), f"{wait} min")
        st.caption(t("Sample wait uses fixed appointment lengths, not a promise or live estimate.",
                     "نمونہ انتظار مقررہ اوقات پر مبنی ہے، حقیقی یا یقینی اندازہ نہیں۔"))


def show_clinic_directory(t, *, urdu, heading):
    heading(t("Clinic directory", "کلینک ڈائریکٹری"), t("Find a clinic", "کلینک تلاش کریں"),
            t("Find mapped clinics near a town or your approximate location.",
              "شہر یا اپنی اندازاً لوکیشن کے قریب نقشے پر درج کلینک تلاش کریں۔"))
    modes = {"town": t("Search by city or town", "شہر یا قصبہ تلاش کریں"),
             "gps": t("Use device location", "اپنی لوکیشن استعمال کریں")}
    mode = st.radio(t("Search from", "تلاش کا مقام"), tuple(modes), format_func=modes.get,
                    horizontal=True, key="qe_clinic_origin_mode")
    origin = None
    try:
        snapshot_date, rows = clinic_snapshot()
        if mode == "town":
            with st.form("qe_clinic_city_search"):
                query = st.text_input(t("City or town in Pakistan", "پاکستان میں شہر یا قصبہ"),
                                      placeholder=t("For example: Abbottabad", "مثلاً: ایبٹ آباد"), max_chars=90)
                submitted = st.form_submit_button(t("Find matching towns", "ملتے جلتے شہر تلاش کریں"),
                                                  type="primary")
            if submitted:
                st.session_state.qe_clinic_town_hits = find_towns(query)
                st.session_state.pop("qe_clinic_town", None)
            matches = st.session_state.get("qe_clinic_town_hits")
            if matches:
                options = {r[0]: r for r in matches}
                place = st.selectbox(t("Choose a matching town", "ملنے والا شہر منتخب کریں"), tuple(options),
                                     format_func=lambda key: " · ".join(dict.fromkeys(
                                         v for v in (options[key][1], options[key][6], options[key][5]) if v)),
                                     key="qe_clinic_town")
                origin = (options[place][3], options[place][4])
            elif submitted:
                st.info(t("No matching town in this index. Try a nearby town or device location.",
                          "اس فہرست میں شہر نہیں ملا۔ قریبی شہر یا لوکیشن آزمائیں۔"))
        else:
            st.caption(t("Your browser asks permission. We use an approximate location for this search and do not save it to the clinic database.",
                         "براؤزر اجازت مانگے گا۔ تلاش کے لیے اندازاً لوکیشن استعمال ہوتی ہے اور کلینک ڈیٹابیس میں محفوظ نہیں ہوتی۔"))
            point = get_gps(lang="ur" if urdu else "en", key="qe_device_clinic_gps", default=None)
            if isinstance(point, dict):
                origin = valid_position(point.get("lat"), point.get("lon"))
                if origin is None:
                    st.info(t("This search covers the Pakistan map extract. You can search by town instead.",
                              "یہ تلاش پاکستان کے نقشے تک محدود ہے۔ شہر سے بھی تلاش کر سکتے ہیں۔"))
        if origin is not None:
            radius = st.select_slider(t("Search radius (km)", "تلاش کا دائرہ (کلومیٹر)"),
                                      options=[5, 10, 15, 25, 40], value=10, key="qe_clinic_radius")
            types = {"clinic": t("Clinic", "کلینک"), "doctor": t("Doctor’s office", "ڈاکٹر کا مطب"),
                     "hospital": t("Hospital", "ہسپتال")}
            hospitals = st.checkbox(t("Also include hospitals", "ہسپتال بھی دکھائیں"), key="qe_clinic_hospitals")
            accepted = CATEGORIES if hospitals else {"clinic", "doctor"}
            found = nearest_clinics(origin, radius, accepted, records=rows)
            st.caption(t(f"Map snapshot: {snapshot_date}. Distances are straight-line estimates. Call to confirm details.",
                         f"نقشے کی تاریخ: {snapshot_date}۔ فاصلہ سیدھی لکیر کا اندازہ ہے۔ تفصیلات فون کر کے پوچھیں۔"))
            if found:
                st.map([{"latitude": r[3], "longitude": r[4]} for r in found],
                       color="#174b90", size=72, height=340,
                       alt=t("Map of nearby listed clinics", "قریبی درج شدہ کلینکوں کا نقشہ"))
                st.subheader(t("Nearby listings", "قریبی لسٹنگز"))
                for km, ident, name, _lat, _lon, category, phone in found:
                    with st.container(border=True):
                        st.markdown(f"<h3>{escape(name)}</h3>", unsafe_allow_html=True)
                        st.caption(f"{types[category]} · {km:.1f} km")
                        st.text(t("Listed phone", "درج شدہ فون") + ": " +
                                (phone or t("Not listed", "درج نہیں")))
                        st.caption(t("Not connected to QueueEase. Doctor availability, current token and estimated wait are not available.",
                                     "QueueEase سے منسلک نہیں۔ ڈاکٹر کی دستیابی، موجودہ ٹوکن اور انتظار کی معلومات نہیں ہیں۔"))
                        if re.fullmatch(r"(node|way|relation)/\d+", ident):
                            st.link_button(t("Open map listing", "نقشے کی لسٹنگ کھولیں"),
                                           f"https://www.openstreetmap.org/{ident}")
            else:
                st.info(t("No mapped clinics found in this radius. Try a larger radius or include hospitals.",
                          "اس دائرے میں کوئی کلینک درج نہیں۔ دائرہ بڑھائیں یا ہسپتال بھی شامل کریں۔"))
    except (OSError, ValueError, KeyError):
        st.warning(t("The clinic directory could not load right now.",
                     "کلینک ڈائریکٹری فی الحال نہیں کھل سکی۔"))
    st.caption("[© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) · "
               "[ODbL](https://opendatacommons.org/licenses/odbl/1-0/) · "
               "[GeoNames](https://www.geonames.org/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))")
    sample_queue(t)
