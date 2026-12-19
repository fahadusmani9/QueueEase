"""Verify a staff-to-visitor handoff with a disposable database and sample aliases."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from queue_store import QueueStore

APP = Path(__file__).resolve().parents[1] / "app.py"


class ReceptionPrintingTests(unittest.TestCase):
    def test_private_slip_register_and_visitor_turn(self):
        with TemporaryDirectory() as temp:
            url = "sqlite:///" + str(Path(temp) / "staff-print-test.sqlite3")
            with patch.dict(os.environ, {"QUEUEEASE_DATABASE_URL": url,
                                        "QUEUEEASE_STAFF_PIN": "test-only-staff-credential"}):
                store = QueueStore(url)
                self.addCleanup(store.engine.dispose)
                store.issue(2, sample_alias="Sample Patient D")
                earlier = store.issue(1, sample_alias="Sample Patient B")
                store.call_next(1)
                active, _ = store.board(1)
                store.change_active(active["id"], "serving", 1)
                outputs = {}
                original_download = st.download_button

                def capture(*args, **kwargs):
                    outputs[kwargs["key"]] = args[1]
                    return original_download(*args, **kwargs)

                with patch.object(st, "download_button", side_effect=capture):
                    staff = AppTest.from_file(str(APP)).run()
                    staff.button(key="qe_sidebar_choose_staff").click().run()
                    self.assertNotIn("qe_print_register", outputs)
                    staff.text_input[0].set_value("test-only-staff-credential")
                    next(b for b in staff.button if b.label == "Unlock staff counter").click().run()
                    staff.selectbox(key="staff_sample_patient").set_value("Sample Patient A")
                    next(b for b in staff.button if b.label == "Generate visitor token").click().run()
                    self.assertFalse(staff.exception)
                    code = staff.code[0].value
                    self.assertIn(code, outputs["qe_print_slip"])
                    self.assertIn("QE-002", outputs["qe_print_slip"])
                    self.assertIn("@media print", outputs["qe_print_slip"])
                    self.assertNotIn("Sample Patient A", outputs["qe_print_slip"])
                    report = outputs["qe_print_register"]
                    self.assertIn("Dr. Amina", report)
                    self.assertIn("Sample Patient A", report)
                    self.assertIn("Sample Patient B", report)
                    self.assertNotIn("Sample Patient D", report)
                    self.assertNotIn(code, report)
                    self.assertNotIn(earlier, report)
                    outputs.clear()

                    visitor = AppTest.from_file(str(APP)).run()
                    visitor.button(key="qe_nav_ticket").click().run()
                    next(w for w in visitor.text_input if w.label == "Private tracking code").set_value(code)
                    next(b for b in visitor.button if b.label == "Track token").click().run()
                    self.assertFalse(visitor.exception)
                    metrics = {m.label: m.value for m in visitor.metric}
                    self.assertEqual((metrics["Your token"], metrics["Current token"], metrics["People ahead"]),
                                     ("QE-002", "QE-001", "0"))
                    self.assertTrue(any("next in the waiting queue" in info.value for info in visitor.info))
                    self.assertEqual(outputs, {})
                    self.assertFalse(any(b.label == "Staff counter" for b in visitor.button))
                    self.assertFalse(any("Reception register" in e.label for e in visitor.expander))

                    staff.button(key="complete_service").click().run()
                    staff.button(key="call_next").click().run()
                    visitor.run()
                    self.assertTrue(any("It’s your turn" in msg.value for msg in visitor.success))
                    self.assertEqual({m.label: m.value for m in visitor.metric}["Current token"], "QE-002")

                    outputs.clear()
                    staff.button(key="staff_lock").click().run()
                    self.assertEqual(outputs, {})
