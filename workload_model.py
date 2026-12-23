"""Complete-tick arrival envelopes and matched demand experiments."""
import json
from queue_model import simulate


def counts(trace):
    values = tuple(trace)
    if any(type(x) is not int or x < 0 for x in values):
        raise ValueError("expected nonnegative integer work units")
    return values


def envelope(trace, width):
    a = counts(trace)
    if type(width) is not int or not 1 <= width <= len(a):
        raise ValueError("invalid complete-tick width")
    running = sum(a[:width])
    maximum = running
    for i in range(width, len(a)):
        running += a[i] - a[i - width]
        maximum = max(maximum, running)
    return maximum


def burst_excess(trace, rate):
    a = counts(trace)
    if type(rate) is not int or rate < 0:
        raise ValueError("rate must be a nonnegative integer")
    return max([0] + [envelope(a, w) - rate * w for w in range(1, len(a)+1)])


def estimated_cost(costs):
    return sum(counts(costs))


def main():
    traces = {
        "smooth": [6] * 10,
        "front_loaded": [12] * 5 + [0] * 5,
        "alternating": [12, 0] * 5,
        "short_burst": [15] + [5] * 9,
    }
    for name, a in traces.items():
        records = list(simulate(a, 8))
        print(json.dumps({"trace": name, "arrivals": a, "total": sum(a),
                          "envelopes": {w: envelope(a, w) for w in (1, 5, 10)},
                          "burst_excess": burst_excess(a, 6),
                          "peak_outstanding": max(r.outstanding for r in records),
                          "inventory": [r.outstanding for r in records]}))
    print(json.dumps({"estimated_costs": [estimated_cost([1]*6),
                                         estimated_cost([1,1,1,4,4,4])]}))


if __name__ == "__main__":
    main()
