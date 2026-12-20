"""Streamlit UI for the independent practice register and visitor ticket."""
from html import escape
import streamlit as st
from practice_hundred import MAX_TICKETS, STATES, PracticeBank, sample_patient


@st.cache_resource
def practice_bank_v2():
    return PracticeBank()


def number(value):
    return f"{value:03d}" if value is not None else "—"


def minimal_practice_slip(t, token, patient, patient_id, sample_phone):
    fields = (
        (t("Token number", "ٹوکن نمبر"), token),
        (t("Patient name", "مریض کا نام"), patient),
        (t("Patient ID", "مریض نمبر"), patient_id),
        (t("Sample phone", "فرضی فون"), sample_phone),
    )
    lang = t("en", "ur")
    direction = t("ltr", "rtl")
    rows = "".join(f"<dt>{escape(str(label))}</dt><dd>{escape(str(value))}</dd>" for label, value in fields)
    return (
        f'<!doctype html><html lang="{lang}" dir="{direction}"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{escape(str(token))}</title>'
        '<style>body{font:16px system-ui,sans-serif;color:#17243c;margin:1.25rem}dl{max-width:24rem;margin:0}'
        'dt{font-weight:700}dd{margin:0 0 .7rem;overflow-wrap:anywhere}@media print{body{color:#000;margin:0}}</style>'
        f'<dl>{rows}</dl></html>'
    )


