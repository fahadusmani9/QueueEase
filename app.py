"""QueueEase: virtual tokens and a staff counter, in English and Urdu."""
from datetime import datetime
import os
from pathlib import Path
import re
import secrets
import time
from zoneinfo import ZoneInfo

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from queue_store import QueueError, QueueStore, ticket

st.set_page_config(page_title="QueueEase | Digital Queue", page_icon="🎟️", layout="wide")
st.markdown("""<style>
.qe-hero{padding:1.55rem 1.7rem;border:1px solid #356755;border-radius:22px;background:#113f36;color:#effff7;margin-bottom:1.15rem}
.qe-hero .kicker{color:#a8e0c5;font-size:.94rem;font-weight:650;letter-spacing:.045em}
.qe-hero h1{color:#fff!important;margin:.26rem 0 .44rem;padding:0;font-size:clamp(2rem,5vw,3rem)}
.qe-hero p{color:#deefe7;font-size:1.05rem;line-height:1.6;margin:0}
div[data-testid="stMetricValue"]{font-size:clamp(1.35rem,4vw,2.2rem)!important}
@media(max-width:640px){.qe-hero{padding:1.1rem}}
</style>""", unsafe_allow_html=True)

lang = st.radio("Language / زبان", ("English", "اردو"), horizontal=True, label_visibility="collapsed")
urdu = lang == "اردو"


def t(en, ur):
    return ur if urdu else en


def config(key, default=""):
    value = os.environ.get(key)
    if value is not None:
        return value
    try:
        return str(st.secrets.get(key, default))
    except FileNotFoundError:
        return default


@st.cache_resource
def get_store(url):
    return QueueStore(url)


def status_text(s):
    return {
        "waiting": t("Waiting", "انتظار میں"),
        "called": t("Called", "باری آ گئی"),
        "serving": t("Being served", "سروس جاری ہے"),
        "completed": t("Completed", "مکمل"),
        "missed": t("Missed", "باری چھوٹ گئی"),
        "cancelled": t("Cancelled", "منسوخ"),
    }[s]


def show_error(exc):
    msgs = {
        "queue_full": t("The queue is full. Please try later.", "قطار بھر گئی ہے۔ دوبارہ کوشش کریں۔"),
        "counter_busy": t("Finish the current token before calling another.", "اگلا ٹوکن بلانے سے پہلے موجودہ ٹوکن مکمل کریں۔"),
        "empty": t("No waiting tokens yet.", "ابھی قطار میں کوئی ٹوکن نہیں ہے۔"),
        "cannot_cancel": t("Only a waiting token can be cancelled.", "صرف زیر انتظار ٹوکن منسوخ کیا جا سکتا ہے۔"),
        "invalid_transition": t("This token has already changed. Refresh and try again.", "ٹوکن کی حالت بدل چکی ہے۔ صفحہ تازہ کر کے کوشش کریں۔"),
    }
    st.error(msgs.get(str(exc), t("Queue service temporarily unavailable.", "قطار کی سروس عارضی طور پر دستیاب نہیں۔")))


st.markdown(
    '<section class="qe-hero" dir="' + ("rtl" if urdu else "ltr") + '">'
    '<div class="kicker">' + t("VIRTUAL QUEUE · UNIVERSITY MVP", "ورچوئل قطار · یونیورسٹی کا نمونہ") + '</div>'
    '<h1>QueueEase</h1><p>' +
    t("Get a token. Track your turn. Arrive when you’re needed.",
      "ٹوکن لیں، اپنی باری دیکھیں اور وقت پر پہنچیں۔") + '</p></section>',
    unsafe_allow_html=True,
)
db = config("QUEUEEASE_DATABASE_URL")
if not db:
    db = "sqlite:///" + str(Path(__file__).resolve().with_name("queueease.sqlite3"))
try:
    store = get_store(db)
except (SQLAlchemyError, ValueError):
    st.error(t("The queue database is unavailable.", "قطار کا ڈیٹا بیس دستیاب نہیں۔"))
    st.stop()

if store.sqlite:
    st.info(t("Demo only · One fictional service center. Do not enter real personal information.",
              "صرف نمونہ · ایک فرضی سروس سینٹر۔ اصل ذاتی معلومات درج نہ کریں۔"))
