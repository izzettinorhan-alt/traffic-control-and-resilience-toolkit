from fractions import Fraction
import itertools
import random
import unittest

from bucket_models import TokenBucket, DebtMeter, FIFOShaper
from policy_tournament import TRACES, compare


class TokenTests(unittest.TestCase):
    def test_weighted_chapter_trace(self):
        p=TokenBucket(5,Fraction(1,2))
        rows=[]
        for t,c in [(0,3),(0,3),(1,2),(2,2),(4,2)]:
            rows.append((p.allow(t,c),p.available,p.balance))
        self.assertEqual(rows,[(True,5,2),(False,2,2),
                               (True,Fraction(5,2),Fraction(1,2)),
                               (False,1,1),(True,2,0)])

    def test_fractional_credit_after_rejections(self):
        p=TokenBucket(1,Fraction(1,3))
        self.assertEqual([p.allow(t) for t in range(4)],[True,False,False,True])

    def test_capacity_and_cost(self):
        p=TokenBucket(5,1)
        self.assertFalse(p.allow(100,6))
        self.assertEqual(p.balance,5)
        self.assertTrue(p.allow(100,5))

    def test_zero_rate(self):
        p=TokenBucket(2,0)
        self.assertTrue(p.allow(0,2))
        self.assertFalse(p.allow(100))

    def test_admission_envelope(self):
        rng=random.Random(6608)
        for cap,rate in itertools.product((0,1,5,12),(Fraction(0),Fraction(1,3),Fraction(2))):
            p=TokenBucket(cap,rate)
            trace=sorted((rng.randrange(40),rng.randrange(1,6)) for _ in range(100))
            accepted=[(t,c) for t,c in trace if p.allow(t,c)]
            for s in range(40):
                for t in range(s,40):
                    total=sum(c for at,c in accepted if s<=at<=t)
                    self.assertLessEqual(total,cap+rate*(t-s))


class DebtTests(unittest.TestCase):
    def test_duality(self):
        rng=random.Random(6609)
        for cap,rate in itertools.product((0,1,4,9),(Fraction(0),Fraction(1,2),Fraction(3))):
            a,b=TokenBucket(cap,rate),DebtMeter(cap,rate)
            trace=sorted((rng.randrange(80),rng.randrange(1,8)) for _ in range(300))
            for t,c in trace:
                self.assertEqual(a.allow(t,c),b.allow(t,c))
                self.assertEqual(a.balance+b.debt,cap)

    def test_draining_and_rejection(self):
        p=DebtMeter(4,1)
        self.assertTrue(p.allow(0,4))
        self.assertFalse(p.allow(1,2))
        self.assertEqual(p.debt,3)
        self.assertTrue(p.allow(2,2))
        self.assertEqual(p.debt,4)


class ShaperTests(unittest.TestCase):
    def test_chapter_trace(self):
        p=FIFOShaper(4,1)
        self.assertEqual([p.offer(0) for _ in range(4)],[1,2,3,4])
        self.assertEqual([p.offer(1) for _ in range(2)],[5,None])

    def test_fractional_service(self):
        p=FIFOShaper(4,Fraction(1,2))
        self.assertEqual([p.offer(0) for _ in range(4)],[2,4,6,8])
        self.assertIsNone(p.offer(1))
        self.assertEqual(p.offer(2),10)

    def test_weighted_exercise(self):
        p=FIFOShaper(10,2)
        self.assertEqual(p.offer(3,10),8)
        self.assertEqual(p.offer(5,4),10)

    def test_shaper_debt_equivalence(self):
        rng=random.Random(6619)
        for cap,rate in itertools.product((0,1,5,12),(Fraction(1,3),Fraction(2))):
            s,d=FIFOShaper(cap,rate),DebtMeter(cap,rate)
            for t,c in sorted((rng.randrange(50),rng.randrange(1,9)) for _ in range(150)):
                finish=s.offer(t,c)
                self.assertEqual(finish is not None,d.allow(t,c))
                self.assertEqual(rate*max(0,s.finish-t),d.debt)
                if finish is not None:
                    self.assertLessEqual(finish-t,Fraction(cap)/rate)

    def test_idle_no_carry(self):
        p=FIFOShaper(4,1)
        self.assertEqual(p.offer(0,4),4)
        self.assertEqual(p.offer(20),21)


class InputTests(unittest.TestCase):
    def test_bad_configuration(self):
        for cls in (TokenBucket,DebtMeter,FIFOShaper):
            for args in ((-1,1),(1,-1),(True,1),(1,1.5)):
                with self.subTest(cls=cls,args=args),self.assertRaises(ValueError):
                    cls(*args)
        with self.assertRaises(ValueError):
            FIFOShaper(4,0)

    def test_bad_attempt_preserves_state(self):
        for p in (TokenBucket(4,1),DebtMeter(4,1),FIFOShaper(4,1)):
            call=p.offer if isinstance(p,FIFOShaper) else p.allow
            call(5)
            for args in ((4,1),(6,0),(6,-1),(6,1.5),(True,1)):
                state=vars(p).copy()
                with self.subTest(args=args),self.assertRaises(ValueError):
                    call(*args)
                self.assertEqual(vars(p),state)


class TournamentTests(unittest.TestCase):
    def test_boundary(self):
        r=compare(TRACES["boundary"])
        self.assertEqual(r["fixed"]["admitted"],8)
        self.assertTrue(all(v["admitted"]==4 for k,v in r.items() if k!="fixed"))
        self.assertEqual([x["finish"] for x in r["shaper"]["scheduled"]],["23/2","14","33/2","19"])

    def test_late_burst(self):
        r=compare(TRACES["late_burst"])
        for name in ("weighted","token","debt","shaper"):
            self.assertEqual(r[name]["admitted"],6)
            self.assertEqual(r[name]["peak_true_rolling_count"],6)
        for name in ("log","conservative"):
            self.assertEqual(r[name]["admitted"],4)

    def test_all_traces_conservation_and_contracts(self):
        for trace in TRACES.values():
            r=compare(trace)
            for name,row in r.items():
                self.assertEqual(row["offered"],row["admitted"]+row["rejected"])
                if name in ("log","conservative"):
                    self.assertLessEqual(row["peak_true_rolling_count"],4)
                if name=="shaper":
                    self.assertTrue(all(Fraction(a["lag"])<=10 for a in row["scheduled"]))
            self.assertEqual(r["token"]["accepted_ticks"],r["debt"]["accepted_ticks"])
            self.assertEqual(r["debt"]["accepted_ticks"],r["shaper"]["accepted_ticks"])

    def test_smooth_and_idle(self):
        for name in ("token","debt","shaper"):
            self.assertEqual(compare(TRACES["smooth"])[name]["rejected"],0)
            self.assertEqual(compare(TRACES["post_idle"])[name]["rejected"],0)


if __name__=="__main__":
    unittest.main()
