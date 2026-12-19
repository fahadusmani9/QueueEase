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
