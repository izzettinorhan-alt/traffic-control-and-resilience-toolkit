import unittest
import random
from load_experiment import run as load
from recovery_model import run as recovery
from rollout_gate import decide
from capstone import Job,run
from local_http_lab import run as http

class LoadTests(unittest.TestCase):
    def test_open(self):
        s=load("open")
        self.assertEqual((s["offered"],s["admitted"],s["completed"],s["outstanding"]),(36,11,6,5))
    def test_closed(self):
        s=load("closed")
        self.assertEqual((s["offered"],s["rejected"],s["completed"],s["outstanding"]),(9,0,6,3))
    def test_bounds(self):
        for mode in ("open","closed"):
            for b in (1,2,7):
                s=load(mode,bound=b)
                self.assertEqual(s["offered"],s["admitted"]+s["rejected"])
                self.assertEqual(s["admitted"],s["completed"]+s["outstanding"])
                self.assertTrue(all(x["active"]+x["waiting"]<=b for x in s["trace"]))
    def test_invalid(self):
        with self.assertRaises(ValueError): load("other")
        with self.assertRaises(ValueError): load("open",duration=0)

class RecoveryTests(unittest.TestCase):
    def test_outage(self):
        rows=recovery([2]*9,[2,2,0,0,0,2,3,3,3],4,2)
        self.assertEqual(sum(x["shed"] for x in rows),2)
        self.assertEqual(sum(x["expired"] for x in rows),2)
        self.assertEqual(rows[-1]["remaining"],0)
    def test_expiry_equality(self):
        r=recovery([1,0,0],[0,1,1],2,1)
        self.assertEqual(r[1]["completed"],1)
    def test_seeded_conservation(self):
        rng=random.Random(66)
        for _ in range(40):
            rows=recovery([rng.randrange(6) for _ in range(30)],[rng.randrange(4) for _ in range(30)],5,2)
            for i,x in enumerate(rows):
                prev=rows[i-1]["remaining"] if i else 0
                self.assertEqual(prev+x["admitted"],x["completed"]+x["expired"]+x["remaining"])
                self.assertEqual(x["offered"],x["admitted"]+x["shed"])
                self.assertLessEqual(x["remaining"],5)
    def test_invalid(self):
        with self.assertRaises(ValueError): recovery([1],[1,2],2,1)

class RolloutTests(unittest.TestCase):
    def test_exact_boundary(self):
        self.assertEqual(decide((100,5,8)),"eligible_for_review")
        self.assertEqual(decide((100,6,8)),"rollback")
    def test_small_sample(self):
        self.assertEqual(decide((20,0,6)),"hold")
        self.assertEqual(decide((20,0,9)),"rollback")
    def test_invalid(self):
        with self.assertRaises(ValueError): decide((1,2,3))

class CapstoneTests(unittest.TestCase):
    def test_quota(self):
        r=run([[Job("a","A",2),Job("b","A",2)]],[1],{"A":1},3)
        self.assertEqual(r["outcomes"],{"b":"quota","a":"ok"})
    def test_queue_shed(self):
        r=run([[Job("a","A",2),Job("b","A",2)]],[0],{"A":2},1)
        self.assertEqual(r["outcomes"],{"b":"shed"})
        self.assertEqual(r["pending"],["a"])
        self.assertEqual(r["charges"],{"A":1})
    def test_fair_first_round(self):
        r=run([[Job("a","A",1),Job("b","A",1),Job("c","B",1)]],[2],{"A":2,"B":1},3)
        self.assertEqual(r["outcomes"],{"a":"ok","c":"ok"})
    def test_retry(self):
        b=[[Job("a","A",1,True)],[]]
        r=run(b,[2,1],{"A":1},1,1)
        self.assertEqual(r["attempts"],{"a":2})
        self.assertEqual(r["outcomes"],{"a":"ok"})
        self.assertEqual(r["retry_remaining"],0)
    def test_retry_expiry(self):
        r=run([[Job("a","A",1,True)],[],[]],[1,0,1],{"A":1},1,1)
        self.assertEqual(r["outcomes"],{"a":"expired"})
        self.assertEqual(r["attempts"],{"a":1})
        self.assertEqual(r["retry_remaining"],0)
    def test_invalid(self):
        with self.assertRaises(ValueError): run([[Job("a","B",1)]],[1],{"A":1},1)
        with self.assertRaises(ValueError): run([[Job("a","A",1)]*2],[1],{"A":1},1)
    def test_seeded_conservation(self):
        rng=random.Random(66)
        for _ in range(30):
            batches=[[Job(f"{t}-{i}",rng.choice(["A","B"]),t+rng.randrange(3),bool(rng.randrange(2)))
                      for i in range(rng.randrange(6))] for t in range(20)]
            caps=[rng.randrange(4) for _ in batches]
            r=run(batches,caps,{"A":2,"B":1},3,4)
            self.assertEqual(len(r["outcomes"])+len(r["pending"]),sum(map(len,batches)))
            self.assertTrue(not (set(r["outcomes"])&set(r["pending"])))
            self.assertTrue(all(n<=3 for x in r["trace"] for n in x["queued"].values()))
            self.assertTrue(all(x["dispatched"]<=c for x,c in zip(r["trace"],caps)))
            self.assertLessEqual(sum(n-1 for n in r["attempts"].values()),4)

class HttpTests(unittest.TestCase):
    def test_actual_local_contention(self):
        r=http()
        self.assertEqual(r["held_statuses"],[200,200])
        self.assertEqual(r["contending_statuses"],[503]*4)
        self.assertEqual(r["during"]["held"],2)
        self.assertEqual(r["recovery_status"],200)
        self.assertEqual(r["final"]["held"],0)
