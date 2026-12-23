"""Batch-visible unit-work allocation; no online or distributed guarantees."""
import json


def allocate(demand, capacity, reservations, policy):
    demand, reservations = tuple(demand), tuple(reservations)
    if (type(capacity) is not int or capacity < 0
        or len(demand) != len(reservations)
        or any(type(x) is not int or x < 0 for x in demand + reservations)
        or sum(reservations) > capacity):
        raise ValueError("invalid demand, capacity or reservation")
    if policy not in ("first", "strict", "borrow"):
        raise ValueError("unknown policy")
    allocated = ([0] * len(demand) if policy == "first"
                 else [min(d, r) for d, r in zip(demand, reservations)])
    remaining = capacity - sum(allocated)
    if policy != "strict":
        for i, d in enumerate(demand):
            grant = min(d - allocated[i], remaining)
            allocated[i] += grant
            remaining -= grant
    return tuple(allocated), remaining


def main():
    for demand in ([12, 1], [12, 12], [1, 12], [0, 0], [2, 2]):
        for policy in ("first", "strict", "borrow"):
            a, free = allocate(demand, 8, [4, 4], policy)
            print(json.dumps({"demand": demand, "policy": policy,
                              "allocated": a, "unused": free,
                              "rejected": sum(demand)-sum(a)}))
    a, free = allocate([8,8,8], 8, [2,2,2], "borrow")
    print(json.dumps({"three_tenants": a, "unused": free}))


if __name__ == "__main__":
    main()
