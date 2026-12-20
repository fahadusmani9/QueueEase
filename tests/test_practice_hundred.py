import unittest
from practice_hundred import N, PracticeBank


class PracticeHundredTest(unittest.TestCase):
    def test_fifo_completes_all_hundred(self):
        bank=PracticeBank()
        key=bank.start()
        self.assertEqual(bank.manager(key)[1].count("waiting"), N)
        for i in range(1, N+1):
            self.assertTrue(bank.advance(key, i-1 or None, "next"))
            self.assertEqual(bank.manager(key)[0], i)
        self.assertTrue(bank.advance(key, N, "finish"))
        self.assertEqual(bank.manager(key)[1], ("completed",)*N)
        self.assertFalse(bank.advance(key, None, "next"))

    def test_missed_visitor_and_isolation(self):
        bank=PracticeBank()
        a,b=bank.start(),bank.start()
        first,second=bank.code(a,1),bank.code(a,2)
        self.assertEqual(bank.visitor(second), (2,"waiting",None,1))
        bank.advance(a,None,"next")
        self.assertEqual(bank.visitor(second), (2,"waiting",1,1))
        bank.advance(a,1,"missed")
        self.assertEqual(bank.visitor(first), (1,"missed",2,0))
        self.assertEqual(bank.visitor(second), (2,"called",2,0))
        self.assertEqual(bank.manager(b)[0], None)
        self.assertFalse(bank.advance(a,1,"next"))
        self.assertIsNone(bank.visitor(a))
        self.assertIsNone(bank.visitor(bank.code(b,2).split('.')[0]+'.'+second.split('.')[1]))

    def test_issue_a_new_practice_ticket(self):
        bank=PracticeBank()
        key=bank.start()
        self.assertEqual(bank.issue(key),101)
        self.assertEqual(bank.visitor(bank.code(key,101)),(101,"waiting",None,100))
        self.assertIsNone(bank.code(key,102))
