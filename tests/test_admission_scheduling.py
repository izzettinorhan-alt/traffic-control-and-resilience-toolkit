from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import random
import unittest

from permit_pool import PermitPool, Permit
from queue_budget import QueueBudget, Candidate, TRACE
from fair_queue import FairQueue, example


class PermitTests(unittest.TestCase):
    def test_weighted_trace(self):
        p=PermitPool(8)
        a=p.acquire(3);b=p.acquire(4)
        self.assertIsNotNone(a);self.assertIsNotNone(b)
        self.assertIsNone(p.acquire(2))
        self.assertEqual(p.snapshot()["held"],7)
        self.assertEqual(a.close(),3)
        c=p.acquire(2)
        self.assertIsNotNone(c)
        self.assertEqual(p.snapshot(),dict(capacity=8,available=2,held=6,live_claims=2))
        b.close();c.close()
        self.assertEqual(p.snapshot()["available"],8)

    def test_exception_release(self):
        p=PermitPool(4)
        with self.assertRaises(RuntimeError):
            with p.acquire(3):
                self.assertEqual(p.snapshot()["held"],3)
                raise RuntimeError("test")
        self.assertEqual(p.snapshot()["available"],4)

    def test_double_and_unknown_release(self):
        p=PermitPool(3)
        a=p.acquire(2)
        self.assertEqual(Permit(p).close(),0)
        self.assertEqual(a.close(),2)
        self.assertEqual(a.close(),0)
        self.assertEqual(p.snapshot()["available"],3)

    def test_simultaneous_claims(self):
        p=PermitPool(5)
        sampled=Barrier(13,timeout=5)
        release=Barrier(13,timeout=5)
        def run(_):
            h=p.acquire()
            sampled.wait()
            release.wait()
            if h is not None:
                h.close()
            return h is not None
        with ThreadPoolExecutor(max_workers=12) as pool:
            futures=[pool.submit(run,i) for i in range(12)]
            sampled.wait()
            snap=p.snapshot()
            release.wait()
            results=[f.result() for f in futures]
        self.assertEqual(snap["held"],5)
        self.assertEqual(sum(results),5)
        self.assertEqual(p.snapshot()["available"],5)

    def test_concurrent_duplicate_close(self):
        p=PermitPool(4)
        h=p.acquire(4)
        with ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _:h.close(),range(16)))
        self.assertEqual(sum(results),4)
        self.assertEqual(p.snapshot()["available"],4)

    def test_invalid_and_overweight(self):
        p=PermitPool(4)
        for cost in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                p.acquire(cost)
        self.assertIsNone(p.acquire(5))
        self.assertEqual(p.snapshot()["available"],4)


class QueueTests(unittest.TestCase):
    def test_chapter_trace(self):
        m=QueueBudget(2,2,8)
        rows=[m.offer(j) for j in TRACE]
        self.assertEqual([r["decision"] for r in rows],
                         ["admitted","admitted","admitted","admitted","count","bytes","deadline","admitted"])
        self.assertEqual(rows[-1]["worker_free"],[8,8])
        self.assertEqual([r["projected_finish"] for r in rows if r["decision"]=="admitted"],[4,6,7,8,8])

    def test_rejection_no_schedule_change(self):
        m=QueueBudget(1,1,3)
        m.offer(Candidate("a",0,4,4,1))
        before=m.snapshot()
        for b,s,d in [(0,1,4),(4,1,10)]:
            r=m.offer(Candidate("deny",0,s,d,b))
            self.assertIn(r["decision"],("deadline","bytes"))
            self.assertEqual(m.snapshot(),before)

    def test_zero_count_and_immediate(self):
        m=QueueBudget(1,0,0)
        self.assertEqual(m.offer(Candidate("a",0,1,1,3))["decision"],"admitted")
        self.assertEqual(m.offer(Candidate("b",0,1,4,0))["decision"],"count")
        self.assertEqual(m.offer(Candidate("c",1,1,2,3))["decision"],"admitted")

    def test_zero_byte_waiting(self):
        m=QueueBudget(1,2,0)
        m.offer(Candidate("a",0,3,3,10))
        self.assertEqual(m.offer(Candidate("b",0,1,4,0))["decision"],"admitted")
        self.assertEqual(m.offer(Candidate("c",0,1,5,1))["decision"],"bytes")
        self.assertEqual(m.snapshot()["waiting_count"],1)

    def test_tie_and_deadline_boundary(self):
        m=QueueBudget(2,0,0)
        r=m.offer(Candidate("a",0,1,1,0))
        self.assertEqual((r["projected_worker"],r["decision"]),(0,"admitted"))
        r=m.offer(Candidate("b",0,1,1,0))
        self.assertEqual((r["projected_worker"],r["decision"]),(1,"admitted"))

    def test_seeded_queue_bounds(self):
        rng=random.Random(6617);m=QueueBudget(3,4,12)
        for i,t in enumerate(sorted(rng.randrange(80) for _ in range(400))):
            r=m.offer(Candidate(str(i),t,rng.randrange(1,10),t+rng.randrange(1,20),rng.randrange(10)))
            self.assertLessEqual(r["waiting_count"],4)
            self.assertLessEqual(r["waiting_bytes"],12)
            if r["decision"]=="admitted":
                self.assertLessEqual(r["projected_finish"],r["candidate"]["deadline"])

    def test_invalid_order_and_cost(self):
        m=QueueBudget(1,1,3)
        m.offer(Candidate("a",2,1,3,0))
        old=m.snapshot()
        for j in (Candidate("x",1,1,3,0),Candidate("x",2,0,3,0),Candidate("x",2,1,3,-1)):
            with self.assertRaises(ValueError):
                m.offer(j)
            self.assertEqual(m.snapshot(),old)


