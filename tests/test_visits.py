import os, tempfile, unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timedelta
from streamlit.testing.v1 import AppTest
from queue_store import QueueStore, QueueError, PK


class Visits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + str(Path(tmp.name) / "visits.db")
        self.db = QueueStore(self.url)
        self.addCleanup(self.db.engine.dispose)
        self.uid = self.db.account(self.db.new_pass())["id"]
        self.day = (datetime.now(PK) + timedelta(days=1)).strftime("%Y-%m-%d 09:00")

    def test_slot(self):
        b = self.db.account(self.db.new_pass())["id"]

        def reserve(uid):
            try:
                self.db.reserve(uid, 1, self.day)
                return True
            except QueueError:
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(reserve, [self.uid, b])), [True, False])
        loser = b if self.db.reservation(self.uid) else self.uid
        self.db.reserve(loser, 2, self.day)
        with self.assertRaises(QueueError):
            self.db.reserve(loser, 1, self.day)
        self.assertEqual(self.db.reservation(loser)["qid"], 2)
        with patch(
            "queue_store.now",
            return_value=datetime.fromisoformat(self.day).replace(tzinfo=PK),
        ):
            self.db.admit(1)
            self.db.admit(1)
            self.db.admit(2)
        self.assertEqual(len(self.db.board(1)[1]), 1)
        self.assertEqual(len(self.db.board(2)[1]), 1)

    def test_verify(self):
        code = self.db.issue(2, uid=self.uid)
        with self.assertRaises(QueueError):
            self.db.issue(1, uid=self.uid)
        self.db.call_next(2)
        a = self.db.board(2)[0]
        with self.assertRaises(QueueError):
            self.db.verify_start(a["id"], "invalid", 2)
        self.db.verify_start(a["id"], code, 2)
        self.db.change_active(a["id"], "completed", 2)
        self.assertEqual(self.db.notices(self.uid)[0]["kind"], "completed")
        self.assertIsNone(self.db.current(self.uid))

    def test_screens(self):
        with patch.dict(
            os.environ,
            QUEUEEASE_DATABASE_URL=self.url,
            QUEUEEASE_STAFF_PIN="fixture-passphrase",
        ):
            a = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=12
            ).run()

            def press(label):
                next(x for x in a.button if x.label == label).click().run()
                self.assertFalse(a.exception)

            press("Create account")
            press("Generate my sign-in key")
            key = a.session_state["passkey"]
            press("Save preferences")
            press("Appointments")
            press("Confirm booking")
            press("Cancel reservation")
            press("Visitor dashboard")
            press("Join the queue")
            press("My token")
            code = a.session_state["current_code"]
            press("Notifications")
            press("Sign out")
            press("Sign in")
            a.text_input[0].set_value(key)
            press("Sign in")
            self.assertEqual(a.session_state["current_code"], code)
            press("I’m clinic staff")
            a.text_input[0].set_value("fixture-passphrase")
            press("Unlock staff counter")
            press("Call next token")
            a.text_input[-1].set_value(code)
            press("Verify and start service")
            press("Complete service")
            press("Administration")
            press("Save duration")
            press("Back to visitor")
            a.radio[0].set_value("اردو").run()
            self.assertFalse(a.exception)
