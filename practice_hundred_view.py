"""Streamlit UI for the independent practice register and visitor ticket."""
import streamlit as st
from practice_hundred import MAX_TICKETS, STATES, PracticeBank, sample_patient


@st.cache_resource
def practice_bank_v2():
    return PracticeBank()


def number(value):
    return f"{value:03d}" if value is not None else "—"


def show_practice_hundred(t, heading, printable_page):
    heading(t("Practice workspace", "مشق کا حصہ"), t("100-patient practice", "۱۰۰ مریضوں کی مشق"),
            t("Run the counter or follow a private practice ticket in a second browser.",
              "کاؤنٹر چلائیں یا دوسرے براؤزر میں نجی پریکٹس ٹوکن دیکھیں۔"))
    st.info(t("Fictional patients only. No messages are sent or real queues changed. Practice tickets last up to two hours and reset on an app restart.",
              "صرف فرضی مریض۔ نہ کوئی پیغام جاتا ہے، نہ اصل قطار بدلتی ہے۔ ٹوکن دو گھنٹے تک یا ایپ دوبارہ شروع ہونے تک رہتے ہیں۔"))
    modes = (t("Practice staff manager", "پریکٹس اسٹاف مینیجر"),
             t("Practice visitor tracking", "پریکٹس وزیٹر ٹریکنگ"),
             t("Practice sign-in", "پریکٹس سائن اِن"))
    mode = st.radio(t("Choose a practice view", "پریکٹس کا حصہ چنیں"), modes, horizontal=True, key="p100_mode")
    bank = practice_bank_v2()
    if mode == modes[2]:
        st.subheader(t("Practice sign-in", "پریکٹس سائن اِن"))
        st.caption(t("Choose a fictional name and matching sample phone. This does not create a real account or verify a phone.",
                     "فرضی نام اور اسی کا نمونہ فون منتخب کریں۔ اس سے اصلی اکاؤنٹ یا فون کی تصدیق نہیں ہوتی۔"))
        demo = [sample_patient(i) for i in range(1, 4)]
        if st.session_state.get("p100_demo_name"):
            st.success(t("Practice session: ", "پریکٹس سیشن: ") + st.session_state.p100_demo_name)
            if st.button(t("End practice sign-in", "پریکٹس سائن اِن ختم کریں"), key="p100_demo_leave"):
                st.session_state.pop("p100_demo_name", None)
                st.rerun()
        else:
            with st.form("p100_demo_signin"):
                name = st.selectbox(t("Sample patient name", "فرضی مریض کا نام"), [r[0] for r in demo], index=None, key="p100_demo_patient")
                phone = st.selectbox(t("Sample phone placeholder", "فرضی فون"), [r[2] for r in demo], index=None, key="p100_demo_phone")
                if st.form_submit_button(t("Start practice session", "پریکٹس سیشن شروع کریں"), type="primary"):
                    if not any(name == r[0] and phone == r[2] for r in demo):
                        st.warning(t("Choose the matching name and sample phone.", "ایک ہی فرضی مریض کا نام اور فون چنیں۔"))
                    else:
                        st.session_state.p100_demo_name = name
                        st.rerun()
        return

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
        slip=printable_page(
            t("QueueEase · Practice token", "کیو ایز · پریکٹس ٹوکن"),
            [(t("Token", "ٹوکن"), number(selected))],
            [(t("Patient name", "مریض کا نام"), patient),
             (t("Patient ID", "مریض نمبر"), patient_id),
             (t("Sample phone (not dialable)", "فرضی فون"), sample_phone),
             (t("Private practice code", "نجی پریکٹس کوڈ"), code)],
            note=t("Fictional ticket. In QueueEase, open Practice Clinic → 100-patient practice → Practice visitor tracking.",
                   "فرضی ٹوکن۔ کیو ایز میں پریکٹس کلینک، ۱۰۰ مریضوں کی مشق، پھر پریکٹس وزیٹر ٹریکنگ کھولیں۔"),
        )
        st.download_button(t("Download printable slip", "پرنٹ والی پرچی ڈاؤن لوڈ کریں"), slip,
                           file_name=f"queueease-practice-{selected:03d}.html", mime="text/html", key="p100_slip")
        st.caption(t("Open the downloaded slip and choose Print (Ctrl+P).",
                     "ڈاؤن لوڈ کی گئی پرچی کھول کر پرنٹ (Ctrl+P) منتخب کریں۔"))