class FairTests(unittest.TestCase):
    def test_chapter_rounds(self):
        q=example()
        counts=[]
        for _ in range(4):
            events=q.visit_round()
            counts.append(tuple(sum(c for cls,c in events if cls==k) for k in ("A","B")))
        self.assertEqual(counts,[(0,2),(4,2),(0,2),(4,2)])
        self.assertFalse(q.nonempty())
        self.assertEqual(q.snapshot()["deficit"],{"A":0,"B":0})

    def test_priority(self):
        self.assertEqual(example().drain_priority(),[("A",4)]*2+[("B",1)]*8)

    def test_large_head_carries_deficit(self):
        q=FairQueue({"a":2},{"a":1});q.enqueue("a",7)
        for _ in range(3):
            self.assertEqual(q.visit_round(),[])
        self.assertEqual(q.visit_round(),[("a",7)])
        self.assertEqual(q.snapshot()["deficit"]["a"],0)

    def test_weighted_quantum(self):
        q=FairQueue({"A":4,"B":2},{"A":2,"B":8})
        for _ in range(2):q.enqueue("A",4)
        for _ in range(8):q.enqueue("B",1)
        self.assertEqual(q.visit_round(),[("A",4),("B",1),("B",1)])
        self.assertEqual(q.visit_round(),[("A",4),("B",1),("B",1)])
        self.assertEqual(q.snapshot()["waiting"]["A"],0)

    def test_class_isolation(self):
        q=FairQueue({"a":1,"b":1},{"a":1,"b":1})
        self.assertTrue(q.enqueue("a",1))
        self.assertFalse(q.enqueue("a",1))
        self.assertFalse(q.enqueue("unknown",1))
        self.assertTrue(q.enqueue("b",1))
        self.assertEqual(q.snapshot()["waiting"],{"a":1,"b":1})

    def test_finite_drain_conservation(self):
        rng=random.Random(6618)
        q=FairQueue({"a":2,"b":3},{"a":30,"b":30})
        expected={k:[rng.randrange(1,15) for _ in range(30)] for k in ("a","b")}
        for k,values in expected.items():
            for c in values:self.assertTrue(q.enqueue(k,c))
        results={"a":[],"b":[]}
        for _ in range(sum(map(sum,expected.values()))+1):
            if not q.nonempty():break
            for k,c in q.visit_round():
                results[k].append(c)
        self.assertFalse(q.nonempty())
        self.assertEqual(results,expected)

    def test_invalid_values(self):
        with self.assertRaises(ValueError):FairQueue({"a":0},{"a":1})
        with self.assertRaises(ValueError):FairQueue({"a":1},{"b":1})
        q=FairQueue({"a":1},{"a":1})
        with self.assertRaises(ValueError):q.enqueue("a",0)


if __name__=="__main__":
    unittest.main()
