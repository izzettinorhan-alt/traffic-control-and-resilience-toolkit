"""Serial logical-request replay with a finite extra-attempt budget."""
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class Call:
    key: str
    outcomes: tuple[str, ...]
    safe: bool = True
    deadline: int = 100  # Abstract time ticks, relative to request start.

def replay(calls, extra, max_attempts=3, duration=10, delay=5):
    for value, minimum in ((extra, 0), (max_attempts, 1), (duration, 1), (delay, 0)):
        if type(value) is not int or value < minimum:
            raise ValueError("invalid budget or timing parameter")
    calls = list(calls)
    if len({c.key for c in calls}) != len(calls):
        raise ValueError("duplicate call identity")
    for c in calls:
        if type(c.deadline) is not int or c.deadline < 0 or not c.outcomes or any(
            x not in ("ok", "transient", "permanent") for x in c.outcomes
        ):
            raise ValueError("invalid scripted call")
    left = extra
    rows = []
    for c in calls:
        attempts = elapsed = 0
        reason = "deadline"
        while attempts < max_attempts:
            wait = delay if attempts else 0
            if elapsed + wait + duration > c.deadline:
                reason = "deadline"
                break
            if attempts:
                if left == 0:
                    reason = "budget"
                    break
                left -= 1
            elapsed += wait + duration
            outcome = c.outcomes[min(attempts, len(c.outcomes) - 1)]
            attempts += 1
            if outcome != "transient":
                reason = outcome
                break
            if not c.safe:
                reason = "unsafe"
                break
            reason = "attempt_cap"
        rows.append({"key": c.key, "attempts": attempts, "elapsed": elapsed, "reason": reason})
    return {"initials": sum(r["attempts"] > 0 for r in rows),
            "attempts": sum(r["attempts"] for r in rows), "remaining": left,
            "successes": sum(r["reason"] == "ok" for r in rows), "rows": rows}

def example():
    calls = [Call("a", ("transient", "ok")), Call("b", ("transient",)),
             Call("c", ("transient", "ok")), Call("d", ("ok",))]
    for budget in (0, 2, 8):
        print(json.dumps({"extra": budget, **replay(calls, budget)}))

if __name__ == "__main__":
    example()
