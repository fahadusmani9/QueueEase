from concurrent.futures import ThreadPoolExecutor
import tempfile
from pathlib import Path
import unittest

from queue_store import QueueStore, QueueError


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.url = "sqlite:///" + str(Path(self.tmp.name) / "test.sqlite3")
        self.store = QueueStore(self.url)

    def tearDown(self):
        self.store.engine.dispose()
        self.tmp.cleanup()

    def test_fifo_and_reopen_from_independent_connection(self):
        a, b = self.store.issue(), self.store.issue()
        visitor = QueueStore(self.url)
        try:
            self.assertEqual(visitor.track(b)["ahead"], 1)
            self.assertEqual(self.store.call_next(), 1)
            self.assertEqual(visitor.track(a)["state"], "called")
            self.assertEqual(visitor.track(b)["estimate"], 5)
            active, _ = visitor.board()
            self.assertNotIn("tracking_code", active)
            self.store.change_active(active["id"], "serving")
            self.store.change_active(active["id"], "completed")
            self.assertEqual(visitor.track(b)["estimate"], 0)
            self.assertEqual(self.store.call_next(), 2)
        finally:
            visitor.engine.dispose()

    def test_cancel_and_invalid_transition(self):
        a, b = self.store.issue(), self.store.issue()
        self.store.cancel(a)
        self.assertEqual(self.store.track(a)["state"], "cancelled")
        self.assertEqual(self.store.track(b)["ahead"], 0)
        self.store.call_next()
        with self.assertRaises(QueueError):
            self.store.cancel(b)
        active, _ = self.store.board()
        with self.assertRaises(QueueError):
            self.store.change_active(active["id"], "completed")

    def test_unique_numbers_under_concurrent_issue(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            codes = list(pool.map(lambda _: self.store.issue(), range(25)))
        self.assertEqual(len(set(codes)), 25)
        self.assertEqual({self.store.track(c)["number"] for c in codes}, set(range(1, 26)))

    def test_two_simultaneous_calls_cannot_claim_two(self):
        self.store.issue()
        self.store.issue()
        def call(_):
            try:
                return self.store.call_next()
            except QueueError as err:
                return str(err)
        with ThreadPoolExecutor(max_workers=2) as pool:
            out = list(pool.map(call, range(2)))
        self.assertCountEqual(out, [1, "counter_busy"])
