"""Deterministic, homogeneous-job admission experiment (not a real-time server)."""

from dataclasses import asdict, dataclass
import json


@dataclass(frozen=True)
class Tick:
    offered: int
    admitted: int
    rejected: int
    completed: int
    outstanding: int


def simulate(arrivals, capacity: int, bound: int | None = None):
    """Admit first, then complete; bound covers pre-completion inventory."""
    if type(capacity) is not int or capacity <= 0:
        raise ValueError("capacity must be a positive integer")
    if bound is not None and (type(bound) is not int or bound < 0):
        raise ValueError("bound must be a nonnegative integer or None")
    outstanding = 0
    for offered in arrivals:
        if type(offered) is not int or offered < 0:
            raise ValueError("arrivals must be nonnegative integers")
        admitted = offered if bound is None else min(offered, bound - outstanding)
        outstanding += admitted
        completed = min(outstanding, capacity)
        outstanding -= completed
        yield Tick(offered, admitted, offered - admitted, completed, outstanding)


def main():
    trace = [12, 12, 12, 4, 4, 4]
    for name, bound in (("unbounded", None), ("bounded", 12)):
        for index, row in enumerate(simulate(trace, 8, bound), 1):
            print(json.dumps({"policy": name, "tick": index, **asdict(row)}))


if __name__ == "__main__":
    main()