def show_practice_hundred(t, heading):
    heading(t("Practice workspace", "مشق کا حصہ"), t("100-patient practice", "۱۰۰ مریضوں کی مشق"),
            t("Run the counter or follow a private practice ticket in a second browser.",
              "کاؤنٹر چلائیں یا دوسرے براؤزر میں نجی پریکٹس ٹوکن دیکھیں۔"))
    st.caption(t("Practice data only.", "صرف پریکٹس ڈیٹا۔"))
    modes = (t("Practice staff manager", "پریکٹس اسٹاف مینیجر"),
             t("Practice visitor tracking", "پریکٹس وزیٹر ٹریکنگ"))
    mode = st.radio(t("Choose a practice view", "پریکٹس کا حصہ چنیں"), modes, horizontal=True, key="p100_mode")
    bank = practice_bank_v2()
    if mode == modes[1]:
        with st.form("p100_lookup"):
            code = st.text_input(t("Private practice code", "نجی پریکٹس کوڈ"), max_chars=64, type="password")
            if st.form_submit_button(t("Open practice ticket", "پریکٹس ٹوکن کھولیں"), type="primary"):
                st.session_state.p100_visitor = code.strip()
        if st.session_state.get("p100_visitor"):
            @st.fragment(run_every=3)
            def ticket():
                found = bank.visitor(st.session_state.p100_visitor)
                if not found:
                    st.warning(t("Practice ticket not found or expired. Check the code with reception.",
                                 "پریکٹس ٹوکن نہیں ملا یا ختم ہو گیا۔ کوڈ استقبالیہ سے چیک کریں۔"))
                    return
                token, state, current, ahead = found
                st.subheader(t("Your practice ticket", "آپ کا پریکٹس ٹوکن"))
                a,b,c = st.columns(3)
                a.metric(t("Your token", "آپ کا ٹوکن"), number(token))
                b.metric(t("Now calling", "اب بلایا جا رہا ہے"), number(current))
                c.metric(t("People ahead", "آپ سے آگے لوگ"), ahead if state == "waiting" else "—")
                st.write(t("Status", "حالت") + ": " + t(*STATES[state]))
                if state == "called":
                    st.success(t("It’s your turn. Please go to the practice counter.",
                                 "آپ کی باری آ گئی ہے۔ پریکٹس کاؤنٹر پر جائیں۔"))
                elif state == "waiting" and ahead == 1:
                    st.info(t("You’re next after the current token.", "موجودہ ٹوکن کے بعد آپ کی باری ہے۔"))
            ticket()
        return

    key = st.session_state.get("p100_manager")
    data = bank.manager(key)
    if data is None:
        if st.button(t("Load 100 fictional patients", "۱۰۰ فرضی مریض لوڈ کریں"), type="primary", key="p100_start"):
            key = bank.start()
            if key is None:
                st.warning(t("Practice is full right now. Try again later.", "پریکٹس ابھی بھری ہے۔ بعد میں کوشش کریں۔"))
            else:
                st.session_state.p100_manager = key
                st.rerun()
        return
    current, states = data
    issued = st.session_state.get("p100_issued")
    if issued and issued <= len(states):
        st.success(t("Generated practice token ", "بنایا گیا پریکٹس ٹوکن ") + number(issued))
    a,b,c,d = st.columns(4)
    a.metric(t("Now calling", "اب بلایا جا رہا ہے"), number(current))
    b.metric(t("Waiting", "انتظار میں"), states.count("waiting"))
    c.metric(t("Completed", "مکمل"), states.count("completed"))
    d.metric(t("Missed", "غیر حاضر"), states.count("missed"))
    a,b,c = st.columns(3)
    nxt = t("Call next", "اگلا بلائیں") if current is None else t("Complete & call next", "مکمل کر کے اگلا بلائیں")
    if a.button(nxt, key="p100_next", type="primary", disabled="waiting" not in states):
        bank.advance(key, current, "next")
        st.rerun()
    if b.button(t("Mark missed & call next", "غیر حاضر کر کے اگلا بلائیں"), key="p100_missed", disabled=current is None):
        bank.advance(key, current, "missed")
        st.rerun()
    if c.button(t("Complete current", "موجودہ ٹوکن مکمل کریں"), key="p100_finish", disabled=current is None):
        bank.advance(key, current, "finish")
        st.rerun()
    if st.button(t("Generate practice token", "پریکٹس ٹوکن بنائیں"), key="p100_generate", disabled=len(states) >= MAX_TICKETS):
        issued = bank.issue(key)
        if issued:
            st.session_state.p100_issued = issued
            st.session_state["p100_print"] = issued
        st.rerun()
    st.subheader(t(f"Staff register · {len(states)} fictional patients", f"اسٹاف رجسٹر · {len(states)} فرضی مریض"))
    st.caption(t("All registered patients are shown below. Scroll the table to see every token.", "تمام رجسٹرڈ مریض نیچے ہیں۔ تمام ٹوکن دیکھنے کے لیے جدول اسکرول کریں۔"))
    records=[]
    for i, state in enumerate(states, 1):
        name, patient_id, phone = sample_patient(i)
        records.append({t("Token", "ٹوکن"): number(i), t("Patient name", "مریض کا نام"): name,
                        t("Patient ID", "مریض نمبر"): patient_id, t("Sample phone", "فرضی فون"): phone,
                        t("Status", "حالت"): t(*STATES[state])})
    st.dataframe(records, hide_index=True, height=306, use_container_width=True)
    st.subheader(t("Print a practice token", "پریکٹس ٹوکن پرنٹ کریں"))
    selected=st.selectbox(t("Select token for its slip", "پرچی کے لیے ٹوکن چنیں"), range(1,len(states)+1), format_func=number, key="p100_print")
    code = bank.code(key, selected)
    if code:
        patient, patient_id, sample_phone = sample_patient(selected)
        st.caption(f"{number(selected)} · {patient} · {patient_id}")
        with st.expander(t("Show the selected token’s private code", "منتخب ٹوکن کا نجی کوڈ دکھائیں")):
            st.code(code, language=None)
        slip = minimal_practice_slip(t, number(selected), patient, patient_id, sample_phone)
        st.download_button(t("Download printable slip", "پرنٹ والی پرچی ڈاؤن لوڈ کریں"), slip,
                           file_name=f"queueease-practice-{selected:03d}.html", mime="text/html", key="p100_slip", on_click="ignore")
        st.caption(t("Open the downloaded slip and choose Print (Ctrl+P).",
                     "ڈاؤن لوڈ کی گئی پرچی کھول کر پرنٹ (Ctrl+P) منتخب کریں۔"))
