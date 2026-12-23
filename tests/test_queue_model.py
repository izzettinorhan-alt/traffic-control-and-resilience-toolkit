import random
import unittest

from queue_model import simulate


class QueueModelTests(unittest.TestCase):
    def test_chapter_unbounded(self):
        rows = list(simulate([12, 12, 12, 4, 4, 4], 8))
        self.assertEqual([r.outstanding for r in rows], [4, 8, 12, 8, 4, 0])
        self.assertEqual(sum(r.completed for r in rows), 48)

    def test_chapter_bounded(self):
        rows = list(simulate([12, 12, 12, 4, 4, 4], 8, 12))
        self.assertEqual([r.outstanding for r in rows], [4, 4, 4, 0, 0, 0])
        self.assertEqual([r.rejected for r in rows], [0, 4, 4, 0, 0, 0])
        self.assertEqual(sum(r.completed for r in rows), 40)

    def test_sustained_burst_solution(self):
        unbounded = list(simulate([12] * 10, 8))
        bounded = list(simulate([12] * 10, 8, 12))
        self.assertEqual(unbounded[-1].outstanding, 40)
        self.assertEqual(bounded[-1].outstanding, 4)
        self.assertEqual(sum(r.rejected for r in bounded), 36)
        self.assertEqual(sum(r.completed for r in bounded), 80)

    def test_conservation(self):
        rng = random.Random(66)
        trace = [rng.randrange(25) for _ in range(1000)]
        for bound in (None, 0, 3, 12, 100):
            prev = 0
            for row in simulate(trace, 8, bound):
                self.assertEqual(row.offered, row.admitted + row.rejected)
                self.assertEqual(prev + row.admitted, row.completed + row.outstanding)
                self.assertGreaterEqual(row.outstanding, 0)
                if bound is not None:
                    self.assertLessEqual(prev + row.admitted, bound)
                prev = row.outstanding

    def test_zero_bound(self):
        row, = simulate([5], 2, 0)
        self.assertEqual((row.admitted, row.rejected, row.completed), (0, 5, 0))

    def test_empty_trace(self):
        self.assertEqual(list(simulate([], 8)), [])

    def test_invalid_inputs(self):
        for args in (([1], 0), ([1], 2, -1), ([-1], 2), ([1.5], 2), ([1], True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                list(simulate(*args))


if __name__ == "__main__":
    unittest.main()
