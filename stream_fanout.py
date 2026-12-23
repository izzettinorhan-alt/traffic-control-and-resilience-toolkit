"""Bounded per-subscriber payload queues; whole-frame drain."""
from collections import deque
import json

class Fanout:
    def __init__(self, capacities, policy="stall"):
        if not capacities or any(type(c) is not int or c <= 0 for c in capacities.values()):
            raise ValueError("positive integer byte capacities required")
        if policy not in ("stall", "disconnect"):
            raise ValueError("unknown policy")
        self.caps = dict(capacities)
        self.policy = policy
        self.queues = {c: deque() for c in capacities}
        self.used = dict.fromkeys(capacities, 0)
        self.active = set(capacities)
        self.delivered = dict.fromkeys(capacities, 0)
        self.discarded = dict.fromkeys(capacities, 0)
        self.accepted = dict.fromkeys(capacities, 0)

    def publish(self, size):
        if type(size) is not int or size <= 0:
            raise ValueError("positive frame size required")
        if not self.active:
            return "no_subscribers"
        blocked = [c for c in self.caps if c in self.active and self.used[c] + size > self.caps[c]]
        if blocked and self.policy == "stall":
            return "stalled"
        for c in blocked:
            self.discarded[c] += self.used[c]
            self.used[c] = 0
            self.queues[c].clear()
            self.active.remove(c)
        if not self.active:
            return "no_subscribers"
        for c in self.caps:
            if c in self.active:
                self.queues[c].append(size)
                self.used[c] += size
                self.accepted[c] += size
        return "accepted"

    def drain(self, consumer):
        q = self.queues[consumer]
        if not q:
            return 0
        n = q.popleft()
        self.used[consumer] -= n
        self.delivered[consumer] += n
        return n

    def snapshot(self):
        return {"active": sorted(self.active), "buffered": dict(self.used),
                "delivered": dict(self.delivered), "discarded": dict(self.discarded),
                "accepted": dict(self.accepted)}

def example():
    for policy in ("stall", "disconnect"):
        f = Fanout({"fast": 6, "slow": 6}, policy)
        outcomes = []
        for _ in range(4):
            outcomes.append(f.publish(3))
            f.drain("fast")
        print(json.dumps({"policy": policy, "outcomes": outcomes, **f.snapshot()}))

if __name__ == "__main__":
    example()
