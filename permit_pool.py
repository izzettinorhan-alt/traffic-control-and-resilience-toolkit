"""Local weighted nonblocking permit ownership; no remote cancellation."""
from threading import Lock
import json


class Permit:
    def __init__(self,pool):
        self._pool=pool

    def close(self):
        return self._pool._release(self)

    def __enter__(self):
        return self

    def __exit__(self,exc_type,exc,tb):
        self.close()
        return False


class PermitPool:
    def __init__(self,capacity):
        if type(capacity) is not int or capacity<0:
            raise ValueError("invalid capacity")
        self._capacity=capacity
        self._available=capacity
        self._live={}
        self._lock=Lock()

    def acquire(self,weight=1):
        if type(weight) is not int or weight<=0:
            raise ValueError("weight must be positive integer")
        with self._lock:
            if weight>self._available:
                return None
            permit=Permit(self)
            self._live[permit]=weight
            self._available-=weight
            return permit

    def _release(self,permit):
        with self._lock:
            weight=self._live.pop(permit,0)
            self._available+=weight
            return weight

    def snapshot(self):
        with self._lock:
            return {"capacity":self._capacity,"available":self._available,
                    "held":sum(self._live.values()),"live_claims":len(self._live)}


def main():
    pool=PermitPool(8)
    print(json.dumps({"action":"initial",**pool.snapshot()}))
    a=pool.acquire(3)
    print(json.dumps({"action":"acquire 3",**pool.snapshot()}))
    b=pool.acquire(4)
    print(json.dumps({"action":"acquire 4",**pool.snapshot()}))
    denied=pool.acquire(2)
    print(json.dumps({"action":"attempt 2","denied":denied is None,**pool.snapshot()}))
    a.close()
    print(json.dumps({"action":"release 3",**pool.snapshot()}))
    c=pool.acquire(2)
    print(json.dumps({"action":"acquire 2",**pool.snapshot()}))
    b.close();c.close()
    exception_observed=False
    try:
        with pool.acquire(3):
            raise RuntimeError("controlled demonstration")
    except RuntimeError:
        exception_observed=True
    print(json.dumps({"action":"exception scope","observed":exception_observed,**pool.snapshot()}))


if __name__=="__main__":
    main()
