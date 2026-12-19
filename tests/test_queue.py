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

    def test_branches_and_services_have_isolated_queues(self):
        catalog = self.store.catalog()
        self.assertEqual({q["branch"] for q in catalog}, {"Main Branch", "East Branch"})
        a = self.store.issue(1)
        b = self.store.issue(3)
        self.assertEqual(self.store.track(b)["branch"], "East Branch")
        self.assertEqual(self.store.track(b)["ahead"], 0)
        self.assertEqual(self.store.call_next(3), 1)
        self.assertEqual(self.store.track(a)["state"], "waiting")
        self.assertEqual(self.store.track(b)["state"], "called")
        active, _ = self.store.board(3)
        with self.assertRaises(QueueError):
            self.store.change_active(active["id"], "serving", 1)
        with self.assertRaises(QueueError):
            self.store.cancel(a, 3)
        self.store.change_active(active["id"], "serving", 3)
        self.assertEqual(self.store.track(b)["state"], "serving")

    def test_seed_preserves_active_queue_on_reopen(self):
        code = self.store.issue(2)
        another = QueueStore(self.url)
        try:
            second = another.issue(2)
            self.assertEqual(another.track(second)["number"], 2)
            self.assertEqual(another.track(code)["state"], "waiting")
        finally:
            another.engine.dispose()

    def test_reception_ticket_and_doctor_counts(self):
        first = self.store.issue(3, sample_alias="Sample Patient A")
        mine = self.store.issue(3, sample_alias="Sample Patient B")
        self.store.issue(3, sample_alias="Sample Patient C")
        with self.assertRaises(QueueError):
            self.store.issue(3, sample_alias="not-a-seeded-alias")
        status = self.store.track(mine)
        self.assertEqual((status["sample_alias"], status["ahead"], status["behind"]),
                         ("Sample Patient B", 1, 1))
        self.assertEqual(self.store.doctor_counts(3)["waiting"], 3)
        self.assertEqual(self.store.doctor_counts(1)["waiting"], 0)
        self.store.call_next(3)
        active, waiting = self.store.board(3)
        self.assertNotIn("sample_alias", active)
        self.assertNotIn("tracking_code", waiting[0])
        self.store.change_active(active["id"], "serving", 3)
        self.assertEqual(self.store.doctor_counts(3)["with_doctor"], 1)
        self.store.change_active(active["id"], "completed", 3)
        self.assertEqual(self.store.track(first)["state"], "completed")
        self.assertEqual(self.store.doctor_counts(3)["served_today"], 1)
        self.assertEqual(self.store.track(mine)["ahead"], 0)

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
