"""Single-worker deterministic FIFO, with optional exact deadline admission."""
from dataclasses import asdict, dataclass
from fractions import Fraction
import json


@dataclass(frozen=True)
class Job:
    name: str
    arrival: int
    duration: int
    deadline: int


@dataclass(frozen=True)
class Decision:
    name: str
    arrival: int
    projected_start: int
    projected_completion: int
    outcome: str


def schedule(jobs, deadline_aware=False):
    free = 0
    previous = 0
    for j in jobs:
        if (type(j.arrival) is not int or type(j.duration) is not int
            or type(j.deadline) is not int or j.arrival < previous
            or j.duration <= 0 or j.deadline < j.arrival):
            raise ValueError("expected ordered nonnegative arrivals, positive duration and valid deadline")
        previous = j.arrival
        start = max(j.arrival, free)
        finish = start + j.duration
        if deadline_aware and finish > j.deadline:
            yield Decision(j.name, j.arrival, start, finish, "rejected")
            continue
        free = finish
        yield Decision(j.name, j.arrival, start, finish,
                       "on_time" if finish <= j.deadline else "late")


def drained_identity(decisions):
    rows = [r for r in decisions if r.outcome != "rejected"]
    if not rows:
        raise ValueError("identity requires positive admitted population")
    end = max(r.projected_completion for r in rows)
    # Boundary starts at zero, empty immediately before any arrivals.
    residence = sum(r.projected_completion - r.arrival for r in rows)
    population = Fraction(residence, end)
    rate = Fraction(len(rows), end)
    sojourn = Fraction(residence, len(rows))
    return population, rate, sojourn


def main():
    jobs = [Job("A", 0, 3, 3), Job("B", 1, 2, 4), Job("C", 2, 1, 6)]
    for aware in (False, True):
        rows = list(schedule(jobs, aware))
        l, rate, w = drained_identity(rows)
        print(json.dumps({"deadline_aware": aware,
                          "decisions": [asdict(r) for r in rows],
                          "L": str(l), "lambda": str(rate), "W": str(w),
                          "identity": l == rate*w}))


if __name__ == "__main__":
    main()
