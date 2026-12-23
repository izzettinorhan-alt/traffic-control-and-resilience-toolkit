"""Serial path admission: local duration, return reserve, finite permits."""
from dataclasses import dataclass
import json

@dataclass(frozen=True)
class Stage:
    name: str
    duration: int
    capacity: int
    occupied: int = 0
    reserve: int = 0  # Minimum budget for remaining return processing at this stage.

def traverse(stages, deadline):
    stages = list(stages)
    if type(deadline) is not int or deadline < 0:
        raise ValueError("nonnegative integer time budget required")
    if len({s.name for s in stages}) != len(stages):
        raise ValueError("duplicate stage")
    for s in stages:
        if any(type(x) is not int for x in (s.duration,s.capacity,s.occupied,s.reserve)):
            raise ValueError("integer fields required")
        if s.duration < 0 or s.reserve < 0 or s.capacity <= 0 or not 0 <= s.occupied <= s.capacity:
            raise ValueError("invalid stage constraint")
    remaining = deadline
    held = []
    events = []
    reason = "ok"
    for s in stages:
        if s.duration + s.reserve > remaining:
            reason = "deadline"
        elif s.occupied == s.capacity:
            reason = "overload"
        else:
            held.append(s.name)
            remaining -= s.duration
            events.append({"stage":s.name,"event":"enter","remaining":remaining})
            continue
        events.append({"stage":s.name,"event":reason,"remaining":remaining})
        break
    for name in reversed(held):
        events.append({"stage":name,"event":"release","remaining":remaining})
    return {"reason":reason,"remaining":remaining,"events":events}

def example():
    stages=[Stage("gateway",8,4,reserve=12),Stage("conversion",20,3,reserve=7),
            Stage("storage",10,2,reserve=5)]
    for budget in (50,35):
        print(json.dumps({"budget":budget,**traverse(stages,budget)}))
    blocked=stages[:-1]+[Stage("storage",10,2,2,5)]
    print(json.dumps({"budget":50,"occupied_storage":2,**traverse(blocked,50)}))

if __name__ == "__main__":
    example()
