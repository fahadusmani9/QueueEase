"""Bilingual hospital pilot views. No third-party data is used for estimates."""

from hashlib import sha256
from datetime import datetime, timedelta
import json
import re
import streamlit as st
import pandas as pd
from sqlalchemy.exc import IntegrityError
import queue_store as qs
from prediction import predict
from pilot_alerts import sender


def wa_config(config):
    if config("QE_ALERT_MODE") != "whatsapp":
        return None
    keys = [
        "TWILIO_ACCOUNT_SID",
        "TWILIO_AUTH_TOKEN",
        "QE_ALERT_FROM",
        "QE_WA_NEXT_SID",
        "QE_WA_CALLED_SID",
    ]
    env = {k: config(k) for k in keys}
    if not all(env.values()):
        return None
    try:
        pairs = json.loads(config("QE_WHATSAPP_PAIRS", "{}"))
    except (TypeError, ValueError):
        return None
    if (
        not isinstance(pairs, dict)
        or not pairs
        or not all(
            re.fullmatch(r"[a-f0-9]{64}", k)
            and isinstance(v, str)
            and re.fullmatch(r"\+[1-9]\d{7,14}", v)
            for k, v in pairs.items()
        )
    ):
        return None
    return env, pairs


def dispatch(db, qid, setup):
    if not setup:
        return
    env, pairs = setup
    for token, pair, kind in db.claim_alert(qid):
        result = "failed"
        try:
            if pair in pairs:
                send = sender(
                    dict(
                        env,
                        QE_ALERT_MODE="whatsapp",
                        QE_RECIPIENT_OPT_IN="confirmed",
                        QE_ALERT_TO=pairs[pair],
                    )
                )
                send(kind)
                result = "submitted"
        except Exception:
            # Never expose provider credentials, phone numbers or raw errors.
            pass
        db.alert_result(token, pair, kind, result)


def notify(db, qid, config):
    try:
        dispatch(db, qid, wa_config(config))
    except Exception:
        # A notification failure must never undo a successful queue operation.
        st.session_state.alert_failure = True


def whatsapp(db, code, t, config):
    st.markdown("#### WhatsApp")
    setup = wa_config(config)
    if not setup:
        st.caption(
            t(
                "WhatsApp is not connected. Keep this ticket open for alerts.",
                "واٹس ایپ منسلک نہیں۔ اطلاع کے لیے ٹوکن کھلا رکھیں۔",
            )
        )
    sub = db.subscription(code)
    if sub:
        states = {
            "ready": t("Ready", "تیار"),
            "claimed": t("Processing", "جاری"),
            "failed": t("Failed", "ناکام"),
            "submitted": t("Submitted", "بھیجنے کے لیے جمع"),
        }
        st.caption(
            t("Next in line", "اگلی باری")
            + " · "
            + states[sub["next_state"]]
            + " | "
            + t("Called", "بلا لیا گیا")
            + " · "
            + states[sub["called_state"]]
        )
        if st.button(t("Stop WhatsApp alerts", "واٹس ایپ بند کریں")):
            db.unsubscribe(code)
            st.rerun()
    elif setup and (state := db.track(code)) and state["state"] == "waiting":
        with st.form("wa_enroll", clear_on_submit=True):
            invitation = st.text_input(
                t("Private pairing key from staff", "عملے سے حاصل کردہ کلید"),
                type="password",
                max_chars=128,
            )
            opt = st.checkbox(
                t(
                    "I agree to WhatsApp alerts for this ticket on my verified number.",
                    "میں اپنے تصدیق شدہ نمبر پر اس ٹوکن کی اطلاعات چاہتا ہوں۔",
                )
            )
            if st.form_submit_button(t("Enable WhatsApp", "واٹس ایپ فعال کریں")):
                digest = sha256(invitation.strip().encode()).hexdigest()
                if not opt or len(invitation.strip()) < 16 or digest not in setup[1]:
                    st.warning(
                        t(
                            "Confirm consent and check your key.",
                            "رضامندی اور کلید چیک کریں۔",
                        )
                    )
                else:
                    try:
                        db.subscribe(code, digest)
                        notify(db, state["queue_id"], config)
                        st.rerun()
                    except (IntegrityError, qs.QueueError):
                        st.warning(
                            t(
                                "Key unavailable or token no longer waiting.",
                                "کلید یا ٹوکن دستیاب نہیں۔",
                            )
                        )


def rank(rows):
    # Joining remotely overlaps travel with the queue.
    return sorted(
        [(max(wait, travel), travel, wait, qid) for qid, travel, wait in rows],
        key=lambda r: (r[0], r[1], r[3]),
    )


