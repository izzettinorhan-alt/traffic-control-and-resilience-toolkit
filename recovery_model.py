"""Finite queue with an injected service-capacity outage and expiry."""
from collections import deque
import json

def run(arrivals, capacities, bound, lifetime):
    arrivals,capacities=list(arrivals),list(capacities)
    if len(arrivals)!=len(capacities) or any(type(x) is not int or x<0 for x in arrivals+capacities):
        raise ValueError("invalid traces")
    if type(bound) is not int or bound<0 or type(lifetime) is not int or lifetime<0:
        raise ValueError("invalid bounds")
    queue=deque()
    rows=[]
    for t,(a,c) in enumerate(zip(arrivals,capacities)):
        expired=0
        while queue and queue[0]+lifetime<t:
            queue.popleft()
            expired+=1
        accepted=min(a,bound-len(queue))
        queue.extend([t]*accepted)
        completed=min(c,len(queue))
        for _ in range(completed):
            queue.popleft()
        rows.append(dict(tick=t,offered=a,capacity=c,admitted=accepted,
                         shed=a-accepted,expired=expired,completed=completed,remaining=len(queue)))
    return rows

if __name__=="__main__":
    print(json.dumps(run([2]*9,[2,2,0,0,0,2,3,3,3],4,2)))