st.caption(t("QueueEase Demo Center · Main Branch · General enquiries · Counter 1",
             "کیو ایز نمونہ سینٹر · مرکزی برانچ · عمومی معلومات · کاؤنٹر ۱"))

visitor, display, staff = st.tabs([
    t("Get or track a token", "ٹوکن لیں یا باری دیکھیں"),
    t("Live queue board", "قطار کا لائیو بورڈ"),
    t("Staff counter", "عملے کا کاؤنٹر"),
])


@st.fragment(run_every=5)
def show_tracking(code):
    try:
        state = store.track(code)
    except SQLAlchemyError:
        st.warning(t("Could not refresh; try again shortly.", "تازہ معلومات نہ مل سکیں؛ دوبارہ کوشش کریں۔"))
        return
    if not state:
        st.warning(t("Tracking code not found.", "ٹریکنگ کوڈ نہیں ملا۔"))
        return
    c1, c2, c3 = st.columns(3)
    c1.metric(t("Your token", "آپ کا ٹوکن"), ticket(state["number"]))
    c2.metric(t("Status", "حالت"), status_text(state["state"]))
    c3.metric(t("People ahead", "آپ سے پہلے"), state["ahead"] if state["ahead"] is not None else "—")
    if state["state"] == "waiting":
        st.caption(t(f"Estimated wait: about {state['estimate']} min. This is not a guarantee.",
                     f"اندازاً انتظار: {state['estimate']} منٹ۔ یہ وقت یقینی نہیں ہے۔"))
        if state["ahead"] == 0:
            st.info(t("You’re next in the waiting queue. Watch for your call.", "قطار میں اگلی باری آپ کی ہے۔ اعلان دیکھتے رہیں۔"))
        if st.button(t("Cancel my token", "میرا ٹوکن منسوخ کریں"), key="cancel_token"):
            try:
                store.cancel(code)
                st.rerun()
            except QueueError as e:
                show_error(e)
    if state["state"] == "called":
        st.success(t("It’s your turn. Please go to Counter 1.", "آپ کی باری ہے۔ کاؤنٹر ۱ پر جائیں۔"))
    st.caption(t("Last refreshed", "آخری اپ ڈیٹ") + " · " +
               datetime.now(ZoneInfo("Asia/Karachi")).strftime("%H:%M:%S PKT"))


with visitor:
    st.subheader(t("Your visit", "آپ کا دورہ"))
    if st.button(t("Join the queue", "قطار میں شامل ہوں"), type="primary", key="join_token"):
        try:
            old_code = st.session_state.get("current_code")
            previous = store.track(old_code) if old_code else None
            if previous and previous["state"] in ("waiting", "called", "serving"):
                st.warning(t("You already have an active token in this session.", "اس سیشن میں آپ کا ٹوکن پہلے سے موجود ہے۔"))
            else:
                st.session_state.current_code = store.issue()
                st.rerun()
        except QueueError as e:
            show_error(e)
        except SQLAlchemyError:
            st.error(t("Could not issue a token right now.", "اس وقت ٹوکن جاری نہیں ہو سکا۔"))
    with st.expander(t("Track an existing token", "موجودہ ٹوکن کی باری دیکھیں")):
        with st.form("track_existing"):
            lookup = st.text_input(t("Private tracking code", "نجی ٹریکنگ کوڈ"), max_chars=24)
            if st.form_submit_button(t("Track token", "ٹوکن دیکھیں")):
                lookup = lookup.strip().upper()
                try:
                    if re.fullmatch(r"[A-F0-9]{24}", lookup) and store.track(lookup):
                        st.session_state.current_code = lookup
                        st.rerun()
                    else:
                        st.warning(t("Enter the 24-character tracking code shown on your token.",
                                     "اپنے ٹوکن کا ۲۴ حروف والا ٹریکنگ کوڈ درج کریں۔"))
                except SQLAlchemyError:
                    st.error(t("Could not look up the token.", "ٹوکن نہیں دیکھا جا سکا۔"))
    code = st.session_state.get("current_code")
    if code:
        st.caption(t("Save this private tracking code to reopen your token on another device.",
                     "دوسرے آلے پر اپنا ٹوکن کھولنے کے لیے یہ نجی کوڈ محفوظ کریں۔"))
        st.code(code, language=None)
        show_tracking(code)


