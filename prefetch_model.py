"""Serial broker-delivery ledger; not an AMQP implementation."""
from collections import deque
import json

class Ledger:
    def __init__(self, messages, limits):
        messages = list(messages)
        if len(set(messages)) != len(messages):
            raise ValueError("message IDs must be distinct")
        if not limits or any(type(n) is not int or n <= 0 for n in limits.values()):
            raise ValueError("positive finite prefetch required")
        self.ready = deque(messages)
        self.limits = dict(limits)
        self.live = {}  # delivery tag -> (consumer, message)
        self.done = []
        self.next_tag = 1
        self.deliveries = 0

    def deliver(self, consumer):
        limit = self.limits[consumer]
        if sum(owner == consumer for owner, _ in self.live.values()) >= limit or not self.ready:
            return None
        tag = self.next_tag
        self.next_tag += 1
        message = self.ready.popleft()
        self.live[tag] = (consumer, message)
        self.deliveries += 1
        return tag, message

    def ack(self, consumer, tag):
        owner, message = self.live[tag]
        if owner != consumer:
            raise ValueError("not delivery owner")
        del self.live[tag]
        self.done.append(message)

    def disconnect(self, consumer):
        if consumer not in self.limits:
            raise KeyError(consumer)
        tags = [tag for tag, (owner, _) in self.live.items() if owner == consumer]
        for tag in tags:
            _, message = self.live.pop(tag)
            self.ready.append(message)
        return len(tags)

    def snapshot(self):
        return {"ready": list(self.ready),
                "live": {c: sum(owner == c for owner, _ in self.live.values()) for c in self.limits},
                "done": list(self.done), "deliveries": self.deliveries}

def example():
    b = Ledger(range(1, 7), {"A": 2, "B": 1})
    a = b.deliver("A")
    b.deliver("A")
    b.deliver("B")
    print(json.dumps({"event": "first_delivery", **b.snapshot()}))
    assert b.deliver("A") is None
    b.ack("A", a[0])
    b.deliver("A")
    print(json.dumps({"event": "ack_and_refill", **b.snapshot()}))
    b.disconnect("A")
    print(json.dumps({"event": "disconnect_A", **b.snapshot()}))
    b.deliver("A")
    print(json.dumps({"event": "refill_A", **b.snapshot()}))

if __name__ == "__main__":
    example()
