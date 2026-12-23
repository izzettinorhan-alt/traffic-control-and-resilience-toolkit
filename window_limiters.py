"""Sequential unit-cost quota models with explicit integer-tick clocks."""
from collections import deque
import json


class ClockedQuota:
    def __init__(self, width, limit):
        if (type(width) is not int or width <= 0
            or type(limit) is not int or limit < 0):
            raise ValueError("width must be positive and limit nonnegative integer")
        self.width = width
        self.limit = limit
        self.last = None

    def _clock(self, t):
        if type(t) is not int or t < 0 or (self.last is not None and t < self.last):
            raise ValueError("timestamps must be nonnegative and nondecreasing integers")
        self.last = t


class FixedWindow(ClockedQuota):
    def __init__(self, width, limit):
        super().__init__(width, limit)
        self.bucket = None
        self.count = 0

    def allow(self, t):
        self._clock(t)
        k = t // self.width
        if k != self.bucket:
            self.bucket, self.count = k, 0
        if self.count == self.limit:
            return False
        self.count += 1
        return True


class SlidingLog(ClockedQuota):
    def __init__(self, width, limit):
        super().__init__(width, limit)
        self.log = deque()

    def allow(self, t):
        self._clock(t)
        while self.log and self.log[0] <= t - self.width:
            self.log.popleft()
        if len(self.log) >= self.limit:
            return False
        self.log.append(t)
        return True


class SlidingCounter(ClockedQuota):
    def __init__(self, width, limit, conservative=False):
        super().__init__(width, limit)
        self.bucket = None
        self.previous = 0
        self.current = 0
        self.conservative = conservative

    def allow(self, t):
        self._clock(t)
        k, elapsed = divmod(t, self.width)
        if self.bucket != k:
            self.previous = self.current if self.bucket is not None and k == self.bucket + 1 else 0
            self.current = 0
            self.bucket = k
        weight = self.width if self.conservative else self.width - elapsed
        prospective_scaled = self.width * (self.current + 1) + weight * self.previous
        if prospective_scaled > self.width * self.limit:
            return False
        self.current += 1
        return True


def replay(policy, groups):
    history = []
    results = []
    peak = 0
    for t, offered in groups:
        if type(offered) is not int or offered < 0:
            raise ValueError("offered must be a nonnegative integer")
        count = 0
        for _ in range(offered):
            if policy.allow(t):
                count += 1
                history.append(t)
            peak = max(peak, sum(t-policy.width < a <= t for a in history))
        results.append({"tick": t, "offered": offered, "accepted": count,
                        "true_rolling_count": sum(t-policy.width < a <= t for a in history)})
    return {"groups": results, "peak_true_rolling_count": peak}


def main():
    cases = {
        "boundary_expiry": [(9,4),(10,4),(18,1),(19,4)],
        "same_bucket": [(8,4),(9,4)],
        "early_previous": [(0,4),(15,4)],
        "late_previous": [(9,4),(15,4)],
        "gap": [(0,4),(30,4)],
    }
    for label, trace in cases.items():
        for name, policy in (
            ("fixed", FixedWindow(10,4)),
            ("log", SlidingLog(10,4)),
            ("weighted", SlidingCounter(10,4)),
            ("conservative", SlidingCounter(10,4,True)),
        ):
            print(json.dumps({"trace": label, "policy": name,
                              **replay(policy, trace)}))


if __name__ == "__main__":
    main()
