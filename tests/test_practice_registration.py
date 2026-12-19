"""Public practice may create sample tickets but never touches the live queue."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


class LivePracticeRegistrationTest(TestCase):
    def test_session_only_registration_printing_and_tracking(self):
        outputs = {}
        original_download = st.download_button

        def capture(*args, **kwargs):
            outputs[kwargs["key"]] = args[1]
            return original_download(*args, **kwargs)

        with TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"QUEUEEASE_DATABASE_URL": f"sqlite:///{tmp}/practice-check.sqlite3"}):
                with patch.object(st, "download_button", side_effect=capture):
                    ui = AppTest.from_file(str(APP)).run()
                    ui.button(key="qe_jump_practice").click().run()
                    self.assertFalse(ui.exception)
                    self.assertFalse(ui.text_input)
                    submit = lambda: next(b for b in ui.button if b.label == "Generate practice token").click().run()
                    ui.selectbox(key="qe_practice_phone").set_value("0000-0000002")
                    submit()
                    self.assertTrue(any("No token was created" in w.value for w in ui.warning))
                    self.assertEqual(next(m for m in ui.metric if m.label == "Waiting").value, "1")
                    self.assertNotIn("qe_practice_print", outputs)

                    ui.selectbox(key="qe_practice_phone").set_value("0000-0000001")
                    submit()
                    self.assertFalse(ui.exception)
                    self.assertTrue(any("DEMO-1-005" in w.value for w in ui.success))
                    self.assertEqual(next(m for m in ui.metric if m.label == "Waiting").value, "2")
                    slip = outputs["qe_practice_print"]
                    self.assertIn("DEMO-1-005", slip)
                    self.assertIn("Not valid in the live queue", slip)
                    for private_value in ("Sample Patient A", "0000-0000001", "00000-0000001-0"):
                        self.assertNotIn(private_value, slip)
                    ui.selectbox(key="qe_practice_ticket_1").set_value(5).run()
                    metrics = {m.label: m.value for m in ui.metric}
                    self.assertEqual((metrics["People ahead"], metrics["People behind you"]), ("1", "0"))

                    other = AppTest.from_file(str(APP)).run()
                    other.button(key="qe_jump_practice").click().run()
                    self.assertEqual(next(m for m in other.metric if m.label == "Waiting").value, "1")
                    ui.button(key="qe_nav_board").click().run()
                    self.assertEqual(next(m for m in ui.metric if m.label == "Waiting").value, "0")

    def test_complete_practice_counter_flow_and_preview_recipients(self):
        tables = []
        original_table = st.table

        def capture(data, *args, **kwargs):
            tables.append(data)
            return original_table(data, *args, **kwargs)

        with TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "QUEUEEASE_DATABASE_URL": f"sqlite:///{tmp}/practice-counter-check.sqlite3"}):
            with patch.object(st, "table", side_effect=capture):
                ui = AppTest.from_file(str(APP)).run()
                ui.button(key="qe_jump_practice").click().run()
                ui.selectbox(key="qe_practice_doctor").set_value(2).run()

                def submit():
                    next(b for b in ui.button if b.label == "Generate practice token").click().run()

                submit()
                ui.selectbox(key="qe_practice_name").set_value("Sample Patient B")
                ui.selectbox(key="qe_practice_phone").set_value("0000-0000002")
                ui.selectbox(key="qe_practice_cnic").set_value("00000-0000002-0")
                submit()
                ui.button(key="qe_practice_call").click().run()
                ui.button(key="qe_practice_miss").click().run()
                self.assertFalse(ui.exception)
                metrics = {m.label: m.value for m in ui.metric}
                self.assertEqual((metrics["Current token"], metrics["Waiting"]), ("DEMO-2-002", "0"))
                register, log = tables[-2:]
                self.assertEqual([(r["Token"], r["Status"]) for r in register],
                                 [("DEMO-2-001", "Missed"), ("DEMO-2-002", "Called")])
                self.assertEqual([(r["Token"], r["Sample recipient"], r["Message preview"]) for r in log], [
                    ("DEMO-2-002", "0000-0000002", "It’s your turn. Please come to reception."),
                    ("DEMO-2-001", "0000-0000001", "You missed your turn. Contact reception."),
                    ("DEMO-2-001", "0000-0000001", "It’s your turn. Please come to reception."),
                ])
                ui.selectbox(key="qe_practice_ticket_2").set_value(1).run()
                self.assertTrue(any("Status: Missed" in w.value for w in ui.caption))
                ui.button(key="qe_practice_start").click().run()
                ui.button(key="qe_practice_complete").click().run()
                self.assertEqual(next(m for m in ui.metric if m.label == "Seen today").value, "1")
                ui.button(key="qe_nav_board").click().run()
                self.assertEqual(next(m for m in ui.metric if m.label == "Waiting").value, "0")
                ui.button(key="qe_nav_landing").click().run()
                ui.button(key="qe_sidebar_choose_staff").click().run()
                self.assertTrue(any("passphrase is configured" in item.value for item in ui.info))

    def test_sidebar_staff_entry_is_a_gate_not_access(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "QUEUEEASE_DATABASE_URL": f"sqlite:///{tmp}/staff-gate.sqlite3",
                "QUEUEEASE_STAFF_PIN": ""}):
            view = AppTest.from_file(str(APP)).run()
            self.assertTrue(any(e.label == "Staff access" for e in view.sidebar.expander))
            self.assertTrue(any(b.key == "qe_sidebar_choose_staff" for b in view.sidebar.button))
            view.button(key="qe_sidebar_choose_staff").click().run()
            self.assertTrue(any("passphrase is configured" in w.value for w in view.info))
            self.assertFalse(any(b.key == "qe_nav_admin" for b in view.sidebar.button))
            self.assertFalse(any(b.label == "Generate visitor token" for b in view.button))
            self.assertFalse(any("reception register" in e.label for e in view.expander))

    def test_welcome_has_patient_actions_and_staff_only_in_sidebar(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "QUEUEEASE_DATABASE_URL": f"sqlite:///{tmp}/welcome.sqlite3"}):
            view = AppTest.from_file(str(APP)).run()
            self.assertFalse(view.exception)
            self.assertFalse(any("Clinic reception" in getattr(w, "value", "")
                                 for w in view.main.markdown))
            self.assertFalse(any("clinic staff" in b.label for b in view.main.button))
            self.assertTrue(any(b.key == "qe_sidebar_choose_staff" for b in view.sidebar.button))
            self.assertTrue({"qe_choose_visitor", "qe_jump_ticket", "qe_jump_practice"}.issubset(
                {b.key for b in view.main.button}))
            view.main.button(key="qe_jump_ticket").click().run()
            self.assertTrue(any(w.label == "Private tracking code" for w in view.main.text_input))
