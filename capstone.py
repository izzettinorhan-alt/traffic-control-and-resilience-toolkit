"""Integrated finite, serial multi-tenant traffic-policy experiment."""
from collections import deque,Counter
from dataclasses import dataclass
from bucket_models import TokenBucket
import json

@dataclass(frozen=True)
class Job:
    key:str
    tenant:str
    deadline:int  # inclusive absolute model tick
    transient:bool=False

def run(batches, capacities, quota, queue_cap, retry_budget=0):
    batches=[list(x) for x in batches]
    capacities=list(capacities)
    if len(batches)!=len(capacities) or any(type(c) is not int or c<0 for c in capacities):
        raise ValueError("invalid capacities")
    if not quota or any(type(v) is not int or v<=0 for v in quota.values()):
        raise ValueError("positive tenant quota required")
    if type(queue_cap) is not int or queue_cap<=0 or type(retry_budget) is not int or retry_budget<0:
        raise ValueError("invalid queue or budget")
    jobs=[j for b in batches for j in b]
    if len({j.key for j in jobs})!=len(jobs) or any(j.tenant not in quota or type(j.deadline) is not int for j in jobs):
        raise ValueError("invalid job identity, tenant, or deadline")
    tenants=list(quota)
    buckets={k:TokenBucket(v,v) for k,v in quota.items()}
    queues={k:deque() for k in tenants}
    outcomes={}
    attempts=Counter()
    charges=Counter()
    cursor=0
    trace=[]
    budget=retry_budget
    for t,(batch,capacity) in enumerate(zip(batches,capacities)):
        for q in queues.values():
            kept=deque()
            while q:
                j=q.popleft()
                if j.deadline<t:
                    outcomes[j.key]="expired"
                else:
                    kept.append(j)
            q.extend(kept)
        for j in batch:
            q=queues[j.tenant]
            if j.deadline<t:
                outcomes[j.key]="expired"
            elif len(q)>=queue_cap:
                outcomes[j.key]="shed"
            elif not buckets[j.tenant].allow(t):
                outcomes[j.key]="quota"
            else:
                charges[j.tenant]+=1
                q.append(j)
        peak=sum(map(len,queues.values()))
        retry=[]
        dispatched=0
        for _ in range(capacity):
            avail=[(cursor+i)%len(tenants) for i in range(len(tenants))
                   if queues[tenants[(cursor+i)%len(tenants)]]]
            if not avail:
                break
            idx=avail[0]
            cursor=(idx+1)%len(tenants)
            j=queues[tenants[idx]].popleft()
            attempts[j.key]+=1
            dispatched+=1
            if j.transient and attempts[j.key]==1:
                if budget>0 and j.deadline>t:
                    budget-=1
                    retry.append(j)
                else:
                    outcomes[j.key]="failed"
            else:
                outcomes[j.key]="ok"
        # The removed job reserved its own freed slot: no arrivals occur here.
        for j in retry:
            queues[j.tenant].append(j)
        trace.append(dict(tick=t,capacity=capacity,offered=len(batch),dispatched=dispatched,
                          peak=peak,queued={k:len(q) for k,q in queues.items()},
                          retry_remaining=budget,terminal=Counter(outcomes.values())))
    pending=[j.key for q in queues.values() for j in q]
    return dict(outcomes=outcomes,pending=pending,attempts=dict(attempts),
                charges=dict(charges),retry_remaining=budget,trace=trace)

def example():
    batches=[[Job("a1","A",3,True),Job("a2","A",3),Job("a3","A",3),
              Job("b1","B",3)],
             [Job("a4","A",1),Job("b2","B",3)],
             [Job("b3","B",4)],[],[]]
    for budget in (0,1):
        print(json.dumps({"budget":budget,**run(batches,[2,0,1,2,2],{"A":2,"B":1},3,budget)}))

if __name__=="__main__":
    example()
