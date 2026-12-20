import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from queue_store import QueueStore, QueueError
from pilot_alerts import monitor, sender


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = QueueStore("sqlite:///" + str(Path(tmp.name) / "test.sqlite3"))
        self.addCleanup(self.db.engine.dispose)

    def test_100(self):
        db = self.db
        ids = [db.account(db.new_pass())["id"] for i in range(100)]
        codes = [db.issue(1, uid=uid) for uid in ids]
        self.assertEqual(len(set(codes)), 100)
        self.assertEqual(db.call_next(1), 1)
        for n, code in enumerate(codes, 1):
            active, waiting = db.board(1)
            self.assertEqual(active["number"], n)
            self.assertEqual(len(waiting), 100 - n)
            db.verify_start(active["id"], code, 1)
            if n == 50:
                r = db.track(codes[50])
                self.assertEqual(
                    (r["active"], r["ahead"], r["behind"], r["state"]),
                    (50, 0, 49, "waiting"),
                )
                self.assertEqual(db.notices(ids[50])[0]["kind"], "next")
            db.change_active(active["id"], "completed", 1, True)
            if n == 50:
                self.assertEqual(db.track(codes[50])["state"], "called")
                self.assertEqual(db.notices(ids[50])[0]["kind"], "called")
        self.assertEqual(db.board(1), (None, []))

    def test_repeat_and_skip(self):
        for _ in range(3):
            self.db.issue(1)
        other = self.db.issue(2)
        self.db.call_next(1)
        i = self.db.board(1)[0]["id"]

        def miss(_):
            try:
                return self.db.change_active(i, "missed", 1, True)
            except QueueError:
                return "stale"

        with ThreadPoolExecutor(2) as p:
            self.assertCountEqual(p.map(miss, range(2)), [2, "stale"])
        self.assertEqual(self.db.board(1)[0]["number"], 2)
        self.assertEqual(self.db.track(other)["state"], "waiting")

    def test_atomic(self):
        db = self.db
        db.issue(1)
        db.issue(1)
        db.call_next(1)
        i = db.board(1)[0]["id"]
        with patch.object(db, "_claim", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                db.change_active(i, "missed", 1, True)
        self.assertEqual(db.board(1)[0]["id"], i)

    def test_alerts(self):
        msgs = []
        stream = iter(
            [dict(state="waiting", ahead=i) for i in (2, 1, 0, 0)]
            + [dict(state="called")]
        )
        monitor(lambda: next(stream), msgs.append, pause=lambda _: None)
        self.assertEqual(msgs, ["next", "called"])
        with self.assertRaises(ValueError):
            sender({"QE_ALERT_MODE": "sms"})
        with patch("builtins.print") as log:
            sender({})("called")
            self.assertEqual(log.call_args.args[0], "SIMULATED")
