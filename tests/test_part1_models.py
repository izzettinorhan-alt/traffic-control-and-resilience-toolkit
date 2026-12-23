import itertools
import unittest
from fractions import Fraction
from queue_model import simulate
from workload_model import envelope, burst_excess, estimated_cost
from deadline_model import Job, schedule, drained_identity
from tenant_model import allocate


class WorkloadTests(unittest.TestCase):
    def test_matched_traces(self):
        smooth = [6]*10
        burst = [12]*5+[0]*5
        self.assertEqual(sum(smooth), sum(burst))
        self.assertEqual([envelope(smooth,w) for w in (1,5,10)], [6,30,60])
        self.assertEqual([envelope(burst,w) for w in (1,5,10)], [12,60,60])
        self.assertEqual(burst_excess(smooth,6), 0)
        self.assertEqual(burst_excess(burst,6),30)
        rows=list(simulate(burst,8))
        self.assertEqual(max(r.outstanding for r in rows),20)
        self.assertEqual(rows[7].outstanding,0)
        self.assertEqual(max(r.outstanding for r in simulate(smooth,8)),0)

    def test_short_burst(self):
        trace=[15]+[5]*9
        self.assertEqual(sum(trace),60)
        self.assertEqual(envelope(trace,1),15)
        self.assertEqual(max(r.outstanding for r in simulate(trace,8)),7)

    def test_cost(self):
        self.assertEqual(estimated_cost([1]*6),6)
        self.assertEqual(estimated_cost([1,1,1,4,4,4]),15)

    def test_exercise(self):
        self.assertEqual(envelope([4]*4,2),8)
        self.assertEqual(envelope([8,0,8,0],2),8)
        self.assertEqual(burst_excess([8,0,8,0],4),4)
        self.assertEqual([r.outstanding for r in simulate([10,2,10,2],6)], [4,0,4,0])

    def test_envelope_against_naive(self):
        for a in itertools.product(range(3),repeat=4):
            for w in range(1,5):
                self.assertEqual(envelope(a,w),max(sum(a[i:i+w]) for i in range(5-w)))

    def test_invalid_workload(self):
        for a,w in (([],1),([1],0),([-1],1),([1],2)):
            with self.subTest(a=a,w=w), self.assertRaises(ValueError):
                envelope(a,w)


class DeadlineTests(unittest.TestCase):
    def setUp(self):
        self.jobs=[Job("A",0,3,3),Job("B",1,2,4),Job("C",2,1,6)]

    def test_unconditional_identity(self):
        rows=list(schedule(self.jobs))
        self.assertEqual([r.projected_start for r in rows],[0,3,5])
        self.assertEqual([r.projected_completion for r in rows],[3,5,6])
        self.assertEqual([r.outcome for r in rows],["on_time","late","on_time"])
        l,rate,w=drained_identity(rows)
        self.assertEqual((l,rate,w),(Fraction(11,6),Fraction(1,2),Fraction(11,3)))
        self.assertEqual(l,rate*w)
        area = sum(sum(r.arrival <= t < r.projected_completion
                       for r in rows) for t in range(6))
        self.assertEqual(area, 11)
        self.assertEqual(Fraction(area, 6), l)

    def test_deadline_rejection(self):
        rows=list(schedule(self.jobs,True))
        self.assertEqual([r.outcome for r in rows],["on_time","rejected","on_time"])
        self.assertEqual(rows[-1].projected_completion,4)
        l,rate,w=drained_identity(rows)
        self.assertEqual(l,rate*w)

    def test_equal_deadline(self):
        jobs=[self.jobs[0],Job("B",1,2,5),self.jobs[2]]
        self.assertEqual([r.outcome for r in schedule(jobs,True)],["on_time"]*3)
        jobs[-1]=Job("C",2,1,5)
        self.assertEqual(list(schedule(jobs,True))[-1].outcome,"rejected")

    def test_invalid_jobs(self):
        for jobs in ([Job("x",-1,1,3)],[Job("x",0,0,3)],
                     [Job("x",0,1,-1)],[Job("x",2,1,3),Job("y",1,1,3)]):
            with self.subTest(jobs=jobs), self.assertRaises(ValueError):
                list(schedule(jobs))

    def test_empty_population(self):
        with self.assertRaises(ValueError):
            drained_identity([])


class TenantTests(unittest.TestCase):
    def test_chapter_table(self):
        self.assertEqual(allocate([12,1],8,[4,4],"first"),((8,0),0))
        self.assertEqual(allocate([12,1],8,[4,4],"strict"),((4,1),3))
        self.assertEqual(allocate([12,1],8,[4,4],"borrow"),((7,1),0))
        self.assertEqual(allocate([12,12],8,[4,4],"borrow"),((4,4),0))

    def test_exercise(self):
        self.assertEqual(allocate([8,1],10,[6,4],"strict"),((6,1),3))
        self.assertEqual(allocate([8,1],10,[6,4],"borrow"),((8,1),1))

    def test_exhaustive_domain(self):
        for d0,d1,r0,r1 in itertools.product(range(6),repeat=4):
            for cap in range(r0+r1,11):
                d=(d0,d1)
                r=(r0,r1)
                for policy in ("first","strict","borrow"):
                    grants,free=allocate(d,cap,r,policy)
                    self.assertEqual(sum(grants)+free,cap)
                    self.assertGreaterEqual(free,0)
                    for g,offer,res in zip(grants,d,r):
                        self.assertTrue(0<=g<=offer)
                        if policy!="first":
                            self.assertGreaterEqual(g,min(offer,res))
                    if policy!="strict":
                        self.assertEqual(sum(grants),min(sum(d),cap))

    def test_surplus_order(self):
        self.assertEqual(allocate([8,8,8],8,[2,2,2],"borrow"),((4,2,2),0))

    def test_invalid_configurations(self):
        for d,c,r,p in (([1],0,[1],"borrow"),([1],1,[],"first"),
                         ([-1],1,[0],"strict"),([1],1,[0],"unknown")):
            with self.subTest(d=d,c=c,r=r,p=p), self.assertRaises(ValueError):
                allocate(d,c,r,p)


if __name__ == "__main__":
    unittest.main()
