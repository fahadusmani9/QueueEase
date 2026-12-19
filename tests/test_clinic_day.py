"""Load fictional clinic activity into a fresh temporary DB, never the app DB."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from queue_store import QueueStore

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "fictional_clinic_day.json"


class FictionalClinicDayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.url = "sqlite:///" + str(Path(self.temp.name) / "isolated-clinic.sqlite3")
        self.store = QueueStore(self.url)
        self.addCleanup(self.store.engine.dispose)
        self.scenario = json.loads(FIXTURE.read_text(encoding="utf-8"))["queues"]
        catalog = {q["id"]: q for q in self.store.catalog()}
        self.codes = {}
        for q in self.scenario:
            qid = q["queue_id"]
            self.assertEqual((catalog[qid]["doctor"], catalog[qid]["branch"]), (q["doctor"], q["branch"]))
            for visit in q["visits"]:
                code = self.store.issue(qid, sample_alias=visit["sample_alias"])
                self.codes[(qid, visit["sample_alias"])] = code
                if visit["state"] in ("serving", "completed"):
                    self.store.call_next(qid)
                    active, _ = self.store.board(qid)
                    self.store.change_active(active["id"], "serving", qid)
                    if visit["state"] == "completed":
                        self.store.change_active(active["id"], "completed", qid)

    def test_expected_counts_for_every_doctor(self):
        for q in self.scenario:
            with self.subTest(doctor=q["doctor"]):
                self.assertEqual(self.store.doctor_counts(q["queue_id"]), q["expected"])

    def test_public_board_and_private_tracking_view(self):
        with patch.dict(os.environ, {"QUEUEEASE_DATABASE_URL": self.url}):
            ui = AppTest.from_file(str(ROOT / "app.py")).run()
            self.assertFalse(ui.exception)
            ui.button(key="qe_nav_board").click().run()
            metrics = {m.label: m.value for m in ui.metric}
            self.assertEqual(metrics, {"Current token": "QE-003", "Waiting": "1",
                                       "With doctor": "1", "Seen today": "2"})
            ui.selectbox(key="board_branch").set_value("East Branch").run()
            ui.selectbox(key="board_service_1").set_value(4).run()
            metrics = {m.label: m.value for m in ui.metric}
            self.assertEqual(metrics, {"Current token": "QE04-001", "Waiting": "2",
                                       "With doctor": "1", "Seen today": "0"})
            code = self.codes[(4, "Sample Patient B")]
            self.assertTrue(all("Sample Patient" not in m.value and code not in m.value for m in ui.markdown))
            ui.button(key="qe_nav_visitor").click().run()
            next(w for w in ui.text_input if w.label == "Private tracking code").set_value(code)
            next(b for b in ui.button if b.label == "Track token").click().run()
            self.assertFalse(ui.exception)
            metrics = {m.label: m.value for m in ui.metric}
            self.assertEqual((metrics["Your token"], metrics["People ahead"], metrics["People behind you"]),
                             ("QE04-002", "0", "1"))
            self.assertTrue(any("Sample Patient B" in m.value for m in ui.success))

    def test_practice_screen_keeps_its_sample_tickets_out_of_app_database(self):
        live_url = "sqlite:///" + str(Path(self.temp.name) / "empty-app.sqlite3")
        with patch.dict(os.environ, {"QUEUEEASE_DATABASE_URL": live_url}):
            ui = AppTest.from_file(str(ROOT / "app.py")).run()
            ui.button(key="qe_jump_practice").click().run()
            self.assertFalse(ui.exception)
            metrics = {m.label: m.value for m in ui.metric}
            self.assertEqual((metrics["Current token"], metrics["Waiting"], metrics["With doctor"],
                              metrics["Seen today"]), ("DEMO-1-003", "1", "1", "2"))
            ui.selectbox(key="qe_practice_doctor").set_value(4).run()
            ui.selectbox(key="qe_practice_ticket_4").set_value(3).run()
            metrics = {m.label: m.value for m in ui.metric}
            self.assertEqual((metrics["Current token"], metrics["People ahead"],
                              metrics["People behind you"]), ("DEMO-4-001", "1", "0"))
            ui.selectbox(key="qe_practice_doctor").set_value(2).run()
            self.assertFalse(ui.exception)
            self.assertFalse(any(m.label == "People ahead" for m in ui.metric))
            ui.button(key="qe_nav_board").click().run()
            metrics = {m.label: m.value for m in ui.metric}
            self.assertEqual(metrics, {"Current token": "—", "Waiting": "0",
                                       "With doctor": "0", "Seen today": "0"})
