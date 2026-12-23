import unittest
import random
from shedding_model import Job, allocate
from retry_budget import Call, replay

class SheddingTests(unittest.TestCase):
    def test_priority_then_fifo(self):
        r = allocate([Job("a", 1, 2), Job("b", 2, 2), Job("c", 1, 2)], 4)
        self.assertEqual([(x["key"],x["mode"]) for x in r["rows"]], [("b","full"),("a","full"),("c","shed")])
    def test_reduction(self):
        self.assertEqual(allocate([Job("a",1,3,1)],1)["rows"][0]["mode"],"reduced")
    def test_no_reduction_when_disabled(self):
        self.assertEqual(allocate([Job("a",1,3,1)],1,False)["remaining"],1)
    def test_zero(self):
        self.assertEqual(allocate([Job("a",1,2)],0)["rows"][0]["mode"],"shed")
    def test_skip_and_continue(self):
        r=allocate([Job("a",2,5),Job("b",1,1)],1)
        self.assertEqual([x["mode"] for x in r["rows"]],["shed","full"])
    def test_duplicate(self):
        with self.assertRaises(ValueError): allocate([Job("a",1,1)]*2,4)
    def test_invalid(self):
        for j in [Job("a",1,0),Job("a",1,2,2),Job("a",1,2,0)]:
            with self.assertRaises(ValueError): allocate([j],4)
        with self.assertRaises(ValueError): allocate([], -1)
    def test_conservation(self):
        rng=random.Random(66)
        for _ in range(100):
            jobs=[Job(str(i),rng.randrange(3),rng.randrange(2,8),1) for i in range(20)]
            b=rng.randrange(60)
            r=allocate(jobs,b)
            self.assertEqual(len(r["rows"]),len(jobs))
            self.assertEqual(sum(x["cost"] for x in r["rows"])+r["remaining"],b)
            self.assertGreaterEqual(r["remaining"],0)

class RetryTests(unittest.TestCase):
    def test_success(self):
        self.assertEqual(replay([Call("a",("transient","ok"))],1)["rows"][0],
                         {"key":"a","attempts":2,"elapsed":25,"reason":"ok"})
    def test_no_budget(self):
        self.assertEqual(replay([Call("a",("transient","ok"))],0)["rows"][0]["reason"],"budget")
    def test_permanent(self):
        self.assertEqual(replay([Call("a",("permanent","ok"))],2)["remaining"],2)
    def test_unsafe(self):
        self.assertEqual(replay([Call("a",("transient","ok"),False)],2)["rows"][0]["reason"],"unsafe")
    def test_deadline_boundary(self):
        for d,n in [(9,0),(10,1),(24,1),(25,2)]:
            r=replay([Call("a",("transient","ok"),deadline=d)],2)
            self.assertEqual(r["attempts"],n)
            self.assertEqual(r["remaining"],2-max(0,n-1))
    def test_attempt_cap(self):
        r=replay([Call("a",("transient",))],10)
        self.assertEqual(r["attempts"],3)
        self.assertEqual(r["remaining"],8)
    def test_shared_budget(self):
        r=replay([Call("a",("transient",)),Call("b",("transient","ok"))],1)
        self.assertEqual(r["attempts"],3)
        self.assertEqual(r["successes"],0)
    def test_invalid(self):
        with self.assertRaises(ValueError): replay([], -1)
        with self.assertRaises(ValueError): replay([Call("a",())], 1)
        with self.assertRaises(ValueError): replay([Call("a",("ok",))]*2,1)
    def test_bound(self):
        rng=random.Random(66)
        for _ in range(100):
            calls=[Call(str(i),tuple(rng.choice(("ok","transient","permanent")) for _ in range(3)),
                        deadline=rng.randrange(50)) for i in range(20)]
            b=rng.randrange(20)
            r=replay(calls,b)
            self.assertEqual(r["attempts"]-r["initials"],b-r["remaining"])
            self.assertLessEqual(r["attempts"],r["initials"]+b)
            self.assertTrue(all(row["elapsed"]<=c.deadline for row,c in zip(r["rows"],calls)))
