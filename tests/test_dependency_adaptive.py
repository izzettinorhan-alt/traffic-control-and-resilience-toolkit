import unittest
import random
from dependency_path import Stage,traverse
from adaptive_limit import Window,Config,update
from control_lag import simulate,summary

class PathTests(unittest.TestCase):
    def test_success(self):
        r=traverse([Stage("a",2,1),Stage("b",3,1,reserve=1)],6)
        self.assertEqual((r["reason"],r["remaining"]),("ok",1))
        self.assertEqual([x["stage"] for x in r["events"] if x["event"]=="release"],["b","a"])
    def test_deadline(self):
        r=traverse([Stage("a",2,1),Stage("b",3,1,reserve=2)],6)
        self.assertEqual(r["reason"],"deadline")
        self.assertEqual(r["remaining"],4)
        self.assertEqual(r["events"][-1]["stage"],"a")
    def test_overload(self):
        r=traverse([Stage("a",1,1),Stage("b",1,1,1),Stage("c",1,1)],10)
        self.assertEqual(r["reason"],"overload")
        self.assertNotIn("c",[x["stage"] for x in r["events"]])
    def test_boundary(self):
        self.assertEqual(traverse([Stage("a",3,1,reserve=2)],5)["reason"],"ok")
    def test_invalid(self):
        for stages,d in [([Stage("a",1,1,2)],5),([Stage("a",1,0)],5),([], -1),
                         ([Stage("a",1,1)]*2,5)]:
            with self.assertRaises(ValueError): traverse(stages,d)

class AdaptiveTests(unittest.TestCase):
    def test_increase(self):
        self.assertEqual(update(4,Window(4,4,0,20)),(5,"increase"))
    def test_decrease_on_latency(self):
        self.assertEqual(update(5,Window(5,5,0,21)),(2,"decrease"))
    def test_decrease_on_bad(self):
        self.assertEqual(update(6,Window(6,6,1,10)),(3,"decrease"))
    def test_hold_idle_and_partial(self):
        for w in (Window(2,2,0,10),Window(4,2,0,10)):
            self.assertEqual(update(4,w),(4,"hold"))
        self.assertEqual(update(4,Window(0,0,0,None)),(4,"no_samples"))
    def test_clamp(self):
        self.assertEqual(update(1,Window(1,1,1,10))[0],1)
        self.assertEqual(update(12,Window(12,12,0,10))[0],12)
    def test_invalid(self):
        for w in (Window(5,5,0,10),Window(3,2,3,10),Window(0,0,0,1),Window(1,1,0,None)):
            with self.assertRaises(ValueError): update(4,w)
        with self.assertRaises(ValueError): update(4,Window(0,0,0,None),Config(ceiling=3))
    def test_seeded_bounds(self):
        rng=random.Random(66)
        n=5
        for _ in range(200):
            a=rng.randrange(n+1); d=rng.randrange(a+1); b=rng.randrange(d+1)
            n,_=update(n,Window(a,d,b,rng.randrange(1,40) if d else None))
            self.assertTrue(1<=n<=12)

class LagTests(unittest.TestCase):
    def test_no_lag(self):
        r=simulate(16)
        self.assertEqual(summary(r)["peak_latency"],20)
        self.assertEqual(r[-1]["limit"],6)
    def test_delay(self):
        r=simulate(12,lag=2)
        self.assertEqual([x["observed"] for x in r[:2]],[None,None])
        for i in range(2,len(r)):
            self.assertEqual(r[i]["observed"],r[i-2]["latency"])
    def test_lag_overshoot(self):
        self.assertGreater(summary(simulate(16,lag=2))["peak_latency"],20)
    def test_bounds(self):
        for lag in range(4):
            r=simulate(50,lag=lag,step=4)
            self.assertTrue(all(1<=x["limit"]<=12 and 1<=x["next"]<=12 for x in r))
    def test_invalid(self):
        for kw in ({"lag":-1},{"step":0},{"low":30,"high":20},{"initial":0}):
            with self.assertRaises(ValueError): simulate(10,**kw)
    def test_strict_hysteresis(self):
        r=simulate(2,initial=6,low=20,high=20)
        self.assertEqual(r[0]["action"],"hold")
