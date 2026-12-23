"""Finite-batch DRR and strict priority; no wall-clock timing or concurrency."""
from collections import deque
import json


class FairQueue:
    def __init__(self,quantum,caps):
        q=dict(quantum);limits=dict(caps)
        if (set(q)!=set(limits) or not q
            or any(not isinstance(k,str) or not k for k in q)
            or any(type(v) is not int or v<=0 for v in q.values())
            or any(type(v) is not int or v<0 for v in limits.values())):
            raise ValueError("invalid finite queue configuration")
        self._quantum=q
        self._caps=limits
        self._queues={k:deque() for k in q}
        self._deficit=dict.fromkeys(q,0)

    def enqueue(self,cls,cost):
        if type(cost) is not int or cost<=0:
            raise ValueError("cost must be a positive integer")
        if cls not in self._queues:
            return False
        queue=self._queues[cls]
        if len(queue)>=self._caps[cls]:
            return False
        queue.append(cost)
        return True

    def visit_round(self):
        dispatched=[]
        for cls,queue in self._queues.items():
            if not queue:
                self._deficit[cls]=0
                continue
            self._deficit[cls]+=self._quantum[cls]
            while queue and queue[0]<=self._deficit[cls]:
                cost=queue.popleft()
                self._deficit[cls]-=cost
                dispatched.append((cls,cost))
            if not queue:
                self._deficit[cls]=0
        return dispatched

    def nonempty(self):
        return any(self._queues.values())

    def snapshot(self):
        return {"waiting":{k:len(q) for k,q in self._queues.items()},
                "deficit":dict(self._deficit)}

    def drain_priority(self):
        """Strict configured class order; alternative on a fresh instance."""
        dispatched=[]
        for cls,queue in self._queues.items():
            while queue:
                dispatched.append((cls,queue.popleft()))
            self._deficit[cls]=0
        return dispatched


def example():
    q=FairQueue({"A":2,"B":2},{"A":2,"B":8})
    for cost in (4,4):
        assert q.enqueue("A",cost)
    for _ in range(8):
        assert q.enqueue("B",1)
    return q


def main():
    q=example()
    step=0
    while q.nonempty():
        step+=1
        events=q.visit_round()
        print(json.dumps({"policy":"DRR","round":step,"dispatch":events,
                          "cost":{k:sum(c for cls,c in events if cls==k) for k in ("A","B")},
                          **q.snapshot()}))
    q=example()
    print(json.dumps({"policy":"strict_priority","dispatch":q.drain_priority(),**q.snapshot()}))


if __name__=="__main__":
    main()
