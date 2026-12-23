"""Finite, deterministic allocation of a trusted batch work budget."""
from dataclasses import dataclass, asdict
import json

@dataclass(frozen=True)
class Job:
    key: str
    criticality: int  # Higher first.
    full: int
    reduced: int | None = None

def allocate(jobs, budget, allow_reduced=True):
    jobs = list(jobs)
    if type(budget) is not int or budget < 0:
        raise ValueError("nonnegative integer budget required")
    if len({j.key for j in jobs}) != len(jobs):
        raise ValueError("duplicate job identity")
    for j in jobs:
        if type(j.criticality) is not int or type(j.full) is not int or j.full <= 0:
            raise ValueError("invalid job")
        if j.reduced is not None and (type(j.reduced) is not int or not 0 < j.reduced < j.full):
            raise ValueError("invalid reduced cost")
    left = budget
    rows = []
    for j in sorted(jobs, key=lambda j: -j.criticality):
        if j.full <= left:
            mode, cost = "full", j.full
        elif allow_reduced and j.reduced is not None and j.reduced <= left:
            mode, cost = "reduced", j.reduced
        else:
            mode, cost = "shed", 0
        left -= cost
        rows.append({"key": j.key, "mode": mode, "cost": cost})
    return {"budget": budget, "remaining": left, "rows": rows}

def example():
    jobs = [Job("preview-a", 1, 4, 1), Job("archive", 0, 4),
            Job("essential", 2, 5), Job("preview-b", 1, 4, 2)]
    for reduced in (False, True):
        print(json.dumps({"allow_reduced": reduced, **allocate(jobs, 11, reduced)}))

if __name__ == "__main__":
    example()
