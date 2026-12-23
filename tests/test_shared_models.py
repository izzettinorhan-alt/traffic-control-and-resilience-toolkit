from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
import random
import sqlite3
import tempfile
import unittest

from atomic_model import LockedQuota, broken_experiment, locked_experiment
from shared_quota import SQLiteQuota
from grant_ledger import Ledger


class AtomicTests(unittest.TestCase):
    def test_deliberate_race(self):
        self.assertEqual(broken_experiment()["admitted"],2)
        self.assertEqual(locked_experiment()["admitted"],1)

    def test_many_contenders(self):
        q=LockedQuota(7)
        start=Barrier(16,timeout=5)
        def run(_):
            start.wait()
            return q.allow()
        with ThreadPoolExecutor(max_workers=16) as pool:
            outcomes=list(pool.map(run,range(16)))
        self.assertEqual(sum(outcomes),7)
        self.assertEqual(q.remaining,0)

    def test_weighted_conservation(self):
        q=LockedQuota(15)
        costs=[1,4,3,2,5,6,1,2,4,3]
        with ThreadPoolExecutor(max_workers=5) as pool:
            outcomes=list(pool.map(q.allow,costs))
        self.assertEqual(sum(c for c,ok in zip(costs,outcomes) if ok)+q.remaining,15)
        self.assertGreaterEqual(q.remaining,0)

    def test_invalid_cost(self):
        q=LockedQuota(3)
        for v in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                q.allow(v)
            self.assertEqual(q.remaining,3)


class SQLiteTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"quota.db"
        self.q=SQLiteQuota(self.path,5)

    def test_chapter_trace(self):
        calls=[("first",2),("first",2),("second",4),("second",4),("third",3)]
        actual=[]
        for i,c in calls:
            actual.append((self.q.decide("A",7,i,c),self.q.used("A",7)))
        self.assertEqual(actual,[(True,2),(True,2),(False,2),(False,2),(True,5)])

    def test_concurrent_unique_intents(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            r=list(pool.map(lambda i:self.q.decide("A",7,str(i),1),range(24)))
        self.assertEqual(sum(r),5)
        self.assertEqual(self.q.used("A",7),5)

    def test_concurrent_duplicate_intent(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            r=list(pool.map(lambda _:self.q.decide("A",7,"same",2),range(24)))
        self.assertTrue(all(r))
        self.assertEqual(self.q.used("A",7),2)

    def test_reopen_and_conflict(self):
        self.assertTrue(self.q.decide("A",7,"x",2))
        reopened=SQLiteQuota(self.path,5)
        self.assertTrue(reopened.decide("A",7,"x",2))
        self.assertEqual(reopened.used("A",7),2)
        for epoch,cost in [(7,3),(8,2)]:
            with self.assertRaises(ValueError):
                reopened.decide("A",epoch,"x",cost)
        self.assertEqual(reopened.used("A",7),2)
        self.assertEqual(reopened.used("A",8),0)

    def test_rollback(self):
        with self.assertRaises(RuntimeError):
            self.q.decide("A",7,"x",4,inject_failure=True)
        self.assertEqual(SQLiteQuota(self.path,5).used("A",7),0)
        self.assertTrue(self.q.decide("A",7,"x",4))
        self.assertEqual(self.q.used("A",7),4)

    def test_scope_and_config(self):
        self.assertTrue(self.q.decide("A",7,"x",5))
        self.assertTrue(self.q.decide("B",7,"x",5))
        self.assertTrue(self.q.decide("A",8,"new",5))
        with self.assertRaises(ValueError):
            SQLiteQuota(self.path,6)
        self.assertFalse(self.q.decide("A",7,"z",1))

    def test_contention_is_error(self):
        q=SQLiteQuota(self.path,5,timeout=0.01)
        with closing(self.q.connect()) as holder:
            holder.execute("BEGIN IMMEDIATE")
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    q.decide("A",7,"x",1)
            finally:
                holder.execute("ROLLBACK")
        self.assertEqual(q.used("A",7),0)
        self.assertTrue(q.decide("A",7,"x",1))

    def test_bad_intent(self):
        for e,c in ((-1,1),(1,0),(True,1),(1,1.5),(1,1<<63)):
            with self.assertRaises(ValueError):
                self.q.decide("A",e,"x",c)
        self.assertEqual(self.q.used("A",1),0)


class GrantTests(unittest.TestCase):
    def assert_invariant(self,l):
        d=l.snapshot()
        self.assertTrue(all(v>=0 for v in d.values()))
        self.assertEqual(d["total"],d["unallocated"]+d["active_remaining"]+d["spent"])

    def test_lifecycle(self):
        l=Ledger(12)
        self.assertTrue(l.issue("A",5));self.assertTrue(l.issue("B",4))
        self.assertTrue(l.spend("A","a",4));self.assertTrue(l.spend("B","b",1))
        self.assertEqual(l.snapshot(),dict(unallocated=3,active_remaining=4,spent=5,total=12))
        self.assertEqual(l.close("A"),1)
        self.assertTrue(l.issue("C",4))
        self.assertEqual(l.snapshot(),dict(unallocated=0,active_remaining=7,spent=5,total=12))
        self.assertTrue(l.spend("C","c",4));self.assertTrue(l.spend("B","b2",3))
        self.assertEqual(l.snapshot()["spent"],12)

    def test_replay_and_close(self):
        l=Ledger(10)
        self.assertTrue(l.issue("A",6));self.assertTrue(l.issue("A",6))
        self.assertEqual(l.unallocated,4)
        self.assertTrue(l.spend("A","a",6));self.assertTrue(l.spend("A","a",6))
        self.assertEqual(l.close("A"),0);self.assertEqual(l.close("A"),0)
        self.assertTrue(l.issue("A",6)) # historical result, grant remains closed
        self.assertFalse(l.spend("A","new",1))
        self.assertEqual(l.snapshot()["spent"],6)
        with self.assertRaises(ValueError):
            l.issue("A",5)
        with self.assertRaises(ValueError):
            l.spend("A","a",5)

    def test_stranded_and_returned_credit(self):
        l=Ledger(10)
        self.assertTrue(l.issue("A",6));self.assertTrue(l.issue("B",4))
        self.assertFalse(l.issue("C",1))
        self.assertEqual(l.close("A"),6)
        self.assertFalse(l.issue("C",1)) # original denial replayed
        self.assertTrue(l.issue("C2",6))
        self.assert_invariant(l)

    def test_seeded_conservation(self):
        rng=random.Random(6613)
        l=Ledger(100)
        for i in range(500):
            op=rng.randrange(3)
            if op==0 or not l.grants:
                l.issue(f"g{i}",rng.randrange(1,12))
            else:
                g=rng.choice(list(l.grants))
                if op==1:
                    l.spend(g,f"op{i}",rng.randrange(1,10))
                else:
                    l.close(g)
            self.assert_invariant(l)

    def test_invalid_inputs(self):
        l=Ledger(3)
        for amount in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                l.issue("A",amount)
        self.assertEqual(l.unallocated,3)


if __name__=="__main__":
    unittest.main()
