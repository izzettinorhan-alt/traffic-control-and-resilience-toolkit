"""Finite discrete-time open/closed arrival comparison."""
from collections import deque
import json

def run(mode, ticks=12, sources=3, workers=2, duration=3, bound=5):
    if mode not in ("open","closed") or any(type(x) is not int or x<1 for x in
            (ticks,sources,workers,duration,bound)):
        raise ValueError("invalid scenario")
    waiting=deque()
    active=[]
    offered=admitted=rejected=completed=0
    latencies=[]
    trace=[]
    for t in range(ticks):
        # Completion before arrivals; fixed-duration work.
        done=[x for x in active if x[1]==t]
        active=[x for x in active if x[1]!=t]
        completed+=len(done)
        latencies.extend(t-born for born,_ in done)
        new=sources if mode=="open" else max(0,sources-len(waiting)-len(active))
        offered+=new
        accepted=min(new,max(0,bound-len(waiting)-len(active)))
        admitted+=accepted
        rejected+=new-accepted
        waiting.extend([t]*accepted)
        while waiting and len(active)<workers:
            active.append((waiting.popleft(),t+duration))
        trace.append(dict(tick=t,offered=new,admitted=accepted,rejected=new-accepted,
                          completed=len(done),waiting=len(waiting),active=len(active)))
    return dict(mode=mode,offered=offered,admitted=admitted,rejected=rejected,
                completed=completed,outstanding=len(waiting)+len(active),
                completed_latency=latencies,trace=trace)

if __name__=="__main__":
    for mode in ("open","closed"):
        print(json.dumps(run(mode)))