@st.fragment(run_every=5)
def show_board():
    try:
        active, waiting = store.board()
    except SQLAlchemyError:
        st.warning(t("Could not refresh the board.", "بورڈ کی معلومات تازہ نہیں ہو سکیں۔"))
        return
    a, b = st.columns(2)
    a.metric(t("Now at Counter 1", "کاؤنٹر ۱ پر موجود ٹوکن"), ticket(active["number"]) if active else "—")
    b.metric(t("Waiting", "انتظار میں"), len(waiting))
    st.caption(t("Refreshes every five seconds. The board never shows names or private codes.",
                 "ہر پانچ سیکنڈ بعد تازہ ہوتا ہے۔ یہاں نام یا نجی کوڈ ظاہر نہیں ہوتے۔"))


with display:
    st.subheader(t("Public queue board", "عوامی قطار بورڈ"))
    show_board()


def unlock():
    configured = config("QUEUEEASE_STAFF_PIN")
    if len(configured) < 12:
        st.info(t("Staff controls are locked until a staff passphrase is configured.",
                  "عملے کا پاس فریز ترتیب دینے تک کاؤنٹر بند ہے۔"))
        return False
    if st.session_state.get("staff_unlocked"):
        if st.button(t("Lock staff counter", "کاؤنٹر بند کریں"), key="staff_lock"):
            st.session_state.staff_unlocked = False
            st.rerun()
        return True
    with st.form("staff_login", clear_on_submit=True):
        pin = st.text_input(t("Staff passphrase", "عملے کا پاس فریز"), type="password", max_chars=160)
        if st.form_submit_button(t("Unlock staff counter", "کاؤنٹر کھولیں")):
            now_time = time.monotonic()
            if now_time < st.session_state.get("staff_retry_after", 0):
                st.warning(t("Wait a few seconds and try again.", "چند سیکنڈ بعد دوبارہ کوشش کریں۔"))
            elif secrets.compare_digest(pin.encode(), configured.encode()):
                st.session_state.staff_unlocked = True
                st.rerun()
            else:
                st.session_state.staff_retry_after = now_time + 5
                st.error(t("Passphrase not accepted.", "پاس فریز درست نہیں۔"))
    return False


def staff_action(fn, *args):
    try:
        fn(*args)
        st.rerun()
    except QueueError as e:
        show_error(e)
    except SQLAlchemyError:
        st.error(t("The queue could not be updated.", "قطار کی حالت تبدیل نہیں ہو سکی۔"))


with staff:
    st.subheader(t("Counter 1 · Staff", "کاؤنٹر ۱ · عملہ"))
    if unlock():
        try:
            active, waiting = store.board()
        except SQLAlchemyError:
            st.error(t("The counter cannot load the queue.", "کاؤنٹر قطار نہیں کھول سکا۔"))
            st.stop()
        st.metric(t("Waiting", "انتظار میں"), len(waiting))
        if active:
            st.info(f"{ticket(active['number'])} · {status_text(active['state'])}")
            if active["state"] == "called":
                if st.button(t("Start service", "سروس شروع کریں"), type="primary", key="start_service"):
                    staff_action(store.change_active, active["id"], "serving")
                if st.button(t("Mark missed", "باری چھوٹ گئی"), key="mark_missed"):
                    staff_action(store.change_active, active["id"], "missed")
            elif st.button(t("Complete service", "سروس مکمل کریں"), type="primary", key="complete_service"):
                staff_action(store.change_active, active["id"], "completed")
        elif st.button(t("Call next token", "اگلا ٹوکن بلائیں"), type="primary", key="call_next", disabled=not waiting):
            staff_action(store.call_next)
        if st.button(t("Refresh counter", "کاؤنٹر تازہ کریں"), key="staff_refresh"):
            st.rerun()
        if waiting:
            st.write(t("Next in line", "اگلی باریاں") + ": " +
                     " · ".join(ticket(r["number"]) for r in waiting[:8]))
