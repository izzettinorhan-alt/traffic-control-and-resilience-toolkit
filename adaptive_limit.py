"""Integer educational AIMD window rule; no production controller claims."""
from dataclasses import dataclass
import json

@dataclass(frozen=True)
class Window:
    admitted: int
    completed: int
    bad: int
    latency_ms: int | None

@dataclass(frozen=True)
class Config:
    floor: int = 1
    ceiling: int = 12
    target_ms: int = 20
    step: int = 1
    numerator: int = 1
    denominator: int = 2

def update(limit, w, c=Config()):
    vals=(limit,c.floor,c.ceiling,c.target_ms,c.step,c.numerator,c.denominator,
          w.admitted,w.completed,w.bad)
    if any(type(v) is not int for v in vals):
        raise ValueError("integer parameters required")
    if not (1<=c.floor<=limit<=c.ceiling and c.target_ms>0 and c.step>0
            and 0<c.numerator<c.denominator):
        raise ValueError("invalid controller settings")
    if not (0<=w.completed<=w.admitted<=limit and 0<=w.bad<=w.completed):
        raise ValueError("invalid batch counters")
    if w.completed == 0:
        if w.latency_ms is not None:
            raise ValueError("no latency without completion")
        return limit,"no_samples"
    if type(w.latency_ms) is not int or w.latency_ms<=0:
        raise ValueError("positive observed latency required")
    if w.bad or w.latency_ms>c.target_ms:
        return max(c.floor,limit*c.numerator//c.denominator),"decrease"
    if w.completed==w.admitted==limit:
        return min(c.ceiling,limit+c.step),"increase"
    return limit,"hold"

def example():
    cases=[Window(4,4,0,10),Window(5,5,0,15),Window(6,6,1,35),
           Window(2,2,0,10),Window(0,0,0,None),Window(3,3,0,20)]
    limit=4
    for w in cases:
        next_limit,action=update(limit,w)
        print(json.dumps({"limit":limit,**w.__dict__,"action":action,"next":next_limit}))
        limit=next_limit

if __name__ == "__main__":
    example()
