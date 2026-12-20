import os, tempfile, unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from queue_store import QueueError, QueueStore, SERVICES
from prediction import predict
from hospital_tools import dispatch, rank, wa_config


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + tmp.name + "/pilot.db"
        self.db = QueueStore(self.url)
        self.addCleanup(self.db.engine.dispose)
        self.uid = self.db.account(self.db.new_pass())["id"]

    def test_forecast(self):
        at = datetime(2026, 12, 1)
        rows = [
            (at - timedelta(days=d, hours=h), 5 + h)
            for d in range(1, 13)
            for h in range(4, 16, 2)
        ]
        model = predict(rows, at, 8)
        self.assertEqual(model["method"], "regression")
        self.assertLess(model["mae"], model["baseline"])
        self.assertEqual(predict([(at, 0), (at, 121)], at, 8)["minutes"], 8)
        self.assertEqual(
            predict([(dt, 6) for dt, _ in rows], at, 8)["method"], "median"
        )
        self.assertEqual(rank([(1, 9, 4), (2, 5, 7)])[0], (7, 5, 7, 2))

    def apply(self):
        return self.db.register_site(
            self.uid,
            "Sample Hospital",
            "Lahore",
            "North",
            "Dr Sample",
            "Desk A",
            SERVICES[0],
            9,
        )

    def test_approval(self):
        rid = self.apply()
        with self.assertRaises(QueueError):
            self.apply()
        self.assertEqual(len(self.db.catalog()), 4)
        self.db.review_site(rid, False)
        self.assertEqual(len(self.db.catalog()), 4)
        q = self.db.review_site(self.apply(), True)
        code = self.db.issue(q)
        self.assertEqual(self.db.track(code)["organization"], "Sample Hospital")
        self.assertEqual(self.db.summary(q)["issued"], 1)
        self.assertEqual(sum(self.db.summary(1)["hours"]), 0)
        with self.assertRaises(QueueError):
            self.db.review_site(self.apply(), True)

    @patch("hospital_tools.sender")
    def test_alerts(self, sender):
        self.assertIsNone(wa_config({}.get))
        first, second = self.db.issue(1), self.db.issue(1)
        pair = "a" * 64
        self.db.subscribe(second, pair)
        setup = ({}, {pair: "+12025550123"})
        self.db.call_next(1)
        dispatch(self.db, 1, setup)
        dispatch(self.db, 1, setup)
        sender.return_value.assert_called_once_with("next")
        self.db.change_active(self.db.board(1)[0]["id"], "missed", 1, True)
        sender.return_value.side_effect = ValueError()
        dispatch(self.db, 1, setup)
        self.assertEqual(self.db.subscription(second)["called_state"], "failed")
        self.db.unsubscribe(second)
        self.assertIsNone(self.db.subscription(second))

    def test_app(self):
        with patch.dict(
            os.environ,
            QUEUEEASE_DATABASE_URL=self.url,
            QUEUEEASE_STAFF_PIN="test-only-long-pin",
        ):
            app = AppTest.from_file(os.path.abspath("app.py"), default_timeout=10).run()
            app.button(key="compare_home").click().run()
            self.assertFalse(app.exception)
            app.button(key="choose_3").click().run()
            self.assertFalse(app.exception)
            app.button(key="join_token").click().run()
            self.assertEqual(self.db.summary(3)["issued"], 1)
            rid = self.apply()
            app.session_state.qe_workspace = "staff"
            app.session_state.staff_unlocked = True
            app.session_state.qe_page = "admin"
            app.run()
            app.button(key=f"review_True_{rid}").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(len(self.db.catalog()), 5)
