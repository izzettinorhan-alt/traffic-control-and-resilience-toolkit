"""Synthetic window plant with controllable feedback delay and hysteresis."""
import json

def simulate(epochs, lag=0, step=1, low=15, high=25,
             capacity=5, initial=3, demand=12, ceiling=12):
    values=(epochs,lag,step,low,high,capacity,initial,demand,ceiling)
    if any(type(v) is not int for v in values):
        raise ValueError("integer parameters required")
    if not (epochs>=1 and lag>=0 and step>=1 and 10<=low<=high
            and capacity>=1 and demand>=1 and 1<=initial<=ceiling):
        raise ValueError("invalid simulation settings")
    limit=initial
    rows=[]
    for t in range(epochs):
        admitted=min(limit,demand)
        # An invented latency curve, not measured server behavior.
        latency=10+10*max(0,admitted-capacity)
        observed=rows[t-lag]["latency"] if lag and t>=lag else (latency if lag==0 else None)
        action="hold"
        next_limit=limit
        if observed is not None:
            if observed>high:
                next_limit=max(1,limit-step)
                action="decrease"
            elif observed<low:
                next_limit=min(ceiling,limit+step)
                action="increase"
        rows.append({"epoch":t,"limit":limit,"admitted":admitted,"latency":latency,
                     "observed":observed,"action":action,"next":next_limit})
        limit=next_limit
    return rows

def summary(rows):
    return {"limits":[r["limit"] for r in rows],
            "peak_latency":max(r["latency"] for r in rows),
            "limits_min":min(r["limit"] for r in rows),
            "limits_max":max(r["limit"] for r in rows),
            "over_25":sum(r["latency"]>25 for r in rows)}

if __name__ == "__main__":
    for lag,step,low,high in [(0,1,15,25),(2,1,15,25),(2,2,15,25),(2,1,20,40)]:
        rows=simulate(16,lag,step,low,high)
        print(json.dumps({"lag":lag,"step":step,"low":low,"high":high,
                          **summary(rows),"trace":rows}))