def compare(db, catalog, t, label, doctor, go, account):
    st.subheader(t("Compare hospitals", "ہسپتالوں کا موازنہ"))
    st.caption(
        t(
            "Select one service and enter your travel time to each branch. Estimates assume you join remotely and travel immediately. Only connected demo queues are included.",
            "ایک خدمت منتخب کریں اور ہر برانچ تک سفر کا وقت درج کریں۔ صرف منسلک نمونہ قطاریں شامل ہیں۔",
        )
    )
    sample_model(t)
    services = list(dict.fromkeys(q["service"] for q in catalog))
    service = st.selectbox(t("Service", "خدمت"), services, format_func=label)
    sites = {q["id"]: q for q in catalog if q["service"] == service}
    rows = []
    for qid, q in sites.items():
        name = label(q["organization"]) + " · " + label(q["branch"]) + " · " + doctor(q)
        minutes = st.number_input(
            name + " — " + t("travel minutes", "سفر کے منٹ"),
            0,
            240,
            account["travel"] if account else 10,
            key=f"trip_{qid}",
        )
        waiting, eta, _ = db.forecast(qid)
        if waiting < 150:
            rows.append((qid, minutes, eta))
        else:
            st.caption(t("Queue full", "قطار مکمل"))
    if not rows:
        st.info(t("No available queue.", "کوئی قطار دستیاب نہیں۔"))
        return
    st.caption(
        t(
            "Time to service is the longer of travel and waiting. Arriving after the estimated call could mean missing your turn.",
            "سفر اور انتظار میں سے زیادہ وقت دکھایا گیا ہے۔ تاخیر سے باری چھوٹ سکتی ہے۔",
        )
    )
    ordered = rank(rows)
    safe = [r for r in ordered if r[1] <= r[2]]
    top = (safe or ordered)[0]
    if not safe:
        st.warning(
            t(
                "You may arrive after the call at every branch. Consider booking a slot instead.",
                "ہر جگہ آپ کی آمد میں تاخیر ہو سکتی ہے۔ وقت بک کریں۔",
            )
        )
    for total, travel, wait, qid in sorted(ordered, key=lambda r: r != top):
        q = sites[qid]
        with st.container(border=True):
            if qid == top[3]:
                st.markdown(
                    "**"
                    + t(
                        (
                            "Suggested branch"
                            if safe
                            else "Shortest estimated visit start"
                        ),
                        "تجویز کردہ برانچ" if safe else "کم ترین متوقع وقت",
                    )
                    + "**"
                )
            st.write(
                label(q["organization"])
                + " · "
                + label(q["branch"])
                + " · "
                + doctor(q)
            )
            a, b, c = st.columns(3)
            a.metric(t("Travel", "سفر"), str(travel) + " min")
            b.metric(t("Queue", "قطار"), str(wait) + " min")
            c.metric(t("Earliest start", "متوقع آغاز"), str(total) + " min")
            if travel > wait:
                st.caption(
                    t("Travel exceeds estimated wait.", "سفر انتظار سے زیادہ ہے۔")
                )
            if st.button(
                t("Select this branch", "برانچ منتخب کریں"),
                key=f"choose_{qid}",
                type="primary" if qid == top[3] else "secondary",
            ):
                st.session_state.recommended = (qid, travel)
                go("visitor")
                st.rerun()
    st.button(
        t("Appointments", "ملاقاتیں"),
        on_click=go,
        args=("appointments",),
        key="compare_book",
    )
    st.button(t("Refresh estimates", "وقت تازہ کریں"))


def registration(db, uid, t, label):
    st.caption(
        t(
            "Submit a fictional hospital and its first service counter. Staff approval is required before it appears in the directory. Do not enter real contact details.",
            "فرضی ہسپتال اور پہلا کاؤنٹر شامل کریں۔ عملے کی منظوری ضروری ہے۔ اصل معلومات نہ دیں۔",
        )
    )
    rows = db.applications(uid)
    for r in rows:
        status = {
            "pending": t("Pending review", "زیر غور"),
            "approved": t("Approved", "منظور"),
            "declined": t("Declined", "مسترد"),
        }[r["status"]]
        st.info(f"{r['hospital']} · {r['city']} · {r['branch']} · {status}")
    if any(r["status"] == "pending" for r in rows):
        return
    with st.form("site_entry"):
        one, two = st.columns(2)
        h = one.text_input(t("Hospital name", "ہسپتال کا نام"), max_chars=64)
        city = two.text_input(t("City", "شہر"), max_chars=32)
        branch = one.text_input(t("Branch name", "برانچ"), max_chars=48)
        doc = two.text_input(t("Fictional doctor name", "فرضی ڈاکٹر"), max_chars=58)
        service = one.selectbox(t("Service", "خدمت"), qs.SERVICES, format_func=label)
        counter = two.text_input(t("Counter", "کاؤنٹر"), "Counter 1", max_chars=32)
        duration = st.number_input(
            t("Typical visit in minutes", "معائنے کے منٹ"), 1, 120, 8
        )
        if st.form_submit_button(
            t("Submit for review", "منظوری کے لیے بھیجیں"), type="primary"
        ):
            db.register_site(uid, h, city, branch, doc, counter, service, duration)
            st.rerun()


