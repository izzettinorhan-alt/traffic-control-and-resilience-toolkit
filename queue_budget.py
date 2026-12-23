"""Deterministic online forecast: identical FIFO workers and waiting budgets."""
from dataclasses import asdict, dataclass
import heapq
import json


@dataclass(frozen=True)
class Candidate:
    name: str
    arrival: int
    duration: int
    deadline: int
    payload: int


class QueueBudget:
    def __init__(self,workers,count_cap,byte_cap):
        if (type(workers) is not int or workers<=0 or
            any(type(c) is not int or c<0 for c in (count_cap,byte_cap))):
            raise ValueError("invalid budget")
        self._free=[0]*workers
        self._pending=[]
        self._bytes=0
        self._last=0
        self._count_cap=count_cap
        self._byte_cap=byte_cap

    def offer(self,job):
        t,s,d,b=job.arrival,job.duration,job.deadline,job.payload
        if (any(type(v) is not int for v in (t,s,d,b))
            or t<self._last or s<=0 or d<0 or b<0):
            raise ValueError("invalid ordered candidate")
        self._last=t
        while self._pending and self._pending[0][0]<=t:
            _,size=heapq.heappop(self._pending)
            self._bytes-=size
        i=min(range(len(self._free)),key=lambda n:(self._free[n],n))
        start=max(t,self._free[i])
        finish=start+s
        if finish>d:
            decision="deadline"
        elif start>t and len(self._pending)+1>self._count_cap:
            decision="count"
        elif start>t and self._bytes+b>self._byte_cap:
            decision="bytes"
        else:
            decision="admitted"
            self._free[i]=finish
            if start>t:
                heapq.heappush(self._pending,(start,b))
                self._bytes+=b
        return {"candidate":asdict(job),"decision":decision,"projected_worker":i,
                "projected_start":start,"projected_finish":finish,**self.snapshot()}

    def snapshot(self):
        return {"waiting_count":len(self._pending),"waiting_bytes":self._bytes,
                "worker_free":list(self._free)}


TRACE=[
    Candidate("A",0,4,4,3),Candidate("B",0,6,6,5),
    Candidate("C",1,3,7,4),Candidate("D",1,2,8,4),
    Candidate("E",2,1,12,1),Candidate("F",4,1,9,5),
    Candidate("G",6,1,7,1),Candidate("H",7,1,8,1),
]


if __name__=="__main__":
    model=QueueBudget(2,2,8)
    for job in TRACE:
        print(json.dumps(model.offer(job)))
