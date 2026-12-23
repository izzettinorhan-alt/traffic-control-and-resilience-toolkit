"""Deterministic check-then-act race and serialized fixed permit budget."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock
import json


class LockedQuota:
    def __init__(self, allowance):
        if type(allowance) is not int or allowance < 0:
            raise ValueError("allowance must be nonnegative integer")
        self.remaining = allowance
        self.lock = Lock()

    def allow(self, cost=1):
        if type(cost) is not int or cost <= 0:
            raise ValueError("cost must be positive integer")
        with self.lock:
            if cost > self.remaining:
                return False
            self.remaining -= cost
            return True


def broken_experiment():
    remaining = 1
    barrier = Barrier(2, timeout=5)
    def broken():
        nonlocal remaining
        observed = remaining
        barrier.wait()
        if observed < 1:
            return False
        remaining = observed - 1
        return True
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: broken(), range(2)))
    return {"policy":"deliberately_broken","offered":2,
            "admitted":sum(results),"remaining":remaining}


def locked_experiment():
    quota=LockedQuota(1)
    barrier=Barrier(2,timeout=5)
    def worker(_):
        barrier.wait()
        return quota.allow()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(worker,range(2)))
    return {"policy":"locked","offered":2,"admitted":sum(results),
            "remaining":quota.remaining}


if __name__=="__main__":
    print(json.dumps(broken_experiment()))
    print(json.dumps(locked_experiment()))
