"""QueueEase: virtual tokens and a staff counter, in English and Urdu."""
from datetime import datetime
from html import escape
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
.qe-hero{position:relative;isolation:isolate;overflow:hidden;display:grid;
grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:1.55rem;align-items:center;
padding:clamp(1.2rem,4vw,2.75rem);border-radius:24px;background:linear-gradient(125deg,#103d39,#006a5c);color:#f4fff9;margin:.6rem 0 1rem}
.qe-hero:after{content:"";position:absolute;inset:-45% -7% auto auto;width:30rem;aspect-ratio:1;
border:1px solid #d8fff833;border-radius:50%;box-shadow:0 0 0 2.5rem #ffffff0b,0 0 0 5rem #ffffff08;z-index:-1}
.qe-hero .kicker{display:inline-flex;align-items:center;border:1px solid #78b9ae;border-radius:40px;
padding:.3rem .68rem;background:#124b43;color:#d0fff0;font-size:.88rem;font-weight:730}
.qe-hero h1{color:#fff!important;margin:.35rem 0 .52rem;padding:0;font-size:clamp(2.25rem,6vw,4.05rem);
line-height:1.08;letter-spacing:-.05em}
.qe-hero p{color:#e1f3eb;font-size:1.1rem;line-height:1.55;margin:0;max-width:34rem}
.qe-hero[dir=rtl] h1{letter-spacing:normal}
.qe-journey{display:grid;gap:.52rem;padding:.8rem;border-radius:16px;background:#0d483e;border:1px solid #5c9d91}
.qe-journey-row{display:flex;gap:.65rem;align-items:center;padding:.52rem;color:#effff6;font-weight:680;line-height:1.3}
.qe-journey-row+.qe-journey-row{border-top:1px solid #6fafa256}
.qe-step{display:inline-grid;place-items:center;flex:none;width:2rem;height:2rem;
background:#c9f1e2;color:#124638;border-radius:10px;font-size:.85rem;font-weight:820}
.qe-location,.qe-surface-head,.qe-ticket{border:1px solid #c6ded7;background:#f5fffb;
color:#193d36;border-radius:16px;padding:.82rem 1rem;margin:.05rem 0 .6rem}
.qe-location{display:flex;flex-wrap:wrap;gap:.36rem .68rem;color:#245146;font-size:.93rem;align-items:center}
.qe-location div{display:inline-block}.qe-location strong{font-weight:760;color:#193d36}
.qe-surface-head .qe-kicker{color:#0b6756;font-weight:800;font-size:.89rem}
.qe-surface-head h2{font-size:clamp(1.4rem,3vw,1.85rem);color:#193d36;margin:.24rem 0 .35rem;padding:0;line-height:1.22}
.qe-surface-head p,.qe-ticket p{margin:0;color:#315b52;font-size:1rem;line-height:1.47}
.qe-ticket{display:grid;grid-template-columns:1fr auto;align-items:center;gap:.8rem;
background:#e5f8f1;border-inline-start:5px solid #087663}
.qe-ticket strong{display:block;color:#123e35;font-size:clamp(1.6rem,5vw,2.2rem);line-height:1.18}
.qe-ticket .qe-state{color:#165648;background:#fff;border:1px solid #8ebcac;border-radius:20px;
padding:.33rem .62rem;font-size:.92rem;font-weight:720}
.qe-caption{font-size:.95rem}
.stApp [data-testid="stTabs"] [role="tab"]{min-height:2.8rem;padding:.3rem .68rem}
.stApp [data-testid="stTabs"] [role="tab"] p{font-size:1rem;font-weight:680}
.stApp button[kind="primary"]{background:#066c59!important;color:white!important;border-color:#066c59!important;
min-height:2.72rem;border-radius:10px!important}
.stApp button[kind="primary"]:hover{background:#045243!important;border-color:#045243!important}
.stApp button[kind="primary"]:focus-visible{outline:2px solid #169283;outline-offset:3px}
.stApp button[kind="primary"]:disabled{background:#dbe8e4!important;color:#425b55!important;border-color:#bacfc7!important}
.stApp [data-testid="stMetric"]{padding:.72rem .85rem;border:1px solid #c6ded7;
border-radius:14px;background:#f6fffb;color:#173f35}
.stApp [data-testid="stMetric"] p,.stApp [data-testid="stMetricValue"]{color:#173f35!important}
.stApp [data-testid="stMetricValue"]{font-size:clamp(1.28rem,4vw,1.88rem)!important}
.stApp [data-testid="stMetricValue"]>div{white-space:normal;overflow-wrap:anywhere}
@media(max-width:690px){.qe-hero{grid-template-columns:1fr;gap:.8rem}.qe-journey{gap:0}
.qe-journey-row{padding:.39rem}.qe-ticket{grid-template-columns:1fr auto}.qe-state{max-width:8rem}}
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


def qe_heading(kicker, title, description):
    st.markdown(
        f'<section class="qe-surface-head" dir="{"rtl" if urdu else "ltr"}">'
        f'<div class="qe-kicker">{escape(kicker)}</div><h2>{escape(title)}</h2>'
        f'<p>{escape(description)}</p></section>', unsafe_allow_html=True,
    )


steps = (
    t("Join the queue", "قطار میں شامل ہوں"),
    t("Track your position", "اپنی باری دیکھیں"),
    t("Go to the counter when called", "بلانے پر کاؤنٹر پر جائیں"),
)
journey = "".join(
    f'<div class="qe-journey-row"><span class="qe-step" aria-hidden="true">{i:02}</span>'
    f'<span>{escape(label)}</span></div>' for i, label in enumerate(steps, 1)
)
st.markdown(
    f'<section class="qe-hero" dir="{"rtl" if urdu else "ltr"}"><div>'
    f'<div class="kicker">{t("DIGITAL SERVICE QUEUE · DEMO", "ڈیجیٹل قطار · نمونہ")}</div>'
    f'<h1>QueueEase</h1><p>{t("Wait virtually. Go to the counter when it’s your turn.", "دور سے اپنی باری دیکھیں اور وقت پر کاؤنٹر پر جائیں۔")}</p></div>'
    f'<div class="qe-journey">{journey}</div></section>', unsafe_allow_html=True,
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
st.markdown(
    f'<div class="qe-location" dir="{"rtl" if urdu else "ltr"}">'
    f'<strong>{t("QueueEase Demo Center", "کیو ایز نمونہ سینٹر")}</strong>'
    f'<div>{t("Main Branch · General enquiries · Counter 1", "مرکزی برانچ · عمومی معلومات · کاؤنٹر ۱")}</div></div>',
    unsafe_allow_html=True,
)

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
    st.markdown(
        f'<div class="qe-ticket" dir="{"rtl" if urdu else "ltr"}"><div>'
        f'<p>{t("Digital ticket", "ڈیجیٹل ٹوکن")}</p><strong>{ticket(state["number"])}</strong></div>'
        f'<span class="qe-state">{status_text(state["state"])}</span></div>', unsafe_allow_html=True,
    )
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
    qe_heading(t("Visitor dashboard", "وزیٹر ڈیش بورڈ"), t("Your visit", "آپ کا دورہ"),
               t("Take a digital token or resume tracking with your private code.",
                 "ڈیجیٹل ٹوکن لیں یا اپنے نجی کوڈ سے باری دوبارہ دیکھیں۔"))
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
    qe_heading(t("Staff workspace", "عملے کے لیے"), t("Counter 1", "کاؤنٹر ۱"),
               t("Call the next person, start service, and close the ticket when done.",
                 "اگلی باری بلائیں، سروس شروع کریں اور مکمل ہونے پر ٹوکن بند کریں۔"))
    if unlock():
        try:
            active, waiting = store.board()
        except SQLAlchemyError:
            st.error(t("The counter cannot load the queue.", "کاؤنٹر قطار نہیں کھول سکا۔"))
            st.stop()
        st.metric(t("Waiting", "انتظار میں"), len(waiting))
        if active:
            st.markdown(
                f'<div class="qe-ticket" dir="{"rtl" if urdu else "ltr"}"><div>'
                f'<p>{t("Current token", "موجودہ ٹوکن")}</p><strong>{ticket(active["number"])}</strong></div>'
                f'<span class="qe-state">{status_text(active["state"])}</span></div>',
                unsafe_allow_html=True,
            )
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
