"""Functional homogeneous-work comparison, not a throughput benchmark."""
from fractions import Fraction
import json
from window_limiters import FixedWindow, SlidingLog, SlidingCounter
from bucket_models import TokenBucket, DebtMeter, FIFOShaper

TRACES = {
    "boundary": [(9,4),(10,4)],
    "late_burst": [(9,4),(15,4)],
    "smooth": [(t,1) for t in range(0,30,3)],
    "sustained": [(t,1) for t in range(30)],
    "post_idle": [(0,4),(50,4)],
}


def compare(trace):
    groups = tuple(trace)
    rate = Fraction(2,5)
    policies = {
        "fixed":FixedWindow(10,4),
        "log":SlidingLog(10,4),
        "weighted":SlidingCounter(10,4),
        "conservative":SlidingCounter(10,4,True),
        "token":TokenBucket(4,rate),
        "debt":DebtMeter(4,rate),
        "shaper":FIFOShaper(4,rate),
    }
    output={}
    for name,p in policies.items():
        history=[]
        finishes=[]
        offered=0
        peak=0
        for t,g in groups:
            if type(g) is not int or g<0:
                raise ValueError("offered count must be nonnegative integer")
            offered+=g
            for _ in range(g):
                if name=="shaper":
                    finish=p.offer(t)
                    ok=finish is not None
                    if ok:
                        finishes.append((t,finish))
                else:
                    ok=p.allow(t)
                if ok:
                    history.append(t)
                peak=max(peak,sum(t-10<a<=t for a in history))
        result={"offered":offered,"admitted":len(history),
                "rejected":offered-len(history),"peak_true_rolling_count":peak,
                "accepted_ticks":history}
        if name=="shaper":
            result["scheduled"]=[{"arrival":t,"finish":str(f),"lag":str(f-t)} for t,f in finishes]
        output[name]=result
    return output


def main():
    for label,trace in TRACES.items():
        for policy,result in compare(trace).items():
            print(json.dumps({"trace":label,"policy":policy,**result}))


if __name__=="__main__":
    main()