def review(db, t, label):
    rows = db.applications()
    with st.expander(
        t("Hospital applications", "ہسپتال کی درخواستیں") + f" ({len(rows)})",
        expanded=bool(rows),
    ):
        if not rows:
            st.caption(t("No pending applications.", "کوئی درخواست نہیں۔"))
        for r in rows:
            st.write(
                " · ".join(
                    [
                        r["hospital"],
                        r["city"],
                        r["branch"],
                        r["doctor"],
                        label(r["service"]),
                        r["counter"],
                        str(r["minutes"]) + " min",
                    ]
                )
            )
            a, b = st.columns(2)
            for col, yes in [(a, True), (b, False)]:
                if col.button(
                    t("Approve", "منظور") if yes else t("Decline", "مسترد"),
                    key=f"review_{yes}_{r['id']}",
                ):
                    db.review_site(r["id"], yes)
                    st.rerun()


def method(report, t):
    return {
        "default": t("Configured duration", "طے شدہ وقت"),
        "median": t("Recent median", "حالیہ درمیانی وقت"),
        "regression": t("Ridge regression", "رجریشن ماڈل"),
    }[report["method"]]


def analytics(db, qid, t):
    report = db.summary(qid)
    st.subheader(t("Today’s activity · Pakistan time", "آج کی کارکردگی · پاکستانی وقت"))
    a, b, c, d = st.columns(4)
    a.metric(t("Issued", "جاری"), report["issued"])
    b.metric(
        t("Mean wait to start", "اوسط انتظار"),
        "—" if report["wait"] is None else str(report["wait"]) + " min",
    )
    c.metric(t("Missed", "غیر حاضر"), report["missed"])
    d.metric(t("Cancelled", "منسوخ"), report["cancelled"])
    hourly = pd.DataFrame(
        {
            t("Hour", "گھنٹہ"): [f"{h:02}:00" for h in range(24)],
            t("Tokens", "ٹوکن"): report["hours"],
        }
    )
    peak = max(report["hours"])
    if peak:
        st.caption(
            t("Busiest arrival hour", "سب سے مصروف وقت")
            + f" · {report['hours'].index(peak):02}:00 PKT"
        )
        st.bar_chart(hourly.set_index(hourly.columns[0]), color="#09786c", height=200)
    else:
        st.caption(
            t(
                "Hourly chart will appear after the first token today.",
                "پہلے ٹوکن کے بعد گراف ظاہر ہو گا۔",
            )
        )
    st.download_button(
        t("Export hourly counts", "رپورٹ ڈاؤن لوڈ کریں"),
        hourly.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"queue-{qid}-hourly.csv",
        mime="text/csv",
    )
    st.caption(
        t(
            "Issued, missed and cancelled are based on tokens issued today. Wait is measured from issuance to service for visits started today.",
            "آج جاری ٹوکن کی گنتی اور آج شروع کیے گئے معائنوں کا اوسط انتظار۔",
        )
    )
    model = db.model_report(qid)
    st.subheader(t("Wait prediction", "انتظار کا اندازہ"))
    st.write(method(model, t) + f" · {model['n']} " + t("valid visits", "درست معائنے"))
    if model["mae"] is not None:
        st.caption(
            t("Validation error per visit (minutes)", "فی معائنہ اوسط غلطی (منٹ)")
            + f" · Regression {model['mae']:.2f} · Median {model['baseline']:.2f}"
        )
    else:
        st.caption(
            t(
                "Regression needs 30 completed visits lasting 1–120 minutes. It is used only if it beats the median on recent visits.",
                "رجریشن کے لیے ۳۰ معائنے ضروری ہیں۔ ماڈل صرف بہتر نتیجے پر استعمال ہو گا۔",
            )
        )


def sample_model(t):
    with st.expander(
        t("Try wait prediction · sample data", "نمونہ ڈیٹا پر انتظار کا اندازہ آزمائیں")
    ):
        st.caption(
            t(
                "72 fictional visits, separate from the clinic. The most recent 15 are used to compare prediction errors.",
                "۷۲ فرضی معائنے۔ آخری ۱۵ پر غلطی کی جانچ ہوتی ہے۔",
            )
        )
        hour = st.slider(t("Arrival hour (PKT)", "آمد کا گھنٹہ"), 8, 19, 10)
        count = st.slider(t("People ahead", "آپ سے پہلے مریض"), 0, 30, 3)
        day = datetime(2026, 1, 1)
        rows = [
            (day + timedelta(days=d, hours=h), 6 + (h - 8) * 0.8 + d % 3)
            for d in range(12)
            for h in range(8, 20, 2)
        ]
        report = predict(rows, day + timedelta(days=12, hours=hour), 8)
        a, b = st.columns(2)
        a.metric(
            t("Sample wait", "نمونہ انتظار"), f"{round(count*report['minutes'])} min"
        )
        b.metric(
            method(report, t), f"{report['minutes']:.1f} min / " + t("visit", "معائنہ")
        )
        st.caption(
            t("Mean absolute error per visit", "فی معائنہ اوسط مطلق غلطی")
            + f" · Regression {report['mae']:.2f} min · Median {report['baseline']:.2f} min"
        )
