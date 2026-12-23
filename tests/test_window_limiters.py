import itertools
import random
import unittest
from window_limiters import FixedWindow, SlidingLog, SlidingCounter, replay


class FixedWindowTests(unittest.TestCase):
    def test_boundary(self):
        result = replay(FixedWindow(10,4),[(9,4),(10,4)])
        self.assertEqual([g["accepted"] for g in result["groups"]],[4,4])
        self.assertEqual(result["peak_true_rolling_count"],8)

    def test_same_bucket(self):
        result = replay(FixedWindow(10,4),[(8,4),(9,4)])
        self.assertEqual([g["accepted"] for g in result["groups"]],[4,0])

    def test_aligned_and_rolling_bounds(self):
        rng = random.Random(6605)
        for width in (1,2,10):
            for limit in (0,1,4):
                policy = FixedWindow(width,limit)
                history = []
                for t in sorted(rng.randrange(100) for _ in range(300)):
                    if policy.allow(t):
                        history.append(t)
                    self.assertLessEqual(sum(a//width == t//width for a in history),limit)
                    self.assertLessEqual(sum(t-width < a <= t for a in history),
                                         limit if width==1 else 2*limit)

    def test_gap_no_accumulation(self):
        p=FixedWindow(10,4)
        self.assertEqual([p.allow(0) for _ in range(5)],[True]*4+[False])
        self.assertEqual([p.allow(40) for _ in range(5)],[True]*4+[False])


class SlidingLogTests(unittest.TestCase):
    def test_exact_expiry_and_duplicates(self):
        p=SlidingLog(10,4)
        result=replay(p,[(9,4),(10,4),(18,1),(19,4)])
        self.assertEqual([g["accepted"] for g in result["groups"]],[4,0,0,4])
        self.assertEqual(list(p.log),[19]*4)
        self.assertLessEqual(result["peak_true_rolling_count"],4)

    def test_oracle(self):
        rng=random.Random(6606)
        for width,limit in itertools.product((1,2,10,30),(0,1,4,20)):
            p=SlidingLog(width,limit)
            accepted=[]
            for t in sorted(rng.randrange(80) for _ in range(250)):
                expected=sum(t-width < a <= t for a in accepted)<limit
                actual=p.allow(t)
                self.assertEqual(actual,expected)
                if actual:
                    accepted.append(t)
                self.assertEqual(list(p.log),[a for a in accepted if t-width < a <= t])

    def test_left_endpoint_and_one_tick_later(self):
        p=SlidingLog(5,3)
        for t in (0,1,2):
            self.assertTrue(p.allow(t))
        self.assertTrue(p.allow(5))
        self.assertEqual(list(p.log),[1,2,5])
        self.assertFalse(p.allow(5))

    def test_mass_expiry(self):
        p=SlidingLog(10,100)
        self.assertTrue(all(p.allow(0) for _ in range(100)))
        self.assertTrue(p.allow(50))
        self.assertEqual(list(p.log),[50])


class CounterTests(unittest.TestCase):
    def test_false_admissions(self):
        approx=replay(SlidingCounter(10,4),[(9,4),(15,4)])
        exact=replay(SlidingLog(10,4),[(9,4),(15,4)])
        self.assertEqual(approx["groups"][-1]["accepted"],2)
        self.assertEqual(approx["peak_true_rolling_count"],6)
        self.assertEqual(exact["groups"][-1]["accepted"],0)

    def test_false_rejections(self):
        approx=replay(SlidingCounter(10,4),[(0,4),(15,4)])
        exact=replay(SlidingLog(10,4),[(0,4),(15,4)])
        self.assertEqual(approx["groups"][-1]["accepted"],2)
        self.assertEqual(exact["groups"][-1]["accepted"],4)

    def test_scaled_error_bounds(self):
        width=6
        # Previous bucket timestamps [0,width), current bucket starts at width.
        for previous in itertools.combinations_with_replacement(range(width),4):
            for e in range(width):
                t=width+e
                q=sum(t-width < a <= t for a in previous)
                for c in range(3):
                    p=len(previous)
                    error=width*c+(width-e)*p-width*(c+q)
                    self.assertLessEqual(-e*p,error)
                    self.assertLessEqual(error,(width-e)*p)

    def test_borrowing_no_old_counter_after_gap(self):
        p=SlidingCounter(10,4)
        for _ in range(4):
            self.assertTrue(p.allow(0))
        self.assertTrue(all(p.allow(30) for _ in range(4)))
        self.assertEqual(p.previous,0)
        self.assertFalse(p.allow(30))

    def test_conservative_bound(self):
        rng=random.Random(6607)
        for width,limit in itertools.product((1,3,10),(0,1,4,8)):
            p=SlidingCounter(width,limit,True)
            h=[]
            for t in sorted(rng.randrange(100) for _ in range(300)):
                if p.allow(t):
                    h.append(t)
                self.assertLessEqual(sum(t-width < a <= t for a in h),limit)

    def test_conservative_unnecessary_rejections(self):
        r=replay(SlidingCounter(10,4,True),[(0,4),(15,4)])
        self.assertEqual(r["groups"][-1]["accepted"],0)
        self.assertEqual(r["groups"][-1]["true_rolling_count"],0)


class ClockTests(unittest.TestCase):
    def test_invalid_configuration(self):
        for cls in (FixedWindow,SlidingLog,SlidingCounter):
            for args in ((0,1),(1,-1),(True,1),(1,1.5)):
                with self.subTest(cls=cls,args=args),self.assertRaises(ValueError):
                    cls(*args)

    def test_clock_anomalies(self):
        for cls in (FixedWindow,SlidingLog,SlidingCounter):
            p=cls(10,4)
            self.assertTrue(p.allow(9))
            for invalid in (8,-1,True,9.5):
                with self.subTest(cls=cls,invalid=invalid),self.assertRaises(ValueError):
                    p.allow(invalid)
            self.assertTrue(p.allow(9))

    def test_zero_limits(self):
        for cls in (FixedWindow,SlidingLog,SlidingCounter):
            p=cls(10,0)
            self.assertFalse(any(p.allow(t) for t in [0,0,10,100]))


if __name__ == "__main__":
    unittest.main()
